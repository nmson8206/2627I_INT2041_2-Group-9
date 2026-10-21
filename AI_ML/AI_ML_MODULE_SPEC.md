# Đặc tả module AI/ML

## Mục tiêu chung

AI/ML nhận `FramePacket` từ Computer Vision, tạo feature, dự đoán tư thế và trả `PostureResult` cho backend/UI.

```text
Offline: dataset_loader → feature_builder → baseline_model → evaluator
Runtime: FramePacket → feature_builder → model_service → posture_classifier → PostureResult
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

## Hợp đồng AI phải giữ nguyên

CV gửi sang AI:

```text
FramePacket
```

AI trả về backend/UI:

```text
PostureResult
```

Backend không gọi trực tiếp `baseline_model.py`, `feature_builder.py` hoặc `posture_classifier.py`; chỉ gọi `model_service.py`.

## Tiêu chí hoàn thành

- Đọc được SPD-YOLO hoặc dữ liệu mẫu đã thống nhất.
- Feature lúc train và runtime có cùng thứ tự.
- Có model baseline trong `models/`.
- `model_service.analyze(packet)` luôn trả đúng `PostureResult`.
- Dữ liệu thiếu hoặc confidence thấp không làm app crash.
- Có báo cáo Precision, Recall, F1-score.
- Training/evaluation tách khỏi runtime desktop.
