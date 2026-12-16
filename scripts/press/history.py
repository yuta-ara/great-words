"""Append-only external revision history. No raw management information in books."""
import os,re
from pathlib import Path
from .discover import ROOT,PressError,ID,compact
from .quality import denied
def append_revision(book_id,version,input_sha,run,record):
    root=os.environ.get('ARAKI_PRIVATE_ROOT')
    if not root:denied('PRIVATE_ROOT_UNCONFIGURED')
    private=Path(root).resolve()
    if private==ROOT or ROOT in private.parents or private in ROOT.parents:denied('PRIVATE_ROOT_UNSAFE')
    if not ID.fullmatch(book_id) or not re.fullmatch(r'\d+\.\d+\.\d+',version) or not re.fullmatch(r'[0-9a-f]{64}',input_sha) or not ID.fullmatch(run):denied('REVISION_ID')
    fields=('actor','stage','previous_sha256','reason','retained_strength','next_step','timestamp')
    if any(k not in record or not isinstance(record[k],str) or not record[k].strip() for k in fields):denied('REVISION_FIELDS')
    if record['stage'] not in ('intake','outline','draft','revise','package','review','ready','release'):denied('REVISION_STAGE')
    if record['previous_sha256']!='none' and not re.fullmatch(r'[0-9a-f]{64}',record['previous_sha256']):denied('REVISION_SHA')
    p=private/'editorial/jobs'/book_id/version/input_sha/(run+'.json');p.parent.mkdir(parents=True,exist_ok=True)
    payload={k:record[k] for k in fields}
    payload.update(book_id=book_id,version=version,input_sha256=input_sha,run=run)
    try:
        with p.open('xb') as f:f.write(compact(payload)+b'\n')
    except FileExistsError:raise PressError('REVISION_EXISTS',exit_code=6)
    return p
def review_result(target):
    """Calculate an evidence-bearing review outcome, do not assign judgments."""
    if target.get('violations'):return {'score':None,'state':'forced_reject'}
    if target.get('unresolved'):return {'score':None,'state':'hold'}
    qs=target.get('questions',[])
    if len(qs)!=20 or [q.get('number') for q in qs]!=list(range(1,21)):return {'score':None,'state':'incomplete'}
    if any(type(q.get('points')) is not int or q['points'] not in (0,5) or not q.get('pointer') or not q.get('quote') or not q.get('reason') for q in qs):return {'score':None,'state':'incomplete'}
    score=sum(q['points'] for q in qs)
    return {'score':score,'state':'pass_candidate' if score==100 else 'revise'}
