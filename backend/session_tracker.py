#session_tracker tính toán các dữ liệu từ theo dõi người dùng
import time
from dataclasses import replace
from backend.contracts import PostureLabel, SessionStatistics

class SessionTracker:
    def __init__(self):
        self.reset()

    def start(self, now=None):
        if now is None:
            now = time.monotonic()
        #reset lại toàn bộ dữ liệu
        self.reset()
        #khai báo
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
