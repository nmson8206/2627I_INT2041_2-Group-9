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

    def test_to_rgb_swaps_color_channels(self):
        # BGR: xanh dương = 10, xanh lá = 20, đỏ = 30
        frame = np.array([[[10, 20, 30]]], dtype=np.uint8)

        result = self.processor.to_rgb(frame)

        np.testing.assert_array_equal(result[0, 0], [30, 20, 10])
        np.testing.assert_array_equal(frame[0, 0], [10, 20, 30])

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
            for method_name in ("pre_process", "to_rgb"):
                with self.subTest(
                    method=method_name,
                    frame_type=type(frame).__name__,
                    shape=getattr(frame, "shape", None),
                ):
                    with self.assertRaises(ValueError):
                        getattr(self.processor, method_name)(frame)


if __name__ == "__main__":
    unittest.main()