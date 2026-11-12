#session_tracker tính toán các dữ liệu từ theo dõi người dùng
import time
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
            self.last_update = now

        result = self.snapshot(now)
        result.ended_at = time.time()

        self.reset()
        return result

    def snapshot(self, now=None):
        """Đọc số liệu mà không thay đổi bộ đếm; không cộng thời gian tạm dừng."""
        if now is None:
            now = time.monotonic()
        good, bad, unknown = self.good_seconds, self.bad_seconds, self.unknown_seconds
        if self.active and not self.paused and self.last_update is not None:
            delta = max(0, now - self.last_update)
            if self.last_label == PostureLabel.GOOD:
                good += delta
            elif self.last_label == PostureLabel.BAD:
                bad += delta
            elif self.last_label == PostureLabel.UNKNOWN:
                unknown += delta
        total = good + bad + unknown
        return SessionStatistics(
            started_at=self.started_at, total_seconds=total,
            good_seconds=good, bad_seconds=bad, unknown_seconds=unknown,
            warning_count=self.warning_count,
            good_percentage=100 * good / total if total else 0.0,
        )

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
