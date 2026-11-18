import unittest

import numpy as np

from backend.contracts import FramePacket, Landmark, PoseLandmarks
from computer_vision.cv_pipeline import CVPipeline


class FakeExtractor:
    def __init__(self, pose=None):
        self.pose = pose
        self.received_frame = None
        self.closed = False
        self.error = None

    def extract(self, frame):
        if self.error is not None:
            raise self.error

        self.received_frame = frame.copy()
        return self.pose

    def close(self):
        self.closed = True


class CVPipelineTests(unittest.TestCase):
    def setUp(self):
        self.extractor = FakeExtractor()
        self.pipeline = CVPipeline(extractor=self.extractor)
        self.addCleanup(self.pipeline.close)

        # Một pixel BGR để kiểm tra chuyển màu.
        self.frame = np.array([[[10, 20, 30]]], dtype=np.uint8)

    def test_returns_packet_with_landmarks(self):
        pose = PoseLandmarks(
            left_eye=Landmark(x=0.4, y=0.3, visibility=0.9)
        )
        self.extractor.pose = pose

        packet = self.pipeline.process(self.frame)

        self.assertIsInstance(packet, FramePacket)
        self.assertEqual(packet.frame_id, 0)
        self.assertIsInstance(packet.timestamp, float)
        self.assertIs(packet.landmarks, pose)

    def test_no_person_still_returns_packet(self):
        packet = self.pipeline.process(self.frame)

        self.assertIsNone(packet.landmarks)

    def test_extractor_receives_rgb_packet_keeps_bgr(self):
        packet = self.pipeline.process(self.frame)

        np.testing.assert_array_equal(
            self.extractor.received_frame,
            [[[30, 20, 10]]],
        )
        np.testing.assert_array_equal(packet.frame, self.frame)

    def test_extractor_receives_downscaled_frame_but_packet_keeps_full_size(self):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        packet = self.pipeline.process(frame)

        self.assertEqual(packet.frame.shape, (720, 1280, 3))
        self.assertEqual(self.extractor.received_frame.shape, (360, 640, 3))

    def test_packet_does_not_share_memory_with_input(self):
        packet = self.pipeline.process(self.frame)
        packet.frame[0, 0] = [0, 0, 0]

        np.testing.assert_array_equal(
            self.frame,
            [[[10, 20, 30]]],
        )

    def test_frame_ids_increase(self):
        ids = [
            self.pipeline.process(self.frame).frame_id
            for _ in range(3)
        ]

        self.assertEqual(ids, [0, 1, 2])

    def test_invalid_frame_does_not_consume_id(self):
        with self.assertRaises(ValueError):
            self.pipeline.process(None)

        packet = self.pipeline.process(self.frame)

        self.assertEqual(packet.frame_id, 0)

    def test_extractor_error_propagates_without_consuming_id(self):
        self.extractor.error = RuntimeError("Pose failed")

        with self.assertRaisesRegex(RuntimeError, "Pose failed"):
            self.pipeline.process(self.frame)

        self.extractor.error = None
        packet = self.pipeline.process(self.frame)

        self.assertEqual(packet.frame_id, 0)

    def test_close_releases_extractor(self):
        self.pipeline.close()

        self.assertTrue(self.extractor.closed)


if __name__ == "__main__":
    unittest.main()