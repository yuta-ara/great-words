"""Read-only v1/v2 conversion with audit ledger, no v3 mutation."""
import json,re
from .discover import ROOT, PressError, pointer, sha, compact
from urllib.parse import urlsplit
REG=json.loads((ROOT/'schemas/legacy-v1-v2.json').read_text())
def present(obj,k): return isinstance(obj.get(k),str) and bool(obj[k].strip())
def require(ok,p='',code='LEGACY_INVALID'):
    if not ok: raise PressError(code,p)
def oldid(prefix,n):
    require(type(n) in (int,str) and re.fullmatch(r'[a-zA-Z0-9-]+',str(n)) and (type(n) is not int or n>0))
    result=prefix+str(n).lower()
    require(len(result)<=64)
    return result
def convert(b):
    orig=b.get('template') or REG['books'].get(b['id']) or b.get('editorial',{}).get('suggested_format') or ('tier' if b['schema_version']==1 else 'practical')
    require(orig in REG['templates'],'/template','UNKNOWN_TEMPLATE')
    require(present(b,'title') and isinstance(b.get('chapters'),list) and b['chapters'] and isinstance(b.get('items'),list) and b['items'])
    definition=REG['templates'][orig]
    def complete(item):
        return all(present(item,k) for k in definition['required']) and all(any(present(item,k) for k,_ in definition[side]) for side in ('left','right'))
    effective=orig
    if not all(complete(x) for x in b['items']):
        require(all(present(x,'scene') and present(x,'explanation') for x in b['items']),'/items','LEGACY_INCOMPLETE')
        effective='practical'
    definition=REG['templates'][effective]; template=REG['layout_map'][effective]
    result={k:b[k] for k in ('id','version','title','author','subtitle','category') if present(b,k)}
    result.update(schema_version=b['schema_version'],language='ja',template=template,chapters=[],cover={'palette':'paper'})
    result.setdefault('version','0.0.0'); result.setdefault('category','仕事・ビジネス')
    if isinstance(b.get('cover'),dict) and re.fullmatch(r'#[0-9a-fA-F]{6}',b['cover'].get('color','')): result['cover']['legacy_color']=b['cover']['color']
    sourceids={}; used=set(); ledger={'requested':orig,'effective':effective,'paths':[],'source_ids':{},'item_ids':{},'supplements':[],'hidden':[]}
    def mark(path): ledger['paths'].append(path)
    for key in ('id','title','subtitle','author','version','category','schema_version','cover'):
        if key in b: mark(pointer(key))
    for i,s in enumerate(b.get('sources',[])):
        require(isinstance(s,dict))
        src_id=('s'+str(i+1)) if 'id' in s else 'legacy-'+str(i+1)
        if 'id' in s:
            require(s['id'] not in sourceids,pointer('sources',i,'id')); sourceids[s['id']]=src_id
        url=s.get('url','')
        try: ok=urlsplit(url).scheme in ('https','http') and urlsplit(url).hostname
        except ValueError: ok=False
        if not present(s,'title') or not ok: continue
        v={'id':src_id,'title':s['title'],'url':url}; result.setdefault('sources',[]).append(v); used.add(src_id)
        for k in ('id','title','url'):
            if k in s: mark(pointer('sources',i,k))
    ledger['source_ids']=sourceids
    date=b.get('editorial',{}).get('law_as_of')
    if date:
        result['as_of']=date;mark('/editorial/law_as_of')
    chmap={}; itemids=set()
    for ci,ch in enumerate(b['chapters']):
        require(present(ch,'title') and ch['id'] not in chmap,pointer('chapters',ci))
        cid=oldid('c',ch['id']);require(cid not in [v['id'] for v in chmap.values()])
        node={'id':cid,'title':ch['title'],'items':[]};result['chapters'].append(node);chmap[ch['id']]=node
        mark(pointer('chapters',ci,'id'));mark(pointer('chapters',ci,'title'))
    for ci,ch in enumerate(b['chapters']):
        for ii,item in enumerate(b['items']):
            require(item.get('chapter') in chmap and present(item,'theme'),pointer('items',ii))
            if item['chapter']!=ch['id']: continue
            iid=oldid('u',item['id']);require(iid not in itemids,pointer('items',ii,'id'));itemids.add(iid)
            ledger['item_ids'][str(item['id'])]=iid
            it={'id':iid,'title':item['theme'],'blocks':[],'template':template}
            for k in ('id','chapter','theme'): mark(pointer('items',ii,k))
            for side in ('left','right'):
                if side=='right' and template!='flow': it['split']=len(it['blocks'])
                for k,label in definition[side]:
                    if not present(item,k):continue
                    custom=b.get('template_labels',{}).get(k)
                    label=custom or label
                    if custom: mark(pointer('template_labels',k))
                    # Old tier web view displays question as heading with no label.
                    if effective=='tier' and k=='question': label=''
                    v={'type':'p','text':item[k]}
                    if label:v['label']=label
                    it['blocks'].append(v);mark(pointer('items',ii,k))
            if template=='compare':
                a,c=it['blocks'][0],it['blocks'][it['split']]
                for side,v,label in (('left',a,'比較'),('right',c,'読み解き')):
                    if not v.get('label'):
                        v['label']=label;ledger['supplements'].append({'item':iid,'side':side,'label':label})
                # Preserve original labels; do not silently replace them.
                if a['label']==c['label']: ledger['supplements'].append({'item':iid,'warning':'equal legacy labels'})
            refs=[]
            for sid in item.get('source_ids',[]):
                mapped=sourceids.get(sid)
                require(mapped in used,pointer('items',ii,'source_ids'),'LEGACY_SOURCE_REF')
                if mapped not in refs:refs.append(mapped)
            if refs: it['source_ids']=refs;mark(pointer('items',ii,'source_ids'))
            chmap[ch['id']]['items'].append(it)
    require(all(ch['items'] for ch in result['chapters']),'/chapters')
    marked=set(ledger['paths'])
    def hidden(v,path):
        if path in marked: return
        if isinstance(v,dict):
            for k,x in v.items():hidden(x,path+pointer(k))
        elif isinstance(v,list):
            for i,x in enumerate(v):hidden(x,path+pointer(i))
        else:ledger['hidden'].append({'pointer':path,'sha256':sha(compact(v)),'reason':'not displayed in legacy reader or metadata'})
    hidden(b,'')
    return result,ledger
