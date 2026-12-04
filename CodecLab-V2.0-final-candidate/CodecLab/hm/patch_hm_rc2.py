"""Optional picture boundary instrumentation for Beta-patched HM-16.18."""
import sys
from pathlib import Path

def patch(root):
    p=Path(root)/'source/Lib/TLibDecoder/TDecCu.cpp'; s=p.read_text(encoding='utf-8')
    marker='// CODECLAB_PICTURE_V1'
    if marker in s:return False
    anchor='  std::printf("CLCU,'
    if s.count(anchor)!=1 or '// CODECLAB_BETA_V1' not in s:raise ValueError('Expected Beta-patched HM')
    backup=p.with_suffix('.cpp.beta')
    if backup.exists():raise ValueError('Backup exists; inspect before patching')
    hook=r'''// CODECLAB_PICTURE_V1
  if (pCtu->getCtuRsAddr()==0 && uiAbsPartIdx==0) {
    static unsigned clPicture=0;
    std::printf("CLPIC,%u,%d\n",clPicture++,int(pCtu->getPic()->getPOC()));
  }
'''
    backup.write_bytes(p.read_bytes()); p.write_text(s.replace(anchor,hook+anchor),encoding='utf-8'); return True
if __name__=='__main__':print('RC2 picture patch applied' if patch(sys.argv[1]) else 'Already patched')
