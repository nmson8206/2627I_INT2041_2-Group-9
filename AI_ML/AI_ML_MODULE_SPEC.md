# Đặc tả module AI/ML

## Mục tiêu chung

AI/ML nhận `FramePacket` từ Computer Vision, tạo feature, dự đoán tư thế và trả `PostureResult` cho backend/UI.

```text
Offline (baseline SPD-YOLO): dataset_loader → feature_builder → baseline_model → evaluator
Offline (mô hình tư thế):    webcam_collector → posture_features → train_posture_model.py → models/posture6.joblib + reports/posture6_cv.*
Runtime (app, main.py):     FramePacket → posture6_service (posture_features → model → làm mượt 2 giây) → PostureResult
Runtime dự phòng:           FramePacket → model_service (luật V0 hoặc models/geometric_posture.joblib) → PostureResult
```

Các file dùng chung `FramePacket`, `PostureLabel` và `PostureResult` trong `backend/contracts.py`.

## `AI_ML/dataset_loader.py`

### Cần làm

- Đọc dữ liệu SPD-YOLO.
- Chuyển dữ liệu về một format thống nhất.
- Chia train/validation/test nếu cần.
- Ghi rõ format label và ý nghĩa các nhãn.

### Hàm bắt buộc

```text
load_dataset(path) → Dataset
split_dataset(dataset) → (train_data, validation_data, test_data)
```

Mỗi mẫu phải có dữ liệu đầu vào và label. Dữ liệu thiếu hoặc lỗi phải được bỏ qua hoặc báo lỗi rõ ràng. File này không mở camera, không gọi UI và không chạy khi mở ứng dụng.

## `AI_ML/feature_builder.py`

### Cần làm

- Nhận landmarks trong `FramePacket`.
- Tính/chọn các feature như tọa độ vai, tai, hông, góc cổ và góc lưng.
- Đưa feature về đúng thứ tự cố định.

### Hàm bắt buộc

```text
build_features(packet: FramePacket) → FeatureVector
```

Phải ghi rõ tên và thứ tự từng feature. Thứ tự lúc train và lúc chạy thật phải giống nhau. Thiếu landmark quan trọng thì trả kết quả không hợp lệ theo quy ước nhóm.

## `AI_ML/baseline_model.py`

### Cần làm

- Xây dựng model baseline.
- Huấn luyện, dự đoán, lưu và tải model.
- Lưu model vào thư mục `models/`.

### Hàm bắt buộc

```text
train(train_data) → TrainedModel
predict(model, features) → Prediction
save_model(model, path) → None
load_model(path) → TrainedModel
```

Training không được chạy mỗi lần mở app và không được phụ thuộc vào camera/UI.

## `AI_ML/posture_classifier.py`

### Cần làm

- Chuyển prediction hoặc feature thành nhãn tư thế chuẩn.

### Hàm bắt buộc

```text
classify(prediction) → PostureLabel
```

Chỉ trả `GOOD`, `BAD` hoặc `UNKNOWN`. Confidence thấp hoặc dữ liệu thiếu phải trả `UNKNOWN`. File này không phát cảnh báo và không gọi UI.

## `AI_ML/model_service.py`

### Cần làm

Đây là cửa vào duy nhất để backend gọi AI runtime. File này tải model một lần, gọi feature builder, model và classifier, sau đó tạo `PostureResult`.

### Hàm bắt buộc

```text
analyze(packet: FramePacket) → PostureResult
close() → None
```

`PostureResult` phải có:

```text
label: GOOD | BAD | UNKNOWN
confidence: float trong khoảng 0.0–1.0
neck_angle: float | None
back_angle: float | None
message: str
timestamp: float
```

Không đủ dữ liệu thì trả `UNKNOWN`, confidence `0.0`, góc là `None`. Backend sẽ gọi:

```text
packet = cv_pipeline.process(frame)
result = model_service.analyze(packet)
```

File này không tự mở camera, không tự chạy vòng lặp, không tự gọi UI và không tự quyết định cảnh báo theo thời gian.

## `AI_ML/evaluator.py`

### Cần làm

- Đánh giá model trên test set.
- Tính Precision, Recall, F1-score và sai số tọa độ landmark nếu có dữ liệu phù hợp.
- Có thể thêm Accuracy và Confusion Matrix.

### Hàm bắt buộc

```text
evaluate(model, test_data) → EvaluationReport
```

Chạy riêng khi đánh giá, không gọi trong vòng lặp theo dõi thời gian thực. Kết quả lưu vào `reports/`.

## Mô hình nhiều tư thế (bản app đang dùng)

### `AI_ML/webcam_collector.py`

Thu dữ liệu bằng webcam laptop: GOOD và 6 tư thế xấu `FORWARD_HEAD`, `HEAD_TILT`, `SHOULDER_LEAN`,
`LEAN_SIDE`, `LEAN_BACK`, `SLOUCH` (thu riêng cho đa dạng; khi train gộp còn 4 tư thế xấu, xem
`train_posture_model.py`). Chỉ lưu toạ độ 33 điểm MediaPipe, không lưu ảnh.
File ra `data/posture_landmarks_6/<mã người>_<ánh sáng>_<thời gian>.csv`, nộp lên nhánh `data`
bằng `--nop`. Cách thu xem `DATA_COLLECTION_GUIDE.md`.

### `AI_ML/posture_features.py`

Feature dùng chung lúc train và lúc chạy app, thứ tự cố định `FEATURE_NAMES` (11 feature):

| # | Tên | Ý nghĩa |
|---|---|---|
| 1 | `shoulder_tilt_deg` | góc lệch đường nối hai vai so với phương ngang |
| 2 | `eye_tilt_deg` | góc lệch đường nối hai mắt |
| 3 | `neck_lateral_deg` | góc lệch của đoạn giữa vai → giữa mắt so với phương thẳng đứng |
| 4 | `eye_height` | độ cao mắt trên vai / độ rộng vai |
| 5 | `face_scale` | khoảng cách hai mắt / độ rộng vai |
| 6 | `rel_shoulder_width` | độ rộng vai / độ rộng vai lúc GOOD |
| 7 | `rel_shoulder_drop` | vai tụt xuống so với lúc GOOD / độ rộng vai lúc GOOD |
| 8 | `ear_shoulder_height` | độ cao tai trên vai / độ rộng vai |
| 9 | `rel_shoulder_shift` | độ dịch ngang của giữa vai so với lúc GOOD / độ rộng vai lúc GOOD |
| 10 | `head_offset` | độ lệch ngang của mũi khỏi giữa vai / độ rộng vai |
| 11 | `mouth_shoulder_height` | độ cao giữa miệng trên vai / độ rộng vai |

Feature 6–9 cần mốc lúc ngồi GOOD của chính người dùng (`make_baseline`). Thiếu mắt hoặc vai
(visibility < 0.5) thì không có feature. Thiếu tai, mũi hoặc miệng thì feature 8, 10, 11 lấy theo mốc.
Mũi và miệng không có trong `PoseLandmarks` nên lấy từ `FramePacket.raw_landmarks` (33 điểm).

### `train_posture_model.py`

Train từ `data/posture_landmarks_6/*.csv`. Trước khi train gộp nhãn (`MERGED_POSTURES`):
`SHOULDER_LEAN` vào `LEAN_SIDE` ("lệch người", vì mỗi người làm hai tư thế này một kiểu) và
`SLOUCH` vào `FORWARD_HEAD` ("cúi / gù người về trước", vì webcam trước mặt chỉ thấy từ vai trở lên
nên gù lưng gần như trùng đầu đưa ra trước). Chọn mô hình theo F1 macro kiểm định chéo
(để riêng từng người khi có ≥ 2 người), lưu `models/posture6.joblib` và báo cáo
Precision/Recall/F1 từng tư thế, GOOD/BAD và ma trận nhầm lẫn vào `reports/posture6_cv.txt` / `.json`.

### `AI_ML/posture6_service.py`

`Posture6Classifier().analyze(packet) → PostureResult`, `close()`, `recalibrate()`.

- Vài giây đầu mỗi phiên là bước hiệu chỉnh: lấy mốc từ các khung mà luật V0 cho là GOOD,
  trong lúc đó trả kết quả của luật V0 kèm lời nhắc ngồi thẳng.
- Sau đó: 11 feature → model → trung bình xác suất trong 2 giây. GOOD nếu P(GOOD) cao hơn tổng xác suất các tư thế xấu, ngược lại BAD với tư thế chi tiết là tư thế xấu có xác suất cao nhất. Bên thắng dưới 0.6 thì `UNKNOWN`.
- `label` vẫn chỉ là `GOOD` / `BAD` / `UNKNOWN`. Tư thế chi tiết nằm ở `posture_type`, lời nhắc ở `message`.
  `posture_type` của model hiện tại: `GOOD`, `FORWARD_HEAD` (cúi / gù người về trước), `HEAD_TILT`,
  `LEAN_SIDE` (lệch người), `LEAN_BACK`.
- Không tải được model thì dùng luật V0 cho cả phiên, app không crash.

`models/posture6.joblib` được đưa lên git (các model khác trong `models/` bị `.gitignore`), nên pull về là
app có model. Train lại bằng `python train_posture_model.py` thì commit luôn file model mới.

### `AI_ML/landmark_stability.py`

Đo độ rung của điểm mốc MediaPipe trong các lượt GOOD: trung vị khoảng dịch chuyển
giữa hai mẫu liên tiếp (0.2 giây), theo pixel và theo độ rộng vai, cho mũi, mắt, tai, vai,
tách theo điều kiện ánh sáng. Chạy `python -m AI_ML.landmark_stability`, kết quả ở
`reports/landmark_stability.txt` / `.json`.

### `AI_ML/landmark_annotator.py`

Sai số toạ độ điểm mốc so với điểm do người click tay (ground truth):
`chup` chụp ảnh webcam 640x480, `gan` click 7 điểm (mũi, mắt, tai, vai; tool không hiện điểm
MediaPipe để người gán không bị ảnh hưởng), `danh_gia` chạy MediaPipe Pose cùng cấu hình app và
tính MAE, RMSE, độ lệch trung bình dx/dy, sai số theo độ rộng vai, PCK@0.05/0.10 vào
`reports/landmark_error.txt` / `.json`. Ảnh và nhãn nằm trong `data/landmark_gt/`, không đưa lên git.

## Hợp đồng AI phải giữ nguyên

CV gửi sang AI:

```text
FramePacket
```

AI trả về backend/UI:

```text
PostureResult
```

Backend không gọi trực tiếp `baseline_model.py`, `feature_builder.py`, `posture_features.py` hoặc `posture_classifier.py`; chỉ gọi một bộ phân loại có `analyze(packet)` và `close()`: `posture6_service.Posture6Classifier` (app dùng) hoặc `model_service` (dự phòng).

## Tiêu chí hoàn thành

- Đọc được SPD-YOLO hoặc dữ liệu mẫu đã thống nhất.
- Feature lúc train và runtime có cùng thứ tự.
- Có model baseline trong `models/`.
- `model_service.analyze(packet)` luôn trả đúng `PostureResult`.
- Dữ liệu thiếu hoặc confidence thấp không làm app crash.
- Có báo cáo Precision, Recall, F1-score (`reports/baseline_hog_svm_eval.*`, `reports/geometric_posture_cv.*`, `reports/posture6_cv.*`).
- Có báo cáo sai số toạ độ điểm mốc (`reports/landmark_error.*`) và độ ổn định điểm mốc (`reports/landmark_stability.*`).
- Training/evaluation tách khỏi runtime desktop.
