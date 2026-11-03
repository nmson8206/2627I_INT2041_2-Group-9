"""Cửa vào duy nhất để backend gọi AI lúc chạy thật.

Hàm theo đặc tả AI_ML_MODULE_SPEC.md:
    analyze(packet: FramePacket) -> PostureResult
    close() -> None

Luồng: FramePacket -> build_geometric_features -> predict -> TemporalSmoother
-> classify -> PostureResult.

Có hai bộ phân loại cùng hàm analyze:
- ModelService: model đã train (mặc định).
- RuleBasedPostureClassifier: luật V0 theo độ nghiêng mắt và vai, để so sánh.

File này không mở camera, không tự chạy vòng lặp, không gọi UI và không quyết
định cảnh báo theo thời gian.
"""
import logging
import math
from pathlib import Path

import numpy as np

from AI_ML.baseline_model import DEFAULT_GEOMETRIC_MODEL_PATH, load_model, predict
from AI_ML.feature_builder import (
    GEOMETRIC_FEATURE_NAMES,
    LEFT_EYE,
    LEFT_SHOULDER,
    RIGHT_EYE,
    RIGHT_SHOULDER,
    build_geometric_features,
)
from AI_ML.posture_classifier import TemporalSmoother, classify
from backend.contracts import PostureLabel, PostureResult

logger = logging.getLogger(__name__)

# Trường trong PoseLandmarks -> chỉ số MediaPipe mà build_geometric_features đọc
_GEOMETRIC_FIELDS = {
    "left_eye": LEFT_EYE,
    "right_eye": RIGHT_EYE,
    "left_shoulder": LEFT_SHOULDER,
    "right_shoulder": RIGHT_SHOULDER,
}
_NECK_FEATURE = GEOMETRIC_FEATURE_NAMES.index("neck_lateral_deg")


def _landmarks_to_array(pose):
    """PoseLandmarks -> mảng (x, y, z, visibility). Thiếu điểm cần thiết thì trả None."""
    arr = np.zeros((max(_GEOMETRIC_FIELDS.values()) + 1, 4), dtype=np.float32)
    for name, idx in _GEOMETRIC_FIELDS.items():
        point = getattr(pose, name)
        if point is None:
            return None
        arr[idx] = (point.x, point.y, 0.0, point.visibility)
    return arr


def _back_angle(pose, width, height):
    """Góc lệch của đoạn giữa hông -> giữa vai so với phương thẳng đứng.

    Webcam laptop thường không thấy hông, khi đó trả None.
    """
    points = (pose.left_shoulder, pose.right_shoulder, pose.left_hip, pose.right_hip)
    if any(p is None for p in points):
        return None
    left_sh, right_sh, left_hip, right_hip = points
    dx = ((left_sh.x + right_sh.x) - (left_hip.x + right_hip.x)) / 2 * width
    dy = ((left_sh.y + right_sh.y) - (left_hip.y + right_hip.y)) / 2 * height
    return float(abs(math.degrees(math.atan2(dx, -dy))))


class TrainedPostureClassifier:
    """Giữ model đã tải và lịch sử làm mượt của một phiên theo dõi."""

    def __init__(self, model_path=DEFAULT_GEOMETRIC_MODEL_PATH):
        self.model_path = Path(model_path)
        self._model = None
        self._load_failed = False
        self._smoother = TemporalSmoother()

    def _get_model(self):
        """Tải model một lần. Tải lỗi thì ghi log một lần, không thử lại ở mỗi khung hình."""
        if self._model is None and not self._load_failed:
            try:
                model = load_model(self.model_path)
                if model.feature_type != "geometric":
                    raise ValueError(f"cần model geometric, nhận {model.feature_type}")
                self._model = model
            except (OSError, ValueError) as error:
                self._load_failed = True
                logger.warning("Không tải được model %s: %s", self.model_path, error)
        return self._model

    def analyze(self, packet):
        def unknown():
            return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN, 0.0)

        model = self._get_model()
        pose = packet.landmarks
        if model is None or pose is None:
            return unknown()

        height, width = packet.frame.shape[:2]
        arr = _landmarks_to_array(pose)
        features = None if arr is None else build_geometric_features(arr, (width, height))
        if features is None:
            return unknown()

        smoothed = self._smoother.update(predict(model, features), packet.timestamp)
        if smoothed.prob_bad is None:
            return unknown()

        return PostureResult(
            packet.frame_id,
            packet.timestamp,
            PostureLabel(classify(smoothed)),
            smoothed.confidence,
            neck_angle=float(features[_NECK_FEATURE]),
            back_angle=_back_angle(pose, width, height),
        )

    def close(self):
        """Giải phóng model và xóa lịch sử. Lần analyze sau sẽ tải lại model."""
        self._model = None
        self._load_failed = False
        self._smoother.reset()


class RuleBasedPostureClassifier:
    def __init__(self, shoulder_threshold_deg=12.0, eye_threshold_deg=15.0):
        self.shoulder_threshold_deg = shoulder_threshold_deg
        self.eye_threshold_deg = eye_threshold_deg

    def analyze(self, packet):
        pose = packet.landmarks
        def unknown():
            return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN, 0.0)
        if pose is None:
            return unknown()
        points = (pose.left_eye, pose.right_eye, pose.left_shoulder, pose.right_shoulder)
        if any(p is None for p in points):
            return unknown()
        left_eye, right_eye, left_sh, right_sh = points
        height, width = packet.frame.shape[:2]
        def tilt(a, b):
            dx = (b.x - a.x) * width
            dy = (b.y - a.y) * height
            if abs(dx) < 1e-6:
                return None
            return math.degrees(math.atan2(abs(dy), abs(dx)))
        shoulder = tilt(left_sh, right_sh)
        eye = tilt(left_eye, right_eye)
        if shoulder is None or eye is None:
            return unknown()
        bad = shoulder > self.shoulder_threshold_deg or eye > self.eye_threshold_deg
        # Baseline confidence is a heuristic, not calibrated probability.
        confidence = min(p.visibility for p in points)
        return PostureResult(packet.frame_id, packet.timestamp,
                             PostureLabel.BAD if bad else PostureLabel.GOOD,
                             float(confidence))


ModelService = TrainedPostureClassifier

_default_service = ModelService()


def analyze(packet):
    return _default_service.analyze(packet)


def close():
    _default_service.close()
