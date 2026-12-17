"""Check the rendered proof against the book. No extra test runner needed."""
from pathlib import Path
import json
import sys
import fitz
from layout import validate, noise, check, W, H

def clean(s):
    return ''.join(s.split())

def verify(book, doc):
    validate(book)
    toc = doc.get_toc()
    links = []
    texts = []
    for p in doc:
        check(abs(p.rect.width-W)<.01 and abs(p.rect.height-H)<.01, 'A5')
        links.extend(link['page']+1 for link in p.get_links())
        text = p.get_text()
        check(p.number==0 or not any(s.strip() in noise for s in text.splitlines()), 'LABEL '+str(p.number+1))
        check('�' not in text, 'GLYPH')
        texts.append(clean(text))
    check(links == [v[2] for v in toc[2:3]+toc[4:-2]],'LINKS')
    items = [it for ch in book['chapters'] for it in ch['items']]
    starts = [n for level,s,n in toc if level==2]
    check(len(starts)==len(items),'COUNT')
    for it,n in zip(items,starts):
        layout = it['layout']
        mode = layout['mode']
        if mode in ('reveal','spread'):
            check(n%2==int(mode=='reveal'),it['id']+' SIDE')
        for i,b in enumerate(it['blocks']):
            page = n-1+int(i>=layout.get('cut',len(it['blocks'])))
            target = texts[page]
            if mode=='flow':
                end = next(k for _,_,k in toc if k>n)
                target = ''.join(texts[page:end-1])
                for k in range(n+1,end):
                    target = target.replace(clean(next(ch['title'] for ch in book['chapters'] if it in ch['items'])+it['title']+str(k)),'')
            cells = [b['text']] if b['type']!='table' else [b['caption'],*b['headers'],*sum(b['rows'],[])]
            for s in cells:
                check(clean(s) in target, f'PAGE {page+1} {s[:24]}')
    print(len(doc),'pages,',len(items),'items,',len(links),'links OK')

if __name__ == '__main__':
    with fitz.open(sys.argv[2]) as doc:
        verify(json.loads(Path(sys.argv[1]).read_text(encoding='utf8')),doc)
