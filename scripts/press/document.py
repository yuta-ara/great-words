"""Single reading order: heading, item, block, reference, sources."""
from .legacy import convert
from .discover import pointer, PressError
def document(b):
    if 'schema_version' not in b:
        raise PressError('MISSING_FIELD','/schema_version')
    fixed = b['schema_version'] == 4
    if fixed:
        from .fixed import prepare
        # normalize resolves per-item defaults and cut positions on a copy.
        # Only the untouched source may be sent back through the v4 schema.
        plan = prepare(b)
    legacy=b['schema_version']<3
    b,ledger=convert(b) if legacy else (b,None)
    meta={k:v for k,v in b.items() if k not in ('chapters','sources')}
    sources=b.get('sources',[]); numbers={s['id']:i+1 for i,s in enumerate(sources)}
    toc=[]; nodes=[]; references={s['id']:[] for s in sources}
    def add(kind,role,path,anchor=None,text=None,**kw):
        n={'kind':kind,'role':role,'source_pointer':path,'anchor':anchor,'break_before':False,'keep_with_next':False,**kw}
        if text is not None:n['text']=text
        nodes.append(n)
    def section(name, parent):
        section = b[parent][name]
        path = pointer(parent, name)
        add(name, '前書き' if parent == 'front' else '後書き',
            path+'/title', name, section['title'], keep_with_next=True)
        for i, block in enumerate(section['blocks']):
            add('block', name, path+pointer('blocks', i), f'{name}-b{i}',
                value=block, template='essay', break_before=i == section.get('cut'))

    if fixed:
        section('preface', 'front')
    for ci,ch in enumerate(b['chapters']):
        p=pointer('chapters',ci); ca='ch-'+ch['id']; toc.append({'anchor':ca,'title':ch['title'],'items':[]})
        add('chapter','章',p+'/title',ca,ch['title'],keep_with_next=True)
        if 'lead' in ch:add('lead','本文',p+'/lead',text=ch['lead'])
        for ii,it in enumerate(ch['items']):
            q=p+pointer('items',ii); ia='it-'+it['id']
            part_titles = ()
            if fixed:
                resolved = plan['chapters'][ci]['items'][ii]
                t = resolved['template']
                layout = resolved['layout']
                split = layout.get('cut')
                part_titles = layout.get('part_titles', ())
            else:
                t=it.get('template',b['template']);split=it.get('split')
            toc[-1]['items'].append({'anchor':ia,'title':it['title']})
            add('item','篇',q+'/title',ia,it['title'],template=t,keep_with_next=True)
            refs=list(it.get('source_ids',[]))
            for bi,block in enumerate(it['blocks']):
                ba=ia+'-b'+str(bi);side='前半' if split and bi<split else '後半' if split else '本文'
                if part_titles and bi in (0,split):
                    part = int(bi == split)
                    add('part_title', side, q+pointer('layout','part_titles',part),
                        ia+'-part'+str(part),part_titles[part],keep_with_next=True,
                        break_before=bool(part))
                add('block',side,q+pointer('blocks',bi),ba,value=block,template=t,
                    break_before=bi==split and not part_titles and (fixed or t=='turn'))
                if block['type']=='quote':
                    sid=block['source_id'];references[sid].append(ba)
                    if sid not in refs:refs.append(sid)
            if refs:
                ra=ia+'-refs';add('references','資料',q+'/source_ids',ra,value=refs)
                for sid in refs:references[sid].append(ra)
    if fixed:
        section('afterword', 'back')
        for i,row in enumerate(b['back']['colophon']):
            add('colophon','奥付',pointer('back','colophon',i),f'colophon-{i}',value=row)
        if 'blurb' in b['back']:
            add('blurb','裏表紙','/back/blurb','blurb',b['back']['blurb'])
    if 'as_of' in b:add('as_of','資料','/as_of',text=b['as_of'])
    for i,s in enumerate(sources): add('source','資料',pointer('sources',i),'src-'+s['id'],value=s)
    return {'source_book':b,'book_id':b['id'],'meta':meta,'toc':toc,'ordered_nodes':nodes,'sources':sources,'numbers':numbers,'references':references,'legacy':ledger}
def body_characters(doc):
    texts=[]
    for n in doc['ordered_nodes']:
        if n['kind']=='lead':texts.append(n['text'])
        if n['kind']!='block' or n['role'] in ('preface','afterword'):continue
        b=n['value']
        for k in ('text','speaker','caption','reading'): 
            if k in b:texts.append(b[k])
        texts.extend(b.get('entries',[]));texts.extend(b.get('headers',[]))
        texts.extend(v for row in b.get('rows',[]) for v in row)
    # Do not double count identical paragraphs.
    return sum(sum(not c.isspace() for c in s) for s in dict.fromkeys(texts))
