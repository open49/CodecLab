"""Fixed-grid index preserving original hit ordering, including edge blocks."""
from core.block_statistics import hit
class SpatialIndex:
    def __init__(self,rows=(),cell=64):
        if cell<=0:raise ValueError('cell must be positive')
        self.cell=cell; self.buckets={}
        for r in rows:
            if r['w']<=0 or r['h']<=0:continue
            for y in range(r['y']//cell,(r['y']+r['h']-1)//cell+1):
                for x in range(r['x']//cell,(r['x']+r['w']-1)//cell+1):self.buckets.setdefault((x,y),[]).append(r)
    def hit(self,x,y):return hit(self.buckets.get((int(x//self.cell),int(y//self.cell)),()),x,y)
