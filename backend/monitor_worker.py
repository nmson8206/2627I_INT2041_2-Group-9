#chịu trách nhiệm chạy toàn bộ quá trình theo dõi
#app_controller ra lệnh xem khi nào dừng hoặc tiếp tục > monitor
#monitor kiểu kiểu như game manager trong arkanoid năm 2
import time

from backend.alert_policy import AlertPolicy
from backend.contracts import AppSettings, PresenceObservation, PresenceState
from backend.presence import classify_presence


from computer_vision.camera_manager import CameraManager
from threading import Event, Lock
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage
from math import isfinite

class MonitorWorker(QThread):
    MAX_PREVIEW_FPS = 10
    #cho Camera
    camera_opened = Signal()
    frame_ready = Signal(QImage)
    error_occurred = Signal(str)
    #cho điều phối kết quả
    posture_ready = Signal(object) 
    alert_triggered = Signal(str)
    presence_ready = Signal(object)
    def __init__(
        self,
        *,
        settings: AppSettings,
        parent=None,
        cv_pipeline=None,
        ai_engine=None,
        ) -> None:

        super().__init__(parent)

        camera_index = settings.camera_index
        target_fps = settings.target_fps
        w_time = settings.warning_after_seconds
        cooldown_s = settings.warning_cooldown_seconds
        # Kiểm tra cấu hình
        if target_fps <= 0:
            raise ValueError("target_fps must be positive")

        if w_time < 0 or cooldown_s < 0:
            raise ValueError("Alert settings must be non-negative")

        # Cấu hình camera
        self.camera_index = camera_index
        self.frame_interval = 1.0 / target_fps
        self.preview_interval = 1.0 / min (target_fps, self.MAX_PREVIEW_FPS)    

        # Điều khiển vòng đời Worker
        self.stop_event = Event()
        self.preview_disabled = Event()

        # Các thành phần xử lý CV và AI
        self.cv_pipeline = cv_pipeline
        self.ai_engine = ai_engine

        # Chính sách cảnh báo
        self.alert_policy = AlertPolicy(
            time=w_time,
            cooldown=cooldown_s
        )

        # Khóa bảo vệ cấu hình chờ cập nhật
        self._alert_settings_lock = Lock()

        # Chỉ lưu một bộ cấu hình mới nhất
        self._pending_alert_settings = None

    def update_alert_settings(
        self,
        w_time: float,
        cooldown_s: float
    ) -> None:

        # Kiểm tra dữ liệu trước khi cập nhật
        for name, value in (
            ("w_time", w_time),
            ("cooldown_s", cooldown_s)
        ):
            if (
                type(value) not in (int, float)
                or not isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    f"{name} must be a finite non-negative number"
                )
        # Controller chỉ ghi cấu hình mới nhất
        with self._alert_settings_lock:
            self._pending_alert_settings = (
                float(w_time),
                float(cooldown_s)
            )

    def _apply_pending_alert_settings(self) -> None:
        # Lấy cấu hình mới nhất một cách an toàn
        with self._alert_settings_lock:
            latest = self._pending_alert_settings
            self._pending_alert_settings = None

        if latest is None:
            return

        w_time, cooldown_s = latest

        # Chỉ Worker được thay đổi AlertPolicy
        self.alert_policy.time = w_time
        self.alert_policy.cooldown = cooldown_s
    
    def set_preview_enabled(self, enabled: bool) -> None:
        if enabled:
            self.preview_disabled.clear()
        else:
            self.preview_disabled.set()

    #nếu app_controller báo dừng thì dừng
    def stop(self) -> None:
        self.stop_event.set()

    #app báo chạy thì...
    def run(self) -> None:
        #reset lại camera tránh bị khởi tạo trước đó rồi
        camera = None
        self.alert_policy.reset()
        try:
            #khởi tạo camera
            camera = CameraManager(self.camera_index)

            #không mở được cam thì hú cho dev để sửa
            if not camera.open():
                if not self.stop_event.is_set():
                    self.error_occurred.emit(f"Không mở được camera {self.camera_index}. Kiểm tra quyền truy cập hoặc đóng ứng dụng khác đang dùng camera.")
                return
            
            #đang chạy mà ng dùng bấm dừng thì dừng
            if self.stop_event.is_set():
                return
            self.camera_opened.emit()
            consecutive_failures = 0
            next_preview_at = time.monotonic()
            #vòng lặp nếu k bấm dừng thì:
            while not self.stop_event.is_set():
                self._apply_pending_alert_settings()
                frame_started = time.monotonic()
                success, frame = camera.read()
                if self.stop_event.is_set():
                    break

                #nếu nhận ảnh fail hoặc ko có ảnh thì:
                if not success or frame is None:
                    #ghi sổ
                    consecutive_failures += 1
                    self.alert_policy.mark_unknown()
                    self.presence_ready.emit(PresenceObservation(PresenceState.UNKNOWN, time.monotonic()))
                    #sai nhiều quá thì mách dev
                    if consecutive_failures >= 10:
                        self.error_occurred.emit("Mất hình ảnh camera. Kiểm tra kết nối và thử bắt đầu lại.")
                        break
                else:
                    consecutive_failures = 0
                    preview_now = time.monotonic()
                    if (not self.preview_disabled.is_set() and preview_now >= next_preview_at):
                        height, width = frame.shape[:2]
                        image = QImage(
                            frame.data,
                            width,
                            height,
                            frame.strides[0],
                            QImage.Format.Format_BGR888,
                        ).copy()
                        self.frame_ready.emit(image)
                        next_preview_at = preview_now + self.preview_interval


                    #xử lí CV và AI
                    #cv pipeline xử lí các điểm trên ảnh
                    #ai engine đoán xem người đó ngồi đúng tư thế chưa
                    
                    if self.cv_pipeline is not None:
                        packet = self.cv_pipeline.process(frame)
                        if self.stop_event.is_set():
                            break
                        self.presence_ready.emit(PresenceObservation(
                            classify_presence(packet), time.monotonic()
                        ))
                    else:
                        self.presence_ready.emit(PresenceObservation(PresenceState.UNKNOWN, time.monotonic()))

                    if self.cv_pipeline is not None and self.ai_engine is not None:
                        result = self.ai_engine.analyze(packet)
                        if self.stop_event.is_set():
                            break
                        # 3. Gửi kết qua AI ve Controller
                        self.posture_ready.emit(result)

                        #in tạm ra cảnh báo này để test chức năng trước
                        if self.alert_policy.update(result):
                            hint = (result.message if result.posture_type
                                    else "Hãy kiểm tra lại vị trí đầu và vai.")
                            mess = (
                                "Tư thế cần điều chỉnh đã kéo dài "
                                f"{self.alert_policy.time:g} giây. {hint}"
                            )
                            self.alert_triggered.emit(mess)

                elapsed = time.monotonic() - frame_started
                remaining = max(0.0, self.frame_interval - elapsed)

                if self.stop_event.wait(remaining):
                    break

        except Exception as error:
            if not self.stop_event.is_set():
                self.error_occurred.emit(str(error))

        finally:
            if camera is not None:
                try:
                    camera.release()
                except Exception as error:
                    self.error_occurred.emit(
                        f"Failed to release camera: {error}"
                    )
