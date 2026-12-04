# CodecLab V2.0-final RC1

Windows x64 release candidate based on the tested V2.0-beta ZIP. Existing HM instrumentation and trace protocol are unchanged. Copy your **Beta** TAppDecoder.exe to tools/; no rebuild needed. This is not yet a verified stable Windows release.

## Run
From PowerShell in this directory: `python -m pip install -r requirements.txt`, then `python main.py`. FFmpeg and FFprobe must be on PATH or in tools/. HM Deep Analysis uses tools/TAppDecoder.exe automatically; File > Select HM decoder overrides this.

## New features
- Color/Y/Cb/Cr selector: native planes decoded with FFmpeg; chroma displayed at luma dimensions using nearest-neighbor scaling. Display is not a raw sample inspector.
- File > Save session / Open session: JSON .codecproj with original bitstream SHA-256, analysis and frame/overlay settings. Bitstream remains separate. Relocate session permits selecting an identical moved source. Only open trusted sessions. Do not modify the source while analyzing.
- Stats: CU/PU/luma TU size distributions, QP and prediction count histograms (counts, not pixel-area-weighted). Missing TU data is not inferred.
- Reference: select an inter PU in PU/MV mode, choose L0/L1, view a uniquely mapped output reference picture with nominal quarter-pel reference rectangle. Not the interpolation filter footprint; unavailable references are not inferred.
- Cancel HM stops the decoder process while it is running; parsing and FFmpeg jobs are not cancellable. Completed prior HM results are retained.
- build_exe.bat: copy Beta decoder and static FFmpeg/FFprobe into tools/ (or PATH for FFmpeg/FFprobe), then double-click. Installs PyInstaller and requirements and builds dist/CodecLab.exe via CodecLab.spec. Windows runtime dependencies and distribution licenses must be verified separately. No binaries bundled in this source ZIP.

## Verification
`python -m unittest discover -s tests -v` passed 13 tests in Linux including real x265 8/10-bit streams, plane PNG dimensions, session relocation/hash rejection and prior Beta regression. Python compileall passed. PySide6 unavailable in build environment; Windows GUI, PyInstaller packaging and real HM trace not rerun here.

## Remaining release gates
Chroma TU/CBF/transform skip, true angular intra arrows, slice/tile overlays, POC reset/multi-sequence mapping, detailed progress and dockable redesign are deferred. Existing Beta limitations still apply. RC1 must pass Windows functional checks before promotion to stable. No new C++ patch is needed.
