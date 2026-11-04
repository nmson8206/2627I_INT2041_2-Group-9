
import time

from backend.contracts import PostureLabel


class SessionTracker:
    def __init__(self):
        self.reset()

    def reset(self):
        self.good_time = 0.0
        self.bad_time = 0.0
        self.unknown_time = 0.0

        self.alert_count = 0

        self.start_time = None
        self.last_update_time = None
        self.last_label = PostureLabel.UNKNOWN

        self.running = False

    def start(self):
        if self.running:
            return

        now = time.monotonic()

        self.start_time = now
        self.last_update_time = now
        self.last_label = PostureLabel.UNKNOWN
        self.running = True

    def update(self, label: PostureLabel):
        if not self.running:
            return

        now = time.monotonic()

        elapsed = now - self.last_update_time

        if self.last_label == PostureLabel.GOOD:
            self.good_time += elapsed

        elif self.last_label == PostureLabel.BAD:
            self.bad_time += elapsed

        else:
            self.unknown_time += elapsed

        self.last_label = label
        self.last_update_time = now

    def record_alert(self):
        if self.running:
            self.alert_count += 1

    def stop(self):
        if not self.running:
            return

        self.update(self.last_label)
        self.running = False

    def get_summary(self):
        good = self.good_time
        bad = self.bad_time
        unknown = self.unknown_time

        if self.running:
            now = time.monotonic()
            elapsed = now - self.last_update_time

            if self.last_label == PostureLabel.GOOD:
                good += elapsed
            elif self.last_label == PostureLabel.BAD:
                bad += elapsed
            else:
                unknown += elapsed

        total = good + bad + unknown

        good_percentage = (
            good / total * 100 if total > 0 else 0.0
        )

        return {
            "total_time": total,
            "good_time": good,
            "bad_time": bad,
            "unknown_time": unknown,
            "good_percentage": good_percentage,
            "alert_count": self.alert_count,
        }
