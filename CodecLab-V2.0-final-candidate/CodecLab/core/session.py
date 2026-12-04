"""Versioned, fingerprint-checked local analysis sessions."""
import hashlib, json, os, tempfile
from pathlib import Path

def fingerprint(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def save_session(path,result,settings):
    p=Path(path); source=Path(result['path']).resolve()
    digest=fingerprint(source)
    if result.get('source_sha256') != digest: raise ValueError('Source changed since analysis; reopen bitstream')
    payload=dict(version=1,source=str(source),sha256=digest,result=result,settings=settings)
    if p.resolve()==source: raise ValueError('Cannot overwrite bitstream')
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.codecproj-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(payload,f,allow_nan=False)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def load_session(path,source=None):
    p=Path(path); obj=json.loads(p.read_text(encoding='utf-8'))
    if obj.get('version')!=1:raise ValueError('Unsupported session version')
    r=obj['result']; s=Path(source or obj['source'])
    if not s.is_file() and source is None:s=p.parent/s.name
    if not s.is_file():raise ValueError('Bitstream missing; use Relocate session')
    if fingerprint(s)!=obj['sha256']:raise ValueError('Bitstream SHA-256 mismatch')
    if not isinstance(r,dict) or not all(k in r for k in ('stream','frames','nals','headers')):raise ValueError('Invalid session structure')
    r['path']=str(s.resolve()); r['source_sha256']=obj['sha256']
    return r,obj.get('settings',{})
