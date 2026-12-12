"""Kiểm tra tùy chọn trình bày với QSettings tạm, không mở camera."""
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QSpinBox

from ui.main_window import MainWindow


class AppearanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = temporary.name + '/appearance.ini'
        controller = patch('ui.main_window.AppController')
        mock_cls = controller.start()
        mock_cls.return_value.default_settings.return_value.warning_after_seconds = 3.0
        mock_cls.return_value.default_settings.return_value.warning_cooldown_seconds = 10.0
        mock_cls.return_value.settings.warning_after_seconds = 3.0
        mock_cls.return_value.settings.warning_cooldown_seconds = 10.0
        mock_cls.return_value.default_settings.return_value.eye_break_enabled = True
        mock_cls.return_value.default_settings.return_value.eye_break_interval_minutes = 20
        mock_cls.return_value.settings.eye_break_enabled = True
        mock_cls.return_value.settings.eye_break_interval_minutes = 20
        self.addCleanup(controller.stop)
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            with patch.object(window, '_confirm_action', return_value=True):
                window.close()
            window.deleteLater()
        self.app.processEvents()

    def window(self):
        window = MainWindow(QSettings(self.path, QSettings.Format.IniFormat))
        self.windows.append(window)
        window.show()
        self.settle()
        return window

    def settle(self):
        for _ in range(4):
            self.app.processEvents()

    def test_theme_applies_on_all_pages_and_other_settings_stay_locked(self):
        window = self.window()
        page = window.page_settings
        self.assertFalse(window.property('darkMode'))
        page.theme_selector.setCurrentIndex(page.theme_selector.findData('dark'))
        self.settle()
        self.assertTrue(window.property('darkMode'))
        self.assertIn('#0f172a', window.styleSheet())
        self.assertIn('chevron_down_dark.svg', window.styleSheet())
        for button in (window.sidebar.btn_settings, window.sidebar.btn_tracking, window.sidebar.btn_analytics):
            button.click()
            self.assertTrue(window.property('darkMode'))
        for kind in (QComboBox, QSpinBox, QCheckBox):
            for control in page.findChildren(kind):
                expected = control in (
                    page.theme_selector,
                    page.font_size_selector,
                    page.reminder_level_selector,
                    page.confirm_exit_toggle,
                    page.warning_delay,
                    page.warning_cooldown,
                    page.eye_break_toggle,
                    page.eye_break_interval,
                )
                self.assertEqual(control.isEnabled(), expected, control.objectName())
        page.theme_selector.setCurrentIndex(page.theme_selector.findData('light'))
        self.settle()
        self.assertFalse(window.property('darkMode'))
        self.assertNotIn('chevron_down_dark.svg', window.styleSheet())
        window.controller.start_monitoring.assert_not_called()

    def test_large_text_updates_widgets_and_layout_then_returns_to_standard(self):
        window = self.window()
        base = window.state_label.font().pixelSize()
        window.sidebar.btn_settings.click()
        window.page_settings.theme_selector.setCurrentIndex(1)
        window.page_settings.font_size_selector.setCurrentIndex(1)
        self.settle()
        self.assertGreater(window.state_label.font().pixelSize(), base)
        self.assertGreater(window.page_settings.theme_selector.font().pixelSize(), 12)
        window.sidebar.btn_tracking.click()
        window.set_monitoring(True)
        self.settle()
        window.resize(window.minimumSize())
        window.sidebar.toggle()
        QTest.qWait(250)
        self.settle()
        self.assertTrue(window.video_card.rect().contains(window.preview.geometry()))
        self.assertGreaterEqual(window.video_card.width(), window.video_card.minimumSizeHint().width())
        window.page_settings.font_size_selector.setCurrentIndex(0)
        self.settle()
        self.assertEqual(window.state_label.font().pixelSize(), base)

    def test_first_popup_after_restoring_preferences_uses_styled_row_sizes(self):
        for theme, font_size in (('light', 'standard'), ('dark', 'standard'), ('dark', 'large')):
            with self.subTest(theme=theme, font_size=font_size):
                preferences = QSettings(self.path, QSettings.Format.IniFormat)
                preferences.setValue('appearance/theme', theme)
                preferences.setValue('appearance/font_size', font_size)
                preferences.sync()
                window = self.window()
                window.sidebar.btn_settings.click()
                self.settle()
                selectors = (
                    window.page_settings.theme_selector,
                    window.page_settings.font_size_selector,
                    window.page_settings.reminder_level_selector,
                )
                for selector in selectors:
                    selector.showPopup()
                    self.settle()
                    view = selector.view()
                    previous_bottom = -1
                    for row in range(selector.count()):
                        rect = view.visualRect(selector.model().index(row, 0))
                        self.assertEqual(rect.height(), view.sizeHintForRow(row))
                        self.assertGreater(rect.top(), previous_bottom)
                        self.assertTrue(view.viewport().rect().contains(rect))
                        previous_bottom = rect.bottom()
                    selector.hidePopup()
                window.sidebar.btn_tracking.click()
                self.settle()
                camera = window.camera_selector
                camera.showPopup()
                self.settle()
                self.assertEqual(camera.view().visualRect(camera.model().index(0, 0)).height(),
                                 camera.view().sizeHintForRow(0))
                camera.hidePopup()
                window.close()

    def test_preferences_are_restored_after_reopening(self):
        first = self.window()
        first.page_settings.theme_selector.setCurrentIndex(1)
        first.page_settings.font_size_selector.setCurrentIndex(1)
        self.settle()
        first.close()
        second = self.window()
        self.assertEqual(second.page_settings.theme_selector.currentData(), 'dark')
        self.assertEqual(second.page_settings.font_size_selector.currentData(), 'large')
        self.assertTrue(second.property('darkMode'))
        self.assertGreater(second.state_label.font().pixelSize(), 18)

    def test_system_mode_tracks_os_scheme_and_explicit_choice_stays_fixed(self):
        window = self.window()
        with patch('ui.main_window.QApplication.styleHints') as hints:
            hints.return_value.colorScheme.return_value = Qt.ColorScheme.Dark
            window.page_settings.theme_selector.setCurrentIndex(2)
            self.assertTrue(window.property('darkMode'))
            hints.return_value.colorScheme.return_value = Qt.ColorScheme.Light
            window._system_theme_changed(Qt.ColorScheme.Light)
            self.assertFalse(window.property('darkMode'))
            window.page_settings.theme_selector.setCurrentIndex(1)
            window._system_theme_changed(Qt.ColorScheme.Light)
            self.assertTrue(window.property('darkMode'))

    def test_restore_resets_all_active_settings_after_confirmation(self):
        window = self.window()
        page = window.page_settings
        page.theme_selector.setCurrentIndex(1)
        page.font_size_selector.setCurrentIndex(1)
        page.confirm_exit_toggle.setChecked(False)
        window._appearance_settings.setValue('unrelated/value', 'keep')
        with patch.object(window, '_confirm_action', return_value=False):
            page.restore_settings_button.click()
        self.assertEqual(page.theme_selector.currentData(), 'dark')
        self.assertEqual(page.font_size_selector.currentData(), 'large')
        with patch.object(window, '_confirm_action', return_value=True):
            page.restore_settings_button.click()
        self.settle()
        self.assertEqual(page.theme_selector.currentData(), 'light')
        self.assertEqual(page.font_size_selector.currentData(), 'standard')
        self.assertTrue(page.confirm_exit_toggle.isChecked())
        self.assertEqual(window._appearance_settings.value('unrelated/value'), 'keep')
        reopened = self.window()
        self.assertEqual(reopened.page_settings.theme_selector.currentData(), 'light')
        self.assertEqual(reopened.page_settings.font_size_selector.currentData(), 'standard')
        self.assertTrue(reopened.page_settings.confirm_exit_toggle.isChecked())

    def test_restore_dialog_cancel_and_confirm_use_real_buttons(self):
        window = self.window()
        page = window.page_settings
        page.theme_selector.setCurrentIndex(1)
        page.font_size_selector.setCurrentIndex(1)
        page.confirm_exit_toggle.setChecked(False)
        observed = []

        def cancel():
            dialog = self.app.activeModalWidget()
            observed.append((dialog.objectName(), dialog.cancel_button.text(),
                             dialog.confirm_button.text(), dialog.cancel_button.isDefault()))
            QTest.keyClick(dialog, Qt.Key.Key_Escape)

        QTimer.singleShot(0, cancel)
        page.restore_settings_button.click()
        self.assertEqual(observed, [('confirmationDialog', 'Hủy', 'Khôi phục', True)])
        self.assertEqual(page.theme_selector.currentData(), 'dark')
        self.assertEqual(page.font_size_selector.currentData(), 'large')
        self.assertFalse(page.confirm_exit_toggle.isChecked())

        def confirm():
            dialog = self.app.activeModalWidget()
            QTest.mouseClick(dialog.confirm_button, Qt.MouseButton.LeftButton)

        QTimer.singleShot(0, confirm)
        page.restore_settings_button.click()
        self.settle()
        self.assertEqual(page.theme_selector.currentData(), 'light')
        self.assertEqual(page.font_size_selector.currentData(), 'standard')
        self.assertTrue(page.confirm_exit_toggle.isChecked())

    def test_exit_confirmation_cancel_leaves_session_running(self):
        window = self.window()
        window.set_monitoring(True)
        window.controller.shutdown.reset_mock()
        with patch.object(window, '_confirm_action', return_value=False) as confirm:
            self.assertFalse(window.close())
            confirm.assert_called_once()
        window.controller.shutdown.assert_not_called()
        self.assertEqual(window.video_card.tracking_state, 'monitoring')
        self.assertTrue(window.isVisible())
        with patch.object(window, '_confirm_action', return_value=True):
            self.assertTrue(window.close())
        window.controller.shutdown.assert_called_once()

    def test_exit_confirmation_can_be_disabled_and_still_uses_backend_shutdown(self):
        window = self.window()
        window.page_settings.confirm_exit_toggle.setChecked(False)
        window.set_monitoring(True)
        window.controller.shutdown.return_value = False
        with patch.object(window, '_confirm_action') as confirm:
            self.assertFalse(window.close())
            confirm.assert_not_called()
        window.controller.shutdown.assert_called_once()
        self.assertTrue(window.isVisible())
        window.controller.shutdown.return_value = True
        window.set_monitoring(False)

    def test_appearance_does_not_stop_monitoring_or_discard_frame(self):
        window = self.window()
        window.set_monitoring(True)
        frame = QImage(640, 480, QImage.Format.Format_RGB32)
        frame.fill(Qt.GlobalColor.green)
        window.show_frame(frame)
        stopped = QSignalSpy(window.stop_requested)
        window.page_settings.theme_selector.setCurrentIndex(1)
        window.page_settings.font_size_selector.setCurrentIndex(1)
        self.settle()
        self.assertEqual(window.video_card.tracking_state, 'monitoring')
        self.assertFalse(window.frame_view.pixmap().isNull())
        self.assertEqual(stopped.count(), 0)
        self.assertTrue(window.stop_button.isEnabled())

    def test_reminder_level_preset_and_custom_sync(self):
        window = self.window()
        page = window.page_settings
        emitted = []
        page.reminders_changed.connect(lambda d, c: emitted.append((d, c)))

        page.set_reminders(3, 10)
        self.assertEqual(page.reminder_level_selector.currentData(), 'high')
        page.set_reminders(5, 30)
        self.assertEqual(page.reminder_level_selector.currentData(), 'balanced')
        page.set_reminders(10, 60)
        self.assertEqual(page.reminder_level_selector.currentData(), 'gentle')
        page.set_reminders(7, 25)
        self.assertEqual(page.reminder_level_selector.currentData(), 'custom')
        self.assertEqual(emitted, [])

        page.reminder_level_selector.setCurrentIndex(
            page.reminder_level_selector.findData('balanced')
        )
        self.assertEqual((page.warning_delay.value(), page.warning_cooldown.value()), (5, 30))
        self.assertEqual(emitted[-1], (5, 30))

        page.reminder_level_selector.setCurrentIndex(
            page.reminder_level_selector.findData('gentle')
        )
        self.assertEqual((page.warning_delay.value(), page.warning_cooldown.value()), (10, 60))
        self.assertEqual(emitted[-1], (10, 60))

        page.warning_delay.setValue(8)
        page.warning_cooldown.setValue(45)
        page.warning_cooldown.editingFinished.emit()
        self.assertEqual(page.reminder_level_selector.currentData(), 'custom')
        self.assertEqual(emitted[-1], (8, 45))

        page.warning_delay.setValue(3)
        page.warning_cooldown.setValue(10)
        page.warning_delay.editingFinished.emit()
        self.assertEqual(page.reminder_level_selector.currentData(), 'high')
        self.assertEqual(emitted[-1], (3, 10))


if __name__ == '__main__':
    unittest.main()
