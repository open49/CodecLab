# Kiến thức codec

## Ba nhóm dữ liệu

| Nhóm | Ví dụ | Cách đọc |
|---|---|---|
| Syntax trực tiếp | NAL/OBU type, slice flag, base qindex, mức lọc báo hiệu | Đọc bit và giá trị trong Header trace; offset tính theo đơn vị mà FFmpeg trace. |
| Giá trị decoder | HEVC final MV, AVC luma QP, VP9 segment qindex, AV1 block qindex và CDF | Một giá trị có thể kết hợp syntax với các trạng thái hoặc giá trị mặc định. |
| Ước tính workload | Số chu kỳ lý tưởng theo số bin hoặc số lần gọi entropy | Đọc giả định đi kèm. So kết quả với số chu kỳ từ waveform/counter của ASIC khi làm performance sign-off. |

## Từ bitstream đến pixel

- **AVC/H.264** dùng macroblock 16×16. SPS chứa các thuộc tính chuỗi. PPS điều khiển nhiều tùy chọn của picture/slice, gồm lựa chọn CABAC hoặc CAVLC qua entropy_coding_mode_flag trong cấu hình phù hợp.
- **HEVC/H.265** tổ chức ảnh theo CTU, chia thành CU cho mã hóa, PU cho dự đoán và TU cho biến đổi. HM theo dõi ảnh bằng decode order và POC. Trên timeline CodecLab, điều hướng chuẩn dùng display order. SAO (Sample Adaptive Offset) bổ sung sau deblocking.
- **AV1** đóng gói cú pháp trong OBU, chia superblock thành các block. Bộ giải mã range dùng CDF thích nghi nếu bật. Một sự kiện show_existing_frame tái sử dụng ảnh tham chiếu. CDEF và restoration lọc ảnh sau deblocking khi được bật.
- **VP9** dùng superblock, các block con và bộ mã hóa entropy nhị phân thích nghi. Segmentation có thể điều chỉnh qindex và filter level. Trình decode có thể xuất ảnh tham chiếu đã có khi show_existing_frame được báo hiệu.

## Dự đoán, residual và lọc

Intra dự đoán từ vùng đã tái tạo trong cùng ảnh. Inter dùng ảnh tham chiếu. Motion vector cuối là kết quả sau suy diễn hoặc cộng prediction với phần chênh lệch. Hai giá trị này có thể dùng đơn vị fractional sample. HEVC MV trong HM dùng đơn vị 1/4 luma pixel, AV1 adapter dùng 1/8. AVC hiển thị theo motion_scale mà FFmpeg xuất.

Residual đi qua biến đổi và lượng tử. Trong HEVC, CBF = 1 báo khối có hệ số dư trong phạm vi của cờ. Trong AV1, skip_txfm điều khiển bỏ qua truyền residual tương ứng. Các trường này hữu ích để đo coverage và đối chiếu block. Chúng thiếu giá trị từng hệ số. Deblocking, SAO, CDEF và loop restoration có tác động khác nhau và codec có thể tắt từng bộ lọc. Chú giải overlay thể hiện đúng dữ liệu đã có cho block.

## Entropy và đọc CDF

HEVC CABAC Inspector đếm regular, bypass, termination và chia regular thành MPS/LPS. Aligned bypass là tập con của bypass. Count là logical bins. AV1 accounting đếm lượt gọi binary/multisymbol do libaom ghi và ước lượng mức sử dụng bit theo đơn vị 1/8. CDF hiển thị là ba context skip_txfm của frame context sau cập nhật theo cấu hình frame. Xác suất symbol 0 được tính từ inverse CDF Q15. Các context có thể giữ trạng thái khởi tạo khi cập nhật bị vô hiệu.

## Mẫu raw và workflow

YUV400 chỉ có Y. 420 chia hai trục chroma, 422 chia trục ngang, 444 giữ đủ mẫu. NV12 lưu UV xen kẽ và NV21 lưu VU. P010 chứa mẫu 10 bit ở 10 bit cao của từ 16 bit. RGB/ARGB/RGBA/BGRA lưu kênh theo đúng thứ tự tên. Khi so sánh bit-exact, chọn đúng layout, độ sâu và byte order rồi đặt tolerance bằng 0. Preview có chuyển màu để nhìn ảnh.

Mở User Guide trong Help để tra thao tác, Feature Support để xem phạm vi, và Explain Syntax khi muốn hiểu một dòng cụ thể.
