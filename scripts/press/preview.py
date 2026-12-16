"""Local validation shelf only. Never deploy or copy management records."""
import shutil,json
from .discover import ROOT,PressError
from .catalog import make_catalog
from .legacy import REG
from .build import write_json,FILES
def preview(out,site):
    if site.exists() and any(site.iterdir()):raise PressError('PREVIEW_NOT_EMPTY')
    site.mkdir(parents=True,exist_ok=True)
    records=[]
    for p in sorted((out/'records').glob('*.json')):
        r=json.loads(p.read_bytes());bid=r['id']
        # A local preview is not an authorization to publish.
        rank=REG['baseline_order'].index(bid) if bid in REG['baseline_order'] else 999999
        r['rank']=[1,rank,bid];records.append(r)
        relative='objects/'+bid+'/'+r['key'];dest=site/relative;dest.mkdir(parents=True)
        for f in FILES:shutil.copy2(out/relative/f,dest/f)
    for f in ('index.html','shelf.js','shelf.css'):shutil.copy2(ROOT/'web'/f,site/f)
    c=make_catalog(records,site);write_json(site/'current.json',c)
    return c
