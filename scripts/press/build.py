"""Build isolated content-addressed outputs; verify before recording."""
import json, subprocess, re, shutil, os
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_STORED
from .discover import ROOT,sha,compact,blobsha,read,PressError
from .validate import validate
from .document import document,body_characters
from .cover import make_cover,font_file
from .html import full
from .epub import make_epub
from .pdf import make_pdf
from .render import expected_values
FILES=('book.html','book.epub','book.pdf','cover.jpg','thumb.jpg')
def write_json(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_bytes(compact(obj)+b'\n');os.replace(tmp,p)
def fixed_document(doc):
    if 'schema_version' not in doc.get('meta', {}):
        raise PressError('MISSING_FIELD','/meta/schema_version',exit_code=4)
    if doc['meta']['schema_version'] != 4:
        return False
    if not isinstance(doc.get('source_book'), dict):
        raise PressError('MISSING_FIELD','/source_book',exit_code=4)
    return True

def key_for(doc,raw):
    fixed = fixed_document(doc)
    assets=set()
    for n in doc['ordered_nodes']:
        if n['kind']=='block' and n['value']['type']=='figure':assets.add(n['value']['asset']['sha256'])
    if 'art' in doc['meta'].get('cover',{}):assets.add(doc['meta']['cover']['art']['sha256'])
    code_paths=sorted((ROOT/'scripts/press').glob('*.py'))+[ROOT/'schemas/book-v3.schema.json',ROOT/'scripts/publish.py']
    if fixed:
        code_paths+=sorted(p for p in (ROOT/'templates/print_v4').iterdir() if p.suffix in ('.py','.html','.txt'))+[ROOT/'schemas/book-v4.schema.json']
    code_hash=sha(compact([[p.relative_to(ROOT).as_posix(),sha(p.read_bytes())] for p in code_paths]))
    css_hash=sha(compact([sha((ROOT/'web'/f).read_bytes()) for f in ('reader.css','print.css','reader.js')]))
    fonts=sorted({font_file(f'Noto {s} CJK JP:style={w}')[0] for s in ('Sans','Serif') for w in ('Regular','Bold')})
    font_hash=sha(compact([sha(Path(p).read_bytes()) for p in fonts]))
    data=[sha(raw),sorted(assets),'press-v1',code_hash,css_hash,font_hash,sha((ROOT/'requirements-press.txt').read_bytes())]
    if doc['legacy']:data.append(sha((ROOT/'schemas/legacy-v1-v2.json').read_bytes()))
    return sha(compact(data))
def value_list(tree):
    return [''.join(el.itertext()) for el in tree.iter() if el.attrib.get('data-value')=='1']
def normalize(s):return re.sub(r'\s+','',s)
def parse_html_file(p):return ET.fromstring(p.read_text().removeprefix('<!DOCTYPE html>'))
def check_href(root,available,external=False):
    for el in root.iter():
        href=el.get('href')
        if not href or href.startswith(('https://','http://')):continue
        if '#' in href:
            path,anchor=href.split('#',1)
            if path not in available or anchor not in available[path]:raise PressError('BROKEN_LINK',detail=href,exit_code=4)
def check_epub(dest,epubcheck):
    if epubcheck:
        try:
            import epubcheck as package
            jar=Path(package.__file__).parent/'epubcheck.jar'
            cmd=['java','-jar',str(jar)] if jar.is_file() and shutil.which('java') else None
        except ImportError:cmd=None
        if not cmd and shutil.which('epubcheck'):cmd=['epubcheck']
        if not cmd:raise PressError('EPUBCHECK_UNAVAILABLE',exit_code=4)
        r=subprocess.run([*cmd,str(dest/'book.epub')],capture_output=True,text=True)
        if r.returncode or re.search(r'WARNING\(',r.stdout+r.stderr) or not re.search(r'0 fatals / 0 errors / 0 warnings',r.stdout+r.stderr):raise PressError('EPUBCHECK',detail='nonzero or warning',exit_code=4)
def verify_object(doc,dest,epubcheck=False):
    if fixed_document(doc):
        from .fixed import job
        checks=job('verify.py',doc['source_book'],dest)
        for field in ('pdf_pages','phone_pages','html_values','epub_values'):
            if type(checks.get(field)) is not int or checks[field] < 1:
                raise PressError('V4_CHECKS','/checks/'+field,exit_code=4)
        check_epub(dest,epubcheck)
        return dict(checks,epubcheck=epubcheck)
    expected=expected_values(doc);html=parse_html_file(dest/'book.html')
    if value_list(html)!=expected:raise PressError('HTML_CONTENT',exit_code=4)
    check_href(html,{'':{el.get('id') for el in html.iter() if el.get('id')}})
    actual=[]
    with ZipFile(dest/'book.epub') as z:
        if z.testzip() or z.infolist()[0].filename!='mimetype' or z.infolist()[0].compress_type!=ZIP_STORED or z.read('mimetype')!=b'application/epub+zip':raise PressError('EPUB_CONTAINER',exit_code=4)
        ns={'p':'http://www.idpf.org/2007/opf'}
        pkg=ET.fromstring(z.read('EPUB/package.opf'))
        manifest={x.get('id'):x.get('href') for x in pkg.findall('p:manifest/p:item',ns)}
        for f in manifest.values():
            if 'EPUB/'+f not in z.namelist():raise PressError('EPUB_MANIFEST',exit_code=4)
        trees={}
        for ref in pkg.findall('p:spine/p:itemref',ns):
            f=manifest[ref.get('idref')];tree=ET.fromstring(z.read('EPUB/'+f));trees[f]=tree;actual.extend(value_list(tree))
        available={p:{x.get('id') for x in tree.iter() if x.get('id')} for p,tree in trees.items()}
        for p,tree in trees.items():check_href(tree,dict(available,**{'':available[p]}))
    if actual!=expected:raise PressError('EPUB_CONTENT',exit_code=4)
    check_epub(dest,epubcheck)
    from pypdf import PdfReader
    reader=PdfReader(dest/'book.pdf');
    def body(p):
        lines=(p.extract_text() or '').splitlines()
        if lines and lines[-1].strip().isdigit(): lines.pop()
        return '\n'.join(lines)
    alltext=normalize(''.join(body(p) for p in reader.pages))
    if not alltext or '\ufffd' in alltext:raise PressError('PDF_TEXT',exit_code=4)
    # Check presence of every ordered content value after removal of whitespace.
    # Page counters and repeated table headers can interrupt a paragraph; ordered full
    # glyph verification is a separate visual review gate retained in release.
    for i,v in enumerate(expected):
        if normalize(v) not in alltext:raise PressError('PDF_CONTENT',detail=f'value #{i+1}',exit_code=4)
    for p in reader.pages:
        if abs(float(p.mediabox.width)/72*25.4-148)>.5 or abs(float(p.mediabox.height)/72*25.4-210)>.5:raise PressError('PDF_SIZE',exit_code=4)
    return {'html_values':len(expected),'epub_values':len(actual),'pdf_pages':len(reader.pages),'epubcheck':epubcheck,'pdf_manual_review':False}
def build_one(path,out,epubcheck=False):
    b,raw=read(path);validate(b);doc=document(b);key=key_for(doc,raw);bid=b['id']
    dest=out/'objects'/bid/key;record_path=out/'records'/(bid+'.json')
    if record_path.exists() and not record_path.is_symlink():
        record=json.loads(record_path.read_bytes())
        if record.get('key')==key and all((dest/f).is_file() and sha((dest/f).read_bytes())==record['output_hashes'][f] for f in FILES):
            if epubcheck and not record['checks'].get('epubcheck'):
                record['checks']=verify_object(doc,dest,True);write_json(record_path,record)
            return record,True
    tmp=dest.with_name(key+'.working')
    if tmp.exists():shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        if b['schema_version']==4:
            from .fixed import job
            report=job('layout.py',b,tmp)
            write_json(out/'layout'/bid/(key+'.json'),report)
        else:
            make_cover(doc['meta'],tmp)
            (tmp/'book.html').write_text(full(doc,tmp),encoding='utf-8')
            make_epub(doc,tmp)
            make_pdf(doc,tmp,ROOT)
        checks=verify_object(doc,tmp,epubcheck)
        output_hashes={f:sha((tmp/f).read_bytes()) for f in FILES}
        if dest.exists():
            if any(not (dest/f).exists() or sha((dest/f).read_bytes())!=output_hashes[f] for f in FILES):raise PressError('OBJECT_CONFLICT',exit_code=6)
            shutil.rmtree(tmp)
        else:tmp.rename(dest)
        meta=doc['meta']
        row={k:meta[k] for k in ('id','version','title','subtitle','author','category','description') if k in meta}
        row.update(count=sum(len(ch['items']) for ch in doc['toc']),key=key,**{k:f'objects/{bid}/{key}/{f}' for k,f in [('thumb','thumb.jpg'),('html','book.html'),('epub','book.epub'),('pdf','book.pdf')]})
        record={'id':bid,'key':key,'input_sha256':sha(raw),'blob_sha':blobsha(raw),'version':meta['version'],'legacy':doc['legacy'] is not None,'row':row,'output_hashes':output_hashes,'checks':checks,'body_characters':body_characters(doc),'items':[i['anchor'][3:] for c in doc['toc'] for i in c['items']]}
        write_json(record_path,record)
        if doc['legacy']:write_json(out/'audit'/(bid+'.json'),doc['legacy'])
        return record,False
    finally:
        if tmp.exists():shutil.rmtree(tmp)
