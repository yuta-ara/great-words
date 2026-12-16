"""Export any registered manuscript to standalone HTML, EPUB 3 and A5 PDF.

Outputs are generated locally, never published by this command.
Use --all or select one or more book IDs.
"""
from pathlib import Path
from html import escape
from datetime import datetime, timezone
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
from xml.etree import ElementTree as ET
from urllib.parse import urlparse
import argparse
import json
from template_catalog import ROOT, load_registry, read_books, present

CSS = """body{color:#27231f;background:#fff;font-family:'Noto Serif CJK JP',serif;font-size:1em;line-height:1.8;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.45;font-weight:700}h1{font-size:1.8em}h2{font-size:1.35em;margin:0 0 1.4em}h3{font-size:.95em;margin:1.2em 0 .2em}
p{margin:.55em 0 1em;white-space:pre-wrap}.number{font-size:.8em;color:#746a59;letter-spacing:.04em}.field{margin:0 0 1.1em}.field-label{color:#735b35;border-bottom:1px solid #cfc3af;padding-bottom:.2em}.first{font-weight:bold;font-size:1.2em}.conclusion{margin-top:1.4em;border-top:1px solid #b7a990;padding-top:.8em}.cover{padding:2em 0}.cover h1{font-size:2em}.subtitle{font-size:1.1em}.chapter-title{margin:3em 0 2em}.topic-page{margin-bottom:2em}.references li{margin:.5em 0}a{color:#53462d}
@page{size:A5;margin:17mm 16mm 18mm;@bottom-center{content:counter(page);font-size:9pt;color:#777}}
@media print{body{font-size:10.5pt;line-height:1.8}.cover,.contents,.chapter-title,.topic-page,.references{break-before:page}.cover{break-before:auto}.topic-page{margin:0}.chapter-title{padding-top:30mm}.cover{padding-top:25mm}.field-label,h2{break-after:avoid}p{orphans:2;widows:2}}"""

def e(value):
    return escape(str(value), quote=True)

def doc(title, body, epub=False):
    ns = ' xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ja"' if epub else ''
    styles = '<link rel="stylesheet" type="text/css" href="book.css"/>' if epub else '<style>'+CSS+'</style>'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n' if epub else '') + '<!DOCTYPE html>\n'+f'<html{ns} lang="ja"><head><meta charset="UTF-8"/><title>{e(title)}</title>{styles}</head><body>{body}</body></html>'

def cover(book):
    return (f'<section class="cover"><h1>{e(book["title"])}</h1>'
            f'<p class="subtitle">{e(book.get("subtitle", ""))}</p>'
            f'<p>{e(book.get("author") or "荒木書店")}</p></section>')

def chapter_body(book, chapter, template, registry):
    definition = registry["templates"][template]
    n = chapter["id"]
    body = [f'<section class="chapter-title" id="chapter-{e(n)}"><p class="number">第{e(n)}章</p><h1>{e(chapter["title"])}</h1></section>']
    for item in book["items"]:
        if item["chapter"] != n:
            continue
        for side in ("left", "right"):
            fields = []
            for key, label in definition[side]:
                if not present(item, key):
                    continue
                label = book.get("template_labels", {}).get(key, label)
                if key == "question" and template == "tier":
                    fields.append(f'<h2>{e(item[key])}</h2>')
                else:
                    heading = f'<h3 class="field-label">{e(label)}</h3>' if label else ''
                    fields.append(f'<div class="field {e(key)}">{heading}<p>{e(item[key])}</p></div>')
            marker = f'topic-{e(item["id"])}-{side}'
            head = f'<p class="number">{e(item["id"])}</p>'
            if side == "left" and template != "tier":
                head += f'<h2>{e(item["theme"])}</h2>'
            if side == "right":
                head += f'<p class="number">{e(item["theme"])}</p>'
            body.append(f'<section class="topic-page" id="{marker}">{head}{"".join(fields)}</section>')
    return "\n".join(body)

def reference_body(book):
    rows = []
    for source in book.get("sources", []):
        if not source.get("title") or not source.get("url"):
            continue
        url = source["url"]
        if urlparse(url).scheme in ("http", "https"):
            rows.append(f'<li><a href="{e(url)}">{e(source["title"])}</a></li>')
    date = book.get("editorial", {}).get("law_as_of")
    if not rows and not date:
        return ""
    stamp = f'<p>法令の基準日：{e(date)}</p>' if date else ""
    return '<section class="references"><h1>参考資料</h1>'+stamp+'<ul>'+''.join(rows)+'</ul></section>'

def export(book, template, registry, destination, formats):
    destination.mkdir(parents=True, exist_ok=True)
    name = book["id"]
    chapters = [(f"chapter-{i+1:03}.xhtml", ch, chapter_body(book, ch, template, registry))
                for i, ch in enumerate(book["chapters"])]
    refs = reference_body(book)
    print_toc = '<section class="contents"><h1>目次</h1><ol>'+''.join(f'<li>{e(ch["title"])}</li>' for _,ch,_ in chapters)+'</ol></section>'
    full = doc(book["title"], cover(book)+print_toc+''.join(body for _,_,body in chapters)+refs)
    result = {"id":name,"template":template,"items":len(book["items"]),"outputs":{}}
    if "html" in formats:
        path = destination / f"{name}.html"
        path.write_text(full, encoding="utf-8")
        result["outputs"]["html"] = str(path)
    if "epub" in formats:
        nav = '<nav epub:type="toc" id="toc"><h1>目次</h1><ol>'+''.join(f'<li><a href="{file}">{e(ch["title"])}</a></li>' for file,ch,_ in chapters)+('</ol></nav>' if not refs else '<li><a href="references.xhtml">参考資料</a></li></ol></nav>')
        files = {"title.xhtml":doc(book["title"],cover(book),True),"nav.xhtml":doc("目次",nav,True),"book.css":CSS}
        files.update({file:doc(ch["title"],body,True) for file,ch,body in chapters})
        if refs:
            files["references.xhtml"] = doc("参考資料",refs,True)
        manifest = '<item id="style" href="book.css" media-type="text/css"/><item id="title" href="title.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        spine = '<itemref idref="title"/><itemref idref="nav"/>'
        for i,(file,_,_) in enumerate(chapters):
            manifest += f'<item id="c{i}" href="{file}" media-type="application/xhtml+xml"/>'
            spine += f'<itemref idref="c{i}"/>'
        if refs:
            manifest += '<item id="refs" href="references.xhtml" media-type="application/xhtml+xml"/>'
            spine += '<itemref idref="refs"/>'
        modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        files["package.opf"] = f'<?xml version="1.0" encoding="UTF-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="ja"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book-id">urn:arakishoten:{e(name)}</dc:identifier><dc:title>{e(book["title"])}</dc:title><dc:creator>{e(book.get("author") or "荒木書店")}</dc:creator><dc:language>ja</dc:language><meta property="dcterms:modified">{modified}</meta></metadata><manifest>{manifest}</manifest><spine page-progression-direction="ltr">{spine}</spine></package>'
        path = destination / f"{name}.epub"
        container = '<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
        for file, content in files.items():
            if file.endswith((".xhtml",".opf")):
                ET.fromstring(content)
        with ZipFile(path,"w") as z:
            z.writestr("mimetype","application/epub+zip",compress_type=ZIP_STORED)
            z.writestr("META-INF/container.xml",container,compress_type=ZIP_DEFLATED)
            for file,content in files.items():
                z.writestr("EPUB/"+file,content,compress_type=ZIP_DEFLATED)
        with ZipFile(path) as z:
            assert z.testzip() is None and z.infolist()[0].filename == "mimetype"
        result["outputs"]["epub"] = str(path)
    if "pdf" in formats:
        from weasyprint import HTML
        from pypdf import PdfReader
        path = destination / f"{name}.pdf"
        HTML(string=full,base_url=str(ROOT)).write_pdf(path)
        pdf = PdfReader(path)
        if not pdf.pages:
            raise ValueError(f"Empty PDF: {name}")
        result["outputs"]["pdf"] = str(path)
        result["pdf_pages"] = len(pdf.pages)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--formats", default="html,epub,pdf")
    parser.add_argument("--destination",type=Path,default=ROOT/"output"/"generic")
    args = parser.parse_args()
    if bool(args.ids) == args.all:
        parser.error("Select book IDs or --all")
    formats = set(args.formats.split(","))
    if not formats or formats - {"html","epub","pdf"}:
        parser.error("Formats must be html,epub,pdf")
    registry = load_registry()
    available = dict((book["id"],(book,template)) for book,template in read_books(registry))
    unknown = set(args.ids)-available.keys()
    if unknown:
        parser.error("Unknown book IDs: "+", ".join(sorted(unknown)))
    for name in (available if args.all else args.ids):
        book, template = available[name]
        print(json.dumps(export(book,template,registry,args.destination,formats),ensure_ascii=False))

if __name__ == "__main__":
    main()
