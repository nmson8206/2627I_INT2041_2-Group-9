import unittest
from unittest.mock import patch
from backend.contracts import AppSettings
from backend.paths import resource_path

import main


class TestMain(unittest.TestCase):

    def setUp(self):
        for name in (
            "QApplication",
            "QIcon",
            "CVPipeline",
            "Posture6Classifier",
            "MainWindow",
            "QSystemTrayIcon",
            "SettingsRepository",
        ):
            patcher = patch(f"main.{name}")
            mock = patcher.start()
            self.addCleanup(patcher.stop)
            setattr(self, name, mock)

        self.QSystemTrayIcon.isSystemTrayAvailable.return_value = False
        self.QApplication.return_value.exec.return_value = 0
        self.SettingsRepository.return_value.load.side_effect = (lambda defaults: defaults)

    def test_normal_exit(self):
        result = main.main()

        self.assertEqual(result, 0)

        self.Posture6Classifier.return_value.close.assert_called_once()
        self.CVPipeline.return_value.close.assert_called_once()

    def test_window_initialization_failure(self):
        self.MainWindow.side_effect = RuntimeError("Window error")

        with self.assertRaises(RuntimeError):
            main.main()

        self.Posture6Classifier.return_value.close.assert_called_once()
        self.CVPipeline.return_value.close.assert_called_once()

    def test_ai_cleanup_failure(self):
        self.Posture6Classifier.return_value.close.side_effect = (
            RuntimeError("AI cleanup error")
        )

        with self.assertRaises(RuntimeError):
            main.main()

        self.CVPipeline.return_value.close.assert_called_once()

    def test_default_model_path(self):
        main.main()

        self.Posture6Classifier.assert_called_once_with(
            model_path=resource_path("models/posture6.joblib")
        )

        self.SettingsRepository.return_value.load.assert_called_once()

    def test_custom_model_path(self):
        settings = AppSettings(
            warning_after_seconds=5.0,
            warning_cooldown_seconds=20.0,
            model_path="models/custom.joblib"
        )

        self.SettingsRepository.return_value.load.side_effect = None
        self.SettingsRepository.return_value.load.return_value = settings

        main.main()

        self.Posture6Classifier.assert_called_once_with(
            model_path=resource_path(settings.model_path)
        )

        self.MainWindow.assert_called_once_with(
            self.CVPipeline.return_value,
            self.Posture6Classifier.return_value,
            initial_settings=settings,
            settings_load_failed=False
        )

    def test_settings_load_failure(self):
        self.SettingsRepository.return_value.load.side_effect = (
            ValueError("Invalid settings file")
        )

        result = main.main()

        self.assertEqual(result, 0)

        self.Posture6Classifier.assert_called_once_with(
            model_path=resource_path("models/posture6.joblib")
        )

        self.MainWindow.assert_called_once_with(
            self.CVPipeline.return_value,
            self.Posture6Classifier.return_value,
            initial_settings=main.AppController.default_settings(),
            settings_load_failed=True
        )

    def test_eye_break_notification_is_connected_to_system_tray(self):
        self.QSystemTrayIcon.isSystemTrayAvailable.return_value = True
        with patch('main.QMenu'):
            main.main()
        signal = self.MainWindow.return_value.controller.eye_break_triggered
        callback = signal.connect.call_args.args[0]
        callback()
        self.assertEqual(
            self.QSystemTrayIcon.return_value.showMessage.call_args.args[0],
            'PostureAI - Đến lúc nghỉ mắt'
        )

if __name__ == "__main__":
    unittest.main()
