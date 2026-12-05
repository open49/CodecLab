"""Read-only CABAC counters for HM-16.18; no changes to arithmetic state."""
import argparse
import re
from pathlib import Path

MARK = '// CODECLAB_CABAC_V1'
FIELDS = ('regular','bypass','termination','aligned_bypass','pcm_bits','mps','lps')
BIN_DECL = r'''
// CODECLAB_CABAC_V1
#include <cstdio>
// Process-global counters: HM reference decoder is serial. Never copied with CABAC state.
unsigned long long clCabacCounts[7] = {0,0,0,0,0,0,0};
struct ClCabacTotalReporter {
  ~ClCabacTotalReporter() {
    std::printf("CLCTOTAL,1,%llu,%llu,%llu,%llu,%llu,%llu,%llu\n",
      clCabacCounts[0],clCabacCounts[1],clCabacCounts[2],clCabacCounts[3],
      clCabacCounts[4],clCabacCounts[5],clCabacCounts[6]);
  }
};
static ClCabacTotalReporter clCabacTotalReporter;
'''
SLICE_DECL = r'''
// CODECLAB_CABAC_V1
#include <cstdio>
extern unsigned long long clCabacCounts[7];
struct ClCabacSnapshot {
  unsigned long long base[7];
  ClCabacSnapshot() { for (int i=0;i<7;++i) base[i]=clCabacCounts[i]; }
  void report(const char *tag, int poc, int addr) const {
    std::printf("%s,%d,%d,%llu,%llu,%llu,%llu,%llu,%llu,%llu\n",tag,poc,addr,
      clCabacCounts[0]-base[0],clCabacCounts[1]-base[1],clCabacCounts[2]-base[2],
      clCabacCounts[3]-base[3],clCabacCounts[4]-base[4],clCabacCounts[5]-base[5],clCabacCounts[6]-base[6]);
  }
};
struct ClCabacSliceGuard {
  TComPic *pic;
  ClCabacSnapshot start;
  ClCabacSliceGuard(TComPic *p):pic(p) {}
  ~ClCabacSliceGuard() { start.report("CLCSL",int(pic->getPOC()),-1); }
};
'''

def once(s,pattern,replacement):
    out,n=re.subn(pattern,replacement,s,flags=re.M)
    if n!=1: raise ValueError(f'Expected one HM-16.18 anchor, got {n}: {pattern}')
    return out

def entry(s,cls,name,code):
    # HM uses two alternative signatures separated by #else/#endif for debug statistics.
    pattern=rf'({cls}::{name}\s*\([^\n]*\)\s*\n(?:[ \t]*#else[^\n]*\n[^\n]*{cls}::{name}\s*\([^\n]*\)\s*\n[ \t]*#endif[^\n]*\n)?[ \t]*\{{)'
    return once(s,pattern,lambda m:m[0]+'\n  '+code)

def bin_patch(s):
    s=once(s,r'(^[ \t]*#include\s+"TDecBinCoderCABAC\.h"[^\n]*$)',lambda m:m[0]+'\n'+BIN_DECL)
    for name,code in [('decodeBin','++clCabacCounts[0];'),('decodeBinEP','if (m_uiRange != 256) ++clCabacCounts[1];'),('decodeBinsEP','if (m_uiRange != 256) clCabacCounts[1] += numBins;'),('decodeAlignedBinsEP','clCabacCounts[1] += numBins; clCabacCounts[3] += numBins;'),('decodeBinTrm','++clCabacCounts[2];'),('xReadPCMCode','clCabacCounts[4] += uiLength;')]:
        s=entry(s,'TDecBinCABAC',name,code)
    for name,index in [('updateMPS',5),('updateLPS',6)]:
        s=once(s,rf'(rcCtxModel\.{name}\s*\(\s*\)\s*;)',lambda m:m[0]+f' ++clCabacCounts[{index}];')
    return s

def slice_patch(s):
    # Insert declarations after includes, immediately before the function definition (TComPic complete).
    s=once(s,r'(^[ \t]*Void\s+TDecSlice::decompressSlice\s*\()',lambda m:SLICE_DECL+'\n'+m[0])
    s=entry(s,'TDecSlice','decompressSlice','ClCabacSliceGuard clCabacSlice(pcPic);')
    s=once(s,r'(^[ \t]*if\s*\(\s*pcSlice->getSPS\(\)->getUseSAO\(\)\s*\))',lambda m:'    ClCabacSnapshot clCabacCtu;\n'+m[0])
    # Snapshot ends after CTU syntax and reconstruction, but before substream termination.
    # CLPIC is printed during reconstruction so CLCAB must follow it.
    s=once(s,r'(m_pcCuDecoder->decompressCtu\s*\(\s*pCtu\s*\)\s*;)',lambda m:m[0]+'\n    clCabacCtu.report("CLCAB",int(pcPic->getPOC()),int(pCtu->getCtuRsAddr()));')
    return s

def patch(root):
    base=Path(root)/'source/Lib/TLibDecoder'
    if 'CODECLAB_CHROMA_V1' not in (base/'TDecCu.cpp').read_text(encoding='utf-8'):
        raise ValueError('Expected V2.0-final patched HM; apply earlier patches first')
    paths=[base/'TDecBinCoderCABAC.cpp',base/'TDecSlice.cpp']
    originals=[p.read_bytes() for p in paths]; texts=[v.decode('utf-8-sig') for v in originals]
    marked=[MARK in s for s in texts]
    if all(marked):return False
    if any(marked):raise ValueError('Partial CABAC patch detected; restore both files')
    backups=[p.with_suffix('.cpp.v20') for p in paths]
    if any(p.exists() for p in backups):raise ValueError('Backup exists; inspect before patching')
    # Validate ALL anchors before writing ANY files.
    outputs=[bin_patch(texts[0].replace('\r\n','\n')),slice_patch(texts[1].replace('\r\n','\n'))]
    for p,v in zip(backups,originals):p.write_bytes(v)
    try:
        for p,v in zip(paths,outputs):p.write_text(v,encoding='utf-8')
    except OSError:
        for p,v in zip(paths,originals):p.write_bytes(v)
        raise
    return True

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('hm_root'); args=a.parse_args()
    print('CABAC patch applied' if patch(args.hm_root) else 'Already patched')
