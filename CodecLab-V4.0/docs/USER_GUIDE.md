# Hướng dẫn sử dụng CodecLab 4.0

## Bitstream

1. Mở **CodecLab.exe** và chọn **Open video**. Codec được nhận diện từ video stream đầu tiên. Chọn bitstream HEVC Annex B nếu cần chạy HM.
2. Mở **Header trace** để đọc các trường được báo hiệu. Dùng ô tìm kiếm để tra tên syntax. Di chuột để xem tooltip hoặc nhấp đúp một dòng để mở **Explain Syntax**.
3. Chọn frame từ cây hoặc thanh điều hướng. Nhấp vào hình để chọn block hoặc một điểm ảnh. **Pixel** hiển thị mẫu native ở hệ thập phân và hex. Cuộn để zoom, kéo bằng nút phải hoặc giữa để pan.
4. Chọn **Deep Analysis**. HEVC Annex B dùng HM. AVC và VP9 dùng FFmpeg decoder qua PyAV. AV1 dùng libaom. Chọn overlay tương ứng và đọc chú giải ngay dưới ảnh. **Labels** hiện giá trị hoặc ID. Với bộ lọc hiển thị Cb/Cr, hình chroma được phóng theo kích thước ảnh để điều hướng; Pixel vẫn trả mẫu native.
5. Vào **Analysis → Frame verification report** để xem cấu hình entropy/filter trong header, quan sát decoder và ước tính workload. **Decoder block records** xem dữ liệu block chi tiết. **CABAC Inspector** của HEVC tiếp tục hỗ trợ xuất CSV. **Feature coverage** đếm lần xuất hiện theo cặp tên và giá trị syntax.
6. **Save session** lưu phân tích và thiết lập hiển thị. **Open session** xác minh SHA-256 của file nguồn. Dùng **Relocate session** khi file nguồn đã di chuyển. Tùy chỉnh **Dark**, **Light** hoặc **System** trong **File → Settings**.

## Raw video và đối chiếu ảnh

Chọn **Raw video** rồi nhập kích thước, tổ chức kênh, bit depth, byte order và chỉ số frame bắt đầu từ 0. Chọn **View A** để hiển thị ảnh. Với YUV, chọn ma trận BT.601/709/2020 và dải màu cho preview theo nguồn. Khi nhấp ảnh, công cụ trả giá trị mẫu theo bố cục gốc. Mẫu chroma lấy theo tọa độ đã chia tỷ lệ lấy mẫu.

Dùng **Compare A/B** để so sánh raw/raw hoặc raw/video. **Analysis → Compare current picture with raw/video** dùng ảnh decoded hiện tại làm A. A và B phải đồng nhất kích thước, bit depth, tỷ lệ chroma và tập kênh. Hai bên có thể khác cách lưu, ví dụ planar và NV12 hoặc little-endian và big-endian. **Save raw session** lưu cấu hình A/B và fingerprint.

Mỗi kênh có số mẫu sai vượt ngưỡng, tối đa 16 vị trí lỗi đầu tiên, sai số tuyệt đối lớn nhất, MSE, PSNR và SSIM. Tọa độ trong báo cáo là tọa độ của từng plane. MSE, PSNR và SSIM dùng mọi mẫu. PSNR dùng mức đỉnh 2^bit_depth − 1 và hiển thị `inf` khi MSE bằng 0. SSIM là trung bình đồng trọng số của các cửa sổ 8×8 rời nhau với trọng số đều, phương sai tổng thể và cửa sổ nhỏ ở cạnh ảnh. Số SSIM có thể khác công cụ dùng cửa sổ trượt Gaussian.

## Pattern rule và batch regression

Mở **Analysis → Batch regression** rồi chọn manifest JSON. Đường dẫn tương đối tính từ thư mục chứa manifest. Có thể đặt `codec`, `frame_count`, `width`, `height`, `pixel_format`, `frame_types`, `source_sha256`, `decoded_sha256` hoặc mảng `syntax`. Mỗi rule syntax ghi `name`, `value` và `min_occurrences`. Giá trị 0 yêu cầu cặp tên/giá trị đó không xuất hiện. Các trường được so với dữ liệu thực quan sát được. Chỉ cấu hình rule cấm khi trace có phạm vi phù hợp.

```json
{
  "version": 1,
  "cases": [{
    "path": "clip.hevc",
    "expect": {
      "codec": "hevc",
      "frame_count": 8,
      "syntax": [{"name": "nal_unit_type", "value": 33, "min_occurrences": 1}]
    }
  }]
}
```

`ANALYZED` chỉ có coverage. `PASS` cần ít nhất một kỳ vọng và tất cả kỳ vọng đều đúng. `FAIL` là sai kỳ vọng. `ERROR` là lỗi file, decode, trace hoặc cấu hình. CLI ghi JSON ngay cả khi test case thất bại và trả exit code 1.

Thêm `"deep_minimum": {"blocks": 1}` vào `expect` để chạy decoder và yêu cầu có block thật. Các metric phụ gồm `motion_vectors` với AVC, `cabac_bins` với HEVC và `cdf_pictures` với AV1. Metric không có trên stream đã chọn được báo `ERROR`.

```powershell
Start-Process -FilePath .\CodecLab.exe -ArgumentList '--batch','manifest.json','reports.json' -Wait
```

## Build Windows x64

Dùng PowerShell 7 và Python x64. Build trên máy kiểm thử sử dụng Python 3.14, PySide6, NumPy và PyAV theo `requirements.txt`. Các công cụ runtime kiểm thử nằm trong `tools`.

```powershell
pwsh -File .\build.ps1
```

Script cài dependency vào `.build-deps`, chạy suite, dựng `dist\CodecLab.exe` và thực hiện smoke test trên EXE. Nếu Python chưa có trong PATH, truyền `-Python "C:\path\python.exe"`. `-UseInstalledDependencies` dùng môi trường đã cài. `-DependencyPath` có thể trỏ tới một thư mục package bổ sung.

Muốn dựng lại decoder AV1, chạy `pwsh -File .\av1\build.ps1` với MSVC, CMake và Perl. Có thể truyền đường dẫn qua `-CMake` và `-Perl`. Script dùng mã nguồn libaom v3.13.1 trong gói. Với HM, mã 16.18 đã vá và project Visual Studio nằm trong `decoder_sources\HM-16.18`. Build TAppDecoder x64 Release và chép vào `tools\TAppDecoder.exe`. Tài liệu và script HM cũ được giữ trong gói để đối chiếu lịch sử.

Windows sẽ giải nén thư viện và decoder vào thư mục tạm khi chạy bản one-file. Cho phép ghi thư mục tạm và chờ quá trình khởi động kết thúc.
