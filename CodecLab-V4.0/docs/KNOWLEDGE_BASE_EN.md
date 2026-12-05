# Codec knowledge base

## Evidence and units

- **Signaled syntax** comes from the codec header trace. Each row identifies a section, decoded field value, and the bit string reported by FFmpeg. Offsets are relative to the traced structure. Emulation-prevention bytes and container framing can affect the relationship to file offsets.
- **Decoder observations** come from an instrumented reference decoder or a decoder side-data API. Examples are final motion vectors, effective quantizers, CABAC counters, and end-of-frame context values.
- **Workload estimates** model ideal issue rates using observed logical bins or accounted symbol calls. Actual ASIC cycles depend on architecture, memory and scheduling.

## Codecs

| Codec | Structure | Entropy and in-loop tools |
|---|---|---|
| AVC (H.264) | SPS, PPS, slices, 16×16 macroblocks | CABAC or CAVLC, deblocking |
| HEVC (H.265) | VPS, SPS, PPS, slices, CTU/CU/PU/TU | CABAC, deblocking and sample adaptive offset (SAO) |
| AV1 | OBU, tile groups, superblocks and coding blocks | Range decoding with CDF adaptation, deblocking, CDEF and restoration |
| VP9 | Frames/superframes, tiles and superblocks | Binary entropy decode, segmentation and loop filtering |

Prediction can use samples from the current picture or a reference picture. Motion compensation may use fractional-sample positions. The final vector may be derived from a predictor, reference information, and signaled components. HEVC HM vectors use quarter-luma-sample units. The libaom adapter reports eighth-luma-sample AV1 vectors. The AVC decoder export supplies a scale for each vector.

Residual syntax describes the difference left after prediction. A coded block flag or transform skip flag can help locate the areas to inspect, while coefficient-by-coefficient comparison requires a coefficient trace. In AV1, the skip-transform flag refers to skipping residual transform coding at that block. AV1 CDEF values reported per block are decoder luma strength codes, while header values describe available presets.

## Entropy counters

HEVC regular bins split into MPS and LPS. The total includes regular, bypass and termination. Aligned bypass is included within bypass. Byte counts and bin counts have different meanings. AV1 accounting includes recorded binary and multisymbol calls and estimated usage in one-eighth-bit units. The AV1 CDF view includes the three binary skip-transform contexts from the final frame context. The 15-bit inverse CDF and update counters reflect libaom representation. Symbols outside those three contexts are absent from the snapshot.

## Native pixel layouts

4:0:0 stores luma only, 4:2:0 subsamples chroma in both axes, 4:2:2 in the horizontal axis and 4:4:4 uses full-resolution chroma. NV12 and NV21 use an interleaved chroma plane with opposite orders. P010 uses high-bit-aligned samples in 16-bit words. RGB variants store packed channels and optional alpha. Use the preview controls for matrix and range, and use native sample inspection and comparison for verification.

## Local help

Open the User Guide for tasks and the Support tab for codec restrictions. Double-click any header syntax row to see its English and Vietnamese notes. Use the Overlay Legend to read colors and current scale.
