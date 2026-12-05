# Test Report · CodecLab 4.0

Windows x64, ngày 05/12/2026 (Asia/Saigon). Python 3.14, PySide6 6.12.0, NumPy 2.5.2, PyAV 19.0.2, FFmpeg 2025-10-27, patched HM-16.18, libaom v3.13.1 và MSVC 18.12.1.

| Phép kiểm tra | Kết quả trên máy kiểm thử |
|---|---|
| Baseline V2.1-alpha1 | Chạy lại 34 bài từ source gốc: 33 đạt, 1 bỏ qua do fixture yêu cầu g++. 31/31 Functional Test là kết quả nghiệm thu đã ghi trong lịch sử. |
| Suite V4.0 | 42/42 đạt, 0 bỏ qua trong Visual Studio Developer PowerShell. Fixture CABAC đã chạy bằng MSVC với cả hai chế độ thống kê. |
| Header và decode | 4 codec, 10 frame/stream từ các encoder AVC/HEVC/AV1/VP9 thực. Kiểm tra header bits, frame cuối, kích thước và native sample. |
| AVC / VP9 | Kiểm tra 80 macroblock của AVC, motion vector do decoder xuất và VP9 qindex cấp block trên file có segmentation. |
| HEVC | Phân tích HM clip Main10 và đối chiếu các tổng CABAC. Lưu và đọc lại session với CABAC. |
| AV1 | Kiểm tra grid, entropy accounting, ba context CDF, reference slots và xử lý giá trị trace suy ra. |
| Raw và metrics | Tất cả layout công bố, bit depths tương ứng, cả byte order và kích thước lẻ; kiểm tra thứ tự kênh, P010 padding, file thiếu mẫu, PSNR/SSIM và vị trí mismatch. |
| Batch | Test manifest PASS, FAIL, ANALYZED và ERROR; giải mã SHA-256 và kiểm tra dữ liệu deep. |
| UI | Qt Windows platform: render Dark/Light, legend thay đổi theo mode, tooltip, mở 4 tab Help offline và đọc Native Raw Pixel. |
| Build libaom | Dựng lại adapter từ gói v3.13.1 được bàn giao bằng CMake/MSVC. Chạy trace trên IVF tạo bởi libaom encoder. |
| Windows one-file | Smoke test đạt. EXE khởi tạo Qt và xác nhận tài liệu offline cùng FFmpeg, FFprobe, HM, libaom và PyAV. |
| Batch trên EXE | 4/4 đạt qua trình chạy đóng gói, với mỗi codec có kỳ vọng frame count và decoder deep riêng. Lượt chạy dùng thư mục tạm và bỏ PYTHONPATH/PYTHONHOME. |

## Mẫu HEVC độc lập

`sample_640x360.hevc` có 400 frame Main 8-bit YUV420. HM map được 400 ảnh, 126.507 CU và 2.121.072 logical CABAC bins. So sánh đầu ra YUV của HM với FFmpeg cho toàn bộ ảnh. Hai luồng byte cùng SHA-256 `5d43e331d3bbb1c63962db1be2307724159683edc8be8645016dfbf1929a5f25`.

## Artifact

- `CodecLab.exe` có 291.846.434 byte. SHA-256 `fc81202a9fbca25fbb3c462fdedb4ef409dde749a5fa5a0f65031cc5b8c9bfb1`.
- Bằng chứng xuất từ build: `smoke.json` và `packaged-regression.json` trong cùng thư mục với báo cáo.
- Build đầu lấy nhầm ICU từ PATH và không import được QtCore. Bản này dùng ICU của Windows. Kết quả smoke và batch ở trên thuộc bản đã sửa.

## Phạm vi chưa nghiệm thu

Chưa chạy lại từng mục trong checklist thủ công 31 bài của baseline. Chưa chạy bộ conformance đầy đủ, chưa benchmark trên ASIC và chưa xác nhận trên một máy Windows sạch thứ hai. Các bài chức năng được ghi PASS dựa trên các lượt chạy đã thực hiện.
