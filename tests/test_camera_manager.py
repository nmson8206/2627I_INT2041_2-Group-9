"""Kiểm thử CameraManager không truy cập webcam thật.

Chạy: python -m unittest discover -s tests -p "test_camera_manager.py" -v
"""

import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from computer_vision.camera_manager import CameraManager


class CameraManagerTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("computer_vision.camera_manager.cv2.VideoCapture")
        self.factory = patcher.start()
        self.addCleanup(patcher.stop)
        self.capture = self.factory.return_value
        self.capture.isOpened.return_value = True
        self.manager = CameraManager(camera_index=2)
        self.addCleanup(self.manager.release)

    def test_constructor_does_not_open_camera(self):
        self.factory.assert_not_called()

    def test_open_uses_selected_index_and_is_idempotent(self):
        self.assertTrue(self.manager.open())
        self.assertTrue(self.manager.open())
        self.factory.assert_called_once_with(2)

    def test_read_before_open_returns_failure(self):
        self.assertEqual(self.manager.read(), (False, None))
        self.factory.assert_not_called()

    def test_read_returns_original_bgr_frame(self):
        frame = np.array([[[10, 20, 30]]], dtype=np.uint8)
        self.capture.read.return_value = (True, frame)
        self.manager.open()
        success, result = self.manager.read()
        self.assertTrue(success)
        self.assertIs(result, frame)
        np.testing.assert_array_equal(result[0, 0], [10, 20, 30])

    def test_failed_or_empty_read_returns_failure(self):
        self.manager.open()
        for response in ((False, None), (False, np.ones((1, 1, 3))),
                         (True, None), (True, np.empty((0, 0, 3)))):
            with self.subTest(response=response):
                self.capture.read.return_value = response
                self.assertEqual(self.manager.read(), (False, None))

    def test_closed_device_is_not_read(self):
        self.manager.open()
        self.capture.isOpened.return_value = False
        self.assertEqual(self.manager.read(), (False, None))
        self.capture.read.assert_not_called()

    def test_release_before_open_is_safe(self):
        self.manager.release()
        self.manager.release()
        self.factory.assert_not_called()

    def test_release_is_idempotent_and_read_after_release_fails(self):
        self.manager.open()
        self.manager.release()
        self.manager.release()
        self.capture.release.assert_called_once_with()
        self.assertEqual(self.manager.read(), (False, None))

    def test_can_open_again_after_release(self):
        second_capture = Mock()
        second_capture.isOpened.return_value = True
        self.factory.side_effect = [self.capture, second_capture]
        self.assertTrue(self.manager.open())
        self.manager.release()
        self.assertTrue(self.manager.open())
        self.assertEqual(self.factory.call_count, 2)
        self.capture.release.assert_called_once_with()
        self.manager.release()
        second_capture.release.assert_called_once_with()

    def test_failed_open_releases_device_and_allows_retry(self):
        self.capture.isOpened.return_value = False
        self.assertFalse(self.manager.open())
        self.capture.release.assert_called_once_with()
        self.assertEqual(self.manager.read(), (False, None))
        self.capture.isOpened.return_value = True
        self.assertTrue(self.manager.open())

    def test_open_exception_returns_failure(self):
        self.factory.side_effect = cv2.error("Cannot open camera")
        self.assertFalse(self.manager.open())
        self.assertEqual(self.manager.read(), (False, None))

    def test_status_exception_during_open_releases_device(self):
        self.capture.isOpened.side_effect = cv2.error("Cannot query camera")
        self.assertFalse(self.manager.open())
        self.capture.release.assert_called_once_with()

    def test_read_exception_returns_failure(self):
        self.manager.open()
        self.capture.read.side_effect = cv2.error("Cannot read frame")
        self.assertEqual(self.manager.read(), (False, None))

    def test_release_exception_does_not_break_repeated_cleanup(self):
        self.manager.open()
        self.capture.release.side_effect = cv2.error("Cannot close camera")
        self.manager.release()
        self.manager.release()
        self.capture.release.assert_called_once_with()
        self.assertEqual(self.manager.read(), (False, None))


if __name__ == "__main__":
    unittest.main()
