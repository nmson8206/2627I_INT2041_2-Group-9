import unittest
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from backend.app_controller import AppController
from backend.contracts import PresenceObservation, PresenceState


class FakeWindow(QObject):

    def __init__(self):
        super().__init__()

        self.show_result = MagicMock()
        self.show_warning = MagicMock()
        self.show_eye_break = MagicMock()
        self.show_eye_break_status = MagicMock()
        self.close_eye_break = MagicMock()
        self.eye_break_started = MagicMock()
        self.eye_break_dismissed = MagicMock()
        self.show_error = MagicMock()
        self.show_statistics = MagicMock()
        self.set_monitoring = MagicMock()
        self.set_video_frame = MagicMock()
        self._load_history = MagicMock()

        self.start_requested = MagicMock()
        self.stop_requested = MagicMock()
        self.pause_requested = MagicMock()
        self.resume_requested = MagicMock()
        self.camera_changed = MagicMock()

        self.page_settings = MagicMock()
        self.camera_selector = MagicMock()

        self.camera_selector.count.return_value = 1
        self.camera_selector.findData.return_value = 0


class FakeWorker(QObject):

    camera_opened = Signal()
    frame_ready = Signal(object)
    posture_ready = Signal(object)
    error_occurred = Signal(str)
    finished = Signal()
    alert_triggered = Signal(str)
    presence_ready = Signal(object)

    def __init__(self, **kwargs):
        super().__init__(kwargs.get("parent"))

        self.start = MagicMock()
        self.stop = MagicMock()
        self.wait = MagicMock(return_value=True)


class TestAppController(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        settings_patch = patch(
            "backend.app_controller.SettingsRepository"
        )
        session_patch = patch(
            "backend.app_controller.SessionRepository"
        )
        worker_patch = patch(
            "backend.app_controller.MonitorWorker",
            new=FakeWorker
        )

        self.settings_repo = settings_patch.start()
        self.session_repo = session_patch.start()
        worker_patch.start()

        self.addCleanup(settings_patch.stop)
        self.addCleanup(session_patch.stop)
        self.addCleanup(worker_patch.stop)

        self.settings_repo.return_value.load.return_value = (
            AppController.default_settings()
        )

        self.window = FakeWindow()

        self.controller = AppController(
            window=self.window,
            cv_pipeline=MagicMock(),
            ai_engine=MagicMock()
        )

        self.addCleanup(
            self.controller.statistics_timer.stop
        )

    def start_running(self):
        self.controller.start_monitoring()
        self.controller.worker.camera_opened.emit()

    def feed_presence(self, start, end, state=PresenceState.PRESENT):
        with patch('backend.app_controller.time.monotonic') as clock:
            for now in range(start, end + 1):
                clock.return_value = now
                self.controller.worker.presence_ready.emit(PresenceObservation(state, now))
                self.controller.publish_statistics()

    # Trạng thái ban đầu
    def test_initial_state(self):
        self.assertEqual(self.controller.state, "IDLE")
        self.assertIsNone(self.controller.worker)

    # Khởi động phiên theo dõi
    def test_start_monitoring(self):
        self.controller.start_monitoring()

        self.assertEqual(self.controller.state, "STARTING")
        self.assertIsNotNone(self.controller.worker)

        self.controller.worker.start.assert_called_once()

        self.controller.worker.camera_opened.emit()

        self.assertEqual(self.controller.state, "RUNNING")

    # Mỗi phiên (bắt đầu hoặc tiếp tục) lấy lại mốc tư thế
    def test_start_and_resume_recalibrate_ai(self):
        ai_engine = self.controller.ai_engine
        self.start_running()
        ai_engine.recalibrate.assert_called_once()

        self.controller.pause_preview()
        self.controller.worker.finished.emit()
        self.assertEqual(self.controller.state, "PAUSED")

        self.controller.resume_preview()
        self.assertEqual(ai_engine.recalibrate.call_count, 2)

    # AI không có recalibrate (bộ luật cũ) vẫn chạy bình thường
    def test_start_without_recalibrate_method(self):
        self.controller.ai_engine = object()
        self.controller.start_monitoring()
        self.assertEqual(self.controller.state, "STARTING")

    # Không tạo worker trùng lặp
    def test_duplicate_start(self):
        self.start_running()

        old_worker = self.controller.worker
        self.controller.start_monitoring()

        self.assertIs(self.controller.worker, old_worker)
        old_worker.start.assert_called_once()

    # Tạm dừng và tiếp tục
    def test_pause_resume(self):
        self.start_running()
        old_worker = self.controller.worker

        self.controller.pause_preview()

        self.assertEqual(self.controller.state, "STOPPING")
        old_worker.stop.assert_called_once()

        old_worker.finished.emit()

        self.assertEqual(self.controller.state, "PAUSED")
        self.assertIsNone(self.controller.worker)

        self.controller.resume_preview()

        self.assertEqual(self.controller.state, "STARTING")
        self.assertIsNot(self.controller.worker, old_worker)

        self.controller.worker.camera_opened.emit()

        self.assertEqual(self.controller.state, "RUNNING")

    # Kết thúc phiên và lưu lịch sử
    def test_stop_monitoring(self):
        self.start_running()
        worker = self.controller.worker

        self.controller.stop_monitoring()

        worker.stop.assert_called_once()
        worker.finished.emit()

        self.assertEqual(self.controller.state, "IDLE")
        self.assertIsNone(self.controller.worker)

        self.session_repo.return_value.save_session \
            .assert_called_once()

    # Xử lý lỗi camera
    def test_camera_error(self):
        self.controller.start_monitoring()
        worker = self.controller.worker

        worker.error_occurred.emit("Camera error")

        self.window.show_error.assert_called_once_with(
            "Camera error"
        )

        worker.stop.assert_called_once()
        worker.finished.emit()

        self.assertEqual(self.controller.state, "IDLE")

    # Thoát ứng dụng thành công
    def test_shutdown(self):
        self.start_running()
        worker = self.controller.worker

        self.assertTrue(self.controller.shutdown())

        worker.wait.assert_called_once_with(3000)

        self.assertIsNone(self.controller.worker)
        self.assertEqual(self.controller.state, "IDLE")

    # Worker không dừng trong thời gian cho phép
    def test_shutdown_timeout(self):
        self.start_running()

        worker = self.controller.worker
        worker.wait.return_value = False

        self.assertFalse(self.controller.shutdown())
        self.assertIs(self.controller.worker, worker)

    def test_eye_break_fires_once_and_repeats_after_dismiss(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
        self.feed_presence(0, 1200)
        with patch('backend.app_controller.time.monotonic', return_value=1200):
            self.controller.publish_statistics()
            self.controller.publish_statistics()
            self.window.show_eye_break.assert_called_once()
            self.controller.on_eye_break_started()
            self.controller.on_worker_alert('Điều chỉnh tư thế')
            self.window.show_warning.assert_not_called()
        self.feed_presence(1201, 1220)
        with patch('backend.app_controller.time.monotonic', return_value=1220):
            self.controller.on_eye_break_dismissed()
        self.feed_presence(1221, 2420)
        self.assertEqual(self.window.show_eye_break.call_count, 2)

    def test_eye_break_excludes_paused_time_and_resets_new_session(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
        self.feed_presence(0, 599)
        with patch('backend.app_controller.time.monotonic', return_value=600):
            self.controller.pause_preview()
            self.controller.worker.finished.emit()
        with patch('backend.app_controller.time.monotonic', return_value=1800):
            self.controller.resume_preview()
            self.controller.worker.camera_opened.emit()
        self.feed_presence(1800, 2399)
        self.window.show_eye_break.assert_not_called()
        self.feed_presence(2400, 2400)
        with patch('backend.app_controller.time.monotonic', return_value=2400):
            self.controller.publish_statistics()
            self.controller.stop_monitoring()
            self.controller.worker.finished.emit()
            self.start_running()
            self.controller.publish_statistics()
        self.window.show_eye_break.assert_called_once()

    def test_eye_break_settings_apply_live_and_disable_reminders(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
            self.controller.save_eye_break(True, 1)
        self.feed_presence(0, 60)
        with patch('backend.app_controller.time.monotonic', return_value=60):
            self.controller.publish_statistics()
            self.window.show_eye_break.assert_called_once()
            self.controller.save_eye_break(False, 1)
        with patch('backend.app_controller.time.monotonic', return_value=3600):
            self.controller.publish_statistics()
        self.window.show_eye_break.assert_called_once()
        self.assertFalse(self.controller.settings.eye_break_enabled)

    def test_eye_break_save_failure_keeps_policy_and_settings(self):
        policy = self.controller.eye_break_policy
        self.settings_repo.return_value.save.side_effect = OSError('read only')
        self.controller.save_eye_break(False, 5)
        self.assertTrue(self.controller.settings.eye_break_enabled)
        self.assertEqual(self.controller.settings.eye_break_interval_minutes, 20)
        self.assertIs(self.controller.eye_break_policy, policy)
        self.window.page_settings.set_eye_break.assert_called_with(True, 20)
        self.window.close_eye_break.assert_not_called()

    def test_no_presence_does_not_count_even_with_camera_open(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
        with patch('backend.app_controller.time.monotonic', return_value=3600):
            self.controller.publish_statistics()
        self.assertEqual(self.controller.eye_break_policy.elapsed_seconds, 0)
        self.window.show_eye_break.assert_not_called()

    def test_long_departure_resets_counter_and_closes_pending_reminder(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
            self.controller.save_eye_break(True, 1)
        self.feed_presence(0, 60)
        self.window.show_eye_break.assert_called_once()
        self.window.close_eye_break.reset_mock()
        self.feed_presence(61, 121, PresenceState.ABSENT)
        self.window.close_eye_break.assert_called_once()
        self.assertEqual(self.controller.eye_break_policy.elapsed_seconds, 0)
        self.assertFalse(self.controller.eye_break_policy.pending)

    def test_old_worker_cannot_change_presence_after_resume(self):
        with patch('backend.app_controller.time.monotonic', return_value=0):
            self.start_running()
            old_worker = self.controller.worker
            self.controller.pause_preview()
            old_worker.finished.emit()
            self.controller.resume_preview()
            self.controller.worker.camera_opened.emit()
            old_worker.presence_ready.emit(PresenceObservation(PresenceState.PRESENT, 0))
        self.assertEqual(self.controller.eye_break_policy.presence, PresenceState.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
