"""Sole semantic renderer; wrappers only package emitted XHTML."""
from html import escape

def visible_speaker(b, fixed):
    return not fixed or b['speaker'] not in ('三流','二流','一流')

def e(value):return escape(str(value),quote=True)
def val(tag,text,attrs=''):return f'<{tag} data-value="1"{attrs}>{e(text)}</{tag}>'
def render(doc,image_href,link_href=lambda anchor:'#'+anchor):
    fixed=doc.get('meta',{}).get('schema_version')==4
    nums={} if fixed else doc['numbers'];blocks=[];group=None;item=False;side=False
    def close():
        nonlocal item,side
        if side:blocks.append('</div>');side=False
        if item:blocks.append('</article>');item=False
    def jump(sid):return f'<a href="{e(link_href("src-"+sid))}">[{nums[sid]}]</a>'
    def block(b):
        t=b['type'];prefix=val('div',b['label'],' class="block-label"') if 'label' in b else ''
        if t=='p':out=val('p',b['text'])
        elif t=='speech':out='<div class="speech">'+(val('b',b['speaker']) if visible_speaker(b,fixed) else '')+val('p',b['text'])+'</div>'
        elif t=='quote':out=val('blockquote',b['text'])+jump(b['source_id'])
        elif t=='list':
            tag='ol' if b['ordered'] else 'ul';out=f'<{tag}>'+''.join(val('li',v) for v in b['entries'])+f'</{tag}>'
        elif t=='table':
            out='<table>'+val('caption',b['caption'])+'<thead><tr>'+''.join(val('th',v,' scope="col"') for v in b['headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join(val('td',v) for v in row)+'</tr>' for row in b['rows'])+'</tbody></table>'
        elif t=='figure':
            a=b['asset'];out=f'<figure><img alt="{e(a["alt"])}" src="{e(image_href(a["sha256"]))}"/>'+val('figcaption',b['caption'])+'</figure>'
        elif t=='formula':out=val('p',b['text'],' class="formula"')+val('p',b['reading'])
        else:raise ValueError('Unknown block')
        return prefix+out
    groups={}
    for n in doc['ordered_nodes']:
        kind=n['kind'];a=n['anchor'];p=e(n['source_pointer'])
        attrs=f' data-pointer="{p}"'+(f' id="{e(a)}"' if a else '')
        if kind in ('preface','afterword','colophon','blurb'):
            close()
            if group!=kind:
                group=kind;blocks=[];groups[group]=blocks
            if kind=='colophon':
                row=n['value']
                blocks.append(f'<div{attrs}>'+val('b',row['label'])+val('p',row['text'])+'</div>')
            else:
                blocks.append(val('p' if kind=='blurb' else 'h2',n['text'],attrs))
            continue
        if kind=='part_title':
            if side:blocks.append('</div>');side=False
            blocks.append(val('h4',n['text'],attrs+(' class="turn-break"' if n['break_before'] else '')))
            continue
        if kind in ('chapter','as_of','source'):
            close()
            if kind=='chapter' or group is None or (kind in ('as_of','source') and group!='references'):
                group=a if kind=='chapter' else 'references';blocks=[];groups[group]=blocks
                if group=='references':blocks.append('<h2 id="references">参考資料</h2>')
        if kind=='chapter':blocks.append(val('h2',n['text'],attrs))
        elif kind=='lead':blocks.append(val('p',n['text'],attrs))
        elif kind=='item':
            close();blocks.append(f'<article class="{e(n["template"])}"{attrs}>'+val('h3',n['text']));item=True
        elif kind=='block':
            if n['template']!='flow' and (not fixed or n['role'] in ('前半','後半')):
                role=n['role']
                # Side grouping is presentation only and never changes sequence.
                if role!=locals().get('last_role') or not side:
                    if side:blocks.append('</div>')
                    cls='part second' if role=='後半' else 'part first'
                    blocks.append(f'<div class="{cls}">');side=True
                last_role=role
            cls='block turn-break' if n['break_before'] else 'block'
            blocks.append(f'<div class="{cls}"{attrs}>'+block(n['value'])+'</div>')
        elif kind=='references':
            if side:blocks.append('</div>');side=False
            blocks.append(f'<p class="refs"{attrs}>'+ ' '.join(jump(sid) for sid in n['value'])+'</p>')
        elif kind=='as_of':blocks.append('<p>基準日：'+val('span',n['text'],attrs)+'</p>')
        elif kind=='source':
            s=n['value'];title=val('span',s['title'])
            if s.get('url'):title=f'<a href="{e(s["url"])}">'+title+'</a>'+val('span',s['url'],' class="source-url"')
            detail=''.join(val('p',s[key]) for key in ('locator','date') if key in s)
            back=' '.join(f'<a href="{e(link_href(x))}">戻る</a>' for x in doc['references'][s['id']])
            blocks.append(f'<div class="source"{attrs}>[{nums[s["id"]]}] '+title+detail+back+'</div>')
    close()
    return {k:''.join(v) for k,v in groups.items()}
def cover_html(meta,href):
    alt='、'.join(x for x in (meta['title'],meta.get('author'),meta.get('cover',{}).get('art',{}).get('alt')) if x)
    return f'<section class="cover" id="cover"><img src="{e(href)}" alt="{e(alt)}"/><h1>{e(meta["title"])}</h1>'+ (f'<p>{e(meta["subtitle"])}</p>' if meta.get('subtitle') else '')+(f'<p>{e(meta["author"])}</p>' if meta.get('author') else '')+'</section>'
def toc_html(doc,link=lambda a:'#'+a,epub=False):
    body='<nav id="toc"'+(' epub:type="toc"' if epub else '')+'><h2>目次</h2><ol>'
    for c in doc['toc']:
        body+=f'<li><a href="{e(link(c["anchor"]))}">{e(c["title"])}</a><ol>'
        body+=''.join(f'<li><a href="{e(link(i["anchor"]))}">{e(i["title"])}</a></li>' for i in c['items'])+'</ol></li>'
    if doc['sources'] or doc['meta'].get('as_of'):body+=f'<li><a href="{e(link("references"))}">参考資料</a></li>'
    return body+'</ol></nav>'
def expected_values(doc):
    fixed=doc.get('meta',{}).get('schema_version')==4
    vals=[]
    for n in doc['ordered_nodes']:
        k=n['kind']
        if k in ('chapter','item','lead','as_of','preface','afterword','part_title','blurb'):vals.append(n['text'])
        elif k=='colophon':vals.extend([n['value']['label'],n['value']['text']])
        elif k=='source': vals.extend(n['value'][key] for key in ('title','url','locator','date') if key in n['value'])
        elif k=='block':
            b=n['value'];t=b['type']
            if 'label' in b:vals.append(b['label'])
            if t=='speech' and visible_speaker(b,fixed):vals.append(b['speaker'])
            if 'text' in b:vals.append(b['text'])
            if t=='list':vals.extend(b['entries'])
            if t in ('table','figure'):vals.append(b['caption'])
            if t=='table':vals.extend(b['headers']);vals.extend(v for row in b['rows'] for v in row)
            if t=='formula':vals.append(b['reading'])
    return vals
