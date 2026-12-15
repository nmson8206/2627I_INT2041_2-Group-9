# BÁO CÁO KIỂM THỬ HIỆU NĂNG – POSTUREAI

## 1. Thông tin kiểm thử

- Dự án: PostureAI
- Nhóm thực hiện: Nhóm 9
- Ngày kiểm thử: 01/12/2026
- Ngày tổng hợp kết quả kiểm thử: 15/12/2026
- Loại kiểm thử: Kiểm thử phi chức năng (Performance Testing).
- Phương pháp: Đo hiệu năng thực nghiệm bằng script benchmark.

## 2. Mục tiêu kiểm thử

- Đánh giá tốc độ xử lý hình ảnh từ camera.
- Đánh giá độ trễ của pipeline Camera – Computer Vision – AI.
- Đánh giá mức sử dụng CPU và RAM của ứng dụng.
- So sánh mức sử dụng tài nguyên giữa chế độ chạy nền
  và chế độ hiển thị giao diện.
- Đánh giá khả năng đáp ứng yêu cầu NFR1 và NFR2.

## 3. Công cụ kiểm thử

| Công cụ | Mục đích |
|---|---|
| Python | Thực thi kịch bản kiểm thử |
| psutil | Đo mức sử dụng CPU và RAM |
| benchmark_pipeline.py | Đo FPS và độ trễ xử lý |
| benchmark_resources.py | Đo tài nguyên tiến trình |
| CSV | Lưu trữ kết quả thực nghiệm |

## 4. Kiểm thử tốc độ xử lý và độ trễ

### 4.1. Phương pháp thực hiện

- Sử dụng webcam để cung cấp dữ liệu đầu vào.
- Thiết lập tốc độ xử lý mục tiêu là 15 FPS.
- Thực hiện đo trong 30 giây.
- Ghi nhận số khung hình xử lý, lỗi đọc camera,
  tốc độ xử lý và độ trễ của pipeline.

Script kiểm thử:

[benchmark_pipeline.py](../../benchmarks/benchmark_pipeline.py)

### 4.2. Kết quả thực nghiệm

| Chỉ số | Kết quả |
|---|---:|
| Thời gian đo thực tế | 30.01 giây |
| Số khung hình xử lý | 447 |
| Số lần đọc camera thất bại | 0 |
| FPS mục tiêu | 15 |
| FPS thực tế | 14.89 |
| Thời gian xử lý CV trung bình | 23.856 ms |
| Thời gian xử lý AI trung bình | 0.813 ms |
| Độ trễ pipeline trung bình | 32.545 ms |
| Độ trễ pipeline P95 | 40.033 ms |
| Độ trễ pipeline lớn nhất | 62.954 ms |

### 4.3. Đánh giá kết quả

Tốc độ xử lý thực tế đạt 14.89 FPS, tương đương
99.27% tốc độ mục tiêu, thấp hơn mục tiêu 0.11 FPS.

Trong quá trình kiểm thử, không ghi nhận lỗi đọc
khung hình từ camera.

Độ trễ xử lý trung bình đạt 32.545 ms, trong khi
95% số lần xử lý có độ trễ không vượt quá 40.033 ms.

Kết quả cho thấy pipeline có khả năng xử lý gần
với tốc độ thời gian thực được thiết kế.

Tuy nhiên, nếu áp dụng tiêu chí nghiêm ngặt FPS
phải đạt tối thiểu 15 thì kết quả chưa đạt yêu cầu.

## 5. Kiểm thử mức sử dụng tài nguyên

### 5.1. Phương pháp thực hiện

Tiến hành đo tài nguyên của tiến trình ứng dụng
trong ba trạng thái:

- Idle: Ứng dụng đang chờ, chưa theo dõi tư thế.
- Foreground: Ứng dụng đang theo dõi tư thế và
  hiển thị giao diện.
- Background: Ứng dụng đang theo dõi tư thế nhưng
  cửa sổ được thu nhỏ.

Mỗi trạng thái được đo trong 60 giây sau 10 giây
khởi động ổn định (warm-up).

CPU được chuẩn hóa theo tổng số luồng xử lý logic.
RAM được đo theo RSS (Resident Set Size).

Script kiểm thử:

[benchmark_resources.py](../../benchmarks/benchmark_resources.py)

### 5.2. Kết quả thực nghiệm

| Trạng thái | CPU trung bình (%) | RAM trung bình (MiB) |
|---|---:|---:|
| Idle | 0.00 | 435.04 |
| Foreground | 3.11 | 521.34 |
| Background | 2.96 | 518.55 |

### 5.3. So sánh Foreground và Background

| Chỉ số | Mức giảm tuyệt đối | Mức giảm tương đối |
|---|---:|---:|
| CPU | 0.15 điểm phần trăm | 4.82% |
| RAM | 2.79 MiB | 0.54% |

### 5.4. Đánh giá kết quả

Khi chuyển sang chế độ chạy nền, ứng dụng vẫn
duy trì quá trình nhận diện tư thế nhưng ngừng
cập nhật hình ảnh xem trước trên giao diện.

Mức sử dụng CPU trung bình giảm từ 3.11% xuống
2.96%. Mức sử dụng RAM trung bình giảm từ
521.34 MiB xuống 518.55 MiB.

Kết quả cho thấy ứng dụng có khả năng hoạt động
ở chế độ chạy nền với mức sử dụng CPU thấp
trên máy kiểm thử.

Tuy nhiên, mức giảm tài nguyên còn nhỏ và chưa
đủ dữ liệu để khẳng định sự cải thiện có ý nghĩa
thống kê.

## 6. Tổng hợp kết quả kiểm thử

| ID | Nội dung kiểm thử | Kết quả thực tế | Đánh giá |
|---|---|---|---|
| PERF-01 | Tốc độ xử lý khung hình | 14.89/15 FPS | Gần đạt mục tiêu |
| PERF-02 | Khả năng đọc camera | 0 lỗi | Đạt |
| PERF-03 | Độ trễ xử lý pipeline | Trung bình 32.545 ms | Đã đo |
| PERF-04 | Tài nguyên ở trạng thái Idle | CPU 0.00%, RAM 435.04 MiB | Đã đo |
| PERF-05 | Tài nguyên ở trạng thái Foreground | CPU 3.11%, RAM 521.34 MiB | Đã đo |
| PERF-06 | Tài nguyên ở trạng thái Background | CPU 2.96%, RAM 518.55 MiB | Đã đo |
| PERF-07 | So sánh tài nguyên khi chạy nền | CPU và RAM đều giảm | Ghi nhận cải thiện |

Các chỉ số độ trễ, CPU và RAM chưa có ngưỡng
chấp nhận định lượng cụ thể nên không được
gán kết quả Pass/Fail một cách tùy ý.

## 7. Bằng chứng kiểm thử

Mã nguồn và dữ liệu thực nghiệm được lưu tại:

- [Script kiểm thử pipeline](../../benchmarks/benchmark_pipeline.py)
- [Script kiểm thử tài nguyên](../../benchmarks/benchmark_resources.py)
- [Dữ liệu thực nghiệm CSV](../../benchmarks/results/)

## 8. Hạn chế của quá trình kiểm thử

- Kết quả được thu thập trên một máy kiểm thử.
- Mỗi trạng thái tài nguyên mới được đo một lượt.
- Chưa đánh giá hiệu năng khi hoạt động liên tục
  trong thời gian dài.
- Độ trễ pipeline chưa bao gồm thời gian hiển thị
  giao diện và thông báo của hệ điều hành.
- Kết quả được thu thập trước khi bổ sung chức năng
  ước lượng hiện diện và nhắc nghỉ mắt.
- Chưa thực hiện đo lại CPU và RAM trên phiên bản
  cuối cùng của ứng dụng.

## 9. Kết luận

Kết quả kiểm thử cho thấy PostureAI có tốc độ xử lý
gần với mục tiêu 15 FPS, độ trễ xử lý thấp và có
khả năng hoạt động ở chế độ chạy nền.

Việc thu nhỏ cửa sổ giúp giảm nhẹ mức sử dụng
CPU và RAM trong điều kiện kiểm thử.

Các kết quả thực nghiệm cung cấp bằng chứng đánh
giá yêu cầu phi chức năng NFR1 và NFR2, nhưng
chưa đủ để khẳng định hiệu năng tương đương trên
mọi cấu hình máy tính và mọi phiên bản ứng dụng.
