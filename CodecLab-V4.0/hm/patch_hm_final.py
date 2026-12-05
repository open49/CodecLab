"""Add read-only 4:2:0 component traversal to RC2-patched HM-16.18."""
import sys
from pathlib import Path
MARK='// CODECLAB_CHROMA_V1'
HELPER=r'''// CODECLAB_CHROMA_V1
// Traverse actual HM component rectangles; only 4:2:0 is enabled.
static void clTraceChroma(TComTU &tu, ComponentID comp, unsigned x, unsigned y, bool intra)
{
  if (!intra && !tu.ProcessComponentSection(comp)) return;
  TComDataCU *cu=tu.getCU();
  const UInt d=tu.GetTransformDepthRel();
  const UInt a=tu.GetAbsPartIdxTU();
  if (d>4 || d>cu->getTransformIdx(a)) { std::printf("CLERR,chroma transform depth mismatch\n"); return; }
  if (d!=cu->getTransformIdx(a)) {
    TComTURecurse child(tu, false);
    do { clTraceChroma(child, comp, x, y, intra); } while(child.nextSection(tu));
    return;
  }
  if (!tu.ProcessComponentSection(comp)) return;
  const TComRectangle &r=tu.getRect(comp);
  const int cbf=cu->getCbf(a,comp,d);
  const int ts=(cbf && !cu->getCUTransquantBypass(a)) ? int(cu->getTransformSkip(a,comp)) : -1;
  const int mode=intra ? int(cu->getIntraDir(CHANNEL_TYPE_CHROMA,a)) : -1;
  std::printf("CLTUC,%d,%u,%u,%u,%d,%u,%u,%u,%u,%u,%d,%d,%d\n",
    int(cu->getPic()->getPOC()),unsigned(cu->getCtuRsAddr()),x,y,int(comp),
    unsigned(x/2+r.x0),unsigned(y/2+r.y0),unsigned(r.width),unsigned(r.height),unsigned(d),cbf,ts,mode);
}

'''
HOOK=r'''
  // Work with the same copied leaf CU and TU roots as reconstruction.
  {
    TComDataCU *clCu=m_ppcCU[uiDepth];
    const bool clIntra=clCu->getPredictionMode(0)==MODE_INTRA;
    if(clCu->getPic()->getChromaFormat()==CHROMA_420 && !clCu->getIPCMFlag(0) &&
       !clCu->getSkipFlag(0) && (clIntra || clCu->getQtRootCbf(0))) {
      if(clIntra) {
        TComTURecurse clRoot(clCu,0);
        // 4:2:0 chroma NxN intra uses one chroma PU (HM reconstruction root).
        TComTURecurse clPU(clRoot,false,TComTU::DONT_SPLIT);
        do {
          clTraceChroma(clPU,COMPONENT_Cb,clX,clY,true);
          clTraceChroma(clPU,COMPONENT_Cr,clX,clY,true);
        } while(clPU.nextSection(clRoot));
      } else {
        TComTURecurse clRoot(clCu,0,uiDepth);
        clTraceChroma(clRoot,COMPONENT_Cb,clX,clY,false);
        clTraceChroma(clRoot,COMPONENT_Cr,clX,clY,false);
      }
    }
  }
'''
def patch(root):
    p=Path(root)/'source/Lib/TLibDecoder/TDecCu.cpp'
    s=p.read_text(encoding='utf-8')
    if MARK in s:return False
    if not all(m in s for m in ('CODECLAB_LEAF_V1','CODECLAB_BETA_V1','CODECLAB_PICTURE_V1')):raise ValueError('Expected RC2b-patched HM-16.18')
    import re
    anchor=re.compile(r'm_ppcCU\[uiDepth\]->copySubCU\(\s*pCtu\s*,\s*uiAbsPartIdx\s*\)\s*;')
    if len(anchor.findall(s))!=1:raise ValueError('Unexpected copySubCU anchor; source unchanged')
    # Insert helper before the xDecompressCU definition, not between return type and name.
    start=re.search(r'(?m)^\s*Void\s+TDecCu::xDecompressCU\s*\(',s)
    if not start:raise ValueError('Cannot locate xDecompressCU; source unchanged')
    new=anchor.sub(lambda m:m.group(0)+HOOK,s)
    new=new[:start.start()]+'\n'+HELPER+new[start.start():]
    backup=p.with_suffix('.cpp.rc2b')
    if backup.exists():raise ValueError('Backup already exists; inspect before patching')
    backup.write_bytes(p.read_bytes()); p.write_text(new,encoding='utf-8'); return True
if __name__=='__main__':print('Final chroma patch applied' if patch(sys.argv[1]) else 'Already patched')
