import unittest

from backend.contracts import PostureLabel, PostureResult
from backend.session_tracker import SessionTracker


class TestSessionTracker(unittest.TestCase):

    def setUp(self):
        self.tracker = SessionTracker()

    def update(self, label, now):
        result = PostureResult(
            frame_id=1,
            timestamp=now,
            label=label,
            confidence=1.0
        )
        self.tracker.update(result, now)

    # Không ghi nhận dữ liệu khi chưa bắt đầu phiên
    def test_inactive_session(self):
        self.update(PostureLabel.GOOD, 1)
        self.tracker.add_warning()

        self.assertIsNone(self.tracker.finish(now=2))
        self.assertEqual(
            self.tracker.snapshot(now=2).warning_count, 0
        )

    # Khởi tạo phiên theo dõi
    def test_start(self):
        self.tracker.start(now=0)

        self.assertTrue(self.tracker.active)
        self.assertFalse(self.tracker.paused)
        self.assertEqual(
            self.tracker.snapshot(now=0).total_seconds, 0
        )

    # Tính thời gian của từng loại tư thế
    def test_posture_durations(self):
        self.tracker.start(now=0)

        self.update(PostureLabel.GOOD, 0)
        self.update(PostureLabel.BAD, 6)
        self.update(PostureLabel.UNKNOWN, 9)

        stats = self.tracker.finish(now=10)

        self.assertEqual(stats.good_seconds, 6)
        self.assertEqual(stats.bad_seconds, 3)
        self.assertEqual(stats.unknown_seconds, 1)
        self.assertEqual(stats.total_seconds, 10)
        self.assertAlmostEqual(stats.good_percentage, 60.0)

    # Không tính thời gian tạm dừng
    def test_pause_resume(self):
        self.tracker.start(now=0)
        self.update(PostureLabel.GOOD, 0)

        self.tracker.pause(now=5)
        self.update(PostureLabel.BAD, 10)

        self.tracker.resume(now=15)
        self.update(PostureLabel.BAD, 16)

        stats = self.tracker.finish(now=20)

        self.assertEqual(stats.good_seconds, 5)
        self.assertEqual(stats.bad_seconds, 4)
        self.assertEqual(stats.total_seconds, 9)

    # Kết thúc phiên khi đang Pause
    def test_finish_while_paused(self):
        self.tracker.start(now=0)
        self.update(PostureLabel.GOOD, 0)

        self.tracker.pause(now=5)
        self.tracker.pause(now=8)

        stats = self.tracker.finish(now=20)

        self.assertEqual(stats.total_seconds, 5)

    # Chỉ đếm cảnh báo khi đang theo dõi
    def test_warning_count(self):
        self.tracker.start(now=0)
        self.tracker.add_warning()

        self.tracker.pause(now=1)
        self.tracker.add_warning()

        self.tracker.resume(now=2)
        self.tracker.add_warning()

        stats = self.tracker.finish(now=3)

        self.assertEqual(stats.warning_count, 2)

    # Đọc thống kê nhiều lần không được cộng trùng
    def test_snapshot_no_double_counting(self):
        self.tracker.start(now=0)
        self.update(PostureLabel.GOOD, 0)

        self.assertEqual(
            self.tracker.snapshot(now=5).total_seconds, 5
        )
        self.assertEqual(
            self.tracker.snapshot(now=5).total_seconds, 5
        )
        self.assertEqual(
            self.tracker.finish(now=10).total_seconds, 10
        )

    # Không chấp nhận thời gian chạy ngược
    def test_time_goes_backwards(self):
        self.tracker.start(now=10)

        with self.assertRaises(ValueError):
            self.update(PostureLabel.GOOD, 9)

    # Phiên mới không được chứa dữ liệu phiên cũ
    def test_reset_after_finish(self):
        self.tracker.start(now=0)
        self.update(PostureLabel.BAD, 0)
        self.tracker.add_warning()

        stats = self.tracker.finish(now=5)

        self.assertIsNotNone(stats.ended_at)
        self.assertFalse(self.tracker.active)

        self.tracker.start(now=10)
        stats = self.tracker.snapshot(now=10)

        self.assertEqual(stats.total_seconds, 0)
        self.assertEqual(stats.warning_count, 0)


if __name__ == "__main__":
    unittest.main()