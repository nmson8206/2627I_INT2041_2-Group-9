import unittest
import tempfile
from pathlib import Path
from dataclasses import replace

from backend.settings import SettingsRepository
from backend.app_controller import AppController


class SettingsRepositoryTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.path = Path(self.temp_dir.name) / "settings.json"

        self.repo = SettingsRepository(self.path)
        self.defaults = AppController.default_settings()

    def test_missing_json(self):
        settings = self.repo.load(self.defaults)

        self.assertEqual(settings, self.defaults)

    def test_empty_json(self):
        self.path.write_text("{}", encoding="utf-8")

        settings = self.repo.load(self.defaults)

        self.assertEqual(settings, self.defaults)

    def test_empty_file(self):
        self.path.write_text("", encoding="utf-8")

        settings = self.repo.load(self.defaults)

        self.assertEqual(settings, self.defaults)

    def test_json_overrides_defaults(self):
        self.path.write_text(
            '{"warning_after_seconds": 7}',
            encoding="utf-8"
        )

        settings = self.repo.load(self.defaults)

        self.assertEqual(settings.warning_after_seconds, 7)
        self.assertEqual(
            settings.warning_cooldown_seconds,
            self.defaults.warning_cooldown_seconds
        )

    def test_save_and_reload(self):
        updated = replace(
            self.defaults,
            warning_after_seconds=8,
            warning_cooldown_seconds=20,
            eye_break_enabled=False,
            eye_break_interval_minutes=30
        )

        self.repo.save(updated)

        loaded = self.repo.load(self.defaults)

        self.assertEqual(loaded, updated)

    def test_legacy_settings_get_eye_break_defaults(self):
        self.path.write_text('{"warning_after_seconds": 7}', encoding='utf-8')
        loaded = self.repo.load(self.defaults)
        self.assertTrue(loaded.eye_break_enabled)
        self.assertEqual(loaded.eye_break_interval_minutes, 20)
    
    def test_default_model_path(self):
        from backend.contracts import AppSettings

        settings = AppSettings(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=10.0
        )

        self.assertEqual(
            settings.model_path,
            "models/posture6.joblib"
        )

    def test_legacy_model_path_migration(self):
        from backend.contracts import AppSettings

        defaults = AppSettings(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=10.0
        )

        self.repo.save(
            AppSettings(
                warning_after_seconds=5.0,
                warning_cooldown_seconds=20.0,
                model_path="models/posture_model.joblib"
            )
        )

        loaded = self.repo.load(defaults)

        self.assertEqual(
            loaded.model_path,
            "models/posture6.joblib"
        )
        self.assertEqual(loaded.warning_after_seconds, 5.0)
        self.assertEqual(loaded.warning_cooldown_seconds, 20.0)

    def test_custom_model_path_preserved(self):
        from backend.contracts import AppSettings

        defaults = AppSettings(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=10.0
        )

        custom = AppSettings(
            warning_after_seconds=3.0,
            warning_cooldown_seconds=10.0,
            model_path="models/custom.joblib"
        )

        self.repo.save(custom)
        loaded = self.repo.load(defaults)

        self.assertEqual(
            loaded.model_path,
            "models/custom.joblib"
        )

if __name__ == "__main__":
    unittest.main()
