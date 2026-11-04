
import time

from dataclasses import replace

from backend.contracts import PostureLabel, SessionStatistics


from backend.contracts import PostureLabel



class SessionTracker:
    def __init__(self):
        self.reset()


    def start(self, now=None):
        if now is None:
            now = time.monotonic()

        self.reset()
        self.started_at = time.time()
        self.last_update = now
        self.active = True

    def update(self, result, now):
        if not self.active or self.paused:
            return

        self._accumulate(now)

        self.last_label = result.label
        self.last_update = now

    def _accumulate(self, now):
        if now < self.last_update:
            raise ValueError("Time cannot go backwards")

        delta = now - self.last_update

        if self.last_label == PostureLabel.GOOD:
            self.good_seconds += delta

        elif self.last_label == PostureLabel.BAD:
            self.bad_seconds += delta

        elif self.last_label == PostureLabel.UNKNOWN:
            self.unknown_seconds += delta

    def add_warning(self):
        if self.active and not self.paused:
            self.warning_count += 1

    def pause(self, now=None):
        if not self.active or self.paused:
            return

        if now is None:
            now = time.monotonic()

        self._accumulate(now)
        self.paused = True
        self.last_update = now

    def resume(self, now=None):
        if not self.active or not self.paused:
            return

        if now is None:
            now = time.monotonic()

        self.paused = False
        self.last_update = now
        self.last_label = None

    def finish(self, now=None):
        if not self.active:
            return None

        if now is None:
            now = time.monotonic()

        if not self.paused:
            self._accumulate(now)

        total = (
            self.good_seconds
            + self.bad_seconds
            + self.unknown_seconds
        )

        result = SessionStatistics(
            started_at=self.started_at,
            ended_at=time.time(),
            total_seconds=total,
            good_seconds=self.good_seconds,
            bad_seconds=self.bad_seconds,
            unknown_seconds=self.unknown_seconds,
            warning_count=self.warning_count,
            good_percentage=(
                100.0 * self.good_seconds / total
                if total > 0
                else 0.0
            ),
        )

        self.reset()
        return result

    def reset(self):
        self.started_at = None
        self.last_update = None
        self.last_label = None

        self.good_seconds = 0.0
        self.bad_seconds = 0.0
        self.unknown_seconds = 0.0
        self.warning_count = 0

        self.active = False
        self.paused = False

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
