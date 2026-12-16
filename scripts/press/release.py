"""Atomic local static release with signed external approvals; fail closed."""
import os,json,shutil,fcntl,re
from pathlib import Path
from contextlib import contextmanager
from .discover import ROOT,sha,PressError,read,ID
from .validate import validate
from .document import document,body_characters
from .build import FILES,verify_object,key_for,write_json
from .quality import approval,denied
from .catalog import make_catalog
def settings():
    values=[os.environ.get(k) for k in ('ARAKI_PRIVATE_ROOT','ARAKI_RELEASE_ROOT','ARAKI_APPROVAL_PUBLIC_KEY')]
    if not all(values):denied('PUBLICATION_UNCONFIGURED')
    private,root=map(lambda s:Path(s).resolve(),values[:2])
    if private==root or private in root.parents or root in private.parents or any(p==ROOT or ROOT in p.parents or p in ROOT.parents for p in (private,root)):denied('UNSAFE_RELEASE_ROOT')
    return private,root,values[2]
@contextmanager
def lock(private):
    private.mkdir(parents=True,exist_ok=True)
    with open(private/'release.lock','a') as f:
        fcntl.flock(f,fcntl.LOCK_EX);yield
def current(root):
    p=root/'current.json'
    if not p.exists():return None
    c=json.loads(p.read_bytes());m=root/c['manifest']
    if sha(m.read_bytes())!=c['sha256']:raise PressError('CURRENT_HASH',exit_code=6)
    return c
def assert_expected(c,expected):
    if (c['release'] if c else 'empty')!=expected:raise PressError('RELEASE_CONFLICT',exit_code=6)
def verified_records(private,root,c):
    if not c:return []
    p=private/'releases'/(c['release']+'.json')
    data=json.loads(p.read_bytes())
    if data['current']!=c:raise PressError('RELEASE_LEDGER',exit_code=6)
    for r in data['records']:
        d=root/'objects'/r['id']/r['key']
        if any(not (d/f).is_file() or sha((d/f).read_bytes())!=r['output_hashes'][f] for f in FILES):raise PressError('RELEASE_OBJECT',exit_code=6)
    return data['records']
def version(s):return tuple(map(int,s.split('.')))
def release(out,expected):
    private,root,key=settings()
    with lock(private):
        c=current(root);assert_expected(c,expected)
        old={r['id']:r for r in verified_records(private,root,c)}
        records=dict(old)
        # Current previews are not auto-promoted; initial real shelf only permitted after
        # a separately approved legacy preview migration has been deployed.
        if not c and not (private/'legacy-preview-migration-confirmed').is_file():denied('LEGACY_PREVIEW_CUTOVER_PENDING')
        for p in sorted((out/'records').glob('*.json')):
            record=json.loads(p.read_bytes());bid=record['id']
            if not isinstance(bid,str) or not ID.fullmatch(bid) or not re.fullmatch(r'[0-9a-f]{64}',record.get('key','')):raise PressError('INVALID_RECORD',exit_code=4)
            if record['legacy']:continue
            b,raw=read(ROOT/'books'/(bid+'.json'));validate(b);doc=document(b)
            if sha(raw)!=record['input_sha256'] or key_for(doc,raw)!=record['key']:raise PressError('STALE_INPUT',exit_code=4)
            meta=doc['meta'];expected_row={k:meta[k] for k in ('id','version','title','subtitle','author','category','description') if k in meta}
            expected_row.update(count=sum(len(ch['items']) for ch in doc['toc']),key=record['key'],**{k:f'objects/{bid}/{record["key"]}/{f}' for k,f in [('thumb','thumb.jpg'),('html','book.html'),('epub','book.epub'),('pdf','book.pdf')]})
            if record['row']!=expected_row or record['body_characters']!=body_characters(doc) or record['items']!=[i['anchor'][3:] for c in doc['toc'] for i in c['items']]:raise PressError('RECORD_MISMATCH',exit_code=4)
            if bid in old:
                oldr=old[bid]
                if record['row']['title']!=oldr['row']['title']:denied('TITLE_CONFLICT')
                if version(record['version'])<version(oldr['version']) or (record['version']==oldr['version'] and record['input_sha256']!=oldr['input_sha256']):raise PressError('VERSION_CONFLICT',exit_code=6)
            src=out/'objects'/bid/record['key']
            if any(sha((src/f).read_bytes())!=record['output_hashes'][f] for f in FILES):raise PressError('OUTPUT_HASH',exit_code=4)
            record['checks']=verify_object(doc,src,True)
            stamp=approval(record,private,key)
            record['rank']=old[bid]['rank'] if bid in old else [0,stamp,bid]
            # Do not copy unreviewed data; immutable object only.
            d=root/'objects'/bid/record['key'];d.mkdir(parents=True,exist_ok=True)
            for f in FILES:
                if (d/f).exists():
                    if sha((d/f).read_bytes())!=record['output_hashes'][f]:raise PressError('OBJECT_CONFLICT',exit_code=6)
                else:shutil.copy2(src/f,d/f)
            records[bid]=record
        if not records:denied('NO_APPROVED_BOOKS')
        for r in records.values():approval(r,private,key)
        return switch(private,root,list(records.values()))
def switch(private,root,records):
    c=make_catalog(records,root)
    write_json(private/'releases'/(c['release']+'.json'),{'current':c,'records':records})
    for f in ('index.html','shelf.css','shelf.js'):
        target=root/f; tmp=target.with_suffix(target.suffix+'.tmp');shutil.copy2(ROOT/'web'/f,tmp);os.replace(tmp,target)
    write_json(root/'current.json',c);return {'release':c['release'],'total':len(records)}
def rollback(to,expected):
    private,root,key=settings()
    if not re.fullmatch(r'[0-9a-f]{64}',to):raise PressError('RELEASE_ID')
    with lock(private):
        c=current(root);assert_expected(c,expected)
        target=json.loads((private/'releases'/(to+'.json')).read_bytes())['current']
        if sha((root/target['manifest']).read_bytes())!=target['sha256']:raise PressError('RELEASE_HASH',exit_code=6)
        records=verified_records(private,root,target)
        for r in records:approval(r,private,key)
        write_json(root/'current.json',target);return {'release':to,'total':len(records)}
