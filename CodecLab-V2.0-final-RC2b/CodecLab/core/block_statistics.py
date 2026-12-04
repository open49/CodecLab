from collections import Counter

def geometry(result, index):
    """Resolve active SPS by decoding-order header history, not display order."""
    f=result['frames'][index]; target=f.get('first_slice_nal')
    if target is None: raise ValueError('Missing first slice mapping')
    sps={}; pps={}
    for n in result['nals'][:target+1]:
        if 'header_index' not in n or n.get('layer',0)!=0: continue
        v={x['name']:x['value'] for x in result['headers'][n['header_index']]['fields']}
        if n['type']==33: sps[v['sps_seq_parameter_set_id']]=v
        elif n['type']==34: pps[v['pps_pic_parameter_set_id']]=v
        elif n is result['nals'][target]:
            sp=sps[pps[v['slice_pic_parameter_set_id']]['pps_seq_parameter_set_id']]
            chroma=sp['chroma_format_idc']; separate=sp.get('separate_colour_plane_flag',0)
            sx,sy=(1,1) if separate else {0:(1,1),1:(2,2),2:(2,1),3:(1,1)}[chroma]
            x=sp.get('conf_win_left_offset',0)*sx; y=sp.get('conf_win_top_offset',0)*sy
            w=sp['pic_width_in_luma_samples']-x-sp.get('conf_win_right_offset',0)*sx
            h=sp['pic_height_in_luma_samples']-y-sp.get('conf_win_bottom_offset',0)*sy
            return x,y,w,h
    raise ValueError('Active SPS unavailable')

def hit(rows,x,y):
    return next((r for r in rows if r['x']<=x<r['x']+r['w'] and r['y']<=y<r['y']+r['h']),None)

def statistics(rows):
    return {'CU count':len(rows),'CTU count':len({r['ctu'] for r in rows}), 'QP histogram':dict(sorted(Counter(r['qp'] for r in rows).items())), 'CU size histogram':dict(Counter(f"{r['w']}x{r['h']}" for r in rows)), 'Prediction':dict(Counter('SKIP' if r['skip'] else r['prediction'] for r in rows))}
