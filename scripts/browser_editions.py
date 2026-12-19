"""Publish verified v4 layout as one immutable JSON edition, not three media files."""
import base64
import gzip
import json
import re
import shutil

from press.build import FILES, write_json
from press.catalog import make_catalog
from press.discover import ROOT, compact, sha, strict
from press.legacy import REG

NAME = 'browser.json'
FORMATS = dict(html='book.html', pdf='book.pdf', epub='book.epub', thumb='thumb.jpg')


def filenames(rec):
    return (NAME,) if 'browser' in rec['row'] else FILES


def pack(rec, obj):
    """Extract the exact verified A5/phone plans and Japanese fonts from the build."""
    html = (obj/'book.html').read_text()
    data = json.loads(html.split('id="pages">', 1)[1].split('</script>', 1)[0])
    original = (ROOT/'templates/print_v4/reader.html').read_text()
    before, after = original.split('/*fonts*/', 1)
    start_marker, end_marker = before.split('<title>', 1)[1].split('</title>', 1)[1], after.split('*{box-sizing', 1)[0]
    start = html.index(start_marker) + len(start_marker)
    end = html.index('*{box-sizing', start) - len(end_marker)
    css = html[start:end]
    if data['id'] != rec['id']+'@'+rec['version'] or not css.startswith('svg{') or '@font-face' not in css:
        raise ValueError('Invalid verified reader layout')
    # The old shelf links remain immutable; only new editions omit their static exports.
    layout = dict(data=data, css=css, cover=base64.b64encode((obj/'cover.jpg').read_bytes()).decode())
    compressed = base64.b64encode(gzip.compress(compact(layout), compresslevel=9, mtime=0)).decode()
    proof = {k:rec[k] for k in ('id','key','version','input_sha256','blob_sha','legacy',
                                 'checks','body_characters','items','output_hashes')}
    path = obj/NAME
    write_json(path, dict(schema=1, proof=proof, layout=compressed))
    row = rec['row']
    for key in FORMATS:
        row.pop(key, None)
    row['browser'] = f"objects/{rec['id']}/{rec['key']}/{NAME}"
    row['browser_sha256'] = sha(path.read_bytes())
    rec['output_hashes'][NAME] = row['browser_sha256']


def recover_record(row, path, dest):
    from pages import checked, require
    prefix = f"objects/{row['id']}/{row['key']}/{NAME}"
    require(row['browser'] == prefix, 'BROWSER_PATH')
    raw = checked(path, prefix, row['browser_sha256'])
    envelope = strict(raw)
    record = envelope['proof']
    require(envelope['schema'] == 1 and all(record[k] == row[k] for k in ('id','key','version')),
            'BROWSER_PROOF')
    dest.mkdir(parents=True, exist_ok=False)
    (dest/NAME).write_bytes(raw)
    record['output_hashes'][NAME] = row['browser_sha256']
    return dict(record, row=row)


def preview(out, site, ranks=None):
    from pages import require
    require(not site.exists() or not any(site.iterdir()), 'PREVIEW_NOT_EMPTY')
    site.mkdir(parents=True, exist_ok=True)
    records = []
    for p in sorted((out/'records').glob('*.json')):
        r = strict(p.read_bytes())
        bid = r['id']
        rank = REG['baseline_order'].index(bid) if bid in REG['baseline_order'] else 999999
        r['rank'] = [1,ranks[bid] if ranks is not None else rank,bid]
        d = site/'objects'/bid/r['key']
        d.mkdir(parents=True)
        for f in filenames(r):
            shutil.copy2(out/'objects'/bid/r['key']/f,d/f)
        if NAME in filenames(r):
            # include the actual browser payload in the existing catalogue fingerprint
            r['output_hashes']['book.html'] = r['output_hashes'][NAME]
        records.append(r)
    require((ROOT/'web/edition-reader.html').read_bytes()
            == (ROOT/'templates/print_v4/reader.html').read_bytes(), 'PUBLIC_READER_DRIFT')
    for f in ('index.html','shelf.js','shelf.css','browser-edition.js','edition-reader.html'):
        shutil.copy2(ROOT/'web'/f,site/f)
    write_json(site/'current.json',make_catalog(records,site))
