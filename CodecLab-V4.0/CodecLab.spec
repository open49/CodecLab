from pathlib import Path
import sys

root = Path(SPECPATH)
binaries = [(str(root / 'tools' / f'{name}.exe'), 'tools')
            for name in ('ffmpeg', 'ffprobe', 'TAppDecoder', 'CodecLabAv1')]
datas = [(str(root / 'docs' / '*.md'), 'docs'), (str(root / 'notices' / '*.*'), 'notices')]
a = Analysis([str(root / 'main.py')], pathex=[str(root)], binaries=binaries, datas=datas,
             hiddenimports=[], hookspath=[], runtime_hooks=[], excludes=[], noarchive=False)
# Qt links against the operating system's ICU. An unrelated ICU on PATH can
# have the same file name and versioned exports, which breaks QtCore loading.
system_icu = {'icu.dll', 'icuuc.dll', 'icuin.dll', 'icudt.dll'}
a.binaries = [
    (dst, str(Path(sys.base_prefix) / 'DLLs' / Path(dst).name), kind)
    if Path(dst).name.lower() in {'libssl-3-x64.dll', 'libcrypto-3-x64.dll'}
    and (Path(sys.base_prefix) / 'DLLs' / Path(dst).name).is_file()
    else (dst, src, kind)
    for dst, src, kind in a.binaries
    if Path(dst).name.lower() not in system_icu
    and not Path(dst).name.lower().startswith(('api-ms-win-', 'ext-ms-win-'))
]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='CodecLab',
          debug=False, strip=False, upx=False, console=False)
