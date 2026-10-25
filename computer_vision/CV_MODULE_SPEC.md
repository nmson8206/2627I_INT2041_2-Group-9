# Đặc tả module Computer Vision

## Mục tiêu chung

Module Computer Vision nhận ảnh từ camera, tiền xử lý ảnh và lấy các điểm mốc cơ thể bằng MediaPipe. Module này **không tự phân loại GOOD/BAD, không tự cảnh báo và không tự cập nhật UI**.

Luồng của CV:

```text
CameraManager → frame BGR → FramePreprocessor → PoseLandmarkExtractor → CVPipeline → FramePacket
```

Các file bên CV phải dùng chung kiểu dữ liệu `PoseLandmarks` và `FramePacket` trong `backend/contracts.py`.

---

## 1. `computer_vision/camera_manager.py`

### Cần làm gì?

- Quản lý camera bằng OpenCV.
- Mở camera theo `camera_index`.
- Đọc từng frame.
- Đóng camera khi dừng ứng dụng.
- Không xử lý MediaPipe, không phân loại tư thế, không hiển thị cửa sổ riêng.

### Cần cung cấp các hàm

```text
open() → bool
read() → (success: bool, frame: numpy.ndarray | None)
release() → None
```

### Kết quả yêu cầu

- `open()` trả `True` nếu camera mở được, `False` nếu thất bại.
- `read()` trả `(True, frame)` khi đọc thành công.
- `read()` trả `(False, None)` khi không đọc được frame.
- Frame phải là ảnh OpenCV dạng BGR.
- `release()` gọi được an toàn kể cả khi camera chưa mở.

### Backend sẽ dùng như thế nào?

```text
backend gọi camera.open()
backend gọi camera.read() trong vòng lặp
backend gọi camera.release() khi dừng
```

---

## 2. `computer_vision/frame_preprocessor.py`

### Cần làm gì?

- Kiểm tra frame có hợp lệ không.
- Resize frame nếu MediaPipe/model yêu cầu kích thước cố định.
- Đổi BGR sang RGB trước khi đưa vào MediaPipe.
- Lật ảnh ngang nếu nhóm thống nhất hiển thị ảnh gương.
- Không thay đổi dữ liệu gốc ngoài ý muốn.

### Cần cung cấp các hàm

```text
preprocess(frame) → processed_frame
to_rgb(frame) → rgb_frame
```

### Kết quả yêu cầu

- Trả về `numpy.ndarray` hợp lệ để đưa vào MediaPipe.
- Phải ghi rõ đầu ra đang là BGR hay RGB.
- Nếu frame `None` hoặc sai định dạng thì báo lỗi rõ ràng hoặc trả kết quả lỗi theo quy ước nhóm.

### Không được làm

- Không tự mở camera.
- Không tự lấy landmarks.
- Không tự quyết định tư thế đúng/sai.

---

## 3. `computer_vision/pose_landmark_extractor.py`

### Cần làm gì?

- Khởi tạo và sử dụng MediaPipe Pose.
- Nhận frame RGB đã tiền xử lý.
- Lấy các điểm mốc cần thiết cho bài toán.

Các điểm tối thiểu nên thống nhất:

```text
left_eye, right_eye
left_ear, right_ear
left_shoulder, right_shoulder
left_hip, right_hip
```

- Có thể lấy thêm các điểm khác nếu AI cần.

### Cần cung cấp hàm

```text
extract(frame) → PoseLandmarks | None
```

### Kết quả `PoseLandmarks`

Mỗi điểm nên có tọa độ chuẩn hóa:

```text
x: float trong khoảng 0.0 đến 1.0
y: float trong khoảng 0.0 đến 1.0
visibility: float trong khoảng 0.0 đến 1.0
```

Nếu không phát hiện được người hoặc thiếu điểm quan trọng thì trả `None` hoặc một object có các điểm thiếu là `None`.

### Không được làm

- Không trả nhãn `GOOD` hoặc `BAD`.
- Không phát cảnh báo.
- Không gọi UI.

---

## 4. `computer_vision/cv_pipeline.py`

### Cần làm gì?

- Là cửa vào duy nhất để backend sử dụng toàn bộ module CV.
- Gọi preprocessor.
- Gọi landmark extractor.
- Đóng gói kết quả thành `FramePacket`.

### Cần cung cấp hàm

```text
process(frame) → FramePacket
```

### Kết quả `FramePacket`

```text
frame_id: int
timestamp: float
frame: numpy.ndarray
landmarks: PoseLandmarks | None
```

- `frame_id` tăng dần theo từng frame.
- `timestamp` là thời điểm xử lý/nhận frame.
- `frame` là frame gốc hoặc frame đã chuẩn hóa theo quy ước nhóm.
- `landmarks` là kết quả từ `PoseLandmarkExtractor`.

### Backend sẽ dùng như thế nào?

```text
success, frame = camera.read()
packet = cv_pipeline.process(frame)
model_service.analyze(packet)
```

### Không được làm

- Không gọi model AI phân loại.
- Không quyết định cảnh báo.
- Không cập nhật giao diện.

---

## 5. Hợp đồng CV phải gửi cho AI

AI chỉ cần nhận một object:

```text
FramePacket
```

AI không được tự gọi lại camera hoặc MediaPipe.

CV phải bảo đảm:

- Tên các landmark cố định.
- Cách biểu diễn tọa độ cố định.
- Đơn vị tọa độ được ghi rõ.
- Thiếu landmark được biểu diễn thống nhất bằng `None`.
- Không đổi tên field giữa chừng nếu chưa báo backend.

## 6. Tiêu chí hoàn thành phần CV

- Camera mở/đọc/đóng được.
- Frame trả đúng kiểu và đúng thứ tự màu đã thống nhất.
- MediaPipe nhận được frame hợp lệ.
- Có thể lấy landmarks khi người ngồi trước camera.
- Không crash khi không thấy người hoặc thiếu landmark.
- `CVPipeline.process()` luôn trả `FramePacket` hoặc báo lỗi rõ ràng.
- Backend có thể gọi CV qua đúng một luồng:

```text
camera.read() → cv_pipeline.process(frame) → FramePacket
```
