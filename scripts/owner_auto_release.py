"""Standing-owner-approved publication of new manuscript IDs only.

Existing immutable editions are rechecked and preserved; independently signed
release remains a separate path. No editorial scores or review records are made.
"""
import argparse
import concurrent.futures as futures
import json
import shutil
from pathlib import Path

from pages import catalogue, checked, inspect, install, require
from press.build import FILES, build_one, key_for, verify_object, write_json
from press.discover import ROOT, PressError, blobsha, paths, read, sha, strict
from press.document import body_characters, document
from press.preview import preview
from press.quality import volume_ok
from press.validate import validate

def safe_dir(value):
    p = Path(value).resolve()
    require(p != ROOT and ROOT not in p.parents and p not in ROOT.parents,
            'UNSAFE_OUTPUT')
    return p

def source_map(root=ROOT):
    return {p.stem: p for p in paths(root)}

def existing_source(row, path):
    book, raw = read(path)
    validate(book)
    doc = document(book)
    key = key_for(doc, raw)
    require(row['key'] == key and row['version'] == book['version']
            and row['title'] == book['title'], 'EXISTING_EDITION_CHANGED ' + row['id'])
    return book, raw, doc, key

def seed(row, path, out, root=ROOT):
    bid = row['id']
    book, raw, doc, key = existing_source(row, path)
    dest = out/'objects'/bid/key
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
        print('Held new edition:', bid, code, flush=True)
        return bid, code

def prepare(out, site, root=ROOT):
    require(not out.exists() or not any(out.iterdir()), 'OUTPUT_NOT_EMPTY')
    require(not site.exists() or not any(site.iterdir()), 'PREVIEW_NOT_EMPTY')
    require(out != site and out not in site.parents and site not in out.parents,
            'OVERLAPPING_OUTPUT')
    previous, old = catalogue(root)
    inputs = source_map(root)
    require(set(old) <= set(inputs), 'REMOVAL_HELD')
    new = sorted(set(inputs) - set(old))
    out.mkdir(parents=True, exist_ok=True)
    # Preflight existing originals even when a push only edits an old ID.
    # Standing permission covers new IDs, not removal or replacement.
    for bid, row in old.items():
        existing_source(row, inputs[bid])
    if not new:
        plan = dict(previous=previous, selected=sorted(old), added=[], held={})
        write_json(out/'owner-plan.json', plan)
        print('No new manuscript IDs; current shelf unchanged.', flush=True)
        return plan

    with futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda row: seed(row, inputs[row['id']], out, root), old.values()))
        results = list(pool.map(lambda bid: new_candidate(inputs[bid], out), new))
    added = sorted(bid for bid, error in results if error is None)
    held = {bid:error for bid,error in results if error is not None}
    selected = sorted(set(old) | set(added))
    plan = dict(previous=previous, selected=selected, added=added, held=held)
    write_json(out/'owner-plan.json', plan)
    print(json.dumps(plan, ensure_ascii=False), flush=True)
    require(added, 'NO_ELIGIBLE_NEW_BOOKS')
    preview(out, site)
    inspect(out, site, root, expected_ids=selected)
    return plan

def stage(out, site, root=ROOT):
    plan = strict((out/'owner-plan.json').read_bytes())
    previous, old = catalogue(root)
    require(previous == plan['previous'], 'SHELF_MOVED')
    require(plan['added'] and set(plan['selected']) == set(old) | set(plan['added'])
            and not set(plan['added']) & set(old), 'SELECTION')
    tag, records = inspect(out, site, root, expected_ids=plan['selected'])
    for record in records:
        if record['id'] in plan['added']:
            require(not record['legacy'] and volume_ok(record), 'VOLUME')
    install(site, tag, records, root=root, owner=True)
    inspect(out, root, root, expected_ids=plan['selected'])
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
