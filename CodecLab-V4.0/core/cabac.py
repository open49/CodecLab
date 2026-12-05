"""CABAC trace v1. Counts are logical bins, not compressed bits or HW cycles."""
import csv
FIELDS=('regular','bypass','termination','aligned_bypass','pcm_bits','mps','lps')

def counts(parts):
    if len(parts)!=len(FIELDS):raise ValueError('Invalid CABAC counter width')
    v=dict(zip(FIELDS,map(int,parts)))
    if min(v.values())<0 or v['aligned_bypass']>v['bypass'] or v['mps']+v['lps']!=v['regular']:
        raise ValueError('Invalid CABAC counts')
    return v

def total(v):return sum(v[k] for k in FIELDS[:3])
def add(rows):return {k:sum(r[k] for r in rows) for k in FIELDS}
def subtract(a,b):return counts([a[k]-b[k] for k in FIELDS])

class CabacTrace:
    def __init__(self):self.pics={};self.current=None;self.stream=None;self.active=False;self.pending=[]
    def feed(self,line):
        if not line.startswith(('CLPIC,','CLCAB,','CLCSL,','CLCTOTAL,')):return
        p=line.strip().split(','); tag=p[0]
        if self.stream is not None:raise ValueError('CABAC record after stream total')
        if tag=='CLPIC':
            if self.pending:raise ValueError('Missing CABAC slice summary')
            if len(p)!=3:raise ValueError('Malformed CLPIC')
            idx,poc=map(int,p[1:]);
            if idx!=len(self.pics):raise ValueError('Non-contiguous CABAC picture identity')
            self.current=idx;self.pics[idx]=dict(poc=poc,ctus={},segments=[]);return
        self.active=True
        if tag=='CLCTOTAL':
            if len(p)!=9 or p[1]!='1' or self.pending:raise ValueError('Invalid CABAC stream summary')
            self.stream=counts(p[2:]);return
        if len(p)!=10 or self.current is None:raise ValueError('CABAC requires CLPIC markers')
        poc,addr=map(int,p[1:3]); pic=self.pics[self.current]; v=counts(p[3:])
        if pic['poc']!=poc:raise ValueError('CABAC picture POC mismatch')
        if tag=='CLCAB':
            if addr<0 or str(addr) in pic['ctus']:raise ValueError('Duplicate or invalid CABAC CTU')
            pic['ctus'][str(addr)]=v; self.pending.append(addr)
        else:
            if addr!=-1 or not self.pending:raise ValueError('Empty or invalid CABAC slice summary')
            assigned=add([pic['ctus'][str(a)] for a in self.pending]); extra=subtract(v,assigned)
            pic['segments'].append(dict(index=len(pic['segments']),ctu_addresses=self.pending,counts=v,outside_ctu=extra));self.pending=[]
    def finish(self,frames,blocks):
        if not self.active:return None # old HM supported
        if self.stream is None or self.pending:raise ValueError('Incomplete CABAC trace (missing total)')
        order=sorted(enumerate(frames),key=lambda v:v[1]['decode_index'])
        if len(order)!=len(self.pics):raise ValueError('CABAC picture count mismatch')
        out={}
        for j,(i,f) in enumerate(order):
            pic=self.pics[j]; ids={str(r['ctu']) for r in blocks[str(i)]}
            if pic['poc']!=f['poc'] or ids!=set(pic['ctus']) or not pic['segments']:raise ValueError('CABAC CTU coverage or picture mismatch')
            # Cross-check segment starts against mapped header addresses when available.
            starts=[s['ctu_address'] for s in f.get('slices',[])]; actual=[s['ctu_addresses'][0] for s in pic['segments']]
            if starts and starts!=actual:raise ValueError('CABAC slice segment mapping mismatch')
            pic['counts']=add([s['counts'] for s in pic['segments']]);pic['outside_ctu']=add([s['outside_ctu'] for s in pic['segments']]);out[str(i)]=pic
        outside=subtract(self.stream,add([p['counts'] for p in out.values()]))
        return dict(version=1,frames=out,stream_counts=self.stream,outside_slice=outside)

def ctu_overlay(pic,rows):
    if not pic:return []
    out=[];seen=set()
    for r in rows:
        addr=r['ctu']; v=pic['ctus'].get(str(addr))
        if v is None or addr in seen:continue
        seen.add(addr);out.append(dict(ctu=addr,x=r['ctu_x'],y=r['ctu_y'],w=r['ctu_w'],h=r['ctu_h'],**v,total_bins=total(v)))
    return out

def export_csv(path,data,frames):
    with open(path,'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['display_index','decode_index','sequence_id','poc','slice_segment','ctu_rs',*FIELDS,'total_bins'])
        for i,p in sorted(data['frames'].items(),key=lambda kv:int(kv[0])):
            frame=frames[int(i)]
            for seg in p['segments']:
                for addr in seg['ctu_addresses']:
                    v=p['ctus'][str(addr)];w.writerow([i,frame['decode_index'],frame.get('sequence_id'),p['poc'],seg['index'],addr,*[v[k] for k in FIELDS],total(v)])
