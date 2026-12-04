"""Extend the existing Alpha1 hook in HM-16.18; no changes to decoding state."""
import sys
from pathlib import Path
HOOK=r'''// CODECLAB_BETA_V1
  {
    const UInt base=uiAbsPartIdx, cw=pCtu->getWidth(base), ch=pCtu->getHeight(base);
    const UInt count=pCtu->getTotalNumPart() >> (2*uiDepth);
    const bool intra=pCtu->getPredictionMode(base)==MODE_INTRA;
    const bool pcm=pCtu->getIPCMFlag(base);
    const PartSize shape=pCtu->getPartitionSize(base);
    const int poc=pCtu->getPic()->getPOC();
    const unsigned ctu=pCtu->getCtuRsAddr();
    if (!pcm) {
      unsigned px[4]={0,0,0,0}, py[4]={0,0,0,0}, pw[4]={cw,cw,cw,cw}, ph[4]={ch,ch,ch,ch}, n=1;
      switch(shape) {
      case SIZE_2Nx2N: break;
      case SIZE_2NxN: n=2; ph[0]=ph[1]=ch/2; py[1]=ch/2; break;
      case SIZE_Nx2N: n=2; pw[0]=pw[1]=cw/2; px[1]=cw/2; break;
      case SIZE_NxN: n=4; for(unsigned j=0;j<4;++j){pw[j]=cw/2;ph[j]=ch/2;px[j]=(j%2)*cw/2;py[j]=(j/2)*ch/2;} break;
      case SIZE_2NxnU: n=2; ph[0]=ch/4; ph[1]=ch-ph[0]; py[1]=ph[0]; break;
      case SIZE_2NxnD: n=2; ph[1]=ch/4; ph[0]=ch-ph[1]; py[1]=ph[0]; break;
      case SIZE_nLx2N: n=2; pw[0]=cw/4; pw[1]=cw-pw[0]; px[1]=pw[0]; break;
      case SIZE_nRx2N: n=2; pw[1]=cw/4; pw[0]=cw-pw[1]; px[1]=pw[0]; break;
      default: n=0; break;
      }
      for(unsigned j=0;j<n;++j) {
        UInt a=base;
        for(;a<base+count;++a) {
          if(pCtu->getCUPelX()+g_auiRasterToPelX[g_auiZscanToRaster[a]]==clX+px[j] &&
             pCtu->getCUPelY()+g_auiRasterToPelY[g_auiZscanToRaster[a]]==clY+py[j]) break;
        }
        if(a==base+count) continue;
        int dir=intra?0:pCtu->getInterDir(a), merge=intra?-1:int(pCtu->getMergeFlag(a));
        int mergeidx=merge==1?int(pCtu->getMergeIndex(a)):-1;
        int lum=intra?int(pCtu->getIntraDir(CHANNEL_TYPE_LUMA,a)):-1;
        int ref[2]={-1,-1}, mx[2]={0,0}, my[2]={0,0}, mvp[2]={-1,-1}, rpoc[2]={0,0};
        for(int l=0;l<2;++l) if(dir & (1<<l)) {
          RefPicList list=RefPicList(l);
          ref[l]=pCtu->getCUMvField(list)->getRefIdx(a);
          if(ref[l]>=0 && ref[l]<pCtu->getSlice()->getNumRefIdx(list)) {
            const TComMv &mv=pCtu->getCUMvField(list)->getMv(a);
            mx[l]=mv.getHor(); my[l]=mv.getVer();
            rpoc[l]=pCtu->getSlice()->getRefPOC(list,ref[l]);
            if(!merge) mvp[l]=pCtu->getMVPIdx(list,a);
          } else ref[l]=-1;
        }
        std::printf("CLPU,%d,%u,%u,%u,%u,%u,%u,%u,%u,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
          poc,ctu,unsigned(clX),unsigned(clY),j,unsigned(clX+px[j]),unsigned(clY+py[j]),pw[j],ph[j],int(shape),dir,merge,mergeidx,lum,ref[0],mx[0],my[0],mvp[0],ref[1],mx[1],my[1],mvp[1],rpoc[0],rpoc[1]);
      }
      // Luma leaf transform geometry from decoded transform-depth map.
      // Skip and inter root-CBF=0 have no residual transform tree to report.
      if(!pCtu->getSkipFlag(base) && (intra || pCtu->getQtRootCbf(base))) {
        for(UInt a=base;a<base+count;) {
          UInt d=pCtu->getTransformIdx(a);
          if(d>uiDepth+8 || 2*d>=32) break;
          UInt step=count >> (2*d);
          if(!step || a+step>base+count) break;
          UInt x=pCtu->getCUPelX()+g_auiRasterToPelX[g_auiZscanToRaster[a]];
          UInt y=pCtu->getCUPelY()+g_auiRasterToPelY[g_auiZscanToRaster[a]];
          int cbf=pCtu->getCbf(a,COMPONENT_Y,d);
          int ts=cbf?int(pCtu->getTransformSkip(a,COMPONENT_Y)):-1;
          std::printf("CLTU,%d,%u,%u,%u,%u,%u,%u,%u,%u,%d,%d\n",poc,ctu,unsigned(clX),unsigned(clY),unsigned(x),unsigned(y),unsigned(cw>>d),unsigned(ch>>d),unsigned(d),cbf,ts);
          a+=step;
        }
      }
    }
  }
  '''
def patch(root):
    p=Path(root)/'source/Lib/TLibDecoder/TDecCu.cpp'
    s=p.read_text(encoding='utf-8')
    if '// CODECLAB_BETA_V1' in s:return False
    anchor='// Residual reconstruction'
    if '// CODECLAB_LEAF_V1' not in s or s.count(anchor)!=1:raise ValueError('Expected Alpha1-patched HM-16.18; run patch_hm.py first')
    backup=p.with_suffix('.cpp.alpha1')
    if backup.exists():raise ValueError('Backup already exists; inspect before patching')
    backup.write_bytes(p.read_bytes()); p.write_text(s.replace(anchor,HOOK+anchor),encoding='utf-8');return True
if __name__=='__main__': print('Beta patched' if patch(sys.argv[1]) else 'Already beta patched')
