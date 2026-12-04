"""Conservative IDR-delimited picture identity, not general random access."""
def identities(frames,nals):
    ordered=sorted((f for f in frames if isinstance(f.get('decode_index'),int)),key=lambda f:f['decode_index'])
    if len(ordered)!=len(frames) or len({f['decode_index'] for f in ordered})!=len(frames):return False
    seq=-1; seen=set()
    for f in ordered:
        n=f.get('first_slice_nal')
        if not isinstance(n,int) or not 0<=n<len(nals):return False
        t=nals[n]['type']
        if t in (19,20):seq+=1; seen=set()
        if seq<0 or t in (16,17,18,21,22,23) or f.get('poc') is None or f['poc'] in seen:return False
        seen.add(f['poc']); f['sequence_id']=seq
    return True

def map_marked(pictures,frames):
    if any(not isinstance(f.get('decode_index'),int) for f in frames):raise ValueError('Missing decode index')
    order=sorted(enumerate(frames),key=lambda v:v[1]['decode_index'])
    if len({f['decode_index'] for _,f in order})!=len(order) or len(order)!=len(pictures):raise ValueError('Picture count or decode index mismatch')
    if set(pictures)!=set(range(len(order))):raise ValueError('Non-contiguous HM picture identity')
    out={}
    for j,(i,f) in enumerate(order):
        rows=pictures[j]
        if not rows or any(r['poc']!=f.get('poc') for r in rows):raise ValueError('HM picture order/POC mismatch')
        out[str(i)]=rows
    return out
