"""Generate all 31 legacy samples and v3 fixtures in a separate test area."""
import tempfile,sys,json,concurrent.futures
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'scripts'))
from press.discover import strict
from press.build import build_one
def main():
    with tempfile.TemporaryDirectory(prefix='araki-fixtures-') as tmp:
        root=Path(tmp);src=root/'input';src.mkdir();out=root/'out'
        inputs=[]
        for p in sorted((ROOT/'templates/samples').glob('*.json'))+sorted((ROOT/'tests/fixtures').glob('*.json')):
            raw=p.read_bytes();b=strict(raw);dest=src/(b['id']+'.json');dest.write_bytes(raw);inputs.append(dest)
        def test(p):
            record,_=build_one(p,out,True);print(p.stem,record['checks'],flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(test,inputs))
        print('Validated',len(inputs),'fixtures')
if __name__=='__main__':main()
