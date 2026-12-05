# CodecLab 2.1-alpha1 — CABAC bin analysis

Baseline: V2.0-final candidate, validated by the user (30/30 Windows functional checks). This release adds CABAC workload instrumentation; it is not a full syntax trace or hardware cycle estimator.

## Windows setup
1. Keep a backup of V2.0, HM source and the working TAppDecoder.exe. Copy ffmpeg.exe and ffprobe.exe to the new tools folder (or use PATH), and keep the V2.0 decoder for fallback.
2. Close Visual Studio. From the new CodecLab root, run `python .\hm\patch_hm_cabac.py C:\HEVC\HM` (change the path if necessary). Requires the HM-16.18 tree patched through V2.0 Final. The script checks all anchors before modifying either file. It backs up TDecBinCoderCABAC.cpp and TDecSlice.cpp as `.cpp.v20`. If a patch fails, inspect the error; do not blindly replace source. To roll back, restore both backup files, rebuild and restore the old decoder.
3. Open your existing HM Visual Studio solution; keep Release x64 and your working toolset. Rebuild TAppDecoder and copy the freshly built exe into tools. Old decoder is still usable for V2.0 features; CABAC is unavailable with it.
4. In PowerShell, test `.\tools\TAppDecoder.exe -b "C:\HEVC\test.265" > hm_cabac.log`. `Select-String -Path hm_cabac.log -Pattern '^CL(CAB|CSL|CTOTAL),' | Select-Object -First 10` checks the trace. Check `Select-String -Path hm_cabac.log -Pattern '^CLCTOTAL,'` separately for the final total. Ensure the decoder exits with status 0.
5. `python main.py` → Open bitstream → HM Deep Analysis → Analysis → CABAC Inspector. Choose Stream or display frame; sort CTU or slice segment table by count. Select CABAC Total/Regular/Bypass/Termination overlay; Labels shows the count and click CTU shows all counters. The color scale is relative to the largest CTU count in the current frame/mode, not a fixed cross-frame scale. CSV exports CTU counts for the entire stream; JSON and .codecproj preserve all counters, including slice-level and stream-level overhead.
6. `python -m unittest discover -s tests -v` (libx265 required for the existing regression tests; C++ fixture requires g++, otherwise skipped). `build_exe.bat` packages the new decoder with the same Python/Qt/FFmpeg setup as V2.0. Windows executable not bundled.

## Counting definition
- Regular: one per decodeBin call; MPS and LPS are disjoint subsets and sum to regular.
- Bypass: one per logical EP bin, not per function call. Unaligned single/batched EP paths count at entry only when range != 256. Aligned dispatch counts only at decodeAlignedBinsEP; aligned_bypass is a subset of bypass, not an additional category.
- Termination: one per decodeBinTrm call (includes termination-coded flags such as PCM where applicable, not just end-of-slice). No byte alignment or CABAC initialization bits are counted as bins.
- PCM raw sample bits are counted separately by xReadPCMCode and excluded from total bins.
- CTU snapshot starts immediately before SAO parsing and ends after CTU syntax decoding/reconstruction; substream-ending termination outside that interval is accounted for at slice segment level, not forced onto a CTU.
- A slice guard captures total activity during decompressSlice; stream total is emitted on normal decoder exit. Differences between stream and slice totals remain outside_slice. Picture mapping uses existing CLPIC markers and decode order; CTU coverage and segment starts are cross-checked against available V2.0 mapping. Inconsistent, missing, duplicate or negative counters fail rather than showing partial results.
- Total bins = regular + bypass + termination. This is not compressed bit count, number of bytes, active cycles, or stall cycles. MPS/LPS split is aggregate only, not per context index/state.

## Trace v1 (CSV lines in stdout)
```
CLCAB,poc,ctu_rs,regular,bypass,termination,aligned_bypass,pcm_bits,mps,lps
CLCSL,poc,-1,regular,bypass,termination,aligned_bypass,pcm_bits,mps,lps
CLCTOTAL,1,regular,bypass,termination,aligned_bypass,pcm_bits,mps,lps
```
CLPIC already exists in V2.0. A CLCAB follows the reconstruction records for the CTU. CLCSL ends each slice segment. No CABAC record present means old decoder, not zero counts. The stream total is emitted using a static destructor; abnormal exit/truncated logs are rejected. Assumes the ordinary serial HM decoder, not a parallel decoder. Syntax-element-level bin attribution, individual context IDs, bin values, residual coefficients and filter data are not implemented. Existing V2.0 unsupported corner cases remain unsupported.

## Validation required on Windows
- Compare decoded YUV against backed-up V2.0 decoder using the same bitstream and output bit depth; compare SHA256 via Get-FileHash. Equality is necessary, not proof of trace correctness.
- Check per-CTU sum + outside_ctu = segment totals; segment totals + outside_slice = stream totals. Check regular = MPS + LPS; aligned bypass <= bypass. Check 8/10-bit, B frames, multiple slices, tiles/WPP, repeated IDR sequences; use streams with PCM / RExt alignment only if supported by the baseline. Verify old decoder/session compatibility and CSV/JSON/session/EXE.
- Python regression and C++ stand-in tests are included. Stand-ins test patch anchors and counter behavior, not actual HEVC entropy decoding. HM repo DNS unavailable in author environment, PySide6 missing. Real HM C++ compile and GUI runtime require Windows verification.
