"""Frozen source bytes and legacy display-field digests."""
from pathlib import Path
import json,os,subprocess
from .discover import ROOT,read,strict,sha,blobsha,compact
from .legacy import convert,REG
BASELINE='428e29c0873387e7d7e58cd513cbc772a919461d'
def historical_bytes(id):
    local=os.environ.get('ARAKI_BASELINE_DIR')  # optional read-only local audit copy
    if local:return (Path(local)/(id+'.json')).read_bytes()
    return subprocess.check_output(['git','show',BASELINE+':books/'+id+'.json'],cwd=ROOT)
def snapshot():
    out={}
    for p in sorted(ROOT/'books'/(id+'.json') for id in REG['baseline_order'])+sorted((ROOT/'templates/samples').glob('*.json')):
        raw=historical_bytes(p.stem) if p.parent==ROOT/'books' else p.read_bytes(); b=strict(raw); converted,ledger=convert(b)
        # Audit hashes only; no second text master.
        out[p.relative_to(ROOT).as_posix()]={'blob_sha':blobsha(raw),'sha256':sha(raw),'id':b['id'],'version':b.get('version'),'visible_sha256':sha(compact(converted)),'ledger':ledger}
    return {'baseline_commit':'428e29c0873387e7d7e58cd513cbc772a919461d','order':REG['baseline_order'],'templates_sha256':sha((ROOT/'templates/web-preview.json').read_bytes()),'entries':out}
if __name__=='__main__':print(json.dumps(snapshot(),ensure_ascii=False,indent=2))
