"""Immutable, sharded lightweight catalogue and stable search/detail indices."""
from .discover import ROOT,sha,compact,PressError
from .build import FILES,write_json
SHELF_VERSION=['1',*[sha((ROOT/'web'/f).read_bytes()) for f in ('index.html','shelf.css','shelf.js')]]
def order_key(record):
    rank=record['rank']
    # newer approved timestamp first, deterministic ties
    if rank[0]==0:
        from datetime import datetime
        return (0,-datetime.fromisoformat(rank[1].replace('Z','+00:00')).timestamp(),rank[2])
    return (1,rank[1],rank[2])
def make_catalog(records,root):
    ids=[r['id'] for r in records]
    if len(set(ids))!=len(ids):raise PressError('DUPLICATE_ID',exit_code=6)
    signature=[SHELF_VERSION,[[r['id'],r['key'],r['rank'],[r['output_hashes'][f] for f in FILES]] for r in sorted(records,key=lambda r:r['id'])]]
    release=sha(compact(signature));prefix=f'releases/{release}';folder=root/prefix
    rows=[r['row'] for r in sorted(records,key=order_key)]
    shards=[]
    for i in range(0,len(rows),100):
        part=rows[i:i+100];p=folder/'shelf'/f'{i//100:05}.json';write_json(p,part)
        shards.append({'path':p.relative_to(root).as_posix(),'count':len(part),'sha256':sha(p.read_bytes())})
    details=[{} for _ in range(256)]
    for row in rows:details[int(sha(row['id'].encode())[:2],16)][row['id']]=row
    for i,d in enumerate(details):write_json(folder/'detail'/f'{i:02x}.json',d)
    keys=('id','title','subtitle','category')
    search=[{k:r[k] for k in keys if k in r} for r in rows]
    for i in range(0,len(search),1000):write_json(folder/'search'/f'{i//1000:05}.json',search[i:i+1000])
    manifest=folder/'manifest.json';write_json(manifest,{'schema':1,'total':len(rows),'shards':shards})
    return {'release':release,'manifest':manifest.relative_to(root).as_posix(),'sha256':sha(manifest.read_bytes())}
