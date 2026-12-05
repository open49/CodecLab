# Changelog

## 4.0

Batch regression có điều kiện trên header, metadata, SHA-256 của nguồn và ảnh decoded cùng ngưỡng tối thiểu cho số quan sát deep decoder. Feature coverage đếm các trường có bit. Help chứa tài liệu tiếng Việt, tiếng Anh, hướng dẫn và bảng hỗ trợ. Build Windows x64 one-file có smoke test và batch thực thi từ EXE.

## 3.0

Hỗ trợ header và phát ảnh AVC, HEVC, AV1, VP9. AVC và VP9 lấy dữ liệu qua PyAV. AV1 có adapter libaom cho geometry, mode, qindex, reference slots, vector, skip-transform, CDEF và entropy accounting. Snapshot gồm ba context skip-transform. HEVC Annex B tiếp tục dùng HM.

## 2.2

Raw YUV/RGB parser, sample inspector và so sánh theo plane. Thêm PSNR, SSIM, sai số vượt ngưỡng và lưu phiên raw có fingerprint.

## 2.1-final

Tooltip và Explain Syntax song ngữ. Bảng syntax đánh dấu giá trị FFmpeg suy ra khi không tiêu thụ bit. Tiếp tục đọc phiên bản session compressed v1.

## 2.1-beta

Chú giải dùng chính màu từ painter. CABAC scale cập nhật theo cực đại CTU trong frame, bảng màu topology theo ID. Giữ overlay, zoom/pan, lưu PNG và lựa chọn Dark/Light/System.

## 2.1-alpha2

Báo cáo HEVC theo frame tách trường header, dữ liệu HM và workload ước tính. Tóm tắt TU/CBF, motion vector cuối, logical CABAC bins và các trường báo hiệu loop filter.

## 2.1-alpha1 và các bản trước

Baseline đã có HEVC Annex B, header, NAL/hex, POC, HM CTU/CU/PU/TU, chroma TU, native pixel, overlay, session và CABAC. Kết quả Functional Test lịch sử ở TEST_RESULTS.txt và các tài liệu BETA.md, RC2.md, RC2B.md, FINAL.md, STABLE.md, CABAC.md.
