from collections import Counter
from core.block_statistics import statistics

def advanced_statistics(rows):
    result=statistics(rows)
    for kind in ('pu','tu'):
        children=[b for r in rows for b in r.get(kind,[])]
        result[kind.upper()+' size histogram']=dict(Counter(f"{b['w']}x{b['h']}" for b in children))
    return result

def reference_indices(frames,index,ref_poc):
    if ref_poc is None:return []
    # Unique POC only; refuse ambiguous references rather than guessing.
    seq=frames[index].get('sequence_id')
    return [i for i,f in enumerate(frames) if f.get('poc')==ref_poc and i!=index and (seq is None or f.get('sequence_id')==seq)]
