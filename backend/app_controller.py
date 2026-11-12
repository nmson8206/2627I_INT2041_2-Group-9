#app_controller.py điều khiển luồng hoạt động của ứng dụng
#nhận yêu cầu từ UI, điều khiển các luồng để đáp ứng yêu cầu và back lại UI
import time

from PySide6.QtCore import QObject, Slot, Signal

from backend.monitor_worker import MonitorWorker
from backend.session_tracker import SessionTracker
from backend.session_repository import SessionRepository
from backend.settings import SettingsRepository


class AppController(QObject):                                                                                                                                       

    posture_updated = Signal(object)
    warning_triggered = Signal(str)

    def __init__(self, window, cv_pipeline, ai_engine):
        super().__init__(window)

        self.window = window
        self.cv_pipeline = cv_pipeline
        self.ai_engine = ai_engine
        self.posture_updated.connect(self.window.show_result)
        self.warning_triggered.connect(self.window.show_warning)

        self.worker = None
        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None

        self.settings_repo = SettingsRepository()
        self.settings = self.settings_repo.load()

        self.session_repo = SessionRepository()
        self.session_tracker = SessionTracker()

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
            w_time = 2.0,
            cooldown_s = 5.0
        )

        worker.camera_opened.connect(self.on_camera_opened)
        worker.frame_ready.connect(self.window.set_video_frame)
        worker.posture_ready.connect(self.on_posture_result)
        worker.error_occurred.connect(self.on_camera_error)
        worker.finished.connect(self.on_worker_finished)
        worker.alert_triggered.connect(self.on_worker_alert)

        self.worker = worker
        worker.start()

    @Slot(str)
    def on_worker_alert(self, message):
        if self.state != "RUNNING" or self.stopping:
            return

        self.session_tracker.add_warning()
        self.warning_triggered.emit(message)

    @Slot()
    def start_monitoring(self):
        if self.state != "IDLE" or self.worker is not None:
            return

        self.stopping = False
        self.pending_action = None

        self.session_tracker.start()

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
            self.session_repo.save_session({
                "total_time": statistics.total_seconds,
                "good_time": statistics.good_seconds,
                "bad_time": statistics.bad_seconds,
                "unknown_time": statistics.unknown_seconds,
                "good_percentage": statistics.good_percentage,
                "alert_count": statistics.warning_count,
            })

        self.state = "IDLE"
        self.stopping = False
        self.pending_action = None

        self.window.set_monitoring(False)
        self.window.camera_selector.setEnabled(True)

    def get_session_history(self):
        return self.session_repo.get_all_sessions()

    def shutdown(self):
        self.stop_monitoring()

        if self.worker is None:
            return True

        return self.worker.wait(3000)
    
