# PostureAI V0 — Pipeline xử lý không giao diện

## Lưu ý về phiên bản

Tài liệu này mô tả nguyên mẫu tích hợp V0 trong giai đoạn đầu
phát triển dự án, không đại diện cho kiến trúc hiện tại
của ứng dụng PostureAI.

Phiên bản hiện tại đã được bổ sung:

- Mô hình học máy phân loại tư thế đã được huấn luyện.
- Cơ chế làm mượt kết quả dự đoán theo thời gian.
- Theo dõi tư thế trong luồng nền.
- Lưu trữ lịch sử phiên bằng SQLite.
- Cấu hình thời gian cảnh báo và khoảng cách giữa các cảnh báo.
- Cơ chế xử lý trạng thái UNKNOWN.
- Tối ưu tài nguyên khi thu nhỏ cửa sổ ứng dụng.

Để tìm hiểu kiến trúc và cách triển khai hiện tại,
tham khảo các tài liệu sau:

- [Đặc tả Backend](backend/BACKEND_MODULE_SPEC.md)
- [Đặc tả AI/ML](AI_ML/AI_ML_MODULE_SPEC.md)
- [Đặc tả Computer Vision](computer_vision/CV_MODULE_SPEC.md)
- [Tài liệu tổng quan dự án](README.md)

## Giới thiệu

V0 là nguyên mẫu đánh giá tư thế dựa trên tập luật
(rule-based), chưa sử dụng mô hình học máy đã được
huấn luyện và không phải công cụ đánh giá tư thế
theo tiêu chuẩn y khoa.

Mục tiêu của phiên bản này là xây dựng và kiểm tra
khả năng tích hợp giữa các thành phần Camera,
Computer Vision, AI và Backend trước khi triển khai
ứng dụng hoàn chỉnh.

## Các nội dung đã triển khai

- Giữ nguyên cấu trúc `PoseLandmarks` gồm 8 điểm mốc
  cơ thể được đặt tên để đảm bảo tương thích ngược.

- Bổ sung trường tùy chọn `FramePacket.raw_landmarks`
  chứa 33 điểm mốc MediaPipe với các thuộc tính
  x, y và visibility, phục vụ việc phát triển mô hình
  học máy trong các phiên bản tiếp theo.

- Triển khai các thành phần:
  - `FramePreprocessor`: tiền xử lý hình ảnh.
  - `PoseLandmarkExtractor`: trích xuất điểm mốc cơ thể.
  - `CVPipeline`: điều phối quá trình xử lý ảnh.
  - `ModelService`: đánh giá tư thế dựa trên tập luật.
  - `PosturePipeline`: tích hợp các thành phần xử lý.
  - Chương trình chạy pipeline từ dòng lệnh.

- Chưa thay đổi giao diện người dùng hoặc tích hợp SQLite.

- Chưa kết nối pipeline với `MonitorWorker` tại thời điểm
  phát triển phiên bản V0.

## Hướng dẫn chạy

Thực hiện các lệnh sau trong Windows PowerShell,
tại thư mục gốc của dự án.

### 1. Cài đặt thư viện

```powershell
python -m pip install numpy==1.26.4 opencv-python==4.11.0.86 mediapipe==0.10.21
```

### 2. Chạy kiểm thử

```powershell
python -m unittest tests.test_pipeline_v0
```

Nếu thư mục `tests` không được nhận diện là một
Python package, sử dụng lệnh:

```powershell
python -m unittest discover -s tests -p test_pipeline_v0.py
```

Bài kiểm thử sử dụng bộ trích xuất điểm mốc giả lập
(fake extractor), do đó không yêu cầu webcam
hoặc MediaPipe.

### 3. Chạy thử nghiệm với camera thực tế

```powershell
python run_pipeline_v0.py --camera 0 --seconds 30
```

Trong đó:

- `--camera 0`: sử dụng camera có chỉ số 0.
- `--seconds 30`: chạy pipeline trong 30 giây.

Quá trình chạy thử nghiệm thực tế yêu cầu webcam
và thư viện MediaPipe.

## Hạn chế của phiên bản V0

- Nhãn BAD chỉ biểu thị tình trạng nghiêng đầu hoặc vai
  vượt quá các ngưỡng minh họa được thiết lập,
  không đồng nghĩa với kết luận tư thế xấu về mặt y khoa.

- Chưa phát hiện được tư thế đầu đưa về phía trước
  (forward head) hoặc tư thế ngồi khom lưng (slouching).

- Chưa sử dụng mô hình phân loại đã được huấn luyện.

- Chưa có cơ chế làm mượt kết quả dự đoán theo thời gian
  (temporal smoothing).

- Giá trị visibility thể hiện mức độ nhìn thấy của
  điểm mốc do MediaPipe cung cấp, không phải xác suất
  dự đoán của mô hình phân loại.

- Bộ trích xuất đặc trưng hình học phục vụ học máy
  yêu cầu 33 điểm mốc có cả tọa độ z, trong khi dữ liệu
  raw_landmarks của V0 chỉ chứa x, y và visibility.
  Vì vậy, tại thời điểm phát triển V0, cần thống nhất
  lại giao diện dữ liệu trước khi sử dụng bộ trích xuất
  đặc trưng này.

- Khả năng tương thích với API MediaPipe phụ thuộc
  vào phiên bản thư viện được cài đặt.
  Phiên bản mục tiêu của V0 là `mediapipe==0.10.21`.
