import unittest
from unittest.mock import Mock, patch

import numpy as np
from PySide6.QtWidgets import QApplication

from backend.monitor_worker import MonitorWorker
from dataclasses import replace
from backend.contracts import AppSettings
from backend.contracts import FramePacket, Landmark, PoseLandmarks, PostureLabel, PostureResult, PresenceState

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

    @patch("backend.monitor_worker.CameraManager")
    def test_temporary_camera_read_failure(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True

        frame = np.zeros((48, 64, 3), dtype=np.uint8)

        camera.read.side_effect = [
            (False, None),
            (True, frame)
        ]

        worker = MonitorWorker(settings=self.settings)

        errors = []
        worker.error_occurred.connect(errors.append)
        worker.frame_ready.connect(lambda image: worker.stop())

        with patch.object(
            worker.alert_policy,
            "mark_unknown",
            wraps=worker.alert_policy.mark_unknown
        ) as mark_unknown:

            worker.run()

            mark_unknown.assert_called_once_with()

        self.assertEqual(errors, [])
        self.assertEqual(camera.read.call_count, 2)
        camera.release.assert_called_once_with()

    #kiem thu camera mat hinh anh lien tuc
    @patch("backend.monitor_worker.CameraManager")
    def test_continuous_camera_read_failure(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True
        camera.read.return_value = (False, None)

        worker = MonitorWorker(settings=self.settings)

        errors = []
        alerts = []

        worker.error_occurred.connect(errors.append)
        worker.alert_triggered.connect(alerts.append)

        worker.run()

        self.assertEqual(camera.read.call_count, 10)
        self.assertEqual(len(errors), 1)
        self.assertIn("Mất hình ảnh camera", errors[0])
        self.assertEqual(alerts, [])

        camera.release.assert_called_once_with()

    @patch("backend.monitor_worker.CameraManager")
    def test_alert_after_temporary_camera_failure(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True

        frame = np.zeros((48, 64, 3), dtype=np.uint8)

        camera.read.side_effect = [
            (True, frame),
            (False, None),
            (True, frame),
            (True, frame),
            (True, frame),
        ]

        cv_pipeline = Mock()
        ai_engine = Mock()

        ai_engine.analyze.side_effect = [
            PostureResult(
                frame_id=i,
                timestamp=t,
                label=PostureLabel.BAD,
                confidence=0.9
            )
            for i, t in enumerate([0, 2.5, 3, 3.5], start=1)
        ]

        worker = MonitorWorker(
            settings=self.settings,
            cv_pipeline=cv_pipeline,
            ai_engine=ai_engine
        )

        worker.set_preview_enabled(False)

        alerts = []
        errors = []
        results = []

        def receive_alert(message):
            alerts.append(message)
            worker.stop()

        worker.alert_triggered.connect(receive_alert)
        worker.error_occurred.connect(errors.append)
        worker.posture_ready.connect(results.append)

        with patch("backend.alert_policy.time") as clock:
            clock.monotonic.side_effect = [
                0, 2, 2.5, 3, 3.5
            ]

            worker.run()

        self.assertEqual(errors, [])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(len(results), 4)
        self.assertEqual(camera.read.call_count, 5)
        self.assertEqual(cv_pipeline.process.call_count, 4)
        self.assertEqual(ai_engine.analyze.call_count, 4)

        camera.release.assert_called_once_with()

    #kiểm tra gioi hạn fps của preview
    @patch("backend.monitor_worker.CameraManager")
    def test_preview_fps_limit(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True

        frame = np.zeros((48, 64, 3), dtype=np.uint8)

        worker = MonitorWorker(settings=self.settings)

        frame_times = iter([
            0.00, 0.04, 0.11, 0.35,
            0.36, 0.44, 0.46
        ])

        current_time = 0.0
        preview_times = []
        errors = []

        def read_frame():
            nonlocal current_time

            try:
                current_time = next(frame_times)
                return True, frame
            except StopIteration:
                worker.stop()
                return False, None

        camera.read.side_effect = read_frame

        worker.frame_ready.connect(
            lambda image: preview_times.append(current_time)
        )
        worker.error_occurred.connect(errors.append)

        with patch("backend.monitor_worker.time") as clock:
            clock.monotonic.side_effect = lambda: current_time

            with patch.object(
                worker.stop_event, "wait", return_value=False
            ):
                worker.run()

        self.assertEqual(errors, [])
        self.assertEqual(
            preview_times,
            [0.00, 0.11, 0.35, 0.46]
        )

        for previous, current in zip(
            preview_times, preview_times[1:]
        ):
            self.assertGreaterEqual(
                current - previous,
                0.1 - 1e-9
            )

        camera.release.assert_called_once_with()

    #kiem thu che do chay ngam
    @patch("backend.monitor_worker.CameraManager")
    def test_monitoring_with_preview_disabled(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True

        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        camera.read.return_value = (True, frame)

        cv_pipeline = Mock()
        ai_engine = Mock()

        result = PostureResult(
            frame_id=1,
            timestamp=0.0,
            label=PostureLabel.GOOD,
            confidence=0.95
        )

        ai_engine.analyze.return_value = result

        worker = MonitorWorker(
            settings=self.settings,
            cv_pipeline=cv_pipeline,
            ai_engine=ai_engine
        )

        worker.set_preview_enabled(False)

        images = []
        results = []
        errors = []

        def receive_result(posture):
            results.append(posture)
            worker.stop()

        worker.frame_ready.connect(images.append)
        worker.posture_ready.connect(receive_result)
        worker.error_occurred.connect(errors.append)

        worker.run()

        self.assertEqual(images, [])
        self.assertEqual(results, [result])
        self.assertEqual(errors, [])

        cv_pipeline.process.assert_called_once()
        ai_engine.analyze.assert_called_once()
        camera.release.assert_called_once_with()

    @patch("backend.monitor_worker.CameraManager")
    def test_presence_is_independent_of_unknown_posture_and_hidden_preview(self, camera_class):
        camera = camera_class.return_value
        camera.open.return_value = True
        gradient = np.tile(np.arange(64, dtype=np.uint8) * 3, (48, 1))
        frame = np.repeat(gradient[:, :, None], 3, axis=2)
        camera.read.return_value = (True, frame)
        point = Landmark(0.5, 0.5)
        pipeline = Mock()
        pipeline.process.return_value = FramePacket(
            0, 0, frame, PoseLandmarks(left_shoulder=point, right_shoulder=point)
        )
        engine = Mock()
        engine.analyze.return_value = PostureResult(0, 0, PostureLabel.UNKNOWN, 0)
        worker = MonitorWorker(settings=self.settings, cv_pipeline=pipeline, ai_engine=engine)
        worker.set_preview_enabled(False)
        observations, errors = [], []
        worker.presence_ready.connect(observations.append)
        worker.error_occurred.connect(errors.append)
        worker.posture_ready.connect(lambda result: worker.stop())
        worker.run()
        self.assertEqual(errors, [])
        self.assertEqual([sample.state for sample in observations], [PresenceState.PRESENT])
        pipeline.process.assert_called_once_with(frame)
        engine.analyze.assert_called_once_with(pipeline.process.return_value)

    @patch("backend.monitor_worker.CameraManager")
    def test_camera_read_failure_emits_unknown_presence_not_absence(self, camera_class):
        camera_class.return_value.open.return_value = True
        camera_class.return_value.read.return_value = (False, None)
        worker = MonitorWorker(settings=self.settings)
        observations = []

        def receive(observation):
            observations.append(observation)
            worker.stop()

        worker.presence_ready.connect(receive)
        worker.run()
        self.assertEqual([sample.state for sample in observations], [PresenceState.UNKNOWN])

if __name__ == "__main__":
    unittest.main()
