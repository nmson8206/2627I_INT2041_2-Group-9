"""Kiểm tra UI bằng ảnh/sự kiện mẫu, không mở camera hay chạy backend.

Chạy: QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -p 'test_ui_*.py'
"""
import unittest
from unittest.mock import patch

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from backend.contracts import PostureLabel, PostureResult, SessionStatistics
from ui.main_window import MainWindow


class TrackingUITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        # UI nay đã gắn controller thật: cô lập để test không mở webcam.
        controller = patch('ui.main_window.AppController')
        controller.start()
        self.addCleanup(controller.stop)
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()
        self.video = self.window.video_card
        self.frame = QImage(640, 360, QImage.Format.Format_RGB32)
        self.frame.fill(Qt.GlobalColor.red)

    def tearDown(self):
        with patch.object(self.window, '_confirm_action', return_value=True):
            self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def start(self):
        self.window.action_button.click()
        self.window.set_monitoring(True)

    def test_commands_wait_for_confirmation_without_duplicate_signals(self):
        start = QSignalSpy(self.window.start_requested)
        pause = QSignalSpy(self.window.pause_requested)
        resume = QSignalSpy(self.window.resume_requested)
        stop = QSignalSpy(self.window.stop_requested)
        self.window.action_button.click()
        self.video.start_tracking()
        self.assertEqual(start.count(), 1)
        self.assertEqual(self.video.tracking_state, 'starting')
        self.assertFalse(self.window.action_button.isEnabled())
        self.window.set_video_frame(self.frame)
        self.assertTrue(self.window.frame_view.pixmap().isNull())
        self.window.set_monitoring(True)
        self.window.action_button.click()
        self.video.pause_tracking()
        self.assertEqual(pause.count(), 1)
        self.window.set_monitoring(True, True)
        self.assertEqual(self.window.action_button.text(), 'Tiếp tục')
        self.window.action_button.click()
        self.video.resume_tracking()
        self.assertEqual(resume.count(), 1)
        self.window.set_monitoring(True)
        self.window.stop_button.click()
        self.video.stop_tracking()
        self.assertEqual(stop.count(), 1)
        self.assertFalse(self.window.action_button.isEnabled())
        self.window.set_monitoring(False)
        self.assertEqual(start.count(), 1)
        self.assertEqual(stop.count(), 1)
        self.assertTrue(self.window.camera_selector.isEnabled())

    def test_late_frames_and_results_do_not_overwrite_pause_or_stop(self):
        self.start()
        self.window.show_frame(self.frame)
        self.window.action_button.click()
        self.window.set_monitoring(True, True)
        for stopped in (False, True):
            if stopped:
                self.window.stop_button.click()
                self.window.set_monitoring(False)
            badge = self.window.connection_badge.text()
            title = self.window.state_label.text()
            self.window.set_video_frame(self.frame)
            self.window.update_posture_status('good', 'Kết quả cũ', 'Đến muộn')
            self.assertEqual(self.window.connection_badge.text(), badge)
            self.assertEqual(self.window.state_label.text(), title)
        self.assertTrue(self.window.frame_view.pixmap().isNull())

    def test_frame_is_owned_and_scales_without_distortion(self):
        self.start()
        with QPainter(self.frame) as painter:
            painter.fillRect(0, 0, self.frame.width() // 2, self.frame.height(), Qt.GlobalColor.green)
        self.window.set_video_frame(self.frame)
        self.frame.fill(Qt.GlobalColor.blue)
        self.window.resize(1500, 900)
        self.app.processEvents()
        pixmap = self.window.frame_view.pixmap()
        self.assertFalse(pixmap.isNull())
        self.assertEqual(pixmap.toImage().pixelColor(0, 0), Qt.GlobalColor.red)
        self.assertEqual(pixmap.toImage().pixelColor(pixmap.width() - 1, 0), Qt.GlobalColor.green)
        self.assertAlmostEqual(pixmap.width() / pixmap.height(), 16 / 9, delta=.02)
        self.assertLessEqual(pixmap.width(), self.window.frame_view.width())
        self.assertLessEqual(pixmap.height(), self.window.frame_view.height())

    def test_resuming_clears_frozen_preview_until_a_new_frame_arrives(self):
        self.start()
        self.window.show_frame(self.frame)
        self.window.action_button.click()
        self.window.set_monitoring(True, True)
        self.assertFalse(self.window.frame_view.pixmap().isNull())

        self.window.action_button.click()
        self.assertTrue(self.window.frame_view.pixmap().isNull())
        self.window.set_monitoring(True)
        self.assertTrue(self.window.frame_view.pixmap().isNull())
        self.window.show_frame(self.frame)
        self.assertFalse(self.window.frame_view.pixmap().isNull())

    def test_unassessed_session_keeps_duration_and_clears_when_starting_again(self):
        summary = self.window.status_card.session_summary
        self.window.show_statistics(SessionStatistics(total_seconds=20, unknown_seconds=20))
        self.assertIn('00:00:20', summary.text())
        self.assertIn('Tỷ lệ phù hợp  —', summary.text())
        self.window.show_statistics(SessionStatistics(total_seconds=20, bad_seconds=20))
        self.assertIn('Tỷ lệ phù hợp  0.0%', summary.text())
        self.window.action_button.click()
        self.assertNotIn('00:00:20', summary.text())

    def test_video_bounds_follow_source_ratio_and_stay_centered_on_resize(self):
        self.start()
        for width, height in ((640, 480), (1280, 720), (480, 640)):
            frame = QImage(width, height, QImage.Format.Format_RGB32)
            frame.fill(Qt.GlobalColor.green)
            self.window.show_frame(frame)
            self.window.set_monitoring(True, True)
            for size in ((1500, 900), (1200, 700)):
                self.window.resize(*size)
                self.app.processEvents()
                bounds = self.window.frame_view.geometry()
                available = self.window.preview.contentsRect()
                self.assertTrue(available.contains(bounds))
                self.assertLessEqual(abs(bounds.center().x() - available.center().x()), 1)
                self.assertLessEqual(abs(bounds.center().y() - available.center().y()), 1)
                self.assertAlmostEqual(bounds.width() / bounds.height(), width / height, delta=.01)
                self.assertEqual(self.window.frame_view.pixmap().size(), bounds.size())
                self.assertTrue(self.window.preview.property('hasVideo'))
            self.window.set_monitoring(True)
        self.window.set_monitoring(False)
        self.assertFalse(self.window.preview.property('hasVideo'))
        self.assertEqual(self.window.frame_view.geometry(), self.window.preview.contentsRect())
        self.assertTrue(self.window.frame_view.pixmap().isNull())

    def test_error_waits_for_cleanup_then_allows_new_request(self):
        self.start()
        self.window.show_frame(self.frame)
        start = QSignalSpy(self.window.start_requested)
        self.window.show_error('Không thể truy cập camera.')
        self.assertIn('Không thể truy cập camera', self.window.state_detail.text())
        self.assertFalse(self.window.action_button.isEnabled())
        self.window.show_frame(self.frame)
        self.window.resize(1400, 850)
        self.app.processEvents()
        self.assertTrue(self.window.frame_view.pixmap().isNull())
        self.window.set_monitoring(False)
        self.assertEqual(self.window.state_detail.text(), 'Không thể truy cập camera.')
        self.assertTrue(self.window.action_button.isEnabled())
        self.window.action_button.click()
        self.assertEqual(start.count(), 1)
        self.assertEqual(self.video.tracking_state, 'starting')

    def test_repeated_confirmation_keeps_current_result(self):
        self.start()
        self.window.show_frame(self.frame)
        self.window.update_posture_status('good', 'Tư thế tốt', 'Giữ tư thế thoải mái.')
        self.window.set_monitoring(True)
        self.assertEqual(self.window.state_label.text(), 'Tư thế tốt')
        self.assertEqual(self.window.connection_badge.text(), 'Đang nhận video')

    def test_expanded_sidebar_does_not_overlap_video_at_minimum_size(self):
        self.window.resize(self.window.minimumSize())
        self.window.sidebar.toggle()
        QTest.qWait(250)
        self.app.processEvents()
        self.assertTrue(self.video.rect().contains(self.window.preview.geometry()))
        self.assertGreaterEqual(
            self.video.width(), self.video.minimumSizeHint().width()
        )

    def test_stop_can_be_requested_during_startup(self):
        stop = QSignalSpy(self.window.stop_requested)
        self.window.action_button.click()
        self.window.stop_button.click()
        self.assertEqual(stop.count(), 1)
        self.assertEqual(self.video.tracking_state, 'stopping')
        self.window.set_monitoring(False)
        self.assertEqual(self.video.tracking_state, 'idle')

    def test_posture_result_mapping_and_missing_data(self):
        self.start()
        card = self.window.status_card
        self.window.show_result(PostureResult(0, 1.0, PostureLabel.GOOD, .86))
        self.assertEqual(self.window.state_label.text(), 'Tư thế phù hợp')
        self.assertEqual(card.state_panel.property('status'), 'good')
        self.assertIn('86%', card.result_meta.text())
        self.window.show_result(PostureResult(1, 2.0, PostureLabel.BAD, .74))
        self.assertEqual(self.window.state_label.text(), 'Cần điều chỉnh')
        self.assertEqual(card.state_panel.property('status'), 'warning')
        # BAD tự nó không được phát nhắc nhở: điều kiện do backend quyết định.
        self.assertEqual(card.warning_panel.property('status'), 'idle')
        self.window.show_warning('Hãy chỉnh lại tư thế ngồi.')
        self.window.show_result(PostureResult(2, 3.0, PostureLabel.UNKNOWN, 0.0))
        self.assertEqual(self.window.state_label.text(), 'Chưa đủ dữ liệu')
        self.assertTrue(card.result_meta.isHidden())
        self.assertEqual(card.warning_panel.property('status'), 'idle')

    def test_old_results_are_ignored_and_new_session_resets_order(self):
        self.start()
        self.window.show_result(PostureResult(10, 10.0, PostureLabel.GOOD, .9))
        self.window.show_result(PostureResult(9, 9.0, PostureLabel.BAD, .9))
        self.assertEqual(self.window.state_label.text(), 'Tư thế phù hợp')
        self.window.stop_button.click()
        self.window.set_monitoring(False)
        self.start()
        self.window.show_result(PostureResult(0, 11.0, PostureLabel.BAD, .8))
        self.assertEqual(self.window.state_label.text(), 'Cần điều chỉnh')

    def test_warning_is_inline_and_does_not_steal_focus(self):
        self.start()
        self.window.action_button.setFocus()
        focus = self.app.focusWidget()
        card = self.window.status_card
        self.window.show_warning('Hãy chỉnh lại tư thế ngồi.')
        self.window.show_warning('Hãy chỉnh lại tư thế ngồi.')
        self.assertEqual(card.warning_detail.text(), 'Hãy chỉnh lại tư thế ngồi.')
        self.assertEqual(card.warning_panel.property('status'), 'warning')
        self.assertIs(self.app.focusWidget(), focus)
        self.assertTrue(self.window.stop_button.isEnabled())
        self.window.show_warning('   ')
        self.assertEqual(card.warning_detail.text(), 'Hãy chỉnh lại tư thế ngồi.')
        self.window.show_result(PostureResult(0, 1.0, PostureLabel.GOOD, .9))
        self.assertEqual(card.warning_panel.property('status'), 'idle')

    def test_queued_result_and_warning_do_not_overwrite_paused_ui(self):
        class Events(QObject):
            result = Signal(object)
            warning = Signal(str)
        events = Events()
        events.result.connect(self.window.show_result, Qt.ConnectionType.QueuedConnection)
        events.warning.connect(self.window.show_warning, Qt.ConnectionType.QueuedConnection)
        self.start()
        events.result.emit(PostureResult(0, 1.0, PostureLabel.BAD, .9))
        events.warning.emit('Nhắc nhở đến muộn')
        self.window.action_button.click()
        self.window.set_monitoring(True, True)
        self.app.processEvents()
        self.assertEqual(self.window.state_label.text(), 'Đã tạm dừng')
        self.assertEqual(self.window.status_card.warning_panel.property('status'), 'idle')
        self.window.action_button.click()
        self.window.set_monitoring(True)
        events.result.emit(PostureResult(1, 2.0, PostureLabel.BAD, .9))
        events.warning.emit('Hãy điều chỉnh tư thế.')
        self.app.processEvents()
        self.assertEqual(self.window.state_label.text(), 'Cần điều chỉnh')
        self.assertEqual(self.window.status_card.warning_detail.text(), 'Hãy điều chỉnh tư thế.')
        self.window.show_error('Lỗi camera')
        events.warning.emit('Nhắc nhở cũ')
        self.app.processEvents()
        self.assertEqual(self.window.status_card.warning_panel.property('status'), 'idle')
        self.window.set_monitoring(False)
        self.start()
        self.assertEqual(self.window.status_card.warning_panel.property('status'), 'idle')

    def test_repeated_frames_leave_controls_responsive(self):
        self.start()
        pause = QSignalSpy(self.window.pause_requested)
        for _ in range(300):
            self.window.set_video_frame(self.frame)
            self.app.processEvents()
        QTimer.singleShot(0, self.window.action_button.click)
        self.app.processEvents()
        self.assertEqual(pause.count(), 1)
        self.assertEqual(self.video.tracking_state, 'pausing')


if __name__ == '__main__':
    unittest.main()
