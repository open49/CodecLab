# CodecLab 2.0-final candidate — Windows

This is a release candidate, not a certified stable release. RC2b remains the tested fallback.

## Setup

1. Extract the ZIP in a separate directory. Copy the three Windows executables `ffmpeg.exe`, `ffprobe.exe`, `TAppDecoder.exe` from RC2b to `tools/`. No binaries are bundled in this ZIP.
2. Run `python -m pip install -r requirements.txt` if needed, then `python main.py` from this directory. The old RC2b decoder is supported for existing overlays; it does not produce chroma TU data.
3. Check File > Settings. Defaults: System theme, image cache 128 MiB, raw cache 128 MiB, CU overlay, restore layout, remember recent, auto HM off. Application preferences and layout are stored locally using Qt QSettings (Windows user profile). They are not part of .codecproj. Image cache is compressed image data, still capped at 32 entries; raw cache is bounded separately. Neither limit is a total process RAM limit.
4. Close Visual Studio, back up your known-good `TAppDecoder.exe` and HM source. In PowerShell at CodecLab root: `python .\hm\patch_hm_final.py C:\HEVC\HM`. Requires the previous RC2b source patch markers. The script writes `TDecCu.cpp.rc2b` as backup. It is idempotent and refuses unrecognized anchors. If your HM directory differs, pass its actual path.
5. Open your existing HM solution in Visual Studio, Release/x64, right-click TAppDecoder > Rebuild. Keep the same working toolset. Copy the newly built native executable into `tools/` (close the app first).
6. Test on an 8-bit or 10-bit 4:2:0 stream with I/P/B and residuals:

```powershell
.\tools\TAppDecoder.exe -b "C:\HEVC\test.265" > hm_trace.log
Select-String -Path hm_trace.log -Pattern '^CLTUC,' | Select-Object -First 10
```

7. In CodecLab open that stream, run HM Deep Analysis, choose TU Cb or TU Cr, enable Labels (CBF values) and click a block. Stats shows per-component size histograms. Export JSON or save session. Old sessions lacking CLTUC records need reanalysis for chroma. No chroma records can also be valid for a picture with no residual tree; no data is synthesized.
8. Run `python -m unittest discover -s tests -v` (FFmpeg with libx265 required for backend fixtures). Build EXE: `.\build_exe.bat` and test `dist\CodecLab.exe` on a separate machine. Static FFmpeg/FFprobe and compatible MSVC runtime recommended; observe third-party license obligations when distributing.

## Trace protocol

`CLTUC,poc,ctu,cu_x,cu_y,component,sample_x,sample_y,sample_w,sample_h,transform_depth,cbf,transform_skip,intra_chroma_hm`

Component IDs 1=Cb, 2=Cr. Native component positions/sizes are in chroma samples of the coded picture. Overlay fields x/y/w/h are in coded luma samples (scale 2 for 4:2:0) and the viewer applies the SPS conformance window. Parent identity is checked against the current CLCU and CLPIC; overlapping or out-of-CU rectangles rejected. `transform_skip=-1` (JSON null) for CBF=0 or transquant bypass. Intra mode is HM decoded internal representation, not the bitstream `intra_chroma_pred_mode` code; inter uses -1/null. The trace reports decoder state, not proof that a syntax element was coded. Skip, PCM, inter root-CBF=0 have no reported residual tree. Inter zero-CBF leaf reporting and 4x4 luma vs 4x4 chroma shared geometry require particular validation. New component traversal uses TComTU and copied leaf CU; it does not estimate chroma partition from luma leaf size. Chroma support limited to 4:2:0 for this candidate.

## Validation and rollback

Python tests include real x265 8/10-bit streams for existing backend; new chroma tests use synthetic records and patch anchors. No C++ build or GUI was possible in the author environment (HM repository DNS unavailable; PySide6 missing). Validate real traces for intra/inter, CBF=0/1, transform skip, 4x4 luma sharing, 10-bit, tiles, multiple IDRs. Compare known-good RC2b and new HM decoded YUV using identical decoder options, and compare SHA-256:

```powershell
.\TAppDecoder-rc2b.exe -b input.265 -o old.yuv > old.log
.\tools\TAppDecoder.exe -b input.265 -o new.yuv > new.log
Get-FileHash old.yuv,new.yuv -Algorithm SHA256
```

Use the same output bit depth flags for both (if needed); matching hashes establish decode equivalence for the test, not proof of trace correctness. For rollback restore the saved source and decoder: copy `TDecCu.cpp.rc2b` over `TDecCu.cpp` and rebuild with previous settings, or use the old executable. Do not overwrite the backup. CRA/BLA/non-output/multilayer mapping remains outside validated scope. The progress bar indicates work, not a measured percentage; cancellation applies to HM execution and parsing only. Pixel data comes from FFmpeg, not HM.
