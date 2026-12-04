# CodecLab V1.1
Windows 10/11, Python 3.11+, FFmpeg/FFprobe on PATH or both exe files in tools/.

    python -m pip install -r requirements.txt
    python main.py

Open a raw Annex B HEVC file. Click NAL units for their matched header syntax and hex; click decoded frames for associated NAL syntax and frame metadata (including slice start CTU addresses). Search covers all trace headers, including extradata. D = packet/decode index, P = display index. JSON exports mappings and warnings. Frame cache is session-only, LRU, max 32 PNGs / 128 MiB. Cache misses still decode from stream start.

POC derivation is for ordinary single-layer IDR-start HEVC; unusual random-access, multilayer, broken streams and parameter-set changes are not fully validated. Unknown POC can be null. Trace mapping checks packet counts/sizes and NAL type sequence; unsupported groups remain unlinked. Bit offsets include NAL header and exclude emulation-prevention bytes; not absolute file offsets. Slice addresses are metadata, not pixel overlays. No HM, CU/PU/TU/CABAC or slice overlay yet. Preview is RGB, not bit-exact YUV. Entire file/trace is loaded into memory. Windows GUI has not been tested for this release.

Backend tests (requires FFmpeg with libx265):

    python -m unittest discover -s tests -v

## V2.0-alpha1 (experimental)
HM is not bundled. The patch targets HM-16.18 and emits leaf CU reconstruction records, not raw CABAC syntax. Build on WSL using `bash hm/build_hm.sh` (requires git, python3, make, g++). Windows GUI needs a native Windows executable: alternatively build HM using its Visual Studio solution after `python hm/patch_hm.py PATH_TO_HM`. WSL ELF cannot be launched directly by Windows GUI. For WSL use the same GUI under Linux/WSLg with PySide6 and FFmpeg installed. Select patched decoder via HM Deep Analysis, then Inspect CTU / CU. Export JSON includes hm_blocks. Unique POC mapping only; repeated IDR sequences unsupported. No overlay yet. HM compilation and real trace not verified in author environment (network blocked). Tests use synthetic trace records solely to verify parser, not decoder correctness.

## V2.0-alpha2 — Block visualization

Keep alpha1 as backup. Copy your existing patched Windows TAppDecoder.exe into tools/ (not bundled). No HM rebuild is required. Run `python main.py`, open the stream, then HM Deep Analysis and select the decoder.

- None / CTU / CU / QP / Pred / Skip: real HM trace overlays. Pred distinguishes intra, inter and skip (not P/B per CU).
- Left click: CU fields; wheel: zoom around cursor; right/middle drag: pan; Fit: reset view.
- Opacity controls filled overlays, Labels toggles labels (blocks >=16 pixels); Save PNG exports at decoded resolution, independent of zoom/pan. Stats displays per-frame CU-count histograms as text.
- SPS conformance window offsets are applied in luma coordinates. If SPS cannot be resolved or decoded image dimensions differ, overlays are disabled rather than guessed. Additional display-window cropping, repeated POC sequences and multilayer remain unsupported/unverified.
- HM and header backend are unchanged. PU/TU/MV and CABAC are not implemented. GUI runtime and real HM overlay alignment require Windows testing. Backend tests: `python -m unittest discover -s tests -v`.


## V2.0-final RC1
See [FINAL.md](FINAL.md) for current instructions and release limitations. Use the existing Beta decoder.

## RC2 preview
See [RC2.md](RC2.md) for features, limitations and Windows setup.

## Latest candidate
See RC2B.md for RC2b features, optional HM picture patch and limitations.

## Current: 2.0-final candidate
See [STABLE.md](STABLE.md) for the new Windows setup, optional chroma decoder patch and limitations. [CHANGELOG.md](CHANGELOG.md) lists changes from RC2b. Keep RC2b as fallback until the new native decoder and UI tests pass.
