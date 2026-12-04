"""HEVC angular reference direction in image coordinates (toward reference)."""
import math
ANGLES=(0,2,5,9,13,17,21,26,32)
def intra_vector(mode):
    if not isinstance(mode,int) or not 2<=mode<=34:return None
    vertical=mode>=18
    delta=mode-26 if vertical else 10-mode
    angle=ANGLES[abs(delta)]*(1 if delta>=0 else -1)/32
    x,y=(angle,-1) if vertical else (-1,angle)
    length=math.hypot(x,y)
    return x/length,y/length
