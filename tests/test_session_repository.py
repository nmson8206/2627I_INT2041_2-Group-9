import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.session_repository import SessionRepository


class TestSessionRepository(unittest.TestCase):

    def setUp(self):
        temp_dir = TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)

        self.db_path = Path(temp_dir.name) / "data" / "sessions.db"
        self.repo = SessionRepository(self.db_path)

        self.summary = {
            "total_time": 100.0,
            "good_time": 70.0,
            "bad_time": 20.0,
            "unknown_time": 10.0,
            "good_percentage": 70.0,
            "alert_count": 2
        }

    # Kiểm tra tự động tạo database
    def test_create_database(self):
        self.assertTrue(self.db_path.is_file())
        self.assertEqual(self.repo.get_all_sessions(), [])

    # Kiểm tra lưu và đọc dữ liệu
    def test_save_and_get_session(self):
        session_id = self.repo.save_session(self.summary)
        result = self.repo.get_session(session_id)

        self.assertEqual(result["id"], session_id)
        self.assertTrue(result["created_at"])

        for key, value in self.summary.items():
            self.assertEqual(result[key], value)

    # Dữ liệu vẫn tồn tại khi khởi tạo repository mới
    def test_persistence(self):
        session_id = self.repo.save_session(self.summary)
        new_repo = SessionRepository(self.db_path)

        self.assertEqual(
            new_repo.get_session(session_id),
            self.repo.get_session(session_id)
        )

    # Phiên mới nhất phải xuất hiện đầu tiên
    def test_sessions_order(self):
        with patch("backend.session_repository.datetime") as clock:
            clock.now.side_effect = [
                datetime(2026, 1, 1, tzinfo=timezone.utc),
                datetime(2026, 1, 2, tzinfo=timezone.utc)
            ]

            first_id = self.repo.save_session(self.summary)
            second_id = self.repo.save_session(self.summary)

        sessions = self.repo.get_all_sessions()

        self.assertEqual(
            [row["id"] for row in sessions],
            [second_id, first_id]
        )

    # Truy vấn phiên không tồn tại
    def test_get_nonexistent_session(self):
        self.assertIsNone(self.repo.get_session(999))

    # Xóa đúng phiên, không ảnh hưởng phiên khác
    def test_delete_session(self):
        first_id = self.repo.save_session(self.summary)
        second_id = self.repo.save_session(self.summary)

        self.assertTrue(self.repo.delete_session(first_id))
        self.assertIsNone(self.repo.get_session(first_id))
        self.assertIsNotNone(self.repo.get_session(second_id))

    # Xóa phiên không tồn tại
    def test_delete_nonexistent_session(self):
        self.assertFalse(self.repo.delete_session(999))

    # Dữ liệu thiếu trường bắt buộc không được lưu
    def test_missing_summary_field(self):
        invalid = self.summary.copy()
        del invalid["total_time"]

        with self.assertRaises(KeyError):
            self.repo.save_session(invalid)

        self.assertEqual(self.repo.get_all_sessions(), [])


if __name__ == "__main__":
    unittest.main()