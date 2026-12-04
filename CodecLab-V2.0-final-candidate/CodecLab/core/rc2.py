"""Header-derived CTU topology and native decoded sample inspection."""
import math,re
from core.engine import run
from core.block_statistics import geometry

def active_sets(result,index):
    target=result['frames'][index].get('first_slice_nal')
    if target is None: raise ValueError('Missing mapped first slice')
    sps={}; pps={}
    for i,n in enumerate(result['nals'][:target+1]):
        if n.get('layer',0): continue
        if 'header_index' not in n:
            if n['type'] in (33,34) or i==target: raise ValueError('Unmapped parameter set or slice')
            continue
        v={f['name']:f['value'] for f in result['headers'][n['header_index']]['fields']}
        if n['type']==33:sps[v['sps_seq_parameter_set_id']]=v
        if n['type']==34:pps[v['pps_pic_parameter_set_id']]=v
        if i==target:
            pp=pps[v['slice_pic_parameter_set_id']]; return sps[pp['pps_seq_parameter_set_id']],pp
    raise ValueError('Missing active parameter sets')

def axis(n,count,uniform,pp,prefix):
    if not 1<=count<=n:raise ValueError('Invalid tile count')
    if uniform:return [i*n//count for i in range(count+1)]
    edges=[0]
    for i in range(count-1):edges.append(edges[-1]+pp[f'{prefix}[{i}]']+1)
    if edges[-1]>=n:raise ValueError('Invalid explicit tile size')
    return edges+[n]

def topology(result,index):
    sp,pp=active_sets(result,index)
    c=1<<(3+sp['log2_min_luma_coding_block_size_minus3']+sp['log2_diff_max_min_luma_coding_block_size'])
    w,h=sp['pic_width_in_luma_samples'],sp['pic_height_in_luma_samples']; nx,ny=math.ceil(w/c),math.ceil(h/c)
    tiles=pp.get('tiles_enabled_flag',0); uniform=pp.get('uniform_spacing_flag',1)
    xs=axis(nx,pp.get('num_tile_columns_minus1',0)+1 if tiles else 1,uniform,pp,'column_width_minus1'); ys=axis(ny,pp.get('num_tile_rows_minus1',0)+1 if tiles else 1,uniform,pp,'row_height_minus1')
    rows=[]
    for ty,(y0,y1) in enumerate(zip(ys,ys[1:])):
        for tx,(x0,x1) in enumerate(zip(xs,xs[1:])):
            for y in range(y0,y1):
                for x in range(x0,x1):rows.append(dict(ctu=y*nx+x,x=x*c,y=y*c,w=min(c,w-x*c),h=min(c,h-y*c),tile=ty*(len(xs)-1)+tx,tile_x=tx,tile_y=ty,wpp_row=y-y0 if pp.get('entropy_coding_sync_enabled_flag',0) else None))
    order={r['ctu']:i for i,r in enumerate(rows)}; slices=result['frames'][index].get('slices',[])
    expected=[n for n in result['frames'][index].get('nal_indices',[]) if result['nals'][n]['type']<32 and result['nals'][n].get('layer',0)==0]
    if expected and expected!=[s['nal_index'] for s in slices]:raise ValueError('Incomplete slice header mapping')
    starts=[order[s['ctu_address']] for s in slices]
    if not starts or starts[0]!=0 or any(a>=b for a,b in zip(starts,starts[1:])):raise ValueError('Incomplete or invalid slice segment mapping')
    for i,(a,b) in enumerate(zip(starts,starts[1:]+[len(rows)])):
        for r in rows[a:b]:r.update(segment=i,dependent=slices[i].get('dependent',0),nal_index=slices[i]['nal_index'])
    return rows

def sample_layout(fmt,w,h):
    m=re.fullmatch(r'yuv(420|422|444)p(?:(10|12)le)?',fmt)
    if not m:raise ValueError('Native sample inspector supports planar YUV420/422/444 8/10/12-bit LE only')
    sx,sy={'420':(2,2),'422':(2,1),'444':(1,1)}[m[1]]; depth=int(m[2] or 8)
    return sx,sy,depth,(w+sx-1)//sx,(h+sy-1)//sy

def read_samples(data,fmt,w,h,x,y):
    sx,sy,depth,cw,ch=sample_layout(fmt,w,h); b=1 if depth==8 else 2
    if not (0<=x<w and 0<=y<h) or len(data)!=(w*h+2*cw*ch)*b:raise ValueError('Invalid coordinate or decoded raw size')
    off=(y//sy)*cw+x//sx
    def read(i):return int.from_bytes(data[i*b:(i+1)*b],'little')
    return dict(x=x,y=y,chroma_x=x//sx,chroma_y=y//sy,bit_depth=depth,Y=read(y*w+x),Cb=read(w*h+off),Cr=read(w*h+cw*ch+off))

def pixel(result,index,x,y,cache=None):
    f=result['frames'][index]; fmt=f.get('pix_fmt'); w=int(f['width']); h=int(f['height']); sample_layout(fmt,w,h)
    def loader():return run('ffmpeg',['-v','error','-i',result['path'],'-map','0:v:0','-vf',f'select=eq(n\\,{index})','-frames:v','1','-pix_fmt',fmt,'-f','rawvideo','-']).stdout
    key=(result["path"],result.get("source_sha256"),index,fmt,w,h)
    data=loader() if cache is None else cache.get(key,loader)
    return read_samples(data,fmt,w,h,x,y)
