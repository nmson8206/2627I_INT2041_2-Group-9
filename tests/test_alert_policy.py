import unittest

from backend.alert_policy import AlertPolicy
from backend.contracts import PostureLabel, PostureResult


class TestAlertPolicy(unittest.TestCase):

    def setUp(self):
        self.policy = AlertPolicy(time=3, cooldown=5)

    def _update(self, label, now):
        result = PostureResult(
            frame_id =1,
            timestamp= now,
            label= label,
            confidence= 0.5
        )
        return self.policy.update(result, now = now)

    # Ngồi đúng không phát cảnh báo
    def test_good_posture(self):
        self.assertFalse(self.policy.evaluate(False, now=0))

    # Chưa đủ thời gian ngồi sai
    def test_before_threshold(self):
        self.assertFalse(self.policy.evaluate(True, now=0))
        self.assertFalse(self.policy.evaluate(True, now=2.9))

    # Vừa đủ ngưỡng cảnh báo
    def test_at_threshold(self):
        self.policy.evaluate(True, now=0)
        self.assertTrue(self.policy.evaluate(True, now=3))

    # Kiểm tra khoảng cách giữa hai cảnh báo
    def test_cooldown(self):
        self.policy.evaluate(True, now=0)

        self.assertTrue(self.policy.evaluate(True, now=3))
        self.assertFalse(self.policy.evaluate(True, now=7.9))
        self.assertTrue(self.policy.evaluate(True, now=8))

    # Ngồi đúng trở lại phải reset bộ đếm
    def test_posture_recovery(self):
        self.policy.evaluate(True, now=0)
        self.policy.evaluate(False, now=2)

        self.assertFalse(self.policy.evaluate(True, now=3))
        self.assertFalse(self.policy.evaluate(True, now=5))
        self.assertTrue(self.policy.evaluate(True, now=6))

    # UNKNOWN không được tính là tư thế sai
    def test_unknown_posture(self):
        result = PostureResult(
            frame_id=1,
            timestamp=3,
            label=PostureLabel.UNKNOWN,
            confidence=0.5
        )

        self.policy.evaluate(True, now=0)
        self.assertFalse(self.policy.update(result, now=3))

        self.assertEqual(self.policy.start_time, 0)
        self.assertEqual(self.policy.unknown_since, 3)

    #test chuc nang moi cho unknown
    def test_short_unknown(self):
        self._update(PostureLabel.BAD, 0)

        self.assertFalse(
            self._update(PostureLabel.UNKNOWN, 2)
        )

        self.assertFalse(
            self._update(PostureLabel.BAD, 2.5)
        )

        self.assertFalse(
            self._update(PostureLabel.BAD, 3)
        )

        self.assertTrue(
            self._update(PostureLabel.BAD, 3.5)
        )

    #them kiem thu gia tri bien cho thay doi moi unknown
    def test_unknown_boundary(self):
        for duration, should_alert in (
            (0.0, True),
            (0.999, True),
            (1.0, False),
            (1.001, False),
        ):
            with self.subTest(duration=duration):
                self.policy.reset()

                self._update(PostureLabel.BAD, 0)
                self._update(PostureLabel.UNKNOWN, 1)

                self._update(
                    PostureLabel.BAD, 1 + duration
                )

                self.assertEqual(
                    self._update(PostureLabel.BAD, 4.1),
                    should_alert
                )

    #them cac test cho unknown keo  dai qua nhieu frame
    def test_long_unknown(self):
        self._update(PostureLabel.BAD, 0)

        self._update(PostureLabel.UNKNOWN, 2)
        self._update(PostureLabel.UNKNOWN, 2.5)
        self._update(PostureLabel.UNKNOWN, 3)

        self.assertIsNone(self.policy.start_time)

        self.assertFalse(
            self._update(PostureLabel.BAD, 4)
        )

        self.assertFalse(
            self._update(PostureLabel.BAD, 6.9)
        )

        self.assertTrue(
            self._update(PostureLabel.BAD, 7)
        )

    #nguoi dung ngoi dung sau unknown
    def test_good_after_unknown(self):
        self._update(PostureLabel.BAD, 0)
        self._update(PostureLabel.UNKNOWN, 2)
        self._update(PostureLabel.GOOD, 2.5)

        self.assertIsNone(self.policy.start_time)
        self.assertIsNone(self.policy.unknown_since)

        self.assertFalse(
            self._update(PostureLabel.BAD, 3)
        )

        self.assertTrue(
            self._update(PostureLabel.BAD, 6)
        )

    #unknown khi chua co bad
    def test_unknown_without_bad(self):
        self.assertFalse(
            self._update(PostureLabel.UNKNOWN, 0)
        )

        self.assertIsNone(self.policy.start_time)

        self.assertFalse(
            self._update(PostureLabel.BAD, 2)
        )

        self.assertTrue(
            self._update(PostureLabel.BAD, 5)
        )

    #reset khi dang unknown
    def test_reset_during_unknown(self):
        self._update(PostureLabel.BAD, 0)
        self._update(PostureLabel.UNKNOWN, 2)

        self.policy.reset()

        self.assertIsNone(self.policy.start_time)
        self.assertIsNone(self.policy.last_time)
        self.assertIsNone(self.policy.unknown_since)

    # Reset toàn bộ trạng thái cảnh báo
    def test_reset(self):
        self.policy.evaluate(True, now=0)
        self.policy.evaluate(True, now=3)

        self.policy.reset()

        self.assertIsNone(self.policy.start_time)
        self.assertIsNone(self.policy.last_time)


if __name__ == "__main__":
    unittest.main()