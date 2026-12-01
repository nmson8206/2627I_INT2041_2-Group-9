# Đặc tả module Backend/Integration

Phiên bản cập nhật: 02/12/2026 — PostureAI, commit tham chiếu `4248064`.

## Mục tiêu

Backend nối `computer_vision`, `AI_ML` và `ui`, chịu trách nhiệm quản lý vòng đời phiên theo dõi, cấu hình ứng dụng, cảnh báo tư thế và lịch sử sử dụng.

Backend không tự tính landmarks, không huấn luyện model và không dựng layout giao diện.

Luồng runtime:

```text
UI Start → AppController → MonitorWorker
                              ├─ Camera → CVPipeline → Posture6Classifier
                              │                         ├─ posture_ready
                              │                         └─ AlertPolicy → alert_triggered
                              └─ frame_ready (preview)
                                      ↓ Qt signals
                           AppController → SessionTracker → UI
                                         → SessionRepository
```

Camera, CV và AI chạy trong worker. Việc điều phối trạng thái, cập nhật thống kê và giao tiếp với giao diện được thực hiện bởi AppController.

Luồng hiển thị preview được tách biệt với luồng đánh giá tư thế, cho phép ứng dụng tiếp tục theo dõi khi cửa sổ được thu nhỏ.

## `backend/contracts.py`

Định nghĩa các kiểu dữ liệu dùng chung giữa các module.

```text
PostureLabel: GOOD | BAD | UNKNOWN

Landmark:
    x, y, visibility, z

PoseLandmarks:
    left_eye, right_eye,
    left_ear, right_ear,
    left_shoulder, right_shoulder,
    left_hip, right_hip

FramePacket:
    frame_id, timestamp, frame,
    landmarks, raw_landmarks

PostureResult:
    frame_id, timestamp, label, confidence,
    neck_angle, back_angle, message, posture_type

SessionStatistics:
    started_at, ended_at, total_seconds,
    good_seconds, bad_seconds, unknown_seconds,
    warning_count, good_percentage

AppSettings:
    warning_after_seconds,
    warning_cooldown_seconds,
    camera_index, target_fps,
    model_path, enable_system_tray
```

### Ràng buộc dữ liệu

- `confidence` phải hữu hạn và nằm trong khoảng [0, 1].
- Landmark hoặc thông tin góc không có dữ liệu có thể nhận giá trị `None`.
- `posture_type` mô tả loại tư thế chi tiết do AI trả về.
- Backend sử dụng `PostureLabel` để quyết định cảnh báo, không tự phân loại tư thế.
- `camera_index` phải là số nguyên không âm.
- `target_fps` phải là số nguyên dương.
- Thời gian cảnh báo và cooldown phải hữu hạn, không âm.
- `model_path` phải là chuỗi không rỗng.
- `enable_system_tray` phải có kiểu boolean.

### Cấu hình mặc định

| Thuộc tính | Giá trị mặc định |
|---|---|
| warning_after_seconds | 3.0 giây |
| warning_cooldown_seconds | 10.0 giây |
| camera_index | 0 |
| target_fps | 15 |
| model_path | models/posture6.joblib |
| enable_system_tray | False |

Hai giá trị thời gian mặc định được cung cấp thông qua `AppController.default_settings()`.

## `backend/settings.py`

`SettingsRepository` chịu trách nhiệm đọc, kiểm tra và lưu cấu hình ứng dụng dưới dạng JSON cục bộ.

Không mở camera, tải model hoặc điều khiển giao diện.

### Giao diện

```text
load(defaults: AppSettings) → AppSettings

save(settings: AppSettings) → None
```

### Quy tắc hoạt động

- Nếu file cấu hình không tồn tại hoặc rỗng, sử dụng cấu hình mặc định.
- Nếu file tồn tại, đọc các trường được `AppSettings` hỗ trợ.
- Ghép dữ liệu đã lưu với cấu hình mặc định để bổ sung các trường còn thiếu.
- Kiểm tra kiểu dữ liệu và tính hợp lệ thông qua `AppSettings`.
- Các trường không còn được hỗ trợ sẽ bị bỏ qua.

Để đảm bảo tương thích với phiên bản cũ, đường dẫn:

```text
models/posture_model.joblib
```

được chuyển sang đường dẫn mặc định hiện hành:

```text
models/posture6.joblib
```

khi đọc cấu hình.

Các đường dẫn model tùy chỉnh khác được giữ nguyên.

### Lưu cấu hình

Cấu hình được ghi vào file tạm trước khi thay thế file đích nhằm giảm nguy cơ làm hỏng dữ liệu khi thao tác ghi thất bại.

File tạm phải được dọn dẹp sau khi hoàn thành thao tác.

Nếu đọc cấu hình thất bại khi khởi động, ứng dụng sử dụng cấu hình mặc định và thông báo cho người dùng.

Nếu lưu cấu hình thất bại trong quá trình sử dụng, giữ nguyên cấu hình đang áp dụng.

Cấu hình được đọc trước khi khởi tạo AI engine. AppController nhận cùng bộ cấu hình ban đầu để đảm bảo tính nhất quán giữa cấu hình và model đang sử dụng.

## `backend/alert_policy.py`

`AlertPolicy` quyết định thời điểm phát cảnh báo dựa trên kết quả đánh giá tư thế, thời gian BAD tích lũy và khoảng cách tối thiểu giữa hai lần cảnh báo.

Module không trực tiếp gọi UI hoặc điều khiển camera.

### Giao diện

```text
update(result: PostureResult, now=None) → bool

evaluate(is_bad, now=None) → bool

mark_unknown(now=None) → bool

reset() → None
```

Thời gian được tính bằng đồng hồ monotonic để tránh ảnh hưởng từ việc thay đổi đồng hồ hệ thống.

Tham số `now` có thể được truyền trực tiếp để phục vụ kiểm thử.

### Quy tắc cảnh báo

| Trạng thái | Hành vi |
|---|---|
| GOOD | Reset bộ đếm BAD và trạng thái UNKNOWN, không cảnh báo. |
| BAD | Bắt đầu hoặc tiếp tục tích lũy thời gian BAD. |
| UNKNOWN dưới 1 giây | Tạm dừng bộ đếm BAD, giữ phần thời gian đã tích lũy nếu BAD xuất hiện trở lại trước ngưỡng. |
| UNKNOWN từ 1 giây trở lên | Reset chuỗi BAD trước đó. |

Cảnh báo chỉ được phát khi đồng thời thỏa mãn:

- Kết quả hiện tại là BAD.
- Thời gian BAD tích lũy đạt ngưỡng cảnh báo.
- Khoảng thời gian từ cảnh báo gần nhất đạt ngưỡng cooldown.

UNKNOWN không trực tiếp tạo cảnh báo.

### Xử lý UNKNOWN ngắn hạn

Trong quá trình theo dõi, AI có thể tạm thời không xác định được tư thế do landmark bị che khuất, độ tin cậy thấp hoặc mất hình ảnh camera.

Nếu khoảng UNKNOWN ngắn hơn 1 giây, hệ thống giữ lại thời gian BAD đã tích lũy trước đó.

Thời gian UNKNOWN không được cộng vào thời gian BAD.

Ví dụ với ngưỡng cảnh báo 3 giây:

| Thời điểm | Trạng thái | Hành vi |
|---|---|---|
| 0.0s | BAD | Bắt đầu bộ đếm |
| 2.0s | UNKNOWN | Tạm dừng bộ đếm |
| 2.5s | BAD | Tiếp tục bộ đếm |
| 3.0s | BAD | Chưa đủ thời gian cảnh báo |
| 3.5s | BAD | Đủ 3 giây BAD tích lũy |

Nếu khoảng UNKNOWN kéo dài từ 1 giây trở lên, chuỗi BAD cũ bị hủy và hệ thống bắt đầu bộ đếm mới khi nhận BAD tiếp theo.

Ngưỡng 1 giây là tham số thiết kế của hệ thống, không phải ngưỡng y khoa đã được xác thực.

Cơ chế này xử lý các khoảng UNKNOWN được quan sát thông qua kết quả AI hoặc lỗi đọc camera, không tự suy diễn trạng thái trong trường hợp không có mẫu đầu vào.

### Cooldown

Cooldown giới hạn tần suất cảnh báo nhằm tránh làm phiền người dùng liên tục.

Giá trị mặc định là 10 giây.

Cooldown được tính theo thời gian thực trôi qua giữa hai lần cảnh báo, không phải thời gian BAD tích lũy.

GOOD reset chuỗi BAD nhưng không xóa thời điểm cảnh báo gần nhất.

`reset()` xóa toàn bộ trạng thái theo dõi BAD, UNKNOWN và mốc cooldown.

## `backend/session_tracker.py`

`SessionTracker` chịu trách nhiệm tính toán thống kê của một phiên theo dõi.

Module được quản lý bởi AppController, không trực tiếp lưu database hoặc điều khiển UI.

### Giao diện

```text
start(now=None) → None

update(result, now) → None

add_warning() → None

pause(now=None) → None

resume(now=None) → None

snapshot(now=None) → SessionStatistics

finish(now=None) → SessionStatistics | None

reset() → None
```

### Dữ liệu thống kê

- Thời điểm bắt đầu phiên.
- Thời điểm kết thúc phiên.
- Tổng thời gian theo dõi.
- Thời gian tư thế GOOD.
- Thời gian tư thế BAD.
- Thời gian UNKNOWN.
- Tỷ lệ thời gian GOOD.
- Tổng số cảnh báo.

### Quy tắc hoạt động

- Tích lũy thời gian theo nhãn tư thế gần nhất đã nhận.
- Sử dụng thời gian monotonic để tính khoảng thời gian.
- Sử dụng thời gian hệ thống cho mốc bắt đầu và kết thúc phiên.
- Không tính thời gian tạm dừng vào tổng thời gian theo dõi.
- Không tính khoảng thời gian trước khi nhận nhãn tư thế đầu tiên.
- Khi resume, không kéo dài nhãn tư thế trước lúc pause sang khoảng thời gian mới.
- Chỉ tăng số cảnh báo khi phiên đang hoạt động và không tạm dừng.
- `snapshot()` trả về thống kê hiện tại mà không thay đổi bộ đếm.
- `finish()` trả về thống kê cuối phiên và reset tracker.

### Công thức thống kê

```text
total_seconds =
    good_seconds + bad_seconds + unknown_seconds
```

```text
good_percentage =
    good_seconds / total_seconds × 100
```

Nếu tổng thời gian bằng 0, `good_percentage` bằng 0.

Tỷ lệ GOOD phản ánh kết quả phân loại của AI trong phiên theo dõi, không phải độ chính xác của mô hình so với ground truth.

Lỗi đọc camera không tự tạo một `PostureResult` UNKNOWN cho SessionTracker. Do đó, trong khoảng mất mẫu, thống kê có thể tiếp tục phản ánh nhãn gần nhất.

## `backend/session_repository.py`

`SessionRepository` chịu trách nhiệm lưu trữ và truy xuất lịch sử các phiên theo dõi.

Sử dụng SQLite thay cho phương án lưu JSON trong thiết kế ban đầu.

### Giao diện

```text
save_session(summary: dict) → int

get_all_sessions() → list[dict]

get_session(session_id: int) → dict | None

delete_session(session_id: int) → bool
```

### Cấu trúc dữ liệu

Database: `sessions.db`

Bảng: `sessions`

| Trường | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| id | INTEGER | Khóa chính của phiên |
| created_at | TEXT | Thời điểm lưu phiên theo UTC |
| total_time | REAL | Tổng thời gian theo dõi |
| good_time | REAL | Thời gian GOOD |
| bad_time | REAL | Thời gian BAD |
| unknown_time | REAL | Thời gian UNKNOWN |
| good_percentage | REAL | Tỷ lệ thời gian GOOD |
| alert_count | INTEGER | Số lần cảnh báo |

### Quy tắc hoạt động

- Tự tạo thư mục lưu trữ và bảng dữ liệu nếu chưa tồn tại.
- Lưu dữ liệu khi phiên theo dõi kết thúc.
- Truy xuất lịch sử theo thứ tự mới nhất trước.
- Sử dụng câu lệnh SQL tham số hóa.
- Sử dụng giao dịch SQLite để đảm bảo tính nhất quán khi ghi dữ liệu.
- Đóng kết nối database sau khi thao tác hoàn thành, kể cả khi phát sinh lỗi.
- Không chứa logic cảnh báo.
- Không trực tiếp cập nhật UI.

AppController chịu trách nhiệm chuyển `SessionStatistics` thành cấu trúc dictionary phù hợp trước khi lưu.

## `backend/monitor_worker.py`

`MonitorWorker` kế thừa `QThread`, chịu trách nhiệm thực thi pipeline theo dõi tư thế trong luồng nền.

Mục đích là tránh để quá trình đọc camera, xử lý CV và AI làm gián đoạn luồng giao diện.

Worker nhận:

- AppSettings.
- CVPipeline.
- AI engine.

Worker tạo và quản lý CameraManager và AlertPolicy trong vòng đời của mình.

SessionTracker được quản lý bởi AppController, không phải MonitorWorker.

### Giao diện

```text
run() → None

stop() → None

update_alert_settings(w_time, cooldown_s) → None

set_preview_enabled(enabled: bool) → None
```

### Luồng xử lý

```text
Áp dụng cấu hình cảnh báo đang chờ
    ↓
CameraManager.read()
    ↓
Phát preview nếu được phép
    ↓
CVPipeline.process(frame)
    ↓
FramePacket
    ↓
AI engine.analyze(packet)
    ↓
PostureResult
    ↓
Phát posture_ready
    ↓
AlertPolicy.update(result)
    ↓
Phát alert_triggered nếu đủ điều kiện
    ↓
Chờ phần thời gian còn lại của chu kỳ
```

### Qt signals

| Signal | Dữ liệu | Mục đích |
|---|---|---|
| camera_opened | Không có | Xác nhận mở camera thành công |
| frame_ready | QImage | Cập nhật preview |
| posture_ready | PostureResult | Gửi kết quả tư thế |
| alert_triggered | str | Gửi thông báo cảnh báo |
| error_occurred | str | Thông báo lỗi |
| finished | Không có | Xác nhận worker kết thúc |

`finished` là signal được cung cấp bởi QThread.

Worker không trực tiếp cập nhật Qt widget.

### Kiểm soát FPS

Tốc độ xử lý mục tiêu được xác định bởi:

```text
frame_interval = 1 / target_fps
```

Giá trị `target_fps` mặc định là 15 FPS.

Sau mỗi vòng lặp, worker chờ phần thời gian còn lại của chu kỳ nếu quá trình xử lý hoàn thành sớm.

FPS thực tế phụ thuộc vào tốc độ camera, CV, AI và khả năng lập lịch của hệ điều hành.

### Tối ưu preview

Preview không cần cập nhật với cùng tần suất xử lý của pipeline.

Worker giới hạn tốc độ preview tối đa 10 FPS:

```text
preview_fps = min(target_fps, 10)
```

Khi preview được bật:

- Chỉ chuyển đổi frame thành QImage khi đến thời điểm cập nhật.
- Sao chép dữ liệu QImage trước khi gửi sang luồng giao diện.
- Phát signal `frame_ready`.

Khi preview bị tắt:

- Không tạo QImage phục vụ preview.
- Không phát signal `frame_ready`.
- Camera tiếp tục hoạt động.
- CV và AI tiếp tục xử lý.
- Kết quả tư thế và cảnh báo vẫn được gửi.
- Thống kê phiên tiếp tục được cập nhật thông qua AppController.

Việc giới hạn preview không làm thay đổi FPS mục tiêu của pipeline CV/AI.

### Xử lý lỗi camera

Nếu không mở được camera, worker phát `error_occurred` và kết thúc.

Nếu đọc frame thất bại:

- Tăng bộ đếm lỗi liên tiếp.
- Gọi `AlertPolicy.mark_unknown()`.
- Không thực hiện phân tích CV/AI trên frame không hợp lệ.
- Không coi lỗi camera là tư thế GOOD.

Nếu đọc frame thành công, reset bộ đếm lỗi liên tiếp.

Nếu đọc camera thất bại 10 lần liên tiếp, worker phát thông báo lỗi và kết thúc.

### Đồng bộ đa luồng

Cấu hình cảnh báo mới được lưu vào vùng dữ liệu chờ có lock bảo vệ.

Worker lấy và áp dụng bộ cấu hình mới nhất trong vòng lặp xử lý.

Controller không trực tiếp thay đổi trạng thái bên trong AlertPolicy khi worker đang chạy.

Sử dụng Event để yêu cầu dừng worker và điều khiển trạng thái preview.

### Giải phóng tài nguyên

`stop()` gửi yêu cầu dừng an toàn thông qua stop event.

Camera phải được release trong khối `finally`, kể cả khi xảy ra lỗi trong pipeline.

CV pipeline và AI engine được tái sử dụng giữa các worker và được giải phóng ở cấp ứng dụng.

Worker không đóng CV pipeline hoặc AI engine sau mỗi lần pause hoặc stop.

## `backend/app_controller.py`

`AppController` kế thừa `QObject`, chịu trách nhiệm điều phối toàn bộ hoạt động giữa UI và Backend.

Controller quản lý:

- MonitorWorker.
- SessionTracker.
- SessionRepository.
- SettingsRepository.
- Trạng thái theo dõi.
- Cấu hình cảnh báo.
- Trạng thái preview.

Controller nhận CV pipeline và AI engine đã được khởi tạo từ tầng khởi chạy ứng dụng.

Có thể nhận `initial_settings` và cờ `settings_load_failed` để sử dụng cùng cấu hình đã dùng khi khởi tạo AI engine.

### Giao diện

```text
start_monitoring() → None

stop_monitoring() → None

pause_preview() → None

resume_preview() → None

change_camera(...)

save_reminders(delay, cooldown) → None

set_preview_enabled(enabled: bool) → None

get_session_history() → list[dict]

shutdown() → bool
```

### Trạng thái hoạt động

| Trạng thái | Ý nghĩa |
|---|---|
| IDLE | Chưa có phiên theo dõi |
| STARTING | Đang khởi tạo worker và mở camera |
| RUNNING | Đang theo dõi tư thế |
| STOPPING | Đang yêu cầu worker dừng |
| PAUSED | Phiên đang tạm dừng |

Luồng trạng thái:

```text
IDLE → STARTING → RUNNING

RUNNING → STOPPING → PAUSED

PAUSED → STARTING → RUNNING

RUNNING / STARTING / PAUSED
    → Kết thúc phiên
    → IDLE
```

### Start Monitoring

- Kiểm tra ứng dụng đang ở trạng thái IDLE.
- Khởi tạo phiên thống kê.
- Tạo MonitorWorker.
- Kết nối các signal cần thiết.
- Khởi động worker.
- Chỉ chuyển sang RUNNING sau khi camera mở thành công.

Không tạo thêm worker nếu đã có phiên theo dõi đang hoạt động.

### Pause và Resume

Khi pause:

- Yêu cầu worker dừng.
- Giải phóng camera.
- Tạm dừng SessionTracker.
- Giữ lại thống kê của phiên hiện tại.
- Không lưu hoặc kết thúc phiên.

Khi resume:

- Tiếp tục SessionTracker.
- Tạo worker mới.
- Mở lại camera.
- Tiếp tục phiên theo dõi hiện tại.

### Stop Monitoring

- Yêu cầu worker dừng.
- Chờ worker hoàn thành.
- Kết thúc SessionTracker.
- Lấy thống kê cuối phiên.
- Lưu lịch sử vào SQLite.
- Cập nhật UI.
- Chuyển về trạng thái IDLE.

Nếu lưu lịch sử thất bại, thông báo lỗi cho người dùng thay vì giả định dữ liệu đã được lưu.

### Xử lý kết quả tư thế

Khi nhận signal `posture_ready`:

- Kiểm tra trạng thái phiên.
- Cập nhật SessionTracker.
- Chuyển PostureResult tới UI.

Khi nhận signal `alert_triggered`:

- Kiểm tra trạng thái phiên.
- Tăng số lượng cảnh báo.
- Chuyển thông báo tới UI.

Bỏ qua các kết quả không còn phù hợp với trạng thái RUNNING.

### Cập nhật cấu hình cảnh báo

Khi người dùng thay đổi thời gian cảnh báo hoặc cooldown:

- Tạo cấu hình mới.
- Kiểm tra tính hợp lệ.
- Lưu cấu hình thông qua SettingsRepository.
- Chỉ gửi cấu hình mới tới worker sau khi lưu thành công.

Nếu lưu thất bại, giữ nguyên cấu hình đang áp dụng.

Các thuộc tính cấu hình không liên quan, bao gồm `model_path`, phải được giữ nguyên.

### Theo dõi khi thu nhỏ cửa sổ

Khi người dùng minimize cửa sổ, UI gọi:

```text
set_preview_enabled(False)
```

Controller chuyển trạng thái preview xuống MonitorWorker.

Khi cửa sổ được khôi phục:

```text
set_preview_enabled(True)
```

Worker mới cũng phải nhận trạng thái preview hiện hành khi được khởi tạo.

Cần phân biệt:

| Hành động | Camera | CV/AI | Preview | Thống kê |
|---|---|---|---|---|
| Monitoring | Chạy | Chạy | Bật | Tiếp tục |
| Minimize | Chạy | Chạy | Tắt | Tiếp tục |
| Pause | Dừng | Dừng | Tắt | Tạm dừng |
| Stop | Dừng | Dừng | Tắt | Kết thúc |

### Shutdown

Khi thoát ứng dụng:

- Yêu cầu kết thúc phiên đang hoạt động.
- Chờ worker dừng an toàn.
- Hoàn thành thống kê và lưu lịch sử nếu có.
- Trả về kết quả shutdown.

Nếu worker chưa kết thúc trong thời gian chờ cho phép, `shutdown()` trả về `False`.

## `backend/paths.py`

Quản lý đường dẫn tài nguyên và dữ liệu cục bộ.

Hỗ trợ cả hai trường hợp chạy ứng dụng từ mã nguồn và chạy ứng dụng đã đóng gói.

### Giao diện

```text
resource_path(relative_path) → Path

user_data_dir() → Path
```

### Quy tắc hoạt động

Đường dẫn tài nguyên tương đối được xác định từ thư mục gốc ứng dụng.

Khi chạy từ source, dữ liệu cấu hình và lịch sử mặc định được lưu trong:

```text
data/
```

Khi chạy bản đóng gói trên Windows, dữ liệu được lưu trong thư mục người dùng:

```text
%LOCALAPPDATA%/PostureAI/data/
```

Tách dữ liệu người dùng khỏi tài nguyên đóng gói nhằm tránh phụ thuộc vào quyền ghi của thư mục cài đặt ứng dụng.

## `main.py`

Điểm khởi chạy chính của ứng dụng desktop.

### Luồng khởi tạo

```text
QApplication
    ↓
AppController.default_settings()
    ↓
SettingsRepository.load(defaults)
    ↓
CVPipeline()
    ↓
Posture6Classifier(
    model_path=resource_path(settings.model_path)
)
    ↓
MainWindow
    ↓
AppController
    ↓
Qt Event Loop
```

### Quản lý cấu hình

AI engine phải được khởi tạo theo `AppSettings.model_path`, không sử dụng một đường dẫn model cố định độc lập với cấu hình.

Nếu đọc cấu hình thất bại:

- Sử dụng cấu hình mặc định.
- Truyền trạng thái lỗi đọc cấu hình tới AppController.
- Thông báo cho người dùng thông qua UI.

MainWindow và AppController nhận cùng cấu hình đã được sử dụng khi khởi tạo AI engine.

### Giải phóng tài nguyên

Khi ứng dụng kết thúc:

- Dừng phiên theo dõi thông qua AppController.
- Giải phóng AI engine nếu engine hỗ trợ `close()`.
- Giải phóng CV pipeline.
- Hoàn thành quá trình thoát ứng dụng.

Sử dụng cơ chế `try/finally` lồng nhau để đảm bảo cleanup CV vẫn được thực hiện nếu cleanup AI phát sinh lỗi.

`main.py` không chứa thuật toán AI, CV hoặc mã xây dựng layout giao diện dài.

## `backend/run_with_alert.py`

Điểm chạy CLI phục vụ phát triển, tích hợp và kiểm tra pipeline mà không cần khởi động giao diện desktop.

Sử dụng:

```text
AlertPolicy.update(result)
```

để đảm bảo quy tắc GOOD, BAD và UNKNOWN nhất quán với ứng dụng desktop.

Khi kết thúc, thực hiện cleanup:

- AI classifier.
- CV pipeline.
- Camera.
- Cửa sổ OpenCV.

Sử dụng cơ chế `finally` để thực hiện giải phóng tài nguyên cả khi phát sinh lỗi.

## Hợp đồng với các module khác

### Computer Vision

CV cung cấp:

```text
cv_pipeline.process(frame) → FramePacket

cv_pipeline.close() → None
```

CV chịu trách nhiệm xử lý frame và trích xuất landmarks.

Backend không trực tiếp tính landmarks.

### AI/ML

AI cung cấp:

```text
ai_engine.analyze(packet: FramePacket) → PostureResult

ai_engine.close() → None
```

Phương thức `close()` được gọi nếu AI engine hỗ trợ.

AI chịu trách nhiệm đánh giá tư thế, xác định nhãn, độ tin cậy và thông tin tư thế chi tiết.

Backend không trực tiếp thực hiện thuật toán phân loại.

### UI/UX

UI phát các signal:

```text
start_requested
stop_requested
pause_requested
resume_requested
camera_changed
```

và signal thay đổi cấu hình cảnh báo.

UI cung cấp các phương thức nhận dữ liệu:

```text
show_frame(frame)

set_video_frame(frame)

show_result(result)

show_warning(message)

show_statistics(statistics)

show_error(message)

set_monitoring(active, paused=False)
```

UI không trực tiếp quyết định điều kiện cảnh báo hoặc điều khiển camera.

Khi trạng thái cửa sổ thay đổi, UI thông báo cho AppController để bật hoặc tắt preview.

## Yêu cầu phi chức năng

### Hiệu năng

- Camera, CV và AI được thực thi ngoài luồng giao diện chính.
- FPS xử lý mục tiêu mặc định là 15 FPS.
- Preview được giới hạn tối đa 10 FPS.
- Không thực hiện chuyển đổi và gửi frame preview khi cửa sổ được thu nhỏ.
- Duy trì khả năng đánh giá tư thế và cảnh báo khi chạy nền.

FPS thực tế phụ thuộc vào cấu hình phần cứng và điều kiện hoạt động.

### Độ tin cậy

- Xử lý lỗi mở và đọc camera.
- Không tạo nhiều worker theo dõi đồng thời.
- Xử lý UNKNOWN ngắn hạn mà không reset cảnh báo một cách không cần thiết.
- Reset chuỗi BAD khi UNKNOWN kéo dài.
- Kiểm tra tính hợp lệ của cấu hình.
- Sử dụng cấu hình mặc định khi đọc cấu hình thất bại.
- Giải phóng tài nguyên khi kết thúc hoạt động hoặc xảy ra lỗi thuộc phạm vi quản lý.

### Khả năng bảo trì

- Phân tách trách nhiệm giữa Controller, Worker, Policy, Tracker và Repository.
- Sử dụng các kiểu dữ liệu chung trong contracts.py.
- Không đặt logic cảnh báo trong UI.
- Không đặt logic AI/CV trong AppController.
- Hỗ trợ kiểm thử độc lập từng thành phần Backend.
- Hỗ trợ chạy pipeline thông qua CLI.

### Quyền riêng tư

- Xử lý dữ liệu camera cục bộ.
- Không lưu frame hoặc video vào lịch sử phiên thông qua Backend.
- Lưu cấu hình và thống kê phiên trên thiết bị người dùng.
- Không yêu cầu dịch vụ mạng cho pipeline theo dõi tư thế.

### Khả năng kiểm thử

Backend cần có kiểm thử hồi quy cho:

```text
tests/test_contracts.py
tests/test_setting.py
tests/test_alert_policy.py
tests/test_monitor_worker.py
tests/test_session_tracker.py
tests/test_session_repository.py
tests/test_main.py
```

Các trường hợp kiểm thử bao gồm:

- Cấu hình hợp lệ và không hợp lệ.
- Tương thích cấu hình model cũ.
- Cấu hình đường dẫn model tùy chỉnh.
- Cảnh báo khi BAD đủ thời gian.
- Reset bộ đếm khi GOOD.
- UNKNOWN ngắn hạn.
- UNKNOWN tại biên 1 giây.
- UNKNOWN dài hạn.
- Cooldown giữa các cảnh báo.
- Lỗi mở camera.
- Lỗi đọc camera tạm thời.
- Lỗi đọc camera liên tiếp.
- Giới hạn tốc độ preview.
- Tắt preview nhưng vẫn duy trì pipeline.
- Tính toán thống kê phiên.
- Lưu và truy xuất lịch sử.
- Giải phóng tài nguyên khi khởi chạy hoặc kết thúc ứng dụng.

Kết quả pass/fail được xác nhận bằng log kiểm thử của phiên bản tương ứng.

## Đánh giá hiệu năng

Các công cụ đánh giá hiệu năng được lưu trong:

```text
benchmarks/
    benchmark_pipeline.py
    benchmark_resources.py
    debug_unknown.py
    requirements.txt
    results/
```

Phạm vi đánh giá:

- Mức sử dụng CPU.
- Mức sử dụng RAM.
- FPS thực tế.
- Thời gian đọc camera.
- Thời gian xử lý CV.
- Thời gian xử lý AI.
- Độ trễ pipeline.
- Thời gian kích hoạt cảnh báo.
- Tỷ lệ kết quả UNKNOWN.

Số liệu thực nghiệm được trình bày trong báo cáo đánh giá Backend và các file CSV tương ứng.

Không sử dụng số đo trên một cấu hình phần cứng để khẳng định hiệu năng được đảm bảo trên mọi thiết bị.

## Tiêu chí hoàn thành

- Start mở camera và khởi chạy pipeline.
- Frame đi qua CV và AI đúng hợp đồng dữ liệu.
- Kết quả tư thế được gửi tới UI.
- BAD đủ thời gian và thỏa cooldown mới phát cảnh báo.
- GOOD reset chuỗi BAD.
- UNKNOWN ngắn hạn tạm dừng bộ đếm BAD.
- UNKNOWN dài hạn reset bộ đếm BAD.
- Lỗi camera không tự động được coi là GOOD.
- Lỗi camera liên tiếp đạt ngưỡng phải báo lỗi và dừng worker.
- Preview không vượt giới hạn tốc độ.
- Tắt preview không làm dừng pipeline đánh giá tư thế.
- Minimize vẫn duy trì theo dõi và thống kê.
- Pause và Resume giữ nguyên phiên thống kê.
- Stop kết thúc phiên và lưu lịch sử.
- Model được khởi tạo theo cấu hình.
- Cấu hình model cũ được hỗ trợ tương thích.
- Camera, CV, AI và kết nối database được giải phóng đúng vòng đời.
- Các thành phần Backend có thể được kiểm thử độc lập.
