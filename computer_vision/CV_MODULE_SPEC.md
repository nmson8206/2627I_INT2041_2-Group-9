# Đặc tả module Computer Vision

## Mục tiêu chung

Module Computer Vision nhận ảnh từ camera, tiền xử lý ảnh và lấy các điểm mốc cơ thể bằng MediaPipe. Module này **không tự phân loại GOOD/BAD, không tự cảnh báo và không tự cập nhật UI**.

### Luồng xử lý và trách nhiệm điều phối

Backend chịu trách nhiệm điều khiển vòng đời camera và gọi các chức năng của module Computer Vision.

Module `CVPipeline` chỉ chịu trách nhiệm xử lý frame do Backend cung cấp, không trực tiếp mở, đọc hoặc đóng camera.

Luồng xử lý được thống nhất như sau:

```text
Backend Controller
    |
    |-- CameraManager.open()
    |
    |-- CameraManager.read() → frame BGR
    |
    |-- CVPipeline.process(frame)
    |      |
    |      |-- FramePreprocessor.preprocess(frame)
    |      |
    |      |-- FramePreprocessor.prepare_for_pose(frame)
    |      |
    |      |-- PoseLandmarkExtractor.extract(rgb_frame)
    |      |
    |      |-- Đóng gói FramePacket
    |
    |-- ModelService.analyze(packet)
    |
    |-- Xử lý kết quả AI và chuyển tới UI
    |
    |-- CameraManager.release() khi kết thúc
```

`CameraManager` và `CVPipeline` là hai thành phần độc lập được Backend sử dụng. CV không chịu trách nhiệm phân loại tư thế, phát cảnh báo hoặc cập nhật giao diện.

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
prepare_for_pose(frame, max_side=None) → rgb_frame
```

### Kết quả yêu cầu

- `preprocess(frame)` nhận ảnh BGR từ OpenCV và trả về ảnh BGR đã được tiền xử lý.
- `prepare_for_pose(frame, max_side=None)` nhận ảnh BGR, thu nhỏ giữ nguyên tỉ lệ để
  cạnh dài không vượt quá `max_side` (mặc định 640; `0` hoặc `None` để tắt thu nhỏ)
  rồi trả ảnh RGB để sử dụng với MediaPipe. Chỉ dùng cho nhánh inference;
  `FramePacket.frame` vẫn là ảnh gốc đủ kích thước theo bảng ở mục 4.
- Ảnh đầu vào và đầu ra phải là `numpy.ndarray`, có kiểu dữ liệu `uint8` và 3 kênh màu.
- Mặc định không lật ảnh ngang. Chỉ thực hiện lật ảnh khi có yêu cầu thống nhất từ nhóm.
- Chỉ resize ảnh khi cần thiết và phải thống nhất kích thước đầu ra.
- Không được chỉnh sửa trực tiếp mảng ảnh đầu vào.
- Nếu frame là `None`, rỗng hoặc sai định dạng thì phải phát sinh `ValueError` với thông báo rõ ràng.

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

### Quy ước xử lý landmark bị thiếu

- Nếu MediaPipe không phát hiện được người, `extract(frame)` trả về `None`.
- Nếu phát hiện được người nhưng một hoặc nhiều điểm mốc không đủ độ tin cậy, hàm vẫn trả về `PoseLandmarks`; các trường tương ứng với điểm không đủ tin cậy được gán `None`.
- Mỗi landmark hợp lệ được biểu diễn bằng `Landmark(x, y, visibility)` trong `backend/contracts.py`.
- `x`, `y` là tọa độ chuẩn hóa trong khoảng từ `0.0` đến `1.0`, tính từ góc trên bên trái ảnh.
- `visibility` là độ tin cậy về khả năng điểm mốc đang hiển thị, trong khoảng từ `0.0` đến `1.0`.
- Ngưỡng `visibility` tối thiểu được thống nhất là `0.5`. Điểm có `visibility` thấp hơn ngưỡng này được xem là không đủ tin cậy và biểu diễn bằng `None`.
- Nếu MediaPipe trả tọa độ nằm ngoài khoảng `[0.0, 1.0]`, điểm đó được xem là không hợp lệ và biểu diễn bằng `None`.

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

`CVPipeline.process(frame)` nhận một frame BGR hợp lệ và trả về đối tượng `FramePacket` được định nghĩa trong `backend/contracts.py`.

Các trường của `FramePacket` được thống nhất như sau:

| Trường | Kiểu dữ liệu | Quy định |
|---|---|---|
| `frame_id` | `int` | Bắt đầu từ 0 và tăng 1 sau mỗi lần xử lý thành công |
| `timestamp` | `float` | Thời điểm bắt đầu xử lý frame, lấy bằng `time.time()`, đơn vị giây |
| `frame` | `numpy.ndarray` | Ảnh BGR, `uint8`, 3 kênh màu, giữ nguyên kích thước và nội dung của frame đầu vào |
| `landmarks` | `PoseLandmarks \| None` | Kết quả trích xuất điểm mốc hoặc `None` nếu không phát hiện được người |

**Quy định xử lý lỗi:**

- Nếu frame đầu vào không hợp lệ, `process(frame)` phải phát sinh `ValueError`.
- Nếu không phát hiện được người, hàm vẫn trả về `FramePacket` hợp lệ với `landmarks=None`.
- Nếu MediaPipe gặp lỗi thực thi, lỗi phải được chuyển tới Backend để xử lý, không được tự ý thay thế bằng kết quả giả.
- `CVPipeline` không được tự mở camera, gọi AI hoặc cập nhật UI.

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

### Quy định hợp đồng dữ liệu giữa CV và AI

Module AI nhận duy nhất một đối tượng `FramePacket` từ Backend và không được trực tiếp gọi camera hoặc MediaPipe.

CV phải bảo đảm:

- Sử dụng đúng các kiểu dữ liệu `Landmark`, `PoseLandmarks` và `FramePacket` được định nghĩa trong `backend/contracts.py`.
- Tên các điểm mốc phải thống nhất với các trường trong `PoseLandmarks`.
- Tọa độ `x`, `y` được chuẩn hóa theo kích thước ảnh, với gốc tọa độ ở góc trên bên trái.
- Điểm mốc không đủ tin cậy phải được biểu diễn bằng `None`.
- Nếu không phát hiện được người, `FramePacket.landmarks` phải là `None`.
- `FramePacket.frame` luôn là ảnh BGR.
- Không được tự ý thay đổi tên trường, kiểu dữ liệu hoặc ý nghĩa của các trường trong contract.

**Quy định thay đổi contract:**

Mọi thay đổi liên quan đến `backend/contracts.py` phải được thống nhất với Backend/Integration Lead và thông báo cho các thành viên phụ trách AI, CV và UI trước khi áp dụng.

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

### Kiểm thử nghiệm thu module CV

Module CV được xem là hoàn thành phiên bản đầu tiên khi vượt qua các trường hợp kiểm thử sau:

| Mã | Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|---|
| CV-01 | Camera hoạt động bình thường | `open()` trả `True`, `read()` trả frame BGR hợp lệ |
| CV-02 | Không thể mở camera | `open()` trả `False`, không làm ứng dụng crash |
| CV-03 | Đọc frame thất bại | `read()` trả `(False, None)` |
| CV-04 | Không có người trong ảnh | `FramePacket.landmarks = None` |
| CV-05 | Có người trong ảnh | Trả về các landmark hợp lệ khi MediaPipe nhận diện được |
| CV-06 | Một landmark có `visibility < 0.5` | Trường landmark tương ứng là `None` |
| CV-07 | Frame đầu vào là `None` | Phát sinh `ValueError` |
| CV-08 | Gọi `release()` khi camera chưa mở | Không phát sinh lỗi |
| CV-09 | Xử lý nhiều frame liên tiếp | `frame_id` tăng đúng quy định |
| CV-10 | Backend nhận `FramePacket` | Đọc được đầy đủ các trường theo contract |

Các kiểm thử sử dụng camera thật được thực hiện khi có thiết bị phù hợp. Các kiểm thử xử lý dữ liệu có thể sử dụng frame mẫu hoặc dữ liệu giả để chạy tự động.
