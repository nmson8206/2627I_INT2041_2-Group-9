import unittest

import numpy as np

from computer_vision.frame_preprocessor import FramePreprocessor


class FramePreprocessorTests(unittest.TestCase):
    def setUp(self):
        self.processor = FramePreprocessor()

    def test_preprocess_preserves_content(self):
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        result = self.processor.pre_process(frame)

        np.testing.assert_array_equal(result, frame)
        self.assertFalse(np.shares_memory(result, frame))

    def test_preprocess_does_not_modify_input(self):
        frame = np.zeros((2, 2, 3), dtype=np.uint8)

        result = self.processor.pre_process(frame)
        result[0, 0] = [10, 20, 30]

        np.testing.assert_array_equal(frame[0, 0], [0, 0, 0])

    def test_prepare_for_pose_swaps_color_channels(self):
        # BGR: xanh dương = 10, xanh lá = 20, đỏ = 30
        frame = np.array([[[10, 20, 30]]], dtype=np.uint8)

        result = self.processor.prepare_for_pose(frame)

        np.testing.assert_array_equal(result[0, 0], [30, 20, 10])
        np.testing.assert_array_equal(frame[0, 0], [10, 20, 30])

    def test_prepare_for_pose_downscales_large_frame_keeping_aspect(self):
        # 16:9 phải thành 640x360, không được thành 640x480.
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        result = FramePreprocessor(max_side=640).prepare_for_pose(frame)

        self.assertEqual(result.shape, (360, 640, 3))

    def test_prepare_for_pose_does_not_upscale_small_frame(self):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)

        result = FramePreprocessor(max_side=640).prepare_for_pose(frame)

        self.assertEqual(result.shape, (240, 320, 3))

    def test_prepare_for_pose_can_disable_resize(self):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        result = FramePreprocessor(max_side=0).prepare_for_pose(frame)

        self.assertEqual(result.shape, (720, 1280, 3))

    def test_prepare_for_pose_per_call_max_side_override(self):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        result = FramePreprocessor().prepare_for_pose(frame, max_side=320)

        self.assertEqual(result.shape, (180, 320, 3))

    def test_invalid_frames_raise_value_error(self):
        invalid_frames = [
            None,
            [],
            np.empty((0, 0, 3), dtype=np.uint8),
            np.zeros((10, 10), dtype=np.uint8),
            np.zeros((10, 10, 4), dtype=np.uint8),
            np.zeros((10, 10, 3), dtype=np.float32),
        ]

        for frame in invalid_frames:
            for method_name in ("pre_process", "prepare_for_pose"):
                with self.subTest(
                    method=method_name,
                    frame_type=type(frame).__name__,
                    shape=getattr(frame, "shape", None),
                ):
                    with self.assertRaises(ValueError):
                        getattr(self.processor, method_name)(frame)


class MaxSideTests(unittest.TestCase):
    def test_default_is_640(self):
        self.assertEqual(FramePreprocessor().max_side, 640)

    def test_none_disables_resize(self):
        self.assertIsNone(FramePreprocessor(max_side=None).max_side)

    def test_negative_max_side_is_rejected(self):
        with self.assertRaises(ValueError):
            FramePreprocessor(max_side=-5)


if __name__ == "__main__":
    unittest.main()
