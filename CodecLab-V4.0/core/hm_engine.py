import subprocess, tempfile, os, time
from core.chroma_analysis import parse_chroma
from pathlib import Path

KEYS='poc ctu ctu_x ctu_y ctu_w ctu_h x y w h qp prediction skip depth'.split()
PU_KEYS='poc ctu cu_x cu_y pu_index x y w h part_size inter_dir merge merge_index intra_luma ref_l0 mvx_l0 mvy_l0 mvp_l0 ref_l1 mvx_l1 mvy_l1 mvp_l1 ref_poc_l0 ref_poc_l1'.split()
TU_KEYS='poc ctu cu_x cu_y x y w h transform_depth cbf_luma transform_skip_luma'.split()
def parse_trace(lines, marked=False):
    pictures={}; current=None; seen=set(); parent=None; pic_poc=None
    for line in lines:
        if line.startswith('CLERR,'):raise ValueError(line.strip())
        if line.startswith('CLPIC,') and marked:
            _,idx,poc=line.strip().split(','); idx=int(idx)
            if idx!=len(pictures):raise ValueError('Unexpected CLPIC index')
            current=idx; pic_poc=int(poc); pictures[idx]=[]; seen=set(); parent=None; continue
        if line.startswith('CLTUC,'):
            parse_chroma(line.strip().split(',')[1:],parent); continue
        if line.startswith(('CLPU,','CLTU,')):
            kind='pu' if line.startswith('CLPU,') else 'tu'; keys=PU_KEYS if kind=='pu' else TU_KEYS
            parts=line.strip().split(',')[1:]
            if len(parts)!=len(keys) or parent is None: raise ValueError('Malformed beta record')
            r=dict(zip(keys,map(int,parts)))
            if (r['poc'],r['ctu'],r['cu_x'],r['cu_y']) != (parent['poc'],parent['ctu'],parent['x'],parent['y']): raise ValueError('Beta parent mismatch')
            if min(r['w'],r['h'])<=0 or not (parent['x']<=r['x'] and parent['y']<=r['y'] and r['x']+r['w']<=parent['x']+parent['w'] and r['y']+r['h']<=parent['y']+parent['h']): raise ValueError('Invalid beta geometry')
            if kind=='pu':
                for l in ('l0','l1'):
                    if r['ref_'+l]<0:
                        for k in ('ref','mvx','mvy','mvp','ref_poc'):r[k+'_'+l]=None
                    elif r['mvp_'+l]<0:r['mvp_'+l]=None
                for k in ('merge','merge_index','intra_luma'):
                    if r[k]<0:r[k]=None
            elif r['transform_skip_luma']<0:r['transform_skip_luma']=None
            children=parent.setdefault(kind,[])
            if any((q['x'],q['y'])==(r['x'],r['y']) for q in children):raise ValueError('Duplicate beta block')
            children.append(r); continue
        if not line.startswith('CLCU,'): continue
        parts=line.strip().split(',')[1:]
        if len(parts)!=len(KEYS): raise ValueError('Malformed HM CU record')
        r={k:(v if k=='prediction' else int(v)) for k,v in zip(KEYS,parts)}
        if r['prediction'] not in ('INTRA','INTER') or min(r['w'],r['h'],r['ctu_w'],r['ctu_h'])<=0: raise ValueError('Invalid CU record')
        if marked:
            if current is None or r['poc']!=pic_poc:raise ValueError('Missing or inconsistent CLPIC')
        elif current!=r['poc']:
            current=r['poc']; seen=set()
            if current in pictures: raise ValueError('Repeated POC: unsupported sequence/reset')
            pictures[current]=[]
        key=(r['ctu'],r['x'],r['y'])
        if key in seen: raise ValueError('Duplicate CU: unsupported trace')
        seen.add(key); pictures[current].append(r); parent=r
    if not pictures: raise ValueError('No CLCU records. Use a patched HM decoder.')
    return pictures

def decode_hm(exe,path,frames,cancel=None,include_cabac=False):
    pocs=[f.get('poc') for f in frames]
    if None in pocs:raise ValueError('HM mapping requires known POCs')
    repeated=len(set(pocs))!=len(pocs)
    if repeated and any('sequence_id' not in f for f in frames):raise ValueError('Unsupported POC reset structure')
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/'trace.log'
        with log.open('wb') as out:
            p=subprocess.Popen([str(Path(exe).resolve()),'-b',str(Path(path).resolve())],stdout=out,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            deadline=time.monotonic()+1800
            try:
                while p.poll() is None:
                    if cancel is not None and cancel.is_set():raise InterruptedError('HM analysis cancelled')
                    if time.monotonic()>deadline:raise TimeoutError('HM analysis timed out')
                    time.sleep(.1)
            finally:
                if p.poll() is None:p.kill(); p.wait()
        if p.returncode:
            with log.open('rb') as tail:
                tail.seek(max(0,log.stat().st_size-4096)); msg=tail.read().decode(errors='replace')
            raise RuntimeError('HM failed: '+msg[-2000:])
        with log.open(errors='replace') as inp: marked=any(line.startswith('CLPIC,') for line in inp)
        if repeated and not marked:raise ValueError('Repeated POC requires RC2 picture-patched HM')
        from core.cabac import CabacTrace
        cabac=CabacTrace()
        def checked(lines):
            for i,line in enumerate(lines):
                if i%1024==0 and cancel is not None and cancel.is_set():raise InterruptedError('HM analysis cancelled')
                if include_cabac:cabac.feed(line)
                yield line
        with log.open(errors='replace') as inp: pictures=parse_trace(checked(inp),marked)
    if marked:
        from core.picture_identity import map_marked
        blocks=map_marked(pictures,frames)
    else:
        if set(pictures)!=set(pocs): raise ValueError('HM/FFmpeg POC sets differ; refusing mapping')
        blocks={str(i):pictures[poc] for i,poc in enumerate(pocs)}
    return (blocks,cabac.finish(frames,blocks)) if include_cabac else blocks
