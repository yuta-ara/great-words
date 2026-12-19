"""Validate the complete staged shelf, then optionally install signed media in one Git tree."""
import argparse
import os
import re
import shutil
from pathlib import Path
from press.build import FILES
from browser_editions import filenames, NAME as BROWSER_FILE
from press.discover import ROOT, PressError, paths, read, sha, strict
from press.quality import approval
from press.release import version

def require(ok, reason):
    if not ok:
        raise PressError(reason, exit_code=4)

def checked(root, relative, digest=None):
    path = root / relative
    require(path.is_relative_to(root) and path.resolve() == path and path.is_file()
            and path.stat().st_size > 0, 'MISSING_OR_UNSAFE ' + str(relative))
    raw = path.read_bytes()
    require(not digest or sha(raw) == digest, 'HASH ' + str(relative))
    return raw

def catalogue(root):
    current = strict(checked(root, 'current.json'))
    tag = current['release']
    require(re.fullmatch('[0-9a-f]{64}', tag) and current['manifest'] == f'releases/{tag}/manifest.json', 'MANIFEST_PATH')
    manifest = strict(checked(root, current['manifest'], current['sha256']))
    rows = {}
    for shard in manifest['shards']:
        items = strict(checked(root, shard['path'], shard['sha256']))
        require(len(items) == shard['count'], 'SHARD')
        for row in items:
            bid = row['id']
            require(bid not in rows, 'DUPLICATE')
            bucket = sha(bid.encode())[:2]
            detail = strict(checked(root, f'releases/{tag}/detail/{bucket}.json'))
            require(detail.get(bid) == row, 'DETAIL ' + bid)
            rows[bid] = row
    require(len(rows) == manifest['total'], 'COUNT')
    return tag, rows

def inspect(out, site, root=ROOT, expected_ids=None):
    tag, rows = catalogue(site)
    records = []
    inputs = paths(root)
    if expected_ids is not None:
        expected_ids = set(expected_ids)
        require(expected_ids and set(rows) == expected_ids and expected_ids <= {p.stem for p in inputs}, 'SELECTION')
        inputs = [p for p in inputs if p.stem in expected_ids]
    for path in inputs:
        book, raw = read(path)
        bid = path.stem
        record = strict(checked(out, 'records/'+bid+'.json'))
        require(record['id'] == bid and sha(raw) == record['input_sha256']
                and record['version'] == book['version'] and record['row']['title'] == book['title']
                and record['checks']['epubcheck'] is True and not record['legacy'], 'STALE '+bid)
        row = rows.get(bid)
        require(row == record['row'] and re.fullmatch('[0-9a-f]{64}', record['key']), 'RECORD '+bid)
        prefix = 'objects/'+bid+'/'+record['key']+'/'
        for name in filenames(record):
            field = {'book.pdf':'pdf','book.epub':'epub','book.html':'html','thumb.jpg':'thumb'}.get(name)
            if name == BROWSER_FILE:
                require(row['browser'] == prefix+name and
                        row['browser_sha256'] == record['output_hashes'][name], 'BROWSER_PATH '+bid)
            if field:
                require(row[field] == prefix+name, 'PATH '+bid)
            checked(site, prefix+name, record['output_hashes'][name])
        records.append(record)
    require(len(rows)==len(records), 'INCOMPLETE')
    # An intentionally empty shelf is valid for verification only. Stale output,
    # a requested subset or missing records for existing inputs remains invalid.
    if not records:
        require(expected_ids is None and not inputs and not any((out/'records').glob('*.json')), 'INCOMPLETE')
    return tag, records

def install(site, tag, records, ledger=None, key=None, root=ROOT, owner=False):
    # Check all edition invariants before installing signed or owner-authorized media.
    _, old = catalogue(root)
    require(records, 'INCOMPLETE')
    require(set(old) <= {r['id'] for r in records}, 'REMOVAL_HELD')
    for r in records:
        bid=r['id']
        if bid in old:
            prev=old[bid]
            require(prev['title']==r['row']['title'] and version(prev['version'])<=version(r['version']), 'EDITION '+bid)
            if prev['version']==r['version'] and prev['key']!=r['key']:
                # A partially transferred edition may be repaired after signed review.
                old_folder=root/'objects'/bid/prev['key']
                require(not owner and not all((old_folder/f).is_file() for f in FILES), 'VERSION_CONFLICT '+bid)
        if not owner:
            approval(r,ledger,key)
    for r in records:
        d=Path('objects')/r['id']/r['key']
        require((root/d).resolve()==root/d,'UNSAFE_OBJECT')
        (root/d).mkdir(parents=True,exist_ok=True)
        for name in filenames(r):
            target=root/d/name
            if not target.exists():
                require(not target.is_symlink(),'UNSAFE_FILE')
                shutil.copyfile(site/d/name,target)
            checked(root,d/name,r['output_hashes'][name])
    folder=Path('releases')/tag
    require((root/folder).resolve()==root/folder,'UNSAFE_RELEASE')
    for source in (site/folder).rglob('*.json'):
        relative=source.relative_to(site)
        dst=root/relative
        require(dst.resolve()==dst,'UNSAFE_RELEASE')
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists():
            shutil.copyfile(source,dst)
        checked(root,relative,sha(source.read_bytes()))
    tmp = root/'current.json.tmp'
    require(not tmp.exists() and not tmp.is_symlink(), 'UNSAFE_POINTER')
    shutil.copyfile(site/'current.json', tmp)
    os.replace(tmp, root/'current.json')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('site',type=Path)
    parser.add_argument('--signed',action='store_true')
    parser.add_argument('--owner',action='store_true',help='owner-approved release without signed review')
    args=parser.parse_args()
    site=args.site.resolve()
    tag,records=inspect(args.out.resolve(),site)
    if args.owner:
        install(site,tag,records,owner=True)
        inspect(args.out.resolve(),ROOT)
    elif args.signed:
        install(site,tag,records,Path(os.environ['ARAKI_PRIVATE_ROOT']),os.environ['ARAKI_APPROVAL_PUBLIC_KEY'])
        inspect(args.out.resolve(),ROOT)
    else:
        with open(os.environ.get('GITHUB_STEP_SUMMARY',os.devnull),'a') as f:
            print('### 組版・媒体照合済み（公開前）',file=f)
            for r in records:
                print('-',r['id'],r['version'],r['checks']['pdf_pages'],'頁',file=f)
    print('checked',len(records),'books, release',tag)
