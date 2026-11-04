"""Chuyển prediction của mô hình thành nhãn tư thế chuẩn GOOD / BAD / UNKNOWN.

Hàm theo đặc tả AI_ML_MODULE_SPEC.md:
    classify(prediction) -> PostureLabel

Ngoài ra có TemporalSmoother: lấy trung bình xác suất BAD trong vài giây gần
nhất trước khi gán nhãn. Một khung hình lẻ hay bị nhận nhầm (MediaPipe rung,
người cử động nhanh); thử trên dữ liệu webcam, làm mượt 2 giây nâng F1 macro
của logistic_regression từ 0.79 lên 0.84 khi test trên lượt thu chưa thấy (trung bình 9 cặp lượt).

File này không phát cảnh báo và không gọi UI.
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Tuple

from AI_ML.baseline_model import Prediction

# Dưới ngưỡng này thì coi là chưa chắc chắn và trả UNKNOWN
DEFAULT_MIN_CONFIDENCE = 0.55
DEFAULT_WINDOW_SECONDS = 2.0


def classify(prediction: Prediction, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> str:
    """Prediction -> "GOOD" | "BAD" | "UNKNOWN".

    Trả UNKNOWN nếu thiếu dữ liệu (prob_bad là None) hoặc confidence thấp.
    """
    if prediction.prob_bad is None or prediction.label == "UNKNOWN":
        return "UNKNOWN"
    if prediction.confidence < min_confidence:
        return "UNKNOWN"
    return prediction.label


class TemporalSmoother:
    """Làm mượt xác suất BAD theo thời gian thực.

    Cửa sổ tính theo giây chứ không theo số khung hình, vì tốc độ khung hình
    lúc chạy app (khoảng 30 fps) khác lúc thu dữ liệu (5 mẫu/giây).
    Khung hình UNKNOWN không được đưa vào trung bình.
    """

    def __init__(
        self,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        min_samples: int = 3,
    ) -> None:
        self.window_seconds = window_seconds
        self.min_samples = min_samples
        self._history: Deque[Tuple[float, float]] = deque()  # (timestamp, prob_bad)

    def reset(self) -> None:
        self._history.clear()

    def update(self, prediction: Prediction, timestamp: float) -> Prediction:
        """Thêm prediction mới, trả prediction đã làm mượt.

        Chưa đủ min_samples khung hợp lệ trong cửa sổ thì trả UNKNOWN.
        """
        if prediction.prob_bad is not None:
            self._history.append((timestamp, prediction.prob_bad))
        while self._history and timestamp - self._history[0][0] > self.window_seconds:
            self._history.popleft()

        if len(self._history) < self.min_samples:
            return Prediction(label="UNKNOWN", confidence=0.0)

        prob_bad = sum(p for _, p in self._history) / len(self._history)
        label = "BAD" if prob_bad >= 0.5 else "GOOD"
        confidence = prob_bad if label == "BAD" else 1.0 - prob_bad
        return Prediction(label=label, confidence=confidence, prob_bad=prob_bad)
