#app_controller.py điều khiển luồng hoạt động của ứng dụng
#nhận yêu cầu từ UI, điều khiển các luồng để đáp ứng yêu cầu và back lại UI
import time

from PySide6.QtCore import QObject, Slot, Signal, QTimer
from dataclasses import replace
import sqlite3
import sys
from pathlib import Path

from backend.monitor_worker import MonitorWorker
from backend.session_tracker import SessionTracker
from backend.session_repository import SessionRepository
from backend.settings import SettingsRepository
from backend.contracts import AppSettings, PresenceState
from backend.eye_break_policy import EyeBreakPolicy


class AppController(QObject):                                                                                                                                       
    DEFAULT_ALERT_TIME = 3.0
    DEFAULT_COOLDOWN = 10.0
    posture_updated = Signal(object)
    warning_triggered = Signal(str)
    eye_break_triggered = Signal()

    def __init__(self, window, cv_pipeline, ai_engine, *, initial_settings = None, settings_load_failed = False):
        super().__init__(window)

        self.window = window
        self.cv_pipeline = cv_pipeline
        self.ai_engine = ai_engine
        self.posture_updated.connect(self.window.show_result)
        self.warning_triggered.connect(self.window.show_warning)
        self.worker = None
        self._preview_enabled = True
        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None
        self.settings_repo = SettingsRepository()

        # Lấy cấu hình mặc định từ AppController
        defaults = self.default_settings()
        self._settings_load_failed = settings_load_failed

        if initial_settings is not None:
            self.settings = initial_settings
        else:
            try:
                self.settings = self.settings_repo.load(defaults)
            except (OSError, ValueError, TypeError):
                self._settings_load_failed = True
                self.settings = defaults

        if self._settings_load_failed:
            self.window.page_settings.save_message.setText(
                "Không đọc được cài đặt đã lưu. Đang dùng giá trị mặc định."
            )
        self.session_repo = SessionRepository()
        self.session_tracker = SessionTracker()
        self.eye_break_policy = EyeBreakPolicy(self.settings.eye_break_interval_minutes)
        self._eye_break_resting = False
        self.eye_break_triggered.connect(self.window.show_eye_break)
        self.window.eye_break_started.connect(self.on_eye_break_started)
        self.window.eye_break_dismissed.connect(self.on_eye_break_dismissed)

        #khởi tạo các giá trị trạng thái
        self.window.start_requested.connect(self.start_monitoring)
        self.window.stop_requested.connect(self.stop_monitoring)
        self.window.pause_requested.connect(self.pause_preview)
        self.window.resume_requested.connect(self.resume_preview)
        self.window.camera_changed.connect(self.change_camera)

        self.window.page_settings.set_reminders(self.settings.warning_after_seconds, self.settings.warning_cooldown_seconds)
        self.window.page_settings.reminders_changed.connect(self.save_reminders)
        self.window.page_settings.set_eye_break(
            self.settings.eye_break_enabled, self.settings.eye_break_interval_minutes
        )
        self.window.page_settings.eye_break_changed.connect(self.save_eye_break)
        selector = self.window.camera_selector
        if sys.platform.startswith("linux"):
            devices = []
            for path in sorted(Path("/dev").glob("video*")):
                if not path.name[5:].isdigit():
                    continue
                device = int(path.name[5:])
                metadata = Path("/sys/class/video4linux") / path.name
                try:
                    name = (metadata / "name").read_text().strip().split(":")[0]
                except OSError:
                    name = "Camera"
                devices.append((device, name))
            if devices:
                selector.blockSignals(True)
                selector.clear()
                for position, (device, name) in enumerate(devices):
                    label = "Webcam tích hợp" if position == 0 else "Webcam ngoài"
                    selector.addItem(label, device)
                selector.blockSignals(False)
                if self.settings.camera_index not in [device for device, _ in devices]:
                    self.settings = replace(self.settings, camera_index=devices[0][0])
        else:
            for index in range(selector.count()):
                selector.setItemData(index, index)
        while selector.count() <= self.settings.camera_index:
            if sys.platform.startswith("linux"):
                break
            selector.addItem(f"Camera {selector.count()}", selector.count())
        selected = selector.findData(self.settings.camera_index)
        selector.setCurrentIndex(selected if selected >= 0 else 0)
        self.statistics_timer = QTimer(self)
        self.statistics_timer.setInterval(1000)
        self.statistics_timer.timeout.connect(self.publish_statistics)
        self._publish_eye_break_status()

    def publish_statistics(self):
        if self.session_tracker.active:
            self.window.show_statistics(self.session_tracker.snapshot())
        if self.state == "RUNNING" and not self.stopping and self.settings.eye_break_enabled:
            pending = self.eye_break_policy.pending
            due = self.eye_break_policy.tick(time.monotonic())
            if pending and not self.eye_break_policy.pending:
                self.window.close_eye_break()
            if due:
                self.eye_break_triggered.emit()
        self._publish_eye_break_status()

    @Slot(object)
    def on_presence_observation(self, observation):
        if self.state != "RUNNING" or self.stopping or not self.settings.eye_break_enabled:
            return
        sender = self.sender()
        if sender is not None and sender is not self.worker:
            return
        pending = self.eye_break_policy.pending
        self.eye_break_policy.observe(observation, time.monotonic())
        if pending and not self.eye_break_policy.pending:
            self.window.close_eye_break()

    def _publish_eye_break_status(self):
        if not self.settings.eye_break_enabled:
            message = "Nhắc nghỉ mắt đang tắt."
        elif self.state == "IDLE":
            message = "Nghỉ mắt: bắt đầu theo dõi để tính thời gian hiện diện."
        elif self.state == "STARTING":
            message = "Nghỉ mắt: đang chờ camera và nhận diện người."
        else:
            seconds = int(self.eye_break_policy.elapsed_seconds)
            progress = f"Nghỉ mắt  {seconds // 60:02d}:{seconds % 60:02d} / {self.settings.eye_break_interval_minutes:02d}:00"
            if self.state != "RUNNING" or self.stopping:
                detail = "Đã tạm dừng."
            elif self._eye_break_resting:
                detail = "Đang nghỉ mắt 20 giây."
            elif self.eye_break_policy.presence == PresenceState.ABSENT:
                detail = (
                    "Đã ghi nhận khoảng rời chỗ; chờ bạn quay lại."
                    if self.eye_break_policy.away_break_detected
                    else "Không thấy người; giữ chu kỳ và chờ bạn quay lại."
                )
            elif self.eye_break_policy.presence == PresenceState.UNKNOWN:
                detail = "Tạm ngừng tính: chưa đủ dữ liệu camera."
            elif self.eye_break_policy.pending:
                detail = "Đến lúc nghỉ mắt."
            else:
                detail = "Đang tính thời gian có người trước camera."
            message = progress + "\n" + detail
        self.window.show_eye_break_status(message)

    @Slot(bool, int)
    def save_eye_break(self, enabled, minutes):
        updated = replace(self.settings, eye_break_enabled=enabled,
                          eye_break_interval_minutes=minutes)
        page = self.window.page_settings
        if updated == self.settings and not self._settings_load_failed:
            page.eye_break_save_message.clear()
            return
        try:
            self.settings_repo.save(updated)
        except OSError:
            page.set_eye_break(self.settings.eye_break_enabled,
                               self.settings.eye_break_interval_minutes)
            page.eye_break_save_message.setText(
                "Không lưu được cài đặt nghỉ mắt. Giá trị đang áp dụng được giữ nguyên."
            )
            return
        self.settings = updated
        self._settings_load_failed = False
        self.window.close_eye_break()
        self._eye_break_resting = False
        self.eye_break_policy = EyeBreakPolicy(minutes)
        if enabled and self.state == "RUNNING" and not self.stopping:
            self.eye_break_policy.resume(time.monotonic())
        page.eye_break_save_message.clear()
        self._publish_eye_break_status()

    @Slot()
    def on_eye_break_started(self):
        if self.state == "RUNNING" and self.eye_break_policy.pending:
            self._eye_break_resting = True
            self._publish_eye_break_status()

    @Slot()
    def on_eye_break_dismissed(self):
        self._eye_break_resting = False
        self.eye_break_policy.dismiss(time.monotonic())
        self._publish_eye_break_status()

    def _suspend_eye_break(self):
        self.eye_break_policy.pause(time.monotonic())
        self.window.close_eye_break()
        self._eye_break_resting = False
        self._publish_eye_break_status()

    @Slot(int)
    def change_camera(self, index):
        if self.state != "IDLE":
            return
        previous = self.settings.camera_index
        camera_index = self.window.camera_selector.itemData(index)
        if camera_index is None:
            return
        updated = replace(self.settings, camera_index=camera_index)
        if updated == self.settings and not self._settings_load_failed:
            return
        try:
            self.settings_repo.save(updated)
        except OSError:
            from PySide6.QtCore import QSignalBlocker
            blocker = QSignalBlocker(self.window.camera_selector)
            self.window.camera_selector.setCurrentIndex(self.window.camera_selector.findData(previous))
            del blocker
            self.window.show_error("Không lưu được lựa chọn camera. Kiểm tra quyền ghi thư mục data.")
        else:
            self.settings = updated
            self._settings_load_failed = False

    @Slot(int, int)
    def save_reminders(self, delay, cooldown):
        updated = replace(
            self.settings,
            warning_after_seconds=delay,
            warning_cooldown_seconds=cooldown
        )

        # Không ghi lại nếu cấu hình không đổi
        if updated == self.settings and not self._settings_load_failed:
            self.window.page_settings.save_message.clear()
            return

        try:
            self.settings_repo.save(updated)

        except OSError:
            self.window.page_settings.set_reminders(
                self.settings.warning_after_seconds,
                self.settings.warning_cooldown_seconds
            )
            self.window.page_settings.save_message.setText(
                "Không lưu được cài đặt. Giá trị đang áp dụng được giữ nguyên."
            )

        else:
            self.settings = updated
            self._settings_load_failed = False

            # Chỉ gửi cấu hình mới sau khi lưu thành công
            if self.worker is not None:
                self.worker.update_alert_settings(
                    w_time=updated.warning_after_seconds,
                    cooldown_s=updated.warning_cooldown_seconds
                )

            self.window.page_settings.save_message.clear()

    def set_preview_enabled(self, enabled: bool):
        self._preview_enabled = enabled

        if self.worker is not None:
            self.worker.set_preview_enabled(enabled)

    def _recalibrate_ai(self):
        # Mỗi phiên lấy mốc tư thế mới (người ngồi, vị trí ghế, camera có thể đã đổi).
        # Gọi khi chưa có worker nên không tranh chấp với luồng đang phân tích.
        recalibrate = getattr(self.ai_engine, "recalibrate", None)
        if callable(recalibrate):
            recalibrate()

    def _create_worker(self):
        worker = MonitorWorker(
            settings=self.settings,
            parent=self,
            cv_pipeline=self.cv_pipeline,
            ai_engine=self.ai_engine
        )

        worker.camera_opened.connect(self.on_camera_opened)
        worker.frame_ready.connect(self.window.set_video_frame)
        worker.posture_ready.connect(self.on_posture_result)
        worker.error_occurred.connect(self.on_camera_error)
        worker.finished.connect(self.on_worker_finished)
        worker.alert_triggered.connect(self.on_worker_alert)
        worker.presence_ready.connect(self.on_presence_observation)

        self.worker = worker
        if not self._preview_enabled:
            worker.set_preview_enabled(False)
        worker.start()

    @Slot(str)
    def on_worker_alert(self, message):
        if self.state != "RUNNING" or self.stopping or self._eye_break_resting:
            return

        self.session_tracker.add_warning()
        self.warning_triggered.emit(message)

    @Slot()
    def start_monitoring(self):
        if self.state != "IDLE" or self.worker is not None:
            return

        self.stopping = False
        self.pending_action = None

        self.eye_break_policy.reset()
        self.session_tracker.start()
        self.publish_statistics()
        self.statistics_timer.start()

        self.state = "STARTING"
        self._publish_eye_break_status()
        self._recalibrate_ai()
        self._create_worker()

    @Slot()
    def on_camera_opened(self):
        if self.stopping or self.state != "STARTING":
            return

        self.state = "RUNNING"
        if self.settings.eye_break_enabled:
            self.eye_break_policy.resume(time.monotonic())
        self.window.set_monitoring(True)
        self._publish_eye_break_status()

    @Slot(object)
    def on_posture_result(self, result):
        if self.state != "RUNNING" or self.stopping:
            return

        now = time.monotonic()

        self.session_tracker.update(result, now)
        self.posture_updated.emit(result)
    @Slot()
    def pause_preview(self):
        if self.state != "RUNNING" or self.worker is None:
            return

        self.state = "STOPPING"
        self.stopping = True
        self.pending_action = "PAUSE"
        self._suspend_eye_break()
        self.session_tracker.pause()
        self.worker.stop()

    @Slot()
    def resume_preview(self):
        if self.state != "PAUSED" or self.worker is not None:
            return

        self.stopping = False
        self.pending_action = None

        # Can co resume() trong SessionTracker
        self.session_tracker.resume()
        self.statistics_timer.start()

        self.state = "STARTING"
        self._publish_eye_break_status()
        self._recalibrate_ai()
        self._create_worker()

    @Slot()
    def stop_monitoring(self):
        if self.state == "IDLE":
            return

        if self.state == "PAUSED" and self.worker is None:
            self._finish_session()
            return

        self.state = "STOPPING"
        self.stopping = True
        self.pending_action = "STOP"
        self._suspend_eye_break()
        self.session_tracker.pause()
        if self.worker is not None:
            self.worker.stop()
        else:
            self._finish_session()

    @Slot(str)
    def on_camera_error(self, message):
        self.window.show_error(message)

        self.stopping = True
        self.state = "STOPPING"
        self.pending_action = "STOP"
        self._suspend_eye_break()
        self.session_tracker.pause()
        if self.worker is not None:
            self.worker.stop()
        else:
            self._finish_session()

    @Slot()
    def on_worker_finished(self):
        old_worker = self.sender()

        if old_worker is not self.worker:
            return

        self.worker = None

        if old_worker is not None:
            old_worker.deleteLater()

        if self.pending_action == "PAUSE":
            self.statistics_timer.stop()
            # Can co pause() trong SessionTracker
            self.session_tracker.pause()

            self.state = "PAUSED"
            self.stopping = False
            self.pending_action = None

            self.window.set_monitoring(True, True)
            return

        if self.pending_action == "STOP":
            self._finish_session()
            return

        # Worker tu ket thuc ma khong co yeu cau
        self._finish_session()

    def _finish_session(self):
        save_error = None
        self._suspend_eye_break()
        self.eye_break_policy.reset()
        self.statistics_timer.stop()
        statistics = self.session_tracker.finish()

        if statistics is not None:
            self.window.show_statistics(statistics)
            try:
                self.session_repo.save_session({
                    "total_time": statistics.total_seconds,
                    "good_time": statistics.good_seconds,
                    "bad_time": statistics.bad_seconds,
                    "unknown_time": statistics.unknown_seconds,
                    "good_percentage": statistics.good_percentage,
                    "alert_count": statistics.warning_count,
                })
            except (OSError, sqlite3.Error):
                save_error = (
                    "Phiên theo dõi đã kết thúc nhưng không lưu được "
                    "dữ liệu vào lịch sử. Cơ sở dữ liệu có thể đang bị "
                    "khóa hoặc không có quyền ghi."
                )
                self.window.history_notice = save_error
                self.window._load_history()
            else:
                self.window.history_notice = ""
                self.window._load_history()

        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None

        self.window.set_monitoring(False)
        self.window.camera_selector.setEnabled(True)
        self._publish_eye_break_status()

        if save_error is not None:
            self.window.show_session_save_error(save_error)

    def get_session_history(self):
        return self.session_repo.get_all_sessions()

    def shutdown(self):
        self.stop_monitoring()

        if self.worker is None:
            return True

        worker = self.worker
        if not worker.wait(3000):
            return False
        # Khi chờ đồng bộ lúc thoát, signal finished chưa được event loop xử lý.
        if self.worker is worker:
            self.worker = None
            worker.deleteLater()
            self._finish_session()
        return True

    @classmethod
    def default_settings(cls):
        return AppSettings(
            warning_after_seconds=cls.DEFAULT_ALERT_TIME,
            warning_cooldown_seconds=cls.DEFAULT_COOLDOWN
        ) 
