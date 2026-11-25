import unittest

from backend.alert_policy import AlertPolicy
from backend.contracts import PostureLabel, PostureResult


class TestAlertPolicy(unittest.TestCase):

    def setUp(self):
        self.policy = AlertPolicy(time=3, cooldown=5)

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
        self.assertIsNone(self.policy.start_time)

    # Reset toàn bộ trạng thái cảnh báo
    def test_reset(self):
        self.policy.evaluate(True, now=0)
        self.policy.evaluate(True, now=3)

        self.policy.reset()

        self.assertIsNone(self.policy.start_time)
        self.assertIsNone(self.policy.last_time)


if __name__ == "__main__":
    unittest.main()