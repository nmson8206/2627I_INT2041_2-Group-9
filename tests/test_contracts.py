import unittest

from backend.contracts import (
    AppSettings,
    PostureLabel,
    PostureResult
)


class TestPostureResult(unittest.TestCase):

    def make_result(self, confidence):
        return PostureResult(
            frame_id=1,
            timestamp=0.0,
            label=PostureLabel.GOOD,
            confidence=confidence
        )

    # Confidence hợp lệ, bao gồm hai giá trị biên
    def test_valid_confidence(self):
        for value in (0.0, 0.5, 1.0):
            with self.subTest(value=value):
                self.assertEqual(
                    self.make_result(value).confidence, value
                )

    # Confidence không hợp lệ
    def test_invalid_confidence(self):
        for value in (
            -0.01, 1.01,
            float("nan"), float("inf"), -float("inf")
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.make_result(value)


class TestAppSettings(unittest.TestCase):

    def make_settings(self, **kwargs):
        values = dict(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=5.0
        )
        values.update(kwargs)
        return AppSettings(**values)

    # Kiểm tra cấu hình tại các giá trị biên hợp lệ
    def test_valid_settings(self):
        settings = self.make_settings(
            camera_index=0,
            target_fps=1,
            warning_after_seconds=0,
            warning_cooldown_seconds=0
        )

        self.assertEqual(settings.camera_index, 0)
        self.assertEqual(settings.target_fps, 1)
        self.assertEqual(settings.warning_after_seconds, 0)
        self.assertEqual(settings.warning_cooldown_seconds, 0)

    # Camera phải là số nguyên không âm
    def test_invalid_camera_index(self):
        for value in (-1, 0.5, True, "0"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.make_settings(camera_index=value)

    # FPS phải là số nguyên dương
    def test_invalid_target_fps(self):
        for value in (-1, 0, 1.5, True, "15"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.make_settings(target_fps=value)

    # Thời gian cảnh báo phải hữu hạn và không âm
    def test_invalid_warning_times(self):
        for field in (
            "warning_after_seconds",
            "warning_cooldown_seconds"
        ):
            for value in (
                -0.01, float("nan"), float("inf"),
                -float("inf"), True, "3"
            ):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        self.make_settings(**{field: value})

    # Đường dẫn model không được rỗng
    def test_invalid_model_path(self):
        for value in ("", "   ", None, 123):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.make_settings(model_path=value)

    # System tray phải nhận đúng kiểu bool
    def test_invalid_system_tray(self):
        for value in (0, 1, "True", None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.make_settings(enable_system_tray=value)

    def test_eye_break_defaults_and_validation(self):
        self.assertTrue(self.make_settings().eye_break_enabled)
        self.assertEqual(self.make_settings().eye_break_interval_minutes, 20)
        for value in (0, 121, 1.5, True, '20', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_settings(eye_break_interval_minutes=value)
        for value in (0, 1, 'True', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_settings(eye_break_enabled=value)


if __name__ == "__main__":
    unittest.main()
