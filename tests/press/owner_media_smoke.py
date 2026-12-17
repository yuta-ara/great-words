"""Exercise real v4 upgrades and mixed delivery in a disposable shelf. No publication."""
import os
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfReader

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from browser_smoke import run
from pages import catalogue
from owner_auto_release import prepare, stage
from press.build import FILES, write_json
from press.catalog import make_catalog
from press.discover import ROOT, PressError, read, sha


def check(root, row):
    for field in ('html', 'epub', 'pdf', 'thumb'):
        assert (root/row[field]).stat().st_size > 0
    assert 'reader-controls' in (root/row['html']).read_text()
    with ZipFile(root/row['epub']) as z:
        assert z.testzip() is None
    assert len(PdfReader(root/row['pdf']).pages) >= 180
    with Image.open(root/row['thumb']) as im:
        im.verify()


def test(root):
    os.environ['ARAKI_ISOLATED_TEST']='1'
    _, old = catalogue(ROOT)
    candidates = []
    for bid, row in old.items():
        path=ROOT/'books'/(bid+'.json')
        if not path.exists():
            continue
        try:
            book,raw=read(path)
        except PressError:
            continue
        if book.get('schema_version')==4 and book.get('version')==row['version'] and any(
                b.get('type')=='p' and len(b.get('text',''))>10
                for ch in book['chapters'] for item in ch['items'] for b in item['blocks']):
            candidates.append((bid,row,book,raw))
        if len(candidates)==2:
            break
    (bid,row,book,raw),(other,_,_,second)=candidates
    (root/'books').mkdir()
    for f in ('index.html','shelf.css','shelf.js'):
        shutil.copy2(ROOT/'web'/f,root/f)
    src=root/'books'/(bid+'.json')
    src.write_bytes(raw)
    folder=Path(row['html']).parent
    shutil.copytree(ROOT/folder, root/folder)
    hashes={f:sha((root/folder/f).read_bytes()) for f in FILES}
    rec=dict(id=bid,rank=[1,999999,bid],key=row['key'],row=row,output_hashes=hashes)
    write_json(root/'current.json',make_catalog([rec],root))
    original=(root/'current.json').read_bytes()
    paragraph=next(b for ch in book['chapters'] for item in ch['items'] for b in item['blocks']
                   if b.get('type')=='p' and len(b.get('text',''))>10)
    paragraph['text']='改'+paragraph['text'][1:]
    write_json(src,book)
    try:
        prepare(root/'conflict',root/'unused',root)
    except PressError as e:
        assert 'VERSION_CONFLICT' in str(e),str(e)
    else:
        raise AssertionError('same version accepted')
    assert (root/'current.json').read_bytes()==original
    old_version=book['version']
    book['version']=str(int(old_version.split('.')[0])+1)+'.0.0'
    for entry in book.get('back',{}).get('colophon',[]):
        if entry.get('label')=='版':
            entry['text']=book['version']
    write_json(src,book)
    (root/'books'/(other+'.json')).write_bytes(second)
    out,site=root/'out',root/'site'
    plan=prepare(out,site,root)
    assert plan['revised']==[bid] and plan['added']==[other] and not plan['held']
    assert (root/'current.json').read_bytes()==original
    stage(out,site,root)
    _,rows=catalogue(root)
    assert set(rows)=={bid,other} and rows[bid]['version']==book['version']
    assert rows[bid]['key']!=row['key']
    assert hashes=={f:sha((root/folder/f).read_bytes()) for f in FILES}
    for r in rows.values():
        check(root,r)
    run(root)
    print('PASS real mixed shelf, old bytes preserved, browser and all media opened',flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        test(Path(d).resolve())
