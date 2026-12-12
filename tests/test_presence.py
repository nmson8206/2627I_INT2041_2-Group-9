import unittest

import numpy as np

from backend.contracts import FramePacket, Landmark, PoseLandmarks, PresenceState
from backend.presence import classify_presence


class PresenceTests(unittest.TestCase):
    def packet(self, landmarks=None, frame=None):
        if frame is None:
            gradient = np.tile(np.arange(64, dtype=np.uint8) * 3, (48, 1))
            frame = np.repeat(gradient[:, :, None], 3, axis=2)
        return FramePacket(0, 0, frame, landmarks=landmarks)

    def test_no_pose_on_valid_image_is_absent(self):
        self.assertEqual(classify_presence(self.packet()), PresenceState.ABSENT)

    def test_shoulders_or_head_are_enough_even_if_posture_cannot_be_classified(self):
        point = Landmark(0.5, 0.5, 0.9)
        for pose in (PoseLandmarks(left_shoulder=point, right_shoulder=point),
                     PoseLandmarks(left_eye=point, right_eye=point),
                     PoseLandmarks(left_ear=point, right_ear=point)):
            with self.subTest(pose=pose):
                self.assertEqual(classify_presence(self.packet(pose)), PresenceState.PRESENT)

    def test_partial_or_low_confidence_pose_is_unknown(self):
        for pose in (PoseLandmarks(), PoseLandmarks(left_eye=Landmark(0.5, 0.5)),
                     PoseLandmarks(left_eye=Landmark(0.5, 0.5, 0.1), right_eye=Landmark(0.5, 0.5)),
                     PoseLandmarks(left_shoulder=Landmark(float('nan'), 0.5))):
            with self.subTest(pose=pose):
                self.assertEqual(classify_presence(self.packet(pose)), PresenceState.UNKNOWN)

    def test_dark_flat_or_invalid_images_are_unknown_not_absent(self):
        for frame in (np.zeros((48, 64, 3), dtype=np.uint8),
                      np.full((48, 64, 3), 100, dtype=np.uint8),
                      np.zeros((48, 64), dtype=np.uint8), np.zeros((0, 0, 3), dtype=np.uint8)):
            with self.subTest(shape=frame.shape):
                self.assertEqual(classify_presence(self.packet(frame=frame)), PresenceState.UNKNOWN)
