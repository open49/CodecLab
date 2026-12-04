# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
root=Path(SPECPATH)
binaries=[(str(root/'tools'/f'{name}.exe'),'tools') for name in ('ffmpeg','ffprobe','TAppDecoder')]
a=Analysis([str(root/'main.py')],pathex=[str(root)],binaries=binaries,datas=[],hiddenimports=[],hookspath=[],runtime_hooks=[],excludes=[],noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='CodecLab',debug=False,strip=False,upx=False,console=False)
