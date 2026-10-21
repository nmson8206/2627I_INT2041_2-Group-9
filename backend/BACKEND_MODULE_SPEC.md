# Đặc tả module Backend/Integration

## Mục tiêu

Backend nối `computer_vision`, `AI_ML` và `ui`. Backend không tự tính landmarks, không huấn luyện model và không dựng layout giao diện.

Luồng runtime:

```text
UI Start → AppController → MonitorWorker → Camera → CV → AI
→ AlertPolicy + SessionTracker → UI
```

## `backend/contracts.py`

Định nghĩa kiểu dữ liệu dùng chung. Cả nhóm phải dùng cùng các kiểu này:

```text
PostureLabel: GOOD | BAD | UNKNOWN
PoseLandmarks: các điểm mốc cơ thể và visibility
FramePacket: frame_id, timestamp, frame, landmarks
PostureResult: label, confidence, neck_angle, back_angle, message, timestamp
SessionStatistics: thời gian phiên, thời gian GOOD/BAD/UNKNOWN, số cảnh báo
AppSettings: camera_index, warning_after_seconds, target_fps, model_path
```

`confidence` nằm trong khoảng `0.0–1.0`; landmark thiếu dùng `None`.

## `backend/settings.py`

Quản lý cấu hình chung, không mở camera và không tải model.

```text
load() → AppSettings
save(settings) → None
```

Cấu hình tối thiểu: camera index, thời gian cảnh báo, FPS, đường dẫn model và tùy chọn system tray.

## `backend/alert_policy.py`

Quyết định khi nào tư thế BAD kéo dài đủ lâu để cảnh báo.

```text
update(result: PostureResult, now: float) → bool
reset() → None
```

BAD bắt đầu/tiếp tục bộ đếm. BAD đủ số giây trả `True`. GOOD hoặc UNKNOWN reset bộ đếm và trả `False`. File này không gọi UI.

## `backend/session_tracker.py`

Tính thống kê của phiên theo dõi.

```text
start() → SessionStatistics
update(result, now) → SessionStatistics
add_warning() → None
finish() → SessionStatistics | None
reset() → None
```

Theo dõi thời lượng phiên, thời gian GOOD/BAD/UNKNOWN, tỷ lệ GOOD và số lần cảnh báo. File này không tự lưu file.

## `backend/session_repository.py`

Lưu/đọc thống kê session ở `data/sessions.json`; sau này có thể thay bằng SQLite.

```text
save(statistics: SessionStatistics) → None
list_all() → list[SessionStatistics]
```

Không chứa logic cảnh báo và không gọi UI.

## `backend/monitor_worker.py`

Chạy pipeline ở luồng nền để UI không bị đơ.

```text
camera.read()
→ cv_pipeline.process(frame)
→ model_service.analyze(packet)
→ alert_policy.update(result)
→ session_tracker.update(result)
```

Nhận `CameraManager`, `CVPipeline`, `ModelService`, `AlertPolicy` và `SessionTracker`.

```text
run() → None
stop() → SessionStatistics | None
```

Phải phát ra `frame_ready`, `result_ready`, `warning_ready`, `statistics_ready`, `error_occurred`. Khi dừng phải release camera và close model. Không cập nhật trực tiếp Qt widget trong worker.

## `backend/app_controller.py`

Điều phối lệnh UI và kết quả worker.

```text
start_monitoring() → None
stop_monitoring() → None
toggle_pause() → None
```

Nhận `start_requested`, `stop_requested`, `pause_requested`, `settings_changed`. Khi stop phải dừng worker, lưu session và báo UI chuyển về trạng thái dừng.

## `backend/dependency_container.py`

Tạo mỗi runtime object đúng một lần:

```text
CameraManager, CVPipeline, ModelService, AlertPolicy,
SessionTracker, SessionRepository, MonitorWorker
```

```text
build_dependencies(settings: AppSettings) → ApplicationDependencies
```

Mục đích là tránh tạo trùng camera, model hoặc repository.

## `main.py` ở thư mục gốc

Điểm khởi chạy duy nhất:

```text
QApplication
→ AppSettings
→ MainWindow
→ dependency container
→ AppController
→ nối signal
→ event loop
```

Khi đóng app: stop worker, lưu session, release camera, close model và đóng file/database. `main.py` không chứa thuật toán AI/CV hoặc code layout dài.

## Hợp đồng với module khác

CV cung cấp:

```text
cv_pipeline.process(frame) → FramePacket
```

AI cung cấp:

```text
model_service.analyze(packet) → PostureResult
model_service.close() → None
```

UI cung cấp các hàm `show_frame`, `show_result`, `show_warning`, `show_statistics`, `show_error`, `set_monitoring` và phát các signal start/stop/pause.

## Tiêu chí hoàn thành

- Start mở camera và chạy được pipeline.
- Frame đi qua CV rồi AI và trở về UI đúng kiểu.
- BAD đủ thời gian thì cảnh báo; GOOD/UNKNOWN reset cảnh báo.
- Stop lưu session và giải phóng tài nguyên.
- Lỗi camera/model hiện được lên UI.
- Cấu hình và session được lưu cục bộ.
