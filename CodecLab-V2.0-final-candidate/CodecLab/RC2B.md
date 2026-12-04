# CodecLab 2.0-final RC2b — candidate, not complete stable release

Based on RC2 Preview. Existing Beta HM decoder remains supported for unique POC streams. No new dependencies.

## Windows
Copy ffmpeg.exe, ffprobe.exe and your existing TAppDecoder.exe into tools/. Run `python main.py`. Run `python -m unittest discover -s tests -v` with FFmpeg/libx265 installed. Build portable EXE with existing `build_exe.bat`.

## New
- Intra Arrow overlay shows direction toward reference samples using HEVC angular table, with Planar/DC labels; not a motion vector.
- Raw pixel inspector uses a 128 MiB LRU raw decoded frame cache, cleared on opening a bitstream/session. Do not modify the source file while it is open. Oversized frames are not cached.
- Bitstream and Syntax/Hex docks can be moved, floated, closed and restored from View menu.
- Optional experimental IDR-delimited multi-sequence mapping. Each picture in a patched decoder emits CLPIC,index,poc before the first CU of raster CTU 0. The Python parser validates marker count, contiguous indices, POC and decode order, maps to FFmpeg display order, and refuses mismatches. Only IDR-delimited sequences with complete mapping are supported; CRA/BLA, arbitrary random access, dropped output pictures, multilayer and repeated POC within a sequence are not supported. A unique POC stream still works with old HM.

## Optional HM picture patch (Windows)
Close Visual Studio. Back up the working Beta executable. From project root run `python .\hm\patch_hm_rc2.py C:\HEVC\HM`. It requires existing Beta patch, creates TDecCu.cpp.beta, is idempotent, and does not change decoding state. Rebuild TAppDecoder Release x64 in existing VS solution. Copy rebuilt executable into tools/. Run `tools\TAppDecoder.exe -b input.265 > hm_trace.log` and check `Select-String hm_trace.log -Pattern '^CLPIC,'`. One marker per decoded picture expected. If compilation or mapping fails, restore original Beta executable; for source rollback copy TDecCu.cpp.beta over TDecCu.cpp. The new C++ hook is NOT compiled or tested with real HM in this environment.

## Validation
21 Python tests passed, including 16 existing regression tests, real concatenated x265 IDR sequences with B frames, cache, angular vectors, synthetic marker mapping and patch backup. No PySide6 installed here, so Windows GUI and EXE build not tested. Real HM marker output not tested.

## Deferred
Chroma TU/CBF/transform skip (needs component-aware HM traversal, including minimum-size chroma and zero-CBF branches), full random access handling, progress percentage, block spatial index, memory optimization beyond raw cache, persisted dock layout. Existing session format retained. This is not RC2 Complete or Stable Release.
