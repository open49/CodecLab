# Feature Support Matrix

Các ô ghi rõ phạm vi được triển khai. Phạm vi đã chạy được liệt kê trong Test Report.

| Chức năng | AVC / H.264 | HEVC / H.265 | AV1 | VP9 |
|---|---|---|---|---|
| Header trace | SPS/PPS, slice, NAL | VPS/SPS/PPS, slice, NAL | Sequence/frame OBU, tile headers khi trace xuất | Uncompressed frame header, superframe khi trace xuất |
| Metadata, timeline, preview, JSON, session | Có | Có | Có | Có |
| Hex theo NAL và POC | — | Annex B, khi mapping hợp lệ | — | — |
| Deep blocks | QP và geometry macroblock do decoder xuất | HM CTU/CU/PU/TU, topology Annex B theo mapping | Libaom coding blocks, mode ID, segment, qindex, skip-transform, phần CDEF | Base qindex; block qindex khi FFmpeg xuất side data cho segmentation |
| Motion vector | FFmpeg side data, không có POC tham chiếu chính xác | MV L0/L1 và POC từ HM | Hai slot tham chiếu cục bộ, đơn vị 1/8 luma pixel | — |
| Entropy | Chế độ CABAC/CAVLC từ header | Logical CABAC bin counts theo CTU/slice/frame; không có mọi context | Libaom symbol accounting và snapshot CDF skip_txfm | Trường entropy nếu có trong header |
| Residual | — | Cờ CBF và transform skip ở TU mà HM xuất | Cờ skip-transform và mã tx_size của MBMI; giới hạn transform chi tiết | — |
| Loop filter | Trường deblock từ slice header | Trường deblock/SAO từ header | Trường báo hiệu và mã CDEF luma theo block | Trường loop filter báo hiệu |
| Workload estimate | — | Mô hình lượt issue bin | Mô hình lượt issue entropy từ accounting | — |
| Rule, batch và coverage | Header, metadata, hash | Header, metadata, hash | Header, metadata, hash | Header, metadata, hash |

## Raw pixel formats

| Bố cục | Bit depth | Byte order | Tổ chức |
|---|---|---|---|
| YUV400 | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Y |
| YUV420 | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Y, U, V riêng; giảm 2×2 |
| YUV422 | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Y, U, V riêng; giảm 2×1 |
| YUV444 | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Y, U, V riêng; không giảm |
| NV12 / NV21 | 8 | Một byte | Y và UV/VU xen kẽ 4:2:0 |
| P010 | 10 | LE/BE | Y và UV xen kẽ 4:2:0, bit cao của từ 16-bit |
| RGB / BGR | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Packed, theo thứ tự tên |
| ARGB / RGBA / BGRA | 8 / 9 / 10 / 12 / 14 / 16 | LE/BE khi >8 | Packed, theo thứ tự tên |

Mẫu trên 8 bit nằm ở phần bit thấp của từ 16-bit, riêng P010 căn bit cao. Native decode nhận các pixel format FFmpeg đã được ánh xạ trong core/raw_video.py. Với kích thước lẻ, chiều rộng và chiều cao của plane chroma được làm tròn lên.
