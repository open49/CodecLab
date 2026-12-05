"""Parse actual 4:2:0 HM component geometry; use luma coordinates for overlay."""
KEYS='poc ctu cu_x cu_y component sample_x sample_y sample_w sample_h transform_depth cbf transform_skip intra_chroma_hm'.split()
def parse_chroma(parts,parent):
    if len(parts)!=len(KEYS) or parent is None:raise ValueError('Malformed CLTUC record')
    r=dict(zip(KEYS,map(int,parts)))
    if (r['poc'],r['ctu'],r['cu_x'],r['cu_y'])!=(parent['poc'],parent['ctu'],parent['x'],parent['y']):raise ValueError('Chroma parent mismatch')
    if r['component'] not in (1,2) or r['cbf'] not in (0,1) or r['transform_skip'] not in (-1,0,1) or (not r['cbf'] and r['transform_skip']!=-1):raise ValueError('Invalid chroma flags')
    if r['sample_w']!=r['sample_h'] or r['sample_w'] not in (4,8,16,32) or not 0<=r['transform_depth']<=4:raise ValueError('Invalid chroma TU size/depth')
    r['component']={1:'Cb',2:'Cr'}[r['component']]
    for a in ('x','y','w','h'):r[a]=2*r['sample_'+a]
    if not(parent['x']<=r['x'] and parent['y']<=r['y'] and r['x']+r['w']<=parent['x']+parent['w'] and r['y']+r['h']<=parent['y']+parent['h']):raise ValueError('Chroma geometry outside CU')
    for k in ('transform_skip','intra_chroma_hm'):
        if r[k]<0:r[k]=None
    children=parent.setdefault('chroma_tu',[])
    if any(b['component']==r['component'] and b['x']<r['x']+r['w'] and r['x']<b['x']+b['w'] and b['y']<r['y']+r['h'] and r['y']<b['y']+b['h'] for b in children):raise ValueError('Overlapping chroma TU')
    children.append(r)
    return r
