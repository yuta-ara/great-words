"""Deterministic EPUB3 wrapper for the shared XHTML renderer."""
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED
from xml.etree import ElementTree as ET
from .render import e,render,toc_html,cover_html
from .html import wrap,CSS
from .discover import ROOT
def make_epub(doc,dest,root=ROOT,modified='2026-12-17T00:00:00Z'):
    chapterfiles={c['anchor']:f'chapter-{i+1:03}.xhtml' for i,c in enumerate(doc['toc'])}
    anchors={**chapterfiles,'references':'references.xhtml'};current=None
    for n in doc['ordered_nodes']:
        if n['kind']=='chapter':current=chapterfiles[n['anchor']]
        elif n['kind'] in ('as_of','source'):current='references.xhtml'
        if n['anchor']:anchors[n['anchor']]=current
    def link(a):return anchors[a]+'#'+a
    images={}
    def img(k):
        name=k+'.jpg';images[name]=(root/'assets'/name).read_bytes();return name
    meta=doc['meta'];groups=render(doc,img,link)
    files={'cover.xhtml':wrap(meta['title'],cover_html(meta,'cover.jpg'),epub=True),'nav.xhtml':wrap('目次',toc_html(doc,link,True),epub=True)}
    for g,h in groups.items():files[chapterfiles.get(g,'references.xhtml')]=wrap(meta['title'],h,epub=True)
    spine='';manifest='<item id="css" href="book.css" media-type="text/css"/><item id="coverimg" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>'
    for i,name in enumerate(files):
        manifest+=f'<item id="x{i}" href="{name}" media-type="application/xhtml+xml"'+(' properties="nav"' if name=='nav.xhtml' else '')+'/>'
        spine+=f'<itemref idref="x{i}"/>'
    for i,name in enumerate(images):manifest+=f'<item id="im{i}" href="{name}" media-type="image/jpeg"/>'
    creator=f'<dc:creator>{e(meta["author"])}</dc:creator>' if meta.get('author') else ''
    package=f'<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="ja"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">urn:araki:{e(meta["id"])}:{e(meta["version"])}</dc:identifier><dc:title>{e(meta["title"])}</dc:title>{creator}<dc:language>ja</dc:language><meta property="dcterms:modified">{e(modified)}</meta></metadata><manifest>{manifest}</manifest><spine page-progression-direction="ltr">{spine}</spine></package>'
    container='<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    def add(z,name,data,kind=ZIP_DEFLATED):
        i=ZipInfo(name,(1980,1,1,0,0,0));i.compress_type=kind;z.writestr(i,data)
    with ZipFile(dest/'book.epub','w') as z:
        add(z,'mimetype','application/epub+zip',ZIP_STORED);add(z,'META-INF/container.xml',container)
        for name,data in files.items():ET.fromstring(data);add(z,'EPUB/'+name,data)
        add(z,'EPUB/package.opf',package);add(z,'EPUB/book.css',CSS);add(z,'EPUB/cover.jpg',(dest/'cover.jpg').read_bytes())
        for name,data in images.items():add(z,'EPUB/'+name,data)
