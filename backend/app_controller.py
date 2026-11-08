#app_controller.py điều khiển luồng hoạt động của ứng dụng
#nhận yêu cầu từ UI, điều khiển các luồng để đáp ứng yêu cầu và back lại UI
import time

from PySide6.QtCore import QObject, Slot, Signal

from backend.monitor_worker import MonitorWorker
from backend.alert_policy import AlertPolicy
from backend.session_tracker import SessionTracker
from backend.session_repository import SessionRepository
from backend.settings import SettingsRepository


class AppController(QObject):                                                                                                                                       

    posture_updated = Signal(object)
    warning_triggered = Signal(object)

    def __init__(self, window, cv_pipeline, ai_engine):
        super().__init__(window)

        self.window = window
        self.cv_pipeline = cv_pipeline
        self.ai_engine = ai_engine

        self.worker = None
        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None

        self.settings_repo = SettingsRepository()
        self.settings = self.settings_repo.load()

        self.session_repo = SessionRepository()
        self.session_tracker = SessionTracker()

        # Khởi tạo bộ kiểm soát cảnh báo
        # Ngồi sai liên tục 5 giây mới cảnh báo
        # Mỗi lần cảnh báo cách nhau ít nhất 30 giây
        self.alert_policy = AlertPolicy(
            time=self.settings.warning_after_seconds,
            cooldown=30.0
        )

        self.window.start_requested.connect(self.start_monitoring)
        self.window.stop_requested.connect(self.stop_monitoring)
        self.window.pause_requested.connect(self.pause_preview)
        self.window.resume_requested.connect(self.resume_preview)

    def _create_worker(self):
        worker = MonitorWorker(
            camera_index=self.settings.camera_index,
            target_fps=self.settings.target_fps,
            parent=self,
            cv_pipeline=self.cv_pipeline,
            ai_engine=self.ai_engine,
        )

        worker.camera_opened.connect(self.on_camera_opened)
        worker.frame_ready.connect(self.window.set_video_frame)
        worker.posture_ready.connect(self.on_posture_result)
        worker.error_occurred.connect(self.on_camera_error)
        worker.finished.connect(self.on_worker_finished)

        self.worker = worker
        worker.start()

    @Slot()
    def start_monitoring(self):
        if self.state != "IDLE" or self.worker is not None:
            return

        self.stopping = False
        self.pending_action = None

        self.session_tracker.start()
        self.alert_policy.reset()

        self.state = "STARTING"
        self._create_worker()

    @Slot()
    def on_camera_opened(self):
        if self.stopping or self.state != "STARTING":
            return

        self.state = "RUNNING"
        self.window.set_monitoring(True)

    @Slot(object)
    def on_posture_result(self, result):
        if self.state != "RUNNING" or self.stopping:
            return

        now = time.monotonic()

        self.session_tracker.update(result, now)
        self.posture_updated.emit(result)

        if self.alert_policy.update(result, now):
            self.session_tracker.add_warning()
            self.warning_triggered.emit(result)

    @Slot()
    def pause_preview(self):
        if self.state != "RUNNING" or self.worker is None:
            return

        self.state = "STOPPING"
        self.stopping = True
        self.pending_action = "PAUSE"

        self.worker.stop()

    @Slot()
    def resume_preview(self):
        if self.state != "PAUSED" or self.worker is not None:
            return

        self.stopping = False
        self.pending_action = None

        # Can co resume() trong SessionTracker
        self.session_tracker.resume()

        self.state = "STARTING"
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
            # Can co pause() trong SessionTracker
            self.session_tracker.pause()
            self.alert_policy.reset()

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
        statistics = self.session_tracker.finish()

        if statistics is not None:
            self.session_repo.save(statistics)

        self.alert_policy.reset()

        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None

        self.window.set_monitoring(False)
        self.window.camera_selector.setEnabled(True)

    def shutdown(self):
        self.stop_monitoring()

        if self.worker is None:
            return True

        return self.worker.wait(3000)
