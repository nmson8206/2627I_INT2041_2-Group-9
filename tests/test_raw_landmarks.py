import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from backend.contracts import FramePacket
from computer_vision.cv_pipeline import CVPipeline
from computer_vision.pose_landmark_extractor import PoseLandmarkExtractor

try:
    from AI_ML.feature_builder import FEATURE_DIM, build_features_from_landmarks
    HOG_AVAILABLE = True
except AttributeError:  # opencv-python thuan khong co cv2.HOGDescriptor
    HOG_AVAILABLE = False


def make_points(count=33, visibility=0.9):
    return [
        SimpleNamespace(x=0.5, y=0.5, z=0.0, visibility=visibility)
        for _ in range(count)
    ]


class ExtractRawLandmarksTests(unittest.TestCase):
    def setUp(self):
        patcher = patch(
            "computer_vision.pose_landmark_extractor.mp.solutions.pose.Pose"
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.extractor = PoseLandmarkExtractor()
        self.addCleanup(self.extractor.close)
        self.pose = self.extractor._pose
        self.frame = np.zeros((480, 640, 3), dtype=np.uint8)

    def return_points(self, points):
        self.pose.process.return_value = SimpleNamespace(
            pose_landmarks=SimpleNamespace(landmark=points)
        )

    def test_raw_has_33_points_in_mediapipe_order(self):
        points = make_points()
        for index in range(33):
            points[index].x = index / 33
        self.return_points(points)
        self.extractor.extract(self.frame)

        raw = self.extractor.raw_landmarks
        self.assertEqual(len(raw), 33)
        for index in range(33):
            self.assertAlmostEqual(raw[index].x, index / 33)

    def test_raw_keeps_z(self):
        points = make_points()
        points[11].z = -0.42
        self.return_points(points)
        self.extractor.extract(self.frame)
        self.assertAlmostEqual(self.extractor.raw_landmarks[11].z, -0.42)

    def test_raw_tolerates_missing_z(self):
        points = make_points()
        points[0] = SimpleNamespace(x=0.5, y=0.5, visibility=0.9)
        self.return_points(points)
        self.extractor.extract(self.frame)
        self.assertEqual(self.extractor.raw_landmarks[0].z, 0.0)

    def test_low_visibility_stays_in_raw_but_is_none_in_named_fields(self):
        points = make_points()
        points[2].visibility = 0.2
        self.return_points(points)
        result = self.extractor.extract(self.frame)

        self.assertIsNone(result.left_eye)
        self.assertAlmostEqual(self.extractor.raw_landmarks[2].visibility, 0.2)

    def test_invalid_point_becomes_empty_landmark_without_shifting_index(self):
        points = make_points()
        points[5].x = 1.4
        self.return_points(points)
        self.extractor.extract(self.frame)

        raw = self.extractor.raw_landmarks
        self.assertEqual(len(raw), 33)
        self.assertEqual(raw[5].visibility, 0.0)
        self.assertAlmostEqual(raw[4].x, 0.5)

    def test_no_person_clears_previous_raw(self):
        self.return_points(make_points())
        self.extractor.extract(self.frame)
        self.assertIsNotNone(self.extractor.raw_landmarks)

        self.pose.process.return_value = SimpleNamespace(pose_landmarks=None)
        self.assertIsNone(self.extractor.extract(self.frame))
        self.assertIsNone(self.extractor.raw_landmarks)


class FakeExtractor:
    def __init__(self, raw=None, with_attribute=True):
        if with_attribute:
            self.raw_landmarks = raw

    def extract(self, frame):
        return None

    def close(self):
        pass


class PipelineRawLandmarksTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((48, 64, 3), dtype=np.uint8)

    def test_pipeline_copies_raw_into_packet(self):
        raw = tuple(
            SimpleNamespace(x=0.5, y=0.5, visibility=1.0, z=0.0)
            for _ in range(33)
        )
        pipeline = CVPipeline(extractor=FakeExtractor(raw=raw))
        self.addCleanup(pipeline.close)

        packet = pipeline.process(self.frame)

        self.assertIsInstance(packet, FramePacket)
        self.assertEqual(len(packet.raw_landmarks), 33)

    def test_pipeline_survives_extractor_without_raw_attribute(self):
        pipeline = CVPipeline(extractor=FakeExtractor(with_attribute=False))
        self.addCleanup(pipeline.close)

        self.assertIsNone(pipeline.process(self.frame).raw_landmarks)


@unittest.skipUnless(HOG_AVAILABLE, "can opencv-contrib-python")
class HogFeatureIntegrationTests(unittest.TestCase):
    def test_hog_features_can_be_built_from_raw_landmarks(self):
        from backend.contracts import Landmark

        points = [
            Landmark(x=0.5, y=0.5, visibility=0.0, z=0.0) for _ in range(33)
        ]
        points[2] = Landmark(x=0.42, y=0.30, visibility=0.9)
        points[5] = Landmark(x=0.58, y=0.30, visibility=0.9)
        points[11] = Landmark(x=0.35, y=0.60, visibility=0.9)
        points[12] = Landmark(x=0.65, y=0.60, visibility=0.9)

        features = build_features_from_landmarks(tuple(points), (640, 480))

        self.assertIsNotNone(features)
        self.assertEqual(features.shape, (FEATURE_DIM,))


if __name__ == "__main__":
    unittest.main()