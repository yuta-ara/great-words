from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET
import json
from generate import generate
from weasyprint import HTML
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'
OUT.mkdir(exist_ok=True)
generate()
book=json.loads((ROOT/'books/dx-three-levels.json').read_text(encoding='utf-8'))
assert len(book['items'])==100 and len({i['id'] for i in book['items']})==100
epub=OUT/'dx-three-levels.epub'
with zipfile.ZipFile(epub,'w') as z:
    z.writestr('mimetype','application/epub+zip',compress_type=zipfile.ZIP_STORED)
    z.writestr('META-INF/container.xml','<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',compress_type=zipfile.ZIP_DEFLATED)
    for p in sorted((ROOT/'epub').iterdir()):
        if p.suffix in ('.xhtml','.opf'): ET.parse(p)
        z.write(p,'EPUB/'+p.name,compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(epub) as z:
    assert z.testzip() is None and z.namelist()[0]=='mimetype'
pdf=OUT/'dx-three-levels.pdf'
HTML(filename=str(ROOT/'print.html')).write_pdf(str(pdf))
pages=len(PdfReader(pdf).pages)
assert pages==212, f'Unexpected page count: {pages}'
print(f'Validated ZIP and PDF: {pages} pages')
