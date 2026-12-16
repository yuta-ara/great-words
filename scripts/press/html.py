"""HTML packaging with no manuscript-specific branches."""
import base64
from .discover import ROOT
from .render import e,render,toc_html,cover_html
CSS=(ROOT/'web/reader.css').read_text()
PRINT=(ROOT/'web/print.css').read_text()
def uri(path):return 'data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode()
def wrap(title,body,css=CSS,epub=False):
    if epub:
        return '<?xml version="1.0" encoding="UTF-8"?>\n'+f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="ja" lang="ja"><head><title>{e(title)}</title><link rel="stylesheet" href="book.css" type="text/css"/></head><body>{body}</body></html>'
    return f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><title>{e(title)}</title><style>{css}</style></head><body>{body}</body></html>'
def full(doc,dest,root=ROOT,printing=False):
    groups=render(doc,lambda k:uri(root/'assets'/(k+'.jpg')))
    body=toc_html(doc)+''.join(groups.values())
    if not printing:
        script=base64.b64encode((ROOT/'web/reader.js').read_bytes()).decode()
        body=cover_html(doc['meta'],uri(dest/'cover.jpg'))+body+f'<script defer="defer" src="data:text/javascript;base64,{script}"></script>'
    return wrap(doc['meta']['title'],body,CSS+('\n'+PRINT if printing else ''))
