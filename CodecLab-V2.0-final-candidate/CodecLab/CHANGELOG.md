# 2.0-final candidate

Base: RC2b (22/22 user-reported Windows functional checks).

- Experimental HM-16.18 4:2:0 chroma TU trace: Cb/Cr geometry, decoded CBF, transform skip (not applicable is null), HM chroma intra mode. New `CLTUC` records are optional; older HM traces and sessions remain usable.
- Cb/Cr overlay and inspector, native chroma sample dimensions and luma-coordinate overlay, per-component size histograms.
- Spatial index for CU hit testing; child lookup within selected CU. No new acceleration of full-frame painting or decode.
- Settings: System/Light/Dark, cache limits, default overlay, recent files, optional auto-analysis, dock layout persistence; indeterminate progress indicator.
- Cancel during trace parsing; limit HM failure log tail reads.
- Keeps one-file Windows PyInstaller build script.

Not certified stable: real HM chroma trace, Windows GUI, standalone executable and 4:2:0 4x4 edge cases require user validation. No 4:2:2/4:4:4 chroma trace, no full CRA/BLA/random-access/multilayer support. No CABAC syntax bit offsets at block level. See STABLE.md.
