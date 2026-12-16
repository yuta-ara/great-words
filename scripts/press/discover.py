"""One strict UTF-8 source reader. Never mutate manuscripts."""
import json, hashlib, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,63}\Z')
def sha(data): return hashlib.sha256(data).hexdigest()
def compact(value): return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
def blobsha(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
class PressError(ValueError):
    def __init__(self, code, pointer='', detail='', exit_code=2):
        self.code,self.pointer,self.detail,self.exit_code=code,pointer,detail,exit_code
        super().__init__(f'{code} {pointer}: {detail}')
def pointer(*parts): return '/'+'/'.join(str(x).replace('~','~0').replace('/','~1') for x in parts)
def strict(raw):
    def pairs(seq):
        d={}
        for k,v in seq:
            if k in d: raise PressError('DUPLICATE_KEY',detail=k)
            d[k]=v
        return d
    def reject(v): raise PressError('NONFINITE',detail=v)
    try:
        val=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=reject)
        compact(val)
        return val
    except PressError:
        raise
    except (UnicodeError, ValueError) as e:
        raise PressError('INVALID_JSON',detail=f'line {getattr(e,"lineno",0)} col {getattr(e,"colno",0)}') from e
def read(path):
    if path.is_symlink() or not path.is_file(): raise PressError('UNSAFE_FILE',detail=path.name)
    raw=path.read_bytes(); book=strict(raw)
    if not isinstance(book,dict): raise PressError('TYPE')
    sv=book.get('schema_version')
    if type(sv) is not int or sv not in (1,2,3): raise PressError('UNKNOWN_VERSION','/schema_version')
    if sv==1 and not book.get('id'): book['id']=path.stem
    if sv!=3 and path.parent.resolve()==(ROOT/'books').resolve():
        from .legacy import REG
        if book.get('id') not in REG['baseline_order']:raise PressError('NEW_LEGACY_FORBIDDEN','/schema_version')
    if book.get('id')!=path.stem or not ID.fullmatch(path.stem): raise PressError('ID_FILENAME','/id')
    return book,raw
def paths(root=ROOT):
    folder=root/'books'
    if folder.is_symlink(): raise PressError('UNSAFE_BOOKS')
    out=sorted(folder.glob('*.json')); seen=set()
    for p in out:
        k=p.stem.casefold()
        if k in seen: raise PressError('DUPLICATE_ID','/id',p.stem)
        seen.add(k)
        if p.is_symlink() or not p.is_file(): raise PressError('UNSAFE_FILE',detail=p.name)
    return out
