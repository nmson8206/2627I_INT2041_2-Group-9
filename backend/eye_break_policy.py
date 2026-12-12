"""Nhắc nghỉ theo thời gian hiện diện ước lượng, không suy đoán hướng nhìn.

Mặc định theo khuyến nghị 20–20–20 của American Optometric Association:
https://www.aoa.org/healthy-eyes/eye-and-vision-conditions/computer-vision-syndrome
"""

from backend.contracts import PresenceObservation, PresenceState


class EyeBreakPolicy:
    REST_SECONDS = 20
    ABSENCE_GRACE_SECONDS = 3
    AWAY_BREAK_SECONDS = 60
    OBSERVATION_TIMEOUT_SECONDS = 2

    def __init__(self, interval_minutes: int = 20):
        self.interval_seconds = interval_minutes * 60
        self.reset()

    def reset(self):
        self.elapsed_seconds = 0.0
        self.pending = False
        self._last_time = None
        self.presence = PresenceState.UNKNOWN
        self._observed_at = None
        self._absent_since = None
        self._absence_grace_end = None
        self._absence_reset = False

    def resume(self, now: float):
        self._last_time = now
        self._clear_presence()

    @property
    def away_break_detected(self) -> bool:
        return self.presence == PresenceState.ABSENT and self._absence_reset

    def pause(self, now: float):
        self._advance(now)
        self._last_time = None
        self._clear_presence()

    def _clear_presence(self):
        self.presence = PresenceState.UNKNOWN
        self._observed_at = None
        self._absent_since = None
        self._absence_grace_end = None
        self._absence_reset = False

    def observe(self, observation: PresenceObservation, now: float):
        if self._last_time is None:
            return
        # Bỏ các sự kiện cũ/đảo thứ tự; không kéo lùi bộ đếm hay trạng thái.
        if self._observed_at is not None and observation.timestamp < self._observed_at:
            return
        self._advance(now)
        if not 0 <= now - observation.timestamp <= self.OBSERVATION_TIMEOUT_SECONDS:
            return
        if observation.state == PresenceState.ABSENT:
            if self.presence != PresenceState.ABSENT:
                self._absent_since = now
                self._absence_grace_end = now + (
                    self.ABSENCE_GRACE_SECONDS if self.presence == PresenceState.PRESENT else 0
                )
                self._absence_reset = False
        else:
            self._absent_since = None
            self._absence_grace_end = None
            self._absence_reset = False
        self.presence = observation.state
        self._observed_at = observation.timestamp

    def _advance(self, now: float):
        if self._last_time is None or now < self._last_time:
            return
        if self._observed_at is not None:
            end = min(now, self._observed_at + self.OBSERVATION_TIMEOUT_SECONDS)
            if not self.pending:
                if self.presence == PresenceState.PRESENT:
                    self.elapsed_seconds += max(0.0, end - self._last_time)
                elif self.presence == PresenceState.ABSENT and not self._absence_reset:
                    self.elapsed_seconds += max(
                        0.0, min(end, self._absence_grace_end) - self._last_time
                    )
            if (self.presence == PresenceState.ABSENT and not self._absence_reset
                    and end - self._absent_since >= self.AWAY_BREAK_SECONDS):
                self.elapsed_seconds = 0.0
                self.pending = False
                self._absence_reset = True
            if now - self._observed_at > self.OBSERVATION_TIMEOUT_SECONDS:
                self._clear_presence()
        self._last_time = now

    def tick(self, now: float) -> bool:
        """Trả True đúng một lần khi đến hạn; chờ người dùng xử lý lời nhắc."""
        if self._last_time is None:
            return False
        self._advance(now)
        if (not self.pending and self.presence == PresenceState.PRESENT
                and self.elapsed_seconds >= self.interval_seconds):
            self.pending = True
            return True
        return False

    def dismiss(self, now: float):
        """Bắt đầu chu kỳ tiếp theo sau khi nghỉ hoặc bỏ qua."""
        self._advance(now)
        self.elapsed_seconds = 0.0
        self.pending = False
