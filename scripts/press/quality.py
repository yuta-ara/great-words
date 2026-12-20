"""Verify independent human/model review evidence; never fabricate a score or verdict."""
from .discover import PressError, sha, compact, strict
from pathlib import Path
import hashlib,base64,datetime,unicodedata
from collections import defaultdict
def denied(code,detail=''):raise PressError(code,detail=detail,exit_code=5)
def verify_signed(path,public_key):
    # Trust comes from operator-provided public key and private root, never PR data.
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        envelope=strict(path.read_bytes());payload=envelope['payload']
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(base64.b64decode(envelope['signature'],validate=True),compact(payload))
        return payload
    except Exception:denied('INVALID_APPROVAL_SIGNATURE')
def score_review(review,record,authors):
    if review.get('reviewer') in authors or not review.get('reviewer') or not review.get('run'):denied('SELF_APPROVAL')
    if any(review.get(k)!=record[k] for k in ('id','version','input_sha256','blob_sha')):denied('STALE_REVIEW')
    if review.get('role') not in ('A','B') or review.get('guide_version')!='3.0':denied('REVIEW_ROLE')
    expected={'@book',*record['items']};targets=review.get('targets')
    if not isinstance(targets,dict) or set(targets)!=expected:denied('REVIEW_COVERAGE')
    for target in targets.values():
        if target.get('violations')!=[] or target.get('unresolved')!=[]:denied('FORCED_REJECT')
        questions=target.get('questions')
        if not isinstance(questions,list) or len(questions)!=20:denied('REVIEW_INCOMPLETE')
        if [q.get('number') for q in questions]!=list(range(1,21)):denied('REVIEW_QUESTIONS')
        if any(type(q.get('points')) is not int or q['points'] not in (0,5) or not q.get('pointer') or not q.get('quote') or not q.get('reason') for q in questions):denied('REVIEW_EVIDENCE')
        from .history import review_result
        total=review_result(target)['score']
        if total!=100 or target.get('score')!=total:denied('REVIEW_SCORE')
def volume_ok(record):
    # Fixed v4 verifies two integral cover pages. Older editions omit them.
    checks=record['checks']
    upper=222 if checks.get('phone_pages',0)>0 else 220
    return 40000<=record['body_characters']<=70000 and 180<=checks['pdf_pages']<=upper

def approval(record,private,key):
    p=private/'approvals'/record['id']/(record['input_sha256']+'.json')
    if not p.exists():denied('APPROVAL_MISSING')
    data=verify_signed(p,key)
    if any(data.get(k)!=record[k] for k in ('id','version','input_sha256','blob_sha')):denied('STALE_APPROVAL')
    if data.get('title')!=record['row']['title'] or data.get('public_permission') is not True:denied('PUBLIC_PERMISSION')
    if data.get('unresolved')!=[] or data.get('revoked') is not False:denied('APPROVAL_HELD')
    authors=data.get('contributors')
    if not isinstance(authors,list) or not authors or not all(isinstance(a,str) and a for a in authors):denied('CONTRIBUTORS')
    reviews=data.get('reviews')
    if not isinstance(reviews,list) or len(reviews)!=2:denied('TWO_REVIEWS')
    for r in reviews:score_review(r,record,authors)
    if {r['role'] for r in reviews}!={'A','B'} or len({r['reviewer'] for r in reviews})!=2 or len({r['run'] for r in reviews})!=2:denied('INDEPENDENCE')
    if not volume_ok(record):denied('VOLUME')
    if data.get('facts_verified') is not True or data.get('asset_rights_verified') is not True:denied('FACTS_RIGHTS')
    if data.get('output_hashes')!=record['output_hashes'] or data.get('pdf_visual_review') is not True or data.get('cover_visual_review') is not True:denied('MEDIA_REVIEW')
    stamp=data.get('first_approved_at','')
    try:
        if not stamp.endswith('Z'):raise ValueError()
        datetime.datetime.fromisoformat(stamp.replace('Z','+00:00'))
    except ValueError:denied('APPROVAL_DATE')
    return stamp
def normalized(text):return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())
def duplicate_candidates(items, min_jaccard=.65):
    """Exact and 5-gram candidate retrieval, not a semantic verdict."""
    seen=defaultdict(list);grams={};index=defaultdict(set);hits=[]
    for id,text in items:
        norm=normalized(text)
        if not norm:continue
        h=sha(norm.encode())
        for other in seen[h]:hits.append((other,id,1.0))
        seen[h].append(id)
        g={norm[i:i+5] for i in range(max(1,len(norm)-4))};candidates=set()
        for x in g:candidates.update(index[x])
        for other in candidates:
            og=grams[other];score=len(g&og)/len(g|og)
            if score>=min_jaccard and not (score==1 and other in seen[h]):hits.append((other,id,score))
        grams[id]=g
        for x in g:index[x].add(id)
    return hits
