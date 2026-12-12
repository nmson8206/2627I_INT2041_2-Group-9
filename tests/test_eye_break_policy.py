import unittest

from backend.contracts import PresenceObservation, PresenceState
from backend.eye_break_policy import EyeBreakPolicy


class EyeBreakPolicyTests(unittest.TestCase):
    def observe(self, policy, now, state=PresenceState.PRESENT):
        policy.observe(PresenceObservation(state, now), now)

    def feed(self, policy, start, end, state=PresenceState.PRESENT):
        due = False
        for now in range(start, end + 1):
            self.observe(policy, now, state)
            due = policy.tick(now) or due
        return due

    def test_default_and_no_duplicate_reminder(self):
        policy = EyeBreakPolicy()
        self.assertFalse(policy.tick(9999))  # Chưa bắt đầu phiên.
        policy.resume(0)
        self.assertFalse(self.feed(policy, 0, 1199))
        self.assertTrue(self.feed(policy, 1200, 1200))
        self.assertFalse(self.feed(policy, 1201, 1500))
        policy.dismiss(1500)
        self.assertFalse(self.feed(policy, 1501, 2699))
        self.assertTrue(self.feed(policy, 2700, 2700))

    def test_pause_does_not_count_as_screen_time(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 29)
        policy.pause(30)
        self.assertFalse(policy.tick(300))
        policy.resume(300)
        self.assertFalse(self.feed(policy, 300, 329))
        self.assertTrue(self.feed(policy, 330, 330))

    def test_reminder_due_at_pause_is_delivered_after_resume(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 59)
        policy.pause(60)
        policy.resume(300)
        self.observe(policy, 300)
        self.assertTrue(policy.tick(300))

    def test_pending_does_not_count_rest_time(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.assertTrue(self.feed(policy, 0, 60))
        self.assertFalse(self.feed(policy, 61, 80))
        self.assertEqual(policy.elapsed_seconds, 60)
        policy.dismiss(80)
        self.assertFalse(self.feed(policy, 81, 139))
        self.assertTrue(self.feed(policy, 140, 140))

    def test_reset_stops_clock(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        policy.tick(30)
        policy.reset()
        self.assertFalse(policy.tick(9999))
        self.assertEqual(policy.elapsed_seconds, 0)

    def test_camera_open_without_observations_does_not_count(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.assertFalse(policy.tick(3600))
        self.assertEqual(policy.elapsed_seconds, 0)

    def test_brief_absence_uses_grace_without_resetting(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 30)
        self.feed(policy, 30, 31, PresenceState.ABSENT)
        self.assertFalse(self.feed(policy, 32, 59))
        self.assertTrue(self.feed(policy, 60, 60))

    def test_short_departure_pauses_then_continues(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 30)
        self.feed(policy, 30, 40, PresenceState.ABSENT)
        self.assertEqual(policy.elapsed_seconds, 33)  # Chỉ cộng 3 giây đệm.
        self.assertFalse(self.feed(policy, 40, 66))
        self.assertTrue(self.feed(policy, 67, 67))

    def test_long_departure_resets_once_and_waits_for_return(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 30)
        self.feed(policy, 30, 89, PresenceState.ABSENT)
        self.assertEqual(policy.elapsed_seconds, 33)
        self.feed(policy, 90, 150, PresenceState.ABSENT)
        self.assertEqual(policy.elapsed_seconds, 0)
        self.assertFalse(self.feed(policy, 150, 209))
        self.assertTrue(self.feed(policy, 210, 210))

    def test_unknown_does_not_count_or_reset_as_a_break(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 30)
        self.feed(policy, 30, 300, PresenceState.UNKNOWN)
        self.assertEqual(policy.elapsed_seconds, 30)
        self.assertFalse(self.feed(policy, 300, 329))
        self.assertTrue(self.feed(policy, 330, 330))

    def test_stalled_stream_does_not_count_a_long_gap_or_infer_a_break(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 10)
        self.assertFalse(policy.tick(300))
        self.assertEqual(policy.elapsed_seconds, 12)
        self.assertEqual(policy.presence, PresenceState.UNKNOWN)
        self.observe(policy, 301, PresenceState.ABSENT)
        policy.tick(500)
        self.assertEqual(policy.elapsed_seconds, 12)
        self.assertFalse(policy.pending)

    def test_unknown_interrupts_continuous_absence(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 30)
        self.feed(policy, 30, 70, PresenceState.ABSENT)
        self.feed(policy, 70, 80, PresenceState.UNKNOWN)
        self.feed(policy, 80, 120, PresenceState.ABSENT)
        self.assertEqual(policy.elapsed_seconds, 33)

    def test_reminder_waits_until_user_returns_and_long_departure_clears_pending(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.feed(policy, 0, 59)
        self.assertFalse(self.feed(policy, 59, 70, PresenceState.ABSENT))
        self.assertTrue(self.feed(policy, 70, 70))
        self.feed(policy, 71, 131, PresenceState.ABSENT)
        self.assertFalse(policy.pending)
        self.assertEqual(policy.elapsed_seconds, 0)

    def test_old_observation_does_not_override_newer_presence(self):
        policy = EyeBreakPolicy(1)
        policy.resume(0)
        self.observe(policy, 10)
        policy.observe(PresenceObservation(PresenceState.ABSENT, 9), 10)
        self.assertEqual(policy.presence, PresenceState.PRESENT)
        policy.tick(20)
        policy.observe(PresenceObservation(PresenceState.PRESENT, 11), 20)
        self.assertEqual(policy.presence, PresenceState.UNKNOWN)
