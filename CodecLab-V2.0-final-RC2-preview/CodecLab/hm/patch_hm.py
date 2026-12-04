"""Instrument HM-16.18 leaf reconstruction. Run with HM checkout path."""
import sys
from pathlib import Path

def patch(root):
    p=Path(root)/'source/Lib/TLibDecoder/TDecCu.cpp'
    s=p.read_text(); marker='// CODECLAB_LEAF_V1'
    if marker in s: return False
    anchor='// Residual reconstruction'
    if s.count(anchor)!=1 or 'TDecCu::xDecompressCU' not in s: raise ValueError('Unsupported HM source; expected HM-16.18')
    hook=r'''// CODECLAB_LEAF_V1
  const UInt clX = pCtu->getCUPelX() + g_auiRasterToPelX[g_auiZscanToRaster[uiAbsPartIdx]];
  const UInt clY = pCtu->getCUPelY() + g_auiRasterToPelY[g_auiZscanToRaster[uiAbsPartIdx]];
  std::printf("CLCU,%d,%u,%u,%u,%u,%u,%u,%u,%u,%u,%d,%s,%d,%d\n",
    int(pCtu->getPic()->getPOC()), unsigned(pCtu->getCtuRsAddr()),
    unsigned(pCtu->getCUPelX()), unsigned(pCtu->getCUPelY()),
    unsigned(sps.getMaxCUWidth()), unsigned(sps.getMaxCUHeight()),
    unsigned(clX), unsigned(clY), unsigned(pCtu->getWidth(uiAbsPartIdx)),
    unsigned(pCtu->getHeight(uiAbsPartIdx)), int(pCtu->getQP(uiAbsPartIdx)),
    pCtu->getPredictionMode(uiAbsPartIdx)==MODE_INTRA ? "INTRA" : "INTER",
    int(pCtu->getSkipFlag(uiAbsPartIdx)), int(uiDepth));
  '''
    p.with_suffix('.cpp.original').write_text(s)
    p.write_text('#include <cstdio>\n'+s.replace(anchor,hook+anchor))
    return True
if __name__=='__main__':
    print('Patched' if patch(sys.argv[1]) else 'Already patched')
