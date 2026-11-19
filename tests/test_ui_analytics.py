"""Kiểm tra bộ lọc, số liệu thiếu và dữ liệu xuất từ lịch sử phiên."""

import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
        now = datetime.now(timezone.utc)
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
        self.assertEqual(self.page.metrics['good'].text(), '60.0%')
        self.assertEqual(self.page.table.item(0, 5).text(), '—')
        self.assertEqual(self.page.table.item(1, 5).text(), '75.0%')

        self.page.period.setCurrentIndex(2)
        self.assertEqual(self.page.metrics['good'].text(), '—')
        self.assertEqual(self.page.metrics['time'].text(), '00:00:20')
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
        self.assertEqual(self.page.empty_message.text(), 'Không đọc được lịch sử phiên.')
        self.assertEqual(self.page.metrics['sessions'].text(), '—')

        self.page.set_sessions([], notice='Phiên gần nhất chưa được lưu.')
        self.page.period.setCurrentIndex(3)
        self.assertEqual(self.page.message.text(), 'Phiên gần nhất chưa được lưu.')
        self.assertIn('Kết thúc một phiên', self.page.empty_message.text())
        self.assertEqual(self.page.metrics['sessions'].text(), '0')
