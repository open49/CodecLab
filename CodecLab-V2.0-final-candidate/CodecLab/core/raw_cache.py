from collections import OrderedDict
from threading import RLock

class RawCache:
    def __init__(self,limit=128*1024*1024):
        self.limit=limit; self.size=0; self.items=OrderedDict(); self.lock=RLock()
    def clear(self):
        with self.lock:self.items.clear(); self.size=0
    def get(self,key,loader):
        with self.lock:
            if key in self.items:
                self.items.move_to_end(key); return self.items[key]
            data=loader()
            if len(data)<=self.limit:
                while self.items and self.size+len(data)>self.limit:
                    _,old=self.items.popitem(last=False); self.size-=len(old)
                self.items[key]=data; self.size+=len(data)
            return data
