"""Kiểm tra bộ lọc, số liệu thiếu và dữ liệu xuất từ lịch sử phiên."""

import csv
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from ui.analytics_page import AnalyticsPage


class AnalyticsUITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.page = AnalyticsPage()
        self.addCleanup(self.page.close)

    def test_filter_keeps_unassessed_share_blank_in_history_and_csv(self):
        now = datetime.now(UTC)
        self.page.set_sessions([
            {
                'id': 2, 'created_at': now.isoformat(), 'total_time': 20,
                'good_time': 0, 'bad_time': 0, 'unknown_time': 20,
                'good_percentage': 0, 'alert_count': 0,
            },
            {
                'id': 1, 'created_at': (now - timedelta(days=20)).isoformat(), 'total_time': 80,
                'good_time': 60, 'bad_time': 20, 'unknown_time': 0,
                'good_percentage': 75, 'alert_count': 1,
            },
        ])
        self.assertEqual(self.page.metrics['good'].text(), '60%')
        self.assertEqual(self.page.table.item(0, 2).text(), 'Chưa ghi nhận')
        self.assertEqual(self.page.table.item(1, 2).text(), '75%')

        self.page.period.setCurrentIndex(2)
        self.assertEqual(self.page.metrics['good'].text(), '—')
        self.assertEqual(self.page.metrics['time'].text(), '20 giây')
        self.assertEqual(self.page.table.rowCount(), 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'history.csv'
            self.page.export_csv(path)
            with path.open(encoding='utf-8-sig', newline='') as output:
                rows = list(csv.DictReader(output))
        self.assertEqual([row['id'] for row in rows], ['2'])
        self.assertEqual(rows[0]['good_percentage'], '')

    def test_history_read_error_survives_filter_changes_until_reload(self):
        self.page.show_error('Không đọc được lịch sử phiên.')
        self.page.period.setCurrentIndex(2)
        self.assertTrue(self.page.table.isHidden())
        self.assertFalse(self.page.export_button.isEnabled())
        self.assertEqual(self.page.empty_description.text(), 'Không đọc được lịch sử phiên.')
        self.assertEqual(self.page.metrics['sessions'].text(), '—')

        self.page.set_sessions([], notice='Phiên gần nhất chưa được lưu.')
        self.page.period.setCurrentIndex(3)
        self.assertEqual(self.page.message.text(), 'Phiên gần nhất chưa được lưu.')
        self.assertIn('Kết thúc một phiên', self.page.empty_description.text())
        self.assertEqual(self.page.metrics['sessions'].text(), '0')

    def sessions(self, count):
        now = datetime.now(UTC)
        return [
            {
                'id': index, 'created_at': (now - timedelta(minutes=index)).isoformat(),
                'total_time': 100, 'good_time': 50, 'bad_time': 25,
                'unknown_time': 25, 'good_percentage': 50, 'alert_count': index,
            }
            for index in range(count)
        ]

    def test_paging_keeps_summary_and_exports_all_filtered_sessions(self):
        # Lịch sử được sắp xếp mới nhất trước, kể cả khi đầu vào bị đảo thứ tự.
        self.page.set_sessions(list(reversed(self.sessions(12))))
        self.assertEqual(self.page.metrics['sessions'].text(), '12')
        self.assertEqual(self.page.table.rowCount(), 5)
        self.assertFalse(self.page.previous_button.isEnabled())
        self.page.next_button.click()
        self.assertEqual(self.page.table.item(0, 0).data(Qt.ItemDataRole.UserRole)['id'], 5)
        self.assertEqual(self.page.page_label.text(), '6–10 trong 12 phiên')
        self.assertEqual(self.page.metrics['sessions'].text(), '12')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'history.csv'
            self.page.export_csv(path)
            with path.open(encoding='utf-8-sig', newline='') as output:
                rows = list(csv.DictReader(output))
        self.assertEqual(len(rows), 12)
        self.assertEqual([row['id'] for row in rows], [str(index) for index in range(12)])
        self.page.next_button.click()
        self.assertEqual(self.page.table.rowCount(), 2)
        self.assertFalse(self.page.next_button.isEnabled())
        self.page.period.setCurrentIndex(3)
        self.assertEqual(self.page.page_label.text(), '1–5 trong 12 phiên')

    def test_click_and_keyboard_open_details_for_the_correct_page(self):
        self.page.set_sessions(self.sessions(8))
        self.page.resize(1100, 850)
        self.page.show()
        self.app.processEvents()
        self.page.history_toggle.click()
        self.page.next_button.click()
        self.page.scroll.ensureWidgetVisible(self.page.table)
        self.app.processEvents()
        rect = self.page.table.visualItemRect(self.page.table.item(1, 0))
        QTest.mouseClick(self.page.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        dialog = self.page.detail_dialog
        self.assertIsNotNone(dialog)
        self.assertEqual(dialog.session['id'], 6)
        self.assertEqual(dialog.overview.ring.value.text(), '50%')
        self.assertEqual(dialog.overview.values['unknown_time'].text(), '25 giây')
        dialog.close_button.click()
        self.assertIsNone(self.page.detail_dialog)
        self.page.table.setCurrentCell(2, 0)
        QTest.keyClick(self.page.table, Qt.Key.Key_Return)
        self.assertEqual(self.page.detail_dialog.session['id'], 7)
        QTest.keyClick(self.page.detail_dialog, Qt.Key.Key_Escape)
        self.assertIsNone(self.page.detail_dialog)

    def test_zero_good_time_differs_from_no_posture_recorded(self):
        rows = self.sessions(2)
        rows[0].update(good_time=0, bad_time=0, unknown_time=100)
        rows[1].update(good_time=0, bad_time=100, unknown_time=0)
        self.page.set_sessions(rows)
        self.assertEqual(self.page.table.item(0, 2).text(), 'Chưa ghi nhận')
        self.assertEqual(self.page.table.item(1, 2).text(), '0%')
        self.assertEqual(self.page.distribution.ring.values, (0, 100, 100))
        self.assertEqual(self.page.metrics['good'].text(), '0%')

    def test_empty_state_actions_recover_without_losing_history(self):
        tracking = QSignalSpy(self.page.tracking_requested)
        reloads = QSignalSpy(self.page.reload_requested)
        self.page.empty_action.click()
        self.assertEqual(tracking.count(), 1)
        rows = self.sessions(1)
        rows[0]['created_at'] = (datetime.now(UTC) - timedelta(days=60)).isoformat()
        self.page.set_sessions(rows)
        self.page.period.setCurrentIndex(2)
        self.assertTrue(self.page.table.isHidden())
        self.assertEqual(self.page.empty_action.text(), 'Xem tất cả phiên')
        self.page.empty_action.click()
        self.assertEqual(self.page.table.rowCount(), 1)
        self.page.show_error('Không thể mở lịch sử.')
        self.page.empty_action.click()
        self.assertEqual(reloads.count(), 1)
        self.assertEqual(self.page.empty_action.text(), 'Thử lại')

    def test_history_expands_and_hides_without_resetting_the_selected_page(self):
        self.page.set_sessions(self.sessions(12))
        self.assertTrue(self.page.history_body.isHidden())
        self.assertEqual(self.page.history_toggle.text(), 'Mở rộng')
        self.assertEqual(self.page.history_count.text(), '12 phiên')
        self.page.history_toggle.click()
        self.assertFalse(self.page.history_body.isHidden())
        self.assertEqual(self.page.history_toggle.text(), 'Ẩn lịch sử')
        self.page.next_button.click()
        before = self.page.table.item(0, 0).data(Qt.ItemDataRole.UserRole)['id']
        self.page.history_toggle.click()
        self.assertTrue(self.page.history_body.isHidden())
        self.assertEqual(self.page.metrics['sessions'].text(), '12')
        # Có thể mở bằng bàn phím; vẫn xem đúng trang trước khi ẩn.
        QTest.keyClick(self.page.history_toggle, Qt.Key.Key_Space)
        self.assertFalse(self.page.history_body.isHidden())
        self.assertEqual(self.page.table.item(0, 0).data(Qt.ItemDataRole.UserRole)['id'], before)
        self.assertEqual(self.page.page_label.text(), '6–10 trong 12 phiên')
        self.page.history_toggle.click()
        self.page.set_sessions(self.sessions(3))
        self.assertTrue(self.page.history_body.isHidden())
        self.assertEqual(self.page.history_count.text(), '3 phiên')

    def test_history_load_error_reveals_retry_even_when_collapsed(self):
        self.page.set_sessions(self.sessions(2))
        self.assertTrue(self.page.history_body.isHidden())
        self.page.show_error('Không thể mở lịch sử.')
        self.assertFalse(self.page.history_body.isHidden())
        self.assertTrue(self.page.history_toggle.isChecked())
        self.assertEqual(self.page.history_count.text(), 'Chưa tải được')
        self.assertEqual(self.page.empty_action.text(), 'Thử lại')
