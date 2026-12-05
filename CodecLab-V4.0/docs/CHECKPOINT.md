# Checkpoint của CodecLab 4.0

Ngày kiểm tra trên Windows x64: 05/12/2026 (Asia/Saigon).

Baseline từ `CodecLab-V2.1-alpha1/CodecLab`; thư mục phiên bản mới `CodecLab-V4.0`. Cuộc trò chuyện “Xây dựng app phân tích HEVC” có lịch sử nghiệm thu các bản trước, gồm V2.1-alpha1 31/31 Functional Test.

| Milestone nội bộ | Phần được triển khai | Điểm vào |
|---|---|---|
| V2.1-alpha2 | Báo cáo CABAC, CBF, MV, filter header và mô hình workload của HEVC | core/verification.py |
| V2.1-beta | Chú giải dùng chung bảng màu với painter, thang động theo frame | ui/overlay_legend.py, ui/frame_viewer.py |
| V2.1-final | Tooltip, Explain Syntax, phân loại trường báo hiệu và giá trị suy ra, giữ session v1 | core/knowledge.py, core/session.py |
| V2.2 | Raw reader, native pixel, đối chiếu, PSNR/SSIM và session raw | core/raw_video.py, ui/raw_dialog.py |
| V3.0 | Header bốn codec, decoder side data AVC/VP9, libaom inspection AV1 | core/engine.py, core/decoder_side_data.py, core/av1_trace.py, av1/inspect.c |
| V4.0 | GUI thống nhất, knowledge base, rule/coverage/batch, build Windows one-file | main.py, core/batch.py, build.ps1 |

Báo cáo cuối nằm tại `docs/TEST_REPORT.md`. Tái chạy từ cùng thư mục với `pwsh -File .\build.ps1`. Nếu dùng Visual Studio Developer PowerShell, C++ fixture CABAC chạy qua MSVC. Có thể build lại libaom bằng `av1/build.ps1`. Giới hạn từng codec ở `docs/LIMITATIONS.md`.
