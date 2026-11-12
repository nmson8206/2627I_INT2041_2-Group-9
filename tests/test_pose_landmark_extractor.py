import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from backend.contracts import PoseLandmarks
from computer_vision.pose_landmark_extractor import PoseLandmarkExtractor


class PoseLandmarkExtractorTests(unittest.TestCase):
    def setUp(self):
        # Thay đối tượng MediaPipe Pose bằng mock:
        # không khởi tạo model thật, không cần webcam.
        patcher = patch(
            "computer_vision.pose_landmark_extractor.mp.solutions.pose.Pose"
        )
        self.mock_pose_class = patcher.start()
        self.addCleanup(patcher.stop)

        self.mock_pose = self.mock_pose_class.return_value
        self.extractor = PoseLandmarkExtractor()
        self.addCleanup(self.extractor.close)

        self.frame = np.zeros((480, 640, 3), dtype=np.uint8)

    def make_points(self):
        # MediaPipe Pose trả về 33 điểm.
        # Tạo đối tượng riêng biệt cho từng điểm.
        return [
            SimpleNamespace(x=0.4, y=0.6, visibility=0.9)
            for _ in range(33)
        ]

    def set_pose_result(self, points):
        self.mock_pose.process.return_value = SimpleNamespace(
            pose_landmarks=SimpleNamespace(landmark=points)
        )

    def test_no_person_returns_none(self):
        self.mock_pose.process.return_value = SimpleNamespace(
            pose_landmarks=None
        )

        result = self.extractor.extract(self.frame)

        self.assertIsNone(result)

    def test_person_returns_expected_landmarks(self):
        points = self.make_points()
        indices = self.extractor._pose_module.PoseLandmark

        expected = {
            "left_eye": indices.LEFT_EYE,
            "right_eye": indices.RIGHT_EYE,
            "left_ear": indices.LEFT_EAR,
            "right_ear": indices.RIGHT_EAR,
            "left_shoulder": indices.LEFT_SHOULDER,
            "right_shoulder": indices.RIGHT_SHOULDER,
        }

        # Mỗi điểm có tọa độ riêng để phát hiện lấy nhầm index.
        for number, index in enumerate(expected.values(), start=1):
            points[index.value].x = number / 10

        self.set_pose_result(points)

        result = self.extractor.extract(self.frame)

        self.assertIsInstance(result, PoseLandmarks)

        for field, index in expected.items():
            with self.subTest(field=field):
                landmark = getattr(result, field)
                self.assertIsNotNone(landmark)
                self.assertAlmostEqual(landmark.x, points[index.value].x)
                self.assertAlmostEqual(landmark.y, 0.6)
                self.assertAlmostEqual(landmark.visibility, 0.9)

        passed_frame = self.mock_pose.process.call_args.args[0]
        self.assertIs(passed_frame, self.frame)

    def test_low_visibility_only_removes_affected_point(self):
        points = self.make_points()
        index = self.extractor._pose_module.PoseLandmark.LEFT_EYE.value
        points[index].visibility = 0.4
        self.set_pose_result(points)

        result = self.extractor.extract(self.frame)

        self.assertIsNone(result.left_eye)
        self.assertIsNotNone(result.right_eye)

    def test_invalid_point_values_return_none(self):
        invalid_values = [
            {"x": -0.1},
            {"x": 1.1},
            {"y": -0.1},
            {"y": 1.1},
            {"visibility": 0.49},
            {"visibility": 1.1},
            {"x": float("nan")},
            {"y": float("inf")},
        ]

        for changes in invalid_values:
            with self.subTest(changes=changes):
                values = {"x": 0.4, "y": 0.6, "visibility": 0.9}
                values.update(changes)

                result = self.extractor._to_landmark(
                    SimpleNamespace(**values)
                )

                self.assertIsNone(result)

    def test_boundary_values_are_accepted(self):
        point = SimpleNamespace(x=0.0, y=1.0, visibility=0.5)

        result = self.extractor._to_landmark(point)

        self.assertIsNotNone(result)
        self.assertEqual(result.visibility, 0.5)

    def test_invalid_frame_raises_before_processing(self):
        invalid_frames = [
            None,
            [],
            np.empty((0, 0, 3), dtype=np.uint8),
            np.zeros((10, 10), dtype=np.uint8),
            np.zeros((10, 10, 4), dtype=np.uint8),
            np.zeros((10, 10, 3), dtype=np.float32),
        ]

        for frame in invalid_frames:
            with self.subTest(
                frame_type=type(frame).__name__,
                shape=getattr(frame, "shape", None),
            ):
                with self.assertRaises(ValueError):
                    self.extractor.extract(frame)

        self.mock_pose.process.assert_not_called()

    def test_mediapipe_error_is_not_hidden(self):
        self.mock_pose.process.side_effect = RuntimeError("Pose failed")

        with self.assertRaisesRegex(RuntimeError, "Pose failed"):
            self.extractor.extract(self.frame)

    def test_close_releases_resources(self):
        self.extractor.close()

        self.mock_pose.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()