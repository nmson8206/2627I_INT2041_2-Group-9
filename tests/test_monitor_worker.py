import unittest
from unittest.mock import Mock, patch

import numpy as np
from PySide6.QtWidgets import QApplication

from backend.monitor_worker import MonitorWorker
from dataclasses import replace
from backend.contracts import AppSettings


class MonitorWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_invalid_fps(self):
        with self.assertRaises(ValueError):
            replace(self.settings, target_fps=0)
    def setUp(self):
        self.settings = AppSettings(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=10.0
        )

    @patch("backend.monitor_worker.CameraManager")
    def test_open_camera_failure(self, camera_class):
        # Tạo camera giả và quy định rằng nó không mở được.
        camera = camera_class.return_value
        camera.open.return_value = False

        worker = MonitorWorker(settings=self.settings)

        errors = []
        worker.error_occurred.connect(errors.append)

        worker.run()

        # Phải có một thông báo lỗi.
        self.assertEqual(len(errors), 1)

        # Dù mở thất bại, vẫn phải gọi dọn tài nguyên.
        camera.release.assert_called_once_with()

        # Không được đọc ảnh khi mở camera thất bại.
        camera.read.assert_not_called()

    @patch("backend.monitor_worker.CameraManager")
    def test_read_frame_and_stop(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True

        # Tạo một ảnh giả cao 48, rộng 64, có 3 kênh màu BGR.
        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        frame[0, 0] = [10, 20, 30]

        camera.read.return_value = (True, frame)

        worker = MonitorWorker(settings=replace(self.settings, camera_index=1))
        images = []
        errors = []
        opened = Mock()

        def receive_frame(image):
            images.append(image)

            # Nhận được một ảnh thì yêu cầu worker dừng.
            worker.stop()

        worker.camera_opened.connect(opened)
        worker.frame_ready.connect(receive_frame)
        worker.error_occurred.connect(errors.append)

        worker.run()

        camera_class.assert_called_once_with(1)
        opened.assert_called_once_with()

        self.assertEqual(errors, [])
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0].width(), 64)
        self.assertEqual(images[0].height(), 48)

        # BGR [10, 20, 30] phải được Qt hiểu thành RGB [30, 20, 10].
        self.assertEqual(
            images[0].pixelColor(0, 0).getRgb()[:3],
            (30, 20, 10),
        )

        camera.release.assert_called_once_with()

    def test_alert_settings(self):
        worker = MonitorWorker(settings=self.settings)

        self.assertEqual(worker.alert_policy.time, 3.0)
        self.assertEqual(worker.alert_policy.cooldown, 10.0)


if __name__ == "__main__":
    unittest.main()