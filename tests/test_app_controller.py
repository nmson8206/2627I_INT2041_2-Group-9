import unittest
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from backend.app_controller import AppController


class FakeWindow(QObject):

    def __init__(self):
        super().__init__()

        self.show_result = MagicMock()
        self.show_warning = MagicMock()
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


if __name__ == "__main__":
    unittest.main()