# CodecLab V2.0-beta (experimental)

Base: tested Alpha2. Windows installation: extract to a new directory, open PowerShell in CodecLab, run `python -m pip install -r requirements.txt` if needed.

## Upgrade the existing HM-16.18 source

1. Keep your Alpha2 decoder executable as backup. Close Visual Studio before patching.
2. `python .\hm\patch_hm_beta.py C:\HEVC\HM` (change path if necessary). Requires the existing Alpha1 patch. Creates TDecCu.cpp.alpha1 backup. Does not overwrite the original backup.
3. Open the same Visual Studio solution already retargeted for your installed toolset; Release / x64; right-click TAppDecoder and Rebuild. Find the executable with `Get-ChildItem C:\HEVC\HM -Recurse -Filter TAppDecoder.exe | Select-Object FullName`.
4. Copy rebuilt executable to Beta tools. Verify with ` .\tools\TAppDecoder.exe -b "C:\HEVC\test.265" > hm_trace.log` and `Select-String -Path hm_trace.log -Pattern '^CLPU,','^CLTU,' | Select-Object -First 10`. Use a stream with residual coding, not all skip.
5. `python main.py`, open HEVC and run HM Deep Analysis using the new executable. Select PU, TU, MV L0, MV L1 or Intra. Click a block for fields. JSON export nests `pu` and `tu` inside each CU in hm_blocks. Alpha1 executables still work for CU modes but have no advanced records.

MV values are decoded quarter-luma-sample units; arrow displacement is /4 in native image pixels. Intra labels are luma mode numbers (0 Planar, 1 DC), not angular arrows. PU partition geometry is derived from HM partition type; TU geometry is derived from transform-depth map. Luma TU only; no separate chroma tree. No TU record on PCM, skip, or inter root-CBF zero. Merge index and MVP index are conditional; absent values represented by null. Ref POC comes from active slice reference list. Values are decoder state, not proof that a syntax element was explicitly coded. No CABAC offsets. Part size is the HM enum numeric value.

Testing: `python -m unittest discover -s tests -v`. Existing 8/10-bit FFmpeg regression plus synthetic trace/patch tests. Real HM compilation, GUI and trace correctness still require Windows verification. POC mapping limitations inherited from Alpha2 (unique POC, single sequence). No executable bundled. If build fails send first compiler error; rollback by copying TDecCu.cpp.alpha1 over TDecCu.cpp and rebuilding.
