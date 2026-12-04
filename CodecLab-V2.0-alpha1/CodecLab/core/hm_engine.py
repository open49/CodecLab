import subprocess, tempfile, os
from pathlib import Path

KEYS='poc ctu ctu_x ctu_y ctu_w ctu_h x y w h qp prediction skip depth'.split()
def parse_trace(lines):
    pictures={}; current=None; seen=set()
    for line in lines:
        if not line.startswith('CLCU,'): continue
        parts=line.strip().split(',')[1:]
        if len(parts)!=len(KEYS): raise ValueError('Malformed HM CU record')
        r={k:(v if k=='prediction' else int(v)) for k,v in zip(KEYS,parts)}
        if r['prediction'] not in ('INTRA','INTER') or min(r['w'],r['h'],r['ctu_w'],r['ctu_h'])<=0: raise ValueError('Invalid CU record')
        if current!=r['poc']:
            current=r['poc']; seen=set()
            if current in pictures: raise ValueError('Repeated POC: unsupported sequence/reset')
            pictures[current]=[]
        key=(r['ctu'],r['x'],r['y'])
        if key in seen: raise ValueError('Duplicate CU: unsupported trace')
        seen.add(key); pictures[current].append(r)
    if not pictures: raise ValueError('No CLCU records. Use a patched HM decoder.')
    return pictures

def decode_hm(exe,path,frames):
    pocs=[f.get('poc') for f in frames]
    if None in pocs or len(set(pocs))!=len(pocs): raise ValueError('HM mapping requires known unique POCs (single sequence)')
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/'trace.log'
        with log.open('wb') as out:
            p=subprocess.run([str(Path(exe).resolve()),'-b',str(Path(path).resolve())],stdout=out,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=1800)
        if p.returncode: raise RuntimeError('HM failed: '+log.read_text(errors='replace')[-2000:])
        with log.open(errors='replace') as inp: pictures=parse_trace(inp)
    if set(pictures)!=set(pocs): raise ValueError('HM/FFmpeg POC sets differ; refusing mapping')
    return {str(i):pictures[poc] for i,poc in enumerate(pocs)}
