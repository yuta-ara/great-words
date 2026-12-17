"""Araki press CLI, with explicit isolated builds and fail-closed publication."""
import argparse,json,sys,subprocess,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from press.discover import ROOT,PressError,paths,read,sha
from press.validate import validate
from press.build import build_one,verify_object,key_for,FILES
from press.document import document
def emit(phase,state,id=None,code=None,pointer='',detail='',input_sha256=None,**kw):
    print(json.dumps(dict(id=id,phase=phase,state=state,code=code,pointer=pointer,detail=detail,input_sha256=input_sha256,**kw),ensure_ascii=False),flush=True)
def outdir(s):
    p=Path(s).resolve()
    if p==ROOT or ROOT in p.parents or p in ROOT.parents:raise PressError('UNSAFE_OUTPUT')
    return p
def selected(a):
    allpaths=paths()
    if getattr(a,'id',None):
        ps=[p for p in allpaths if p.stem==a.id]
        if len(ps)!=1:raise PressError('UNKNOWN_ID',detail=a.id)
        return ps
    if getattr(a,'base',None):
        if not (outdir(a.out)/'records').is_dir():return allpaths
        ref=subprocess.check_output(['git','rev-parse','--verify',a.base+'^{commit}'],cwd=ROOT,text=True).strip()
        changed=subprocess.check_output(['git','diff','--name-only','-z',ref,'HEAD'],cwd=ROOT).decode().split('\0')
        if any(s.startswith(('scripts/press/','templates/print_v4/','schemas/','web/')) or s in ('requirements-press.txt','scripts/publish.py') for s in changed):return allpaths
        candidates=set(changed);return [p for p in allpaths if p.relative_to(ROOT).as_posix() in candidates]
    return allpaths
def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    for cmd in ('validate','build'):
        s=sub.add_parser(cmd);g=s.add_mutually_exclusive_group(required=True);g.add_argument('--all',action='store_true');g.add_argument('--id')
        if cmd=='build':
            g.add_argument('--base');s.add_argument('--out',required=True);s.add_argument('--epubcheck',action='store_true');s.add_argument('--workers',type=int,default=4)
    v=sub.add_parser('verify');v.add_argument('--out',required=True);v.add_argument('--structural-only',action='store_true')
    r=sub.add_parser('release');r.add_argument('--out',required=True);r.add_argument('--expected',required=True)
    r=sub.add_parser('rollback');r.add_argument('--to',required=True);r.add_argument('--expected',required=True)
    r=sub.add_parser('preview');r.add_argument('--out',required=True);r.add_argument('--site',required=True)
    sub.add_parser('duplicates')
    a=parser.parse_args()
    phase=a.action
    def error(p,e,raw=None):
        if not isinstance(e,PressError):e=PressError('INTERNAL',detail=type(e).__name__,exit_code=3)
        emit(phase,'failure',p,code=e.code,pointer=e.pointer,detail=e.detail,input_sha256=sha(raw) if raw else None);return e.exit_code
    try:
        if phase=='preview':
            from press.preview import preview
            result=preview(outdir(a.out),outdir(a.site));emit(phase,'success',**result);return 0
        if phase=='duplicates':
            from press.quality import duplicate_candidates
            from press.render import expected_values
            items=[]
            for p in paths():
                b,raw=read(p);validate(b);d=document(b);key=None;values=[]
                for n in d['ordered_nodes']:
                    if n['kind'] in ('item','chapter','source','as_of','afterword'):
                        if key:items.append((key,' '.join(values)))
                        key=b['id']+':'+n['anchor'] if n['kind']=='item' else None;values=[]
                    if key and n['kind']=='block':
                        values.extend(expected_values({'ordered_nodes':[n],'meta':d['meta']}))
                if key:items.append((key,' '.join(values)))
            for x,y,score in duplicate_candidates(items):emit(phase,'candidate',x,other=y,similarity=score)
            emit(phase,'summary',total=len(items));return 0
        if phase in ('release','rollback'):
            from press.release import release,rollback
            result=release(outdir(a.out),a.expected) if phase=='release' else rollback(a.to,a.expected)
            emit(phase,'success',**result);return 0
        if phase=='verify':
            out=outdir(a.out);records=sorted((out/'records').glob('*.json'))
            if not records and paths():raise PressError('NO_RECORDS',exit_code=4)
            def work(p):
                try:
                    record=json.loads(p.read_bytes());b,raw=read(ROOT/'books'/(record['id']+'.json'));validate(b);doc=document(b)
                    if sha(raw)!=record['input_sha256'] or key_for(doc,raw)!=record['key']:raise PressError('STALE_INPUT',exit_code=4)
                    dest=out/'objects'/record['id']/record['key']
                    if any(sha((dest/f).read_bytes())!=record['output_hashes'][f] for f in FILES):raise PressError('OUTPUT_HASH',exit_code=4)
                    verify_object(doc,dest,not a.structural_only)
                    emit(phase,'success',record['id'],input_sha256=sha(raw),structural_only=a.structural_only);return 0
                except Exception as e:return error(p.stem,e)
            results=[work(p) for p in records]
        else:
            ps=selected(a)
            if phase=='build':
                out=outdir(a.out);out.mkdir(parents=True,exist_ok=True)
                if not 1<=a.workers<=4:raise PressError('WORKERS')
            def work(p):
                raw=None
                try:
                    b,raw=read(p);validate(b)
                    if phase=='build':
                        record,reused=build_one(p,out,a.epubcheck);emit(phase,'success',p.stem,input_sha256=sha(raw),reused=reused,checks=record['checks'])
                    else:emit(phase,'success',p.stem,input_sha256=sha(raw))
                    return 0
                except Exception as e:return error(p.stem,e,raw)
            if phase=='build':
                with ThreadPoolExecutor(max_workers=a.workers) as ex:results=list(ex.map(work,ps))
            else:results=[work(p) for p in ps]
        emit(phase,'summary',total=len(results),success=results.count(0),held=0,failed=len(results)-results.count(0))
        return min((e for e in results if e),default=0)
    except Exception as e:return error(None,e)
if __name__=='__main__':sys.exit(main())
