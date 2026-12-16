"""Paired, independent-group benchmark arithmetic and dataset leakage checks."""
from math import sqrt
from .discover import PressError,sha
from .quality import normalized
def wilson_lower(w,l,z=1.96):
    n=w+l
    if not n:return None
    p=w/n
    return (p+z*z/(2*n)-z*sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n)
def summary(groups):
    ids=set();counts={x:0 for x in 'WLTF'};categories={}
    for g in groups:
        if g['group_id'] in ids:raise PressError('DUPLICATE_GROUP')
        ids.add(g['group_id']);result=g['result'];counts[result]+=1
        cat=categories.setdefault(g['category'],{x:0 for x in 'WLTF'});cat[result]+=1
    w,l,t,f=(counts[x] for x in 'WLTF');n=w+l+t+f;net=(w-l)/n if n else None;lower=wilson_lower(w,l)
    category_ok=all(sum(x.values())>=10 and (x['W']-x['L'])/sum(x.values())>=-.1 for x in categories.values())
    return {**counts,'groups':n,'net':net,'win_rate':w/(w+l) if w+l else None,'wilson_lower':lower,'primary_threshold':bool(n>=40 and w+l>=30 and net>=.1 and lower>.5 and len(categories)>=4 and category_ok)}
def dataset_check(*sets):
    used=set();ids=set();n=0
    for dataset in sets:
        for pair in dataset['pairs']:
            if set(('id','bad','problem','better','reason','rules'))-pair.keys():raise PressError('PAIR_FIELDS')
            if any(not isinstance(pair[k],str) or not pair[k].strip() for k in ('id','bad','problem','better','reason')) or not isinstance(pair['rules'],list) or not pair['rules'] or any(not isinstance(x,str) or not x.strip() for x in pair['rules']):raise PressError('PAIR_FORMAT')
            if pair['id'] in ids:raise PressError('PAIR_ID_DUPLICATE')
            ids.add(pair['id'])
            if pair['bad']==pair['better']:raise PressError('PAIR_IDENTICAL')
            hashes={sha(normalized(pair[key]).encode()) for key in ('bad','better')}
            if hashes&used:raise PressError('PAIR_DUPLICATE')
            used.update(hashes)
            n+=1
    return n
