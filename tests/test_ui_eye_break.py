import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QLabel

from backend.app_controller import AppController
from backend.contracts import PresenceObservation, PresenceState
from ui.main_window import MainWindow


class EyeBreakUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        patcher = patch('ui.main_window.AppController')
        controller = patcher.start().return_value
        self.addCleanup(patcher.stop)
        controller.settings = AppController.default_settings()
        controller.default_settings.return_value = AppController.default_settings()
        self.window = MainWindow(appearance_settings=QSettings(
            temporary.name + '/appearance.ini', QSettings.Format.IniFormat
        ))
        self.window._confirm_exit = False
        self.window.show()
        self.window.set_monitoring(True)
        self.app.processEvents()

    def tearDown(self):
        self.window.close_eye_break()
        self.window._confirm_exit = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_settings_sync_does_not_emit_and_user_changes_emit(self):
        page = self.window.page_settings
        changes = QSignalSpy(page.eye_break_changed)
        page.set_eye_break(True, 20)
        self.assertEqual(changes.count(), 0)
        page.eye_break_interval.setValue(30)
        self.assertEqual(changes.at(0), [True, 30])
        page.eye_break_toggle.setChecked(False)
        self.assertEqual(changes.at(1), [False, 30])
        self.assertFalse(page.eye_break_interval.isEnabled())

    def test_countdown_waits_for_start_and_finishes_after_twenty_seconds(self):
        started = QSignalSpy(self.window.eye_break_started)
        dismissed = QSignalSpy(self.window.eye_break_dismissed)
        self.window.show_eye_break()
        dialog = self.window.eye_break_dialog
        self.window.show_eye_break()
        self.assertIs(dialog, self.window.eye_break_dialog)
        self.assertFalse(dialog.isModal())
        self.assertFalse(dialog.timer.isActive())
        with patch('ui.eye_break_dialog.time.monotonic', return_value=100):
            QTest.mouseClick(dialog.confirm_button, Qt.MouseButton.LeftButton)
        self.assertEqual(started.count(), 1)
        self.assertTrue(dialog.timer.isActive())
        self.assertFalse(dialog.confirm_button.isEnabled())
        with patch('ui.eye_break_dialog.time.monotonic', return_value=119.9):
            dialog._update_countdown()
        self.assertIn('1 giây', dialog.countdown.text())
        self.assertIsNotNone(self.window.eye_break_dialog)
        with patch('ui.eye_break_dialog.time.monotonic', return_value=120):
            dialog._update_countdown()
        self.assertEqual(dismissed.count(), 1)
        self.assertIsNone(self.window.eye_break_dialog)
        self.assertFalse(dialog.timer.isActive())

    def test_skip_and_close_during_rest_cancel_timer(self):
        self.window.show_eye_break()
        dialog = self.window.eye_break_dialog
        QTest.mouseClick(dialog.cancel_button, Qt.MouseButton.LeftButton)
        self.assertIsNone(self.window.eye_break_dialog)
        self.window.show_eye_break()
        dialog = self.window.eye_break_dialog
        dialog.confirm_button.click()
        self.window.close_eye_break()
        self.assertIsNone(self.window.eye_break_dialog)
        self.assertFalse(dialog.timer.isActive())

    def test_reminder_can_show_while_minimized_and_does_not_show_when_idle(self):
        self.window.set_monitoring(False)
        self.window.show_eye_break()
        self.assertIsNone(self.window.eye_break_dialog)
        self.window.set_monitoring(True)
        self.window.showMinimized()
        self.app.processEvents()
        self.window.show_eye_break()
        self.app.processEvents()
        self.assertIsNotNone(self.window.eye_break_dialog)
        self.assertTrue(self.window.eye_break_dialog.isVisible())

    def test_restore_also_restores_eye_break_preferences(self):
        self.window.page_settings.set_eye_break(False, 45)
        with patch.object(self.window, '_confirm_action', return_value=True):
            self.window._restore_settings()
        self.window.controller.save_eye_break.assert_called_once_with(True, 20)
        self.assertTrue(self.window.page_settings.eye_break_toggle.isChecked())
        self.assertEqual(self.window.page_settings.eye_break_interval.value(), 20)

    def test_dialog_text_fits_when_changing_theme_and_font_size(self):
        self.window.show_eye_break()
        for theme, font_size in (('light', 'standard'), ('dark', 'large')):
            self.window._change_appearance(theme, font_size)
            for _ in range(4):
                self.app.processEvents()
            for label in self.window.eye_break_dialog.findChildren(QLabel):
                self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))

    def test_presence_controller_closes_reminder_after_natural_break_and_repeats(self):
        # Controller thật + giao diện thật; giả camera/DB để không truy cập thiết bị.
        with patch('backend.app_controller.MonitorWorker'), \
                patch('backend.app_controller.SettingsRepository'), \
                patch('backend.app_controller.SessionRepository'), \
                patch('backend.app_controller.time.monotonic') as clock:
            clock.return_value = 0
            controller = AppController(self.window, None, None,
                                       initial_settings=AppController.default_settings())
            self.window.controller = controller
            controller.start_monitoring()
            controller.on_camera_opened()
            controller.save_eye_break(True, 1)

            def feed(start, end, state):
                for now in range(start, end + 1):
                    clock.return_value = now
                    controller.on_presence_observation(PresenceObservation(state, now))
                    controller.publish_statistics()

            feed(0, 60, PresenceState.PRESENT)
            self.assertIsNotNone(self.window.eye_break_dialog)
            feed(61, 121, PresenceState.ABSENT)
            self.assertIsNone(self.window.eye_break_dialog)
            self.assertEqual(controller.eye_break_policy.elapsed_seconds, 0)
            self.assertIn('Đã ghi nhận khoảng rời chỗ', self.window.status_card.eye_break_summary.text())
            feed(122, 181, PresenceState.PRESENT)
            self.assertIsNone(self.window.eye_break_dialog)
            feed(182, 182, PresenceState.PRESENT)
            dialog = self.window.eye_break_dialog
            self.assertIsNotNone(dialog)
            dialog.confirm_button.click()
            self.assertTrue(controller._eye_break_resting)
            self.assertIn('Đang nghỉ mắt', self.window.status_card.eye_break_summary.text())
            clock.return_value = 202
            dialog._update_countdown()
            self.assertIsNone(self.window.eye_break_dialog)
            self.assertFalse(controller._eye_break_resting)
            self.assertEqual(controller.eye_break_policy.elapsed_seconds, 0)
            controller.shutdown()
