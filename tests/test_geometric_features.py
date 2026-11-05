import unittest
from types import SimpleNamespace

import numpy as np

from AI_ML.feature_builder import (
    GEOMETRIC_FEATURE_DIM,
    GEOMETRIC_FEATURE_NAMES,
    GEOMETRIC_REQUIRED,
    LEFT_EYE,
    LEFT_SHOULDER,
    RIGHT_EYE,
    RIGHT_SHOULDER,
    build_geometric_features,
    landmarks_to_array,
)

FRAME_SIZE = (640, 480)


def make_landmarks():
    # Người ngồi thẳng: hai vai và hai mắt nằm ngang, đầu ở chính giữa hai vai.
    arr = np.zeros((33, 4), dtype=np.float32)
    arr[LEFT_EYE] = (0.55, 0.30, 0.0, 0.99)
    arr[RIGHT_EYE] = (0.45, 0.30, 0.0, 0.99)
    arr[LEFT_SHOULDER] = (0.75, 0.60, 0.0, 0.99)
    arr[RIGHT_SHOULDER] = (0.25, 0.60, 0.0, 0.99)
    return arr


class GeometricFeatureTests(unittest.TestCase):
    def feature(self, values, name):
        return values[GEOMETRIC_FEATURE_NAMES.index(name)]

    def test_values_for_upright_person(self):
        values = build_geometric_features(make_landmarks(), FRAME_SIZE)
        self.assertEqual(values.size, GEOMETRIC_FEATURE_DIM)
        self.assertAlmostEqual(self.feature(values, "shoulder_tilt_deg"), 0.0, places=3)
        self.assertAlmostEqual(self.feature(values, "eye_tilt_deg"), 0.0, places=3)
        self.assertAlmostEqual(self.feature(values, "neck_lateral_deg"), 0.0, places=3)
        # sw = 320 px, vai cách mắt 144 px, hai mắt cách nhau 64 px.
        self.assertAlmostEqual(self.feature(values, "eye_height"), 0.45, places=3)
        self.assertAlmostEqual(self.feature(values, "face_scale"), 0.2, places=3)

    def test_same_scene_at_different_resolution_gives_same_features(self):
        # Thu dữ liệu ở 1280x720 nhưng CameraManager mở 640x480: feature không được đổi
        # khi cùng một cảnh chỉ khác độ phân giải.
        np.testing.assert_allclose(
            build_geometric_features(make_landmarks(), (1280, 720)),
            build_geometric_features(make_landmarks(), (640, 360)),
            rtol=1e-5,
        )

    def test_sitting_closer_or_farther_gives_same_features(self):
        # Phóng to quanh tâm ảnh giống người ngồi gần hoặc xa camera hơn.
        for scale in (0.8, 1.15):
            arr = make_landmarks()
            arr[:, :2] = 0.5 + (arr[:, :2] - 0.5) * scale
            np.testing.assert_allclose(
                build_geometric_features(arr, FRAME_SIZE),
                build_geometric_features(make_landmarks(), FRAME_SIZE),
                rtol=1e-4,
                atol=1e-3,
            )

    def test_head_tilt_changes_eye_tilt(self):
        arr = make_landmarks()
        arr[LEFT_EYE, 1] += 0.05
        values = build_geometric_features(arr, FRAME_SIZE)
        self.assertGreater(self.feature(values, "eye_tilt_deg"), 10.0)

    def test_z_is_not_used(self):
        arr = make_landmarks()
        with_z = arr.copy()
        with_z[:, 2] = -0.7
        np.testing.assert_array_equal(
            build_geometric_features(arr, FRAME_SIZE),
            build_geometric_features(with_z, FRAME_SIZE),
        )

    def test_only_eyes_and_shoulders_are_required(self):
        # Mọi điểm khác có visibility 0, như khi webcam không thấy mũi hay miệng.
        self.assertIsNotNone(build_geometric_features(make_landmarks(), FRAME_SIZE))

    def test_missing_required_landmark_returns_none(self):
        for idx in GEOMETRIC_REQUIRED:
            arr = make_landmarks()
            arr[idx, 3] = 0.1
            self.assertIsNone(build_geometric_features(arr, FRAME_SIZE))

    def test_landmark_outside_frame_returns_none(self):
        arr = make_landmarks()
        arr[LEFT_SHOULDER, 0] = 1.2
        self.assertIsNone(build_geometric_features(arr, FRAME_SIZE))

    def test_landmark_objects_without_z(self):
        # Kiểu Landmark(x, y, visibility) mà CV gửi không có thuộc tính z.
        arr = make_landmarks()
        points = [SimpleNamespace(x=float(p[0]), y=float(p[1]), visibility=float(p[3])) for p in arr]
        np.testing.assert_array_equal(landmarks_to_array(points)[:, [0, 1, 3]], arr[:, [0, 1, 3]])
        np.testing.assert_array_equal(
            build_geometric_features(points, FRAME_SIZE),
            build_geometric_features(arr, FRAME_SIZE),
        )


if __name__ == "__main__":
    unittest.main()
