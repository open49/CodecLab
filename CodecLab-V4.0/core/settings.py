"""Validate portable UI preference values before applying them."""
MODES=('None','CTU','CU','QP','Pred','Skip','PU','TU','MV L0','MV L1','Intra','Intra Arrow','Slice','Tile','WPP','TU Cb','TU Cr','CABAC Total','CABAC Regular','CABAC Bypass','CABAC Termination','Decoder Blocks','Decoder Quantizer','Decoder Motion')
CAPACITIES=(64,128,256,512,1024)
DEFAULTS=dict(theme='System',rgb_cache_mib=128,raw_cache_mib=128,default_overlay='CU',restore_layout=True,remember_recent=True,auto_analysis=False)
def normalized(values):
    out=dict(DEFAULTS)
    for key in ('theme','default_overlay'):
        if values.get(key) in (('Dark','Light','System') if key=='theme' else MODES):out[key]=values[key]
    for key in ('rgb_cache_mib','raw_cache_mib'):
        try:
            v=int(values.get(key,128))
            if v in CAPACITIES:out[key]=v
        except (ValueError,TypeError):pass
    for key in ('restore_layout','remember_recent','auto_analysis'):
        v=values.get(key)
        if isinstance(v,bool):out[key]=v
        elif isinstance(v,str) and v.lower() in ('true','false'):out[key]=v.lower()=='true'
    return out
