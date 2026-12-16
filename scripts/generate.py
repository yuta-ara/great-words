from pathlib import Path
import json
from html import escape
ROOT=Path(__file__).resolve().parents[1]
BOOK=json.loads((ROOT/'books/dx-three-levels.json').read_text(encoding='utf-8'))
DIR=ROOT/'epub'
DIR.mkdir(exist_ok=True)
def write(name,content):
    (DIR/name).write_text(content,encoding='utf-8')
def e(x): return escape(str(x),quote=True)
def xhtml(title,body):
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ja" lang="ja"><head><title>{e(title)}</title><meta charset="UTF-8"/><link rel="stylesheet" type="text/css" href="book.css"/></head><body>{body}</body></html>'
def generate():
    b=BOOK
    assert len(b['chapters'])==10 and len(b['items'])==100
    assert [i['id'] for i in b['items']]==list(range(1,101))
    cover=f'<section class="cover"><p class="series">DX PRACTICE / 100 PRINCIPLES</p><h1>DXを推進する人の<br/>一流、二流、三流</h1><p class="subtitle">{e(b["subtitle"])}</p><p>100の実践原則</p></section>'
    write('title.xhtml',xhtml(b['title'],cover+f'<p class="colophon">レビュー版 Ver. {e(b["version"])} ／ 著者名・奥付は出版前に確定します。</p>'))
    chapters=[]
    for ch in b['chapters']:
        n=ch['id']
        items=[i for i in b['items'] if i['chapter']==n]
        assert len(items)==10
        file=f'chapter-{n:02}.xhtml'
        intro=f'<section class="chapter-title"><p class="kicker">CHAPTER {n:02}</p><h1>{e(ch["title"])}</h1></section>'
        sections=[]
        for i in items:
            k=i['id']
            sections.append(f'<section class="prompt" id="topic-{k}"><p class="kicker">{k:03}　{e(i["theme"])}</p><h2>{e(i["question"])}</h2><p class="tier">三流</p><p class="answer">{e(i["third"])}</p><p class="tier">二流</p><p class="answer">{e(i["second"])}</p></section><section class="solution" id="answer-{k}"><p class="tier first">一流</p><p class="hero">{e(i["first"])}</p><p class="explanation">{e(i["explanation"])}</p></section>')
        body=intro+'\n'.join(sections)
        write(file,xhtml(ch['title'],body))
        chapters.append((n,ch['title'],file,body,items))
    toc=[]
    for n,title,file,body,items in chapters:
        links=''.join(f'<li><a href="{file}#topic-{i["id"]}">{i["id"]:03}　{e(i["question"])}</a></li>' for i in items)
        toc.append(f'<li><a href="{file}">第{n}章　{e(title)}</a><ol>{links}</ol></li>')
    write('nav.xhtml',xhtml('目次','<nav epub:type="toc" id="toc" class="toc"><h1>目次</h1><ol>'+''.join(toc)+'</ol></nav>'))
    # Preserve the book identifier and stylesheet; refresh title and update time.
    from datetime import datetime,timezone
    modified=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    manifest=''.join(f'<item id="ch{n}" href="{file}" media-type="application/xhtml+xml"/>' for n,title,file,body,items in chapters)
    spine=''.join(f'<itemref idref="ch{n}"/>' for n,title,file,body,items in chapters)
    write('package.opf',f'<?xml version="1.0" encoding="UTF-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="ja"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book-id">urn:uuid:aa7ebc86-5b4f-4ec5-9b18-dc147b14c8a1</dc:identifier><dc:title>{e(b["title"])}</dc:title><dc:language>ja</dc:language><meta property="dcterms:modified">{modified}</meta></metadata><manifest><item id="css" href="book.css" media-type="text/css"/><item id="title" href="title.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>{manifest}</manifest><spine page-progression-direction="ltr"><itemref idref="title"/><itemref idref="nav"/>{spine}</spine></package>')
    p=ROOT/'print.html'
    old=p.read_text(encoding='utf-8')
    # Keep print CSS and rebuild body exclusively from JSON.
    head=old.split('<body>',1)[0]
    toc='<section class="print-toc"><h1>目次</h1><ol>'+''.join(f'<li>第{n}章　{e(title)}</li>' for n,title,file,body,items in chapters)+'</ol><p>レビュー版・著者名未確定</p></section>'
    p.write_text(head+'<body>'+cover+toc+'\n'.join(body for n,title,file,body,items in chapters)+'</body></html>',encoding='utf-8')
if __name__=='__main__': generate()
