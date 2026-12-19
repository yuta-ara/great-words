"""Convert the active shelf to immutable JSON and retire per-edition media URLs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess

import browser_editions as browser
from owner_auto_release import existing_source, recover, safe_dir, seed, source_map
from pages import catalogue, inspect, install, require
from press.build import FILES, write_json
from press.discover import ID, ROOT, PressError, strict

ALLOWED = frozenset(FILES)


def retired_files(root):
    """Only exact generated names in tracked objects/<id>/<64-hex> directories."""
    import re
    output = subprocess.check_output(['git', 'ls-files', '-z', '--', 'objects/'], cwd=root)
    for item in output.decode().split('\0'):
        if not item:
            continue
        p=Path(item)
        if (len(p.parts)==4 and p.name in ALLOWED and ID.fullmatch(p.parts[1])
                and re.fullmatch('[0-9a-f]{64}',p.parts[2])):
            absolute=root/p
            require(absolute.resolve()==absolute and absolute.is_file(), 'UNSAFE_MEDIA '+item)
            yield p


def prepare(out, site, root=ROOT):
    previous, old=catalogue(root)
    require(old and not out.exists() and not site.exists(), 'MIGRATION_OUTPUT')
    require(out!=site and out not in site.parents and site not in out.parents, 'OVERLAPPING_OUTPUT')
    effective=out/'effective'/'books'
    effective.mkdir(parents=True)
    inputs=source_map(root)
    legacy=[bid for bid,row in old.items() if 'browser' not in row]
    retired=list(retired_files(root))
    require(legacy and retired, 'NOTHING_TO_MIGRATE')
    def materialize(bid):
        row=old[bid]
        dest=effective/(bid+'.json')
        if bid in inputs:
            shutil.copyfile(inputs[bid],dest)
        try:
            existing_source(row,dest)
        except (OSError,PressError,ValueError,KeyError):
            recover(row,dest,root)
        seed(row,dest,out,root)
        if bid in legacy:
            proof=out/'records'/(bid+'.json')
            record=strict(proof.read_bytes())
            browser.pack(record,out/'objects'/bid/row['key'])
            write_json(proof,record)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(materialize, old))
    browser.preview(out,site,ranks={bid:i for i,bid in enumerate(old)})
    tag, records=inspect(out,site,effective.parent,expected_ids=old)
    require(all('browser' in r['row'] for r in records), 'LEGACY_ROW')
    _, newer=catalogue(site)
    require(list(newer)==list(old), 'SHELF_ORDER')
    plan=dict(previous=previous,release=tag,legacy=legacy,retire=[p.as_posix() for p in retired])
    write_json(out/'migration.json',plan)
    print(f'Prepared {len(old)} unchanged titles; {len(legacy)} migrated; {len(retired)} old files staged for retirement',flush=True)
    return plan


def stage(out,site,root=ROOT):
    plan=strict((out/'migration.json').read_bytes())
    previous,old=catalogue(root)
    require(previous==plan['previous'], 'SHELF_MOVED')
    effective=out/'effective'
    tag,records=inspect(out,site,effective,expected_ids=old)
    require(tag==plan['release'] and all('browser' in r['row'] for r in records), 'MIGRATION_PLAN')
    _,newer=catalogue(site)
    require(list(newer)==list(old), 'SHELF_ORDER')
    for bid,before in old.items():
        expected=dict(before)
        for f in browser.FORMATS:
            expected.pop(f,None)
        actual={k:v for k,v in newer[bid].items() if k not in ('browser','browser_sha256')}
        baseline={k:v for k,v in expected.items() if k not in ('browser','browser_sha256')}
        require(actual==baseline,'BOOK_CHANGED '+bid)
        if 'browser' in before:
            require(newer[bid]==before,'JSON_EDITION_CHANGED '+bid)
    retire=list(retired_files(root))
    require([p.as_posix() for p in retire]==plan['retire'], 'MEDIA_SET_CHANGED')
    size=sum((root/p).stat().st_size for p in retire)
    install(site,tag,records,root=root,owner=True)
    for p in retire:
        (root/p).unlink()
    inspect(out,root,effective,expected_ids=old)
    require(not any((root/p).exists() for p in retire), 'MEDIA_STILL_PRESENT')
    write_json(root/'releases'/tag/'retire-static.json',dict(
        previous=previous,release=tag,count=len(old),converted=len(plan['legacy']),
        retired_files=len(retire),retired_bytes=size))
    print(f'{len(old)} JSON editions; {len(retire)} old files removed; {size} bytes removed before JSON additions',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('prepare','stage'))
    parser.add_argument('--out',required=True)
    parser.add_argument('--site',required=True)
    args=parser.parse_args()
    (prepare if args.action=='prepare' else stage)(safe_dir(args.out),safe_dir(args.site))
