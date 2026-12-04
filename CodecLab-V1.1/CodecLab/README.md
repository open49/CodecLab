# CodecLab V1.1
Windows 10/11, Python 3.11+, FFmpeg/FFprobe on PATH or both exe files in tools/.

    python -m pip install -r requirements.txt
    python main.py

Open a raw Annex B HEVC file. Click NAL units for their matched header syntax and hex; click decoded frames for associated NAL syntax and frame metadata (including slice start CTU addresses). Search covers all trace headers, including extradata. D = packet/decode index, P = display index. JSON exports mappings and warnings. Frame cache is session-only, LRU, max 32 PNGs / 128 MiB. Cache misses still decode from stream start.

POC derivation is for ordinary single-layer IDR-start HEVC; unusual random-access, multilayer, broken streams and parameter-set changes are not fully validated. Unknown POC can be null. Trace mapping checks packet counts/sizes and NAL type sequence; unsupported groups remain unlinked. Bit offsets include NAL header and exclude emulation-prevention bytes; not absolute file offsets. Slice addresses are metadata, not pixel overlays. No HM, CU/PU/TU/CABAC or slice overlay yet. Preview is RGB, not bit-exact YUV. Entire file/trace is loaded into memory. Windows GUI has not been tested for this release.

Backend tests (requires FFmpeg with libx265):

    python -m unittest discover -s tests -v
