"""Draft 2020-12 shape plus cross-reference and asset checks."""
import json,re, datetime, unicodedata
from urllib.parse import urlsplit
from pathlib import Path
from jsonschema import Draft202012Validator
from .discover import ROOT, PressError, pointer, sha
SCHEMA=json.loads((ROOT/'schemas/book-v3.schema.json').read_text())
VALIDATOR=Draft202012Validator(SCHEMA)
def fail(code, path, detail=''): raise PressError(code,pointer(*path),detail)
def date(s,path):
    try:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',s): raise ValueError()
        datetime.date.fromisoformat(s)
    except ValueError: fail('DATE',path)
def url(s,path):
    try:
        u=urlsplit(s)
        if u.scheme!='https' or not u.hostname or u.username or u.password or any(c.isspace() for c in s): raise ValueError()
    except ValueError: fail('URL',path)
def graphemes(s):
    import regex
    return regex.findall(r'\X',s)
def asset(a,path,root):
    from PIL import Image
    p=root/'assets'/(a['sha256']+'.jpg')
    if p.is_symlink() or not p.is_file() or p.parent.is_symlink() or sha(p.read_bytes())!=a['sha256']: fail('ASSET_HASH',path)
    try:
        with Image.open(p) as im:
            if im.format!='JPEG' or im.mode!='RGB' or min(im.size)<1: fail('ASSET_FORMAT',path)
            im.verify()
    except (OSError,ValueError): fail('ASSET_FORMAT',path)
def validate(book,root=ROOT):
    if book['schema_version']==4:
        from .fixed import prepare
        prepare(book)
        return
    if book['schema_version']!=3:
        from .legacy import convert
        convert(book)
        return
    errors=sorted(VALIDATOR.iter_errors(book),key=lambda e:tuple(map(str,e.absolute_path)))
    if errors: fail('SCHEMA',tuple(errors[0].absolute_path),str(errors[0].validator))
    # Python JSON Schema considers 1.0 an integer; read contract requires integer syntax.
    if type(book['schema_version']) is not int: fail('TYPE',['schema_version'])
    if 'as_of' in book: date(book['as_of'],['as_of'])
    cover=book['cover']
    if 'breaks' in cover:
        breaks=cover['breaks']
        if any(type(n) is not int for n in breaks) or breaks!=sorted(breaks) or breaks[-1]>=len(graphemes(book['title'])): fail('COVER_BREAKS',['cover','breaks'])
    if 'art' in cover: asset(cover['art'],['cover','art'],root)
    srcs=set()
    for i,s in enumerate(book.get('sources',[])):
        p=['sources',i]
        if s['id'] in srcs: fail('DUPLICATE_SOURCE',p+['id'])
        srcs.add(s['id'])
        if 'url' in s: url(s['url'],p+['url'])
        if 'date' in s: date(s['date'],p+['date'])
    chs=set(); its=set()
    for ci,ch in enumerate(book['chapters']):
        cp=['chapters',ci]
        if ch['id'] in chs: fail('DUPLICATE_CHAPTER',cp+['id'])
        chs.add(ch['id'])
        for ii,it in enumerate(ch['items']):
            p=cp+['items',ii]; t=it.get('template',book['template']); bs=it['blocks']
            if it['id'] in its: fail('DUPLICATE_ITEM',p+['id'])
            its.add(it['id'])
            n=it.get('split')
            if t=='flow' and 'split' in it: fail('SPLIT',p+['split'])
            if t!='flow':
                if type(n) is not int or not 0<n<len(bs): fail('SPLIT',p+['split'])
                if t=='compare' and (not bs[0].get('label') or not bs[n].get('label') or bs[0]['label']==bs[n]['label']): fail('COMPARE_LABEL',p+['blocks'])
            for k,s in enumerate(it.get('source_ids',[])):
                if s not in srcs: fail('SOURCE_REF',p+['source_ids',k])
            for bi,b in enumerate(bs):
                q=p+['blocks',bi]
                if b['type']=='quote' and b['source_id'] not in srcs: fail('SOURCE_REF',q+['source_id'])
                if b['type']=='figure': asset(b['asset'],q+['asset'],root)
                if b['type']=='table' and any(len(row)!=len(b['headers']) for row in b['rows']): fail('TABLE_WIDTH',q+['rows'])
