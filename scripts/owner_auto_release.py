"""Build owner-authorized new titles and higher editions in isolation."""
import argparse
import concurrent.futures as futures
import json
import shutil
import subprocess
import re
import os
from press.release import version
from pathlib import Path

from pages import catalogue, checked, inspect, install, require
from press.build import FILES, build_one, key_for, verify_object, write_json
from press.discover import ROOT, ID, PressError, blobsha, paths, read, sha, strict
from press.document import body_characters, document
from press.preview import preview
import browser_editions
from press.validate import validate

def volume_ok(record):
    # Lower bounds only (owner path): long books are not held for volume.
    # Kept here, not in press/quality.py, because press code hashes feed the
    # edition key; changing them makes published books VERSION_CONFLICT.
    return record['body_characters']>=40000 and record['checks']['pdf_pages']>=180

def safe_dir(value):
    p = Path(value).resolve()
    require(p != ROOT and ROOT not in p.parents and p not in ROOT.parents,
            'UNSAFE_OUTPUT')
    return p

def source_map(root=ROOT):
    return {p.stem: p for p in paths(root)}

def classify(row, path):
    """Compare with the published row, never with the preceding push."""
    book, raw = read(path)
    value = book.get('version')
    require(isinstance(value, str) and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', value),
            'INVALID_VERSION')
    if row is None:
        return 'added'
    require(row['title'] == book.get('title'), 'TITLE_CHANGED')
    before, after = version(row['version']), version(value)
    require(after >= before, 'VERSION_DOWNGRADE')
    if after > before:
        return 'revised'
    try:
        validate(book)
        key = key_for(document(book), raw)
    except (PressError, ValueError, TypeError, KeyError) as exc:
        raise PressError('VERSION_CONFLICT', detail=str(exc)[:160]) from exc
    require(row['key'] == key, 'VERSION_CONFLICT')
    return 'unchanged'


def recover(row, dest, root):
    """Find the exact released input in checked-out history, never restore it over books/."""
    bid = row['id']
    require(ID.fullmatch(bid), 'BAD_ID')
    name = 'books/' + bid + '.json'
    commits = subprocess.check_output(
        ['git', 'log', '--format=%H', 'HEAD', '--', name], cwd=root, text=True)
    for commit in commits.splitlines():
        result = subprocess.run(['git', 'show', commit + ':' + name], cwd=root, capture_output=True)
        if result.returncode:
            continue
        dest.write_bytes(result.stdout)
        try:
            if classify(row, dest) == 'unchanged':
                return
        except (PressError, ValueError, KeyError, TypeError):
            continue
    raise PressError('PREVIOUS_SOURCE_UNAVAILABLE ' + bid)


def existing_source(row, path):
    require(classify(row, path) == 'unchanged', 'OLD_KEY ' + row['id'])
    book, raw = read(path)
    return book, raw, document(book), row['key']


def seed(row, path, out, root=ROOT):
    bid = row['id']
    book, raw, doc, key = existing_source(row, path)
    dest = out/'objects'/bid/key
    if 'browser' in row:
        rec = browser_editions.recover_record(row, root, dest)
        require(rec['input_sha256'] == sha(raw), 'OLD_INPUT ' + bid)
        write_json(out/'records'/(bid+'.json'), rec)
        return
    dest.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        relative = f'objects/{bid}/{key}/{name}'
        checked(root, relative)
        shutil.copy2(root/relative, dest/name)
    checks = verify_object(doc, dest, True)
    rec = dict(id=bid, key=key, input_sha256=sha(raw), blob_sha=blobsha(raw),
               version=book['version'], legacy=doc['legacy'] is not None, row=row,
               output_hashes={f:sha((dest/f).read_bytes()) for f in FILES},
               checks=checks, body_characters=body_characters(doc),
               items=[i['anchor'][3:] for c in doc['toc'] for i in c['items']])
    write_json(out/'records'/(bid+'.json'), rec)
    print('Reused verified existing edition:', bid, flush=True)

def new_candidate(path, out):
    """Return (ID, failure code). Do not keep a held candidate's record."""
    bid = path.stem
    recpath = out/'records'/(bid+'.json')
    try:
        record, _ = build_one(path, out, True)
        if record['legacy'] or not record['checks'].get('epubcheck'):
            raise PressError('MEDIA_GATE')
        if not volume_ok(record):
            raise PressError('VOLUME')
        print('Eligible new edition:', bid, record['checks']['pdf_pages'], 'pages',
              record['body_characters'], 'characters', flush=True)
        return bid, None
    except Exception as e:
        if recpath.exists():
            recpath.unlink()
        code = e.code if isinstance(e, PressError) else type(e).__name__
        print('Held candidate:', bid, code, str(e)[:250], flush=True)
        return bid, code

def assess(path, old, out):
    bid = path.stem
    try:
        state = classify(old.get(bid), path)
        if state != 'unchanged':
            _, error = new_candidate(path, out)
            if error:
                return bid, 'held', error
        return bid, state, None
    except Exception as exc:
        code = exc.code if isinstance(exc, PressError) else type(exc).__name__
        print('Held candidate:', bid, code, str(exc)[:250], flush=True)
        return bid, 'held', code


def report(plan):
    print(json.dumps(plan, ensure_ascii=False), flush=True)
    with open(os.environ.get('GITHUB_STEP_SUMMARY', os.devnull), 'a') as f:
        print('Owner authorization only. Independent review not performed. No review score.', file=f)
        for group in ('added', 'revised', 'held'):
            print(f"- {group}: {len(plan[group])}", file=f)
            for bid in plan[group]:
                print('  -', bid, plan['held'].get(bid, ''), file=f)


def prepare(out, site, root=ROOT):
    require(not out.exists() or not any(out.iterdir()), 'OUTPUT_NOT_EMPTY')
    require(not site.exists() or not any(site.iterdir()), 'PREVIEW_NOT_EMPTY')
    require(out != site and out not in site.parents and site not in out.parents,
            'OVERLAPPING_OUTPUT')
    previous, old = catalogue(root)
    inputs = source_map(root)
    require(set(old) <= set(inputs), 'REMOVAL_HELD ' + str(sorted(set(old)-set(inputs))))
    out.mkdir(parents=True, exist_ok=True)
    with futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda p: assess(p, old, out), inputs.values()))
    added = sorted(b for b, kind, _ in results if kind == 'added')
    revised = sorted(b for b, kind, _ in results if kind == 'revised')
    held = {b:code for b, kind, code in results if kind == 'held'}
    selected = sorted(set(old) | set(added))
    plan = dict(previous=previous, selected=selected, added=added, revised=revised, held=held)
    write_json(out/'owner-plan.json', plan)
    if not os.environ.get('ARAKI_ISOLATED_TEST'):
        report(plan)
    if not added and not revised:
        require(not held, 'NO_ELIGIBLE_EDITION ' + str(held))
        print('No new editions; current shelf unchanged.', flush=True)
        return plan

    # This effective source set is private to the runner. A failed revision
    # must be verified against its original input, not the rejected manuscript.
    effective = out/'effective'
    folder = effective/'books'
    folder.mkdir(parents=True)
    def materialize(bid):
        dest = folder/(bid+'.json')
        if bid in held:
            recover(old[bid], dest, root)
        else:
            shutil.copyfile(inputs[bid], dest)
        if bid in old and bid not in revised:
            seed(old[bid], dest, out, root)
    with futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(materialize, selected))
    if os.environ.get('ARAKI_BROWSER_EDITION') == '1':
        for bid in added + revised:
            p = out/'records'/(bid+'.json')
            rec = strict(p.read_bytes())
            browser_editions.pack(rec, out/'objects'/bid/rec['key'])
            write_json(p, rec)
    if os.environ.get('ARAKI_BROWSER_EDITION') == '1' or any('browser' in row for row in old.values()):
        browser_editions.preview(out, site)
    else:
        preview(out, site)
    inspect(out, site, effective, expected_ids=selected)
    return plan


def stage(out, site, root=ROOT):
    plan = strict((out/'owner-plan.json').read_bytes())
    previous, old = catalogue(root)
    require(previous == plan['previous'], 'SHELF_MOVED')
    added, revised = set(plan['added']), set(plan['revised'])
    require((added or revised) and not added & set(old) and revised <= set(old)
            and set(plan['selected']) == set(old) | added
            and not (added | revised) & set(plan['held']), 'SELECTION')
    effective = out/'effective'
    tag, records = inspect(out, site, effective, expected_ids=plan['selected'])
    audit = []
    for record in records:
        bid = record['id']
        if bid in added or bid in revised:
            path = root/'books'/(bid+'.json')
            require(classify(old.get(bid), path) == ('added' if bid in added else 'revised'),
                    'EDITION ' + bid)
            require(sha(path.read_bytes()) == record['input_sha256'], 'STALE ' + bid)
            require(not record['legacy'] and volume_ok(record), 'VOLUME ' + bid)
            doc = document(read(path)[0])
            require(key_for(doc, path.read_bytes()) == record['key'], 'KEY ' + bid)
            verify_object(doc, out/'objects'/bid/record['key'], True)
            audit.append(dict(id=bid, previous=old.get(bid, {}).get('version'),
                              version=record['version'], key=record['key'],
                              input_sha256=record['input_sha256']))
        else:
            require(record['row'] == old[bid] and record['key'] == old[bid]['key'],
                    'PRESERVE ' + bid)
    install(site, tag, records, root=root, owner=True)
    inspect(out, root, effective, expected_ids=plan['selected'])
    receipt = dict(authorization='owner', independent_review='not_performed',
                   previous_release=previous, release=tag, editions=audit)
    receipt_path = root/'releases'/tag/'owner-release.json'
    require(not receipt_path.exists() and not receipt_path.is_symlink(), 'AUDIT_EXISTS')
    write_json(receipt_path, receipt)
    print('Staged verified catalogue:', len(records), 'books, release', tag, flush=True)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'stage'))
    parser.add_argument('--out', required=True)
    parser.add_argument('--site', required=True)
    args = parser.parse_args()
    out, site = safe_dir(args.out), safe_dir(args.site)
    (prepare if args.action == 'prepare' else stage)(out, site)

if __name__ == '__main__':
    main()
