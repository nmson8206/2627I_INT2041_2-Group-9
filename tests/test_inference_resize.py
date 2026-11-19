import unittest

import numpy as np

from computer_vision.cv_pipeline import CVPipeline
from computer_vision.frame_preprocessor import FramePreprocessor


class InferenceResizeTests(unittest.TestCase):
    def test_large_frame_is_downscaled(self):
        rgb = FramePreprocessor(max_side=640).prepare_for_pose(
            np.zeros((720, 1280, 3), dtype=np.uint8))
        self.assertEqual(rgb.shape, (360, 640, 3))

    def test_aspect_ratio_is_preserved(self):
        # 16:9 phải thành 640x360, KHÔNG được thành 640x480
        rgb = FramePreprocessor(max_side=640).prepare_for_pose(
            np.zeros((1080, 1920, 3), dtype=np.uint8))
        self.assertEqual(rgb.shape, (360, 640, 3))

    def test_small_frame_is_not_upscaled(self):
        rgb = FramePreprocessor(max_side=640).prepare_for_pose(
            np.zeros((240, 320, 3), dtype=np.uint8))
        self.assertEqual(rgb.shape, (240, 320, 3))

    def test_zero_disables_resize(self):
        rgb = FramePreprocessor(max_side=0).prepare_for_pose(
            np.zeros((720, 1280, 3), dtype=np.uint8))
        self.assertEqual(rgb.shape, (720, 1280, 3))

    def test_color_order_is_rgb(self):
        frame = np.array([[[10, 20, 30]]], dtype=np.uint8)
        rgb = FramePreprocessor().prepare_for_pose(frame)
        np.testing.assert_array_equal(rgb[0, 0], [30, 20, 10])

    def test_input_is_not_modified(self):
        frame = np.full((720, 1280, 3), 7, dtype=np.uint8)
        rgb = FramePreprocessor(max_side=640).prepare_for_pose(frame)
        self.assertFalse(np.shares_memory(rgb, frame))
        self.assertTrue((frame == 7).all())

    def test_invalid_frame_raises(self):
        with self.assertRaises(ValueError):
            FramePreprocessor().prepare_for_pose(None)


class PipelineKeepsFullFrameTests(unittest.TestCase):
    class RecordingExtractor:
        def __init__(self):
            self.received_shape = None
            self.raw_landmarks = None

        def extract(self, frame):
            self.received_shape = frame.shape
            return None

        def close(self):
            pass

    def test_extractor_gets_small_frame_but_packet_keeps_original(self):
        extractor = self.RecordingExtractor()
        pipeline = CVPipeline(extractor=extractor)
        self.addCleanup(pipeline.close)

        packet = pipeline.process(np.zeros((720, 1280, 3), dtype=np.uint8))

        self.assertEqual(packet.frame.shape, (720, 1280, 3))     # contract
        self.assertEqual(extractor.received_shape, (360, 640, 3))  # inference