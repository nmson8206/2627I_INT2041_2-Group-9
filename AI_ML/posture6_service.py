"""Bộ phân loại tư thế cho app: GOOD và 4 tư thế xấu
- FORWARD_HEAD: cúi / gù người về trước (gồm cả SLOUCH),
- HEAD_TILT: nghiêng đầu,
- LEAN_SIDE: lệch người (gồm cả SHOULDER_LEAN),
- LEAN_BACK: ngả ra sau.
SHOULDER_LEAN và SLOUCH vẫn có trong POSTURE_TYPES để đọc được model cũ chưa gộp nhãn
(train_posture_model.MERGED_POSTURES).

Cùng hàm với model_service: analyze(packet) -> PostureResult, close().
PostureResult.label vẫn là GOOD / BAD / UNKNOWN để backend, thống kê và UI cũ
chạy như trước; tư thế chi tiết nằm ở posture_type, lời nhắc ở message.

Luồng:
1. Hiệu chỉnh: vài giây đầu mỗi phiên (app gọi recalibrate() khi bắt đầu / tiếp tục phiên,
   giống lúc train mốc tính theo từng lần thu), lấy độ rộng vai, vị trí vai và khoảng cách
   tai - vai làm mốc cho người đang ngồi (AI_ML/posture_features.make_baseline).
   Ưu tiên các khung mà bộ dự phòng cho là GOOD: đủ CALIBRATION_SAMPLES khung thì chốt ngay.
   Quá CALIBRATION_TIMEOUT giây mà chưa đủ thì chốt bằng các khung GOOD đã có (nếu đủ
   MIN_GOOD_CALIBRATION), không thì bằng mọi khung đã thấy, để không kẹt mãi ở bước này.
   Luật V0 chỉ bắt nghiêng, nên mốc vừa lập được kiểm tra thêm bằng model: P(GOOD) trung bình
   của các khung hiệu chỉnh < MIN_CALIBRATION_GOOD thì bỏ mốc, nhắc ngồi thẳng và hiệu chỉnh
   lại; đến lần thứ MAX_CALIBRATION_ATTEMPTS thì nhận mốc dù sao.
   Trong lúc hiệu chỉnh trả UNKNOWN kèm lời nhắc ngồi thẳng: không tính vào thống kê GOOD/BAD
   và không gây cảnh báo.
2. Sau hiệu chỉnh: 11 feature (posture_features.FEATURE_NAMES) -> model
   (models/posture6.joblib, train bằng train_posture_model.py) -> trung bình xác suất
   trong 2 giây -> GOOD nếu P(GOOD) cao hơn, BAD nếu tổng xác suất các tư thế xấu cao hơn
   (tư thế chi tiết là tư thế xấu có xác suất cao nhất). Bên thắng dưới MIN_CONFIDENCE thì UNKNOWN.
3. Không tải được model thì dùng hẳn bộ dự phòng (luật V0) cho cả phiên.
"""

from __future__ import annotations

import logging
from collections import deque
from pathlib import Path

import joblib
import numpy as np

from AI_ML.feature_builder import (
    GEOMETRIC_FEATURE_NAMES,
    LEFT_EYE,
    LEFT_SHOULDER,
    RIGHT_EYE,
    RIGHT_SHOULDER,
)
from AI_ML.posture_features import (
    FEATURE_NAMES,
    LEFT_EAR,
    MOUTH_LEFT,
    MOUTH_RIGHT,
    NOSE,
    RIGHT_EAR,
    feature_vector,
    make_baseline,
    raw_features,
)
from AI_ML.model_service import RuleBasedPostureClassifier
from backend.contracts import PostureLabel, PostureResult

logger = logging.getLogger(__name__)

DEFAULT_POSTURE6_MODEL_PATH = Path("models/posture6.joblib")
POSTURE_TYPES = ("GOOD", "FORWARD_HEAD", "HEAD_TILT", "SHOULDER_LEAN", "LEAN_SIDE",
                 "LEAN_BACK", "SLOUCH")

# Lời nhắc cho từng tư thế xấu, UI và cảnh báo dùng chung
POSTURE_MESSAGES = {
    # Mô hình hiện gộp SLOUCH vào FORWARD_HEAD ("cúi / gù người về trước")
    "FORWARD_HEAD": "Đầu và người đang cúi về phía màn hình. Hãy ngồi thẳng lưng, kéo cằm và đầu về sau, thẳng trên vai.",
    "HEAD_TILT": "Đầu đang nghiêng sang một bên. Hãy giữ đầu thẳng, hai mắt ngang nhau.",
    "SHOULDER_LEAN": "Hai vai đang lệch nhau. Hãy ngồi cân hai bên, thả lỏng vai.",
    # Mô hình hiện gộp SHOULDER_LEAN vào LEAN_SIDE ("lệch người")
    "LEAN_SIDE": "Người đang lệch sang một bên. Hãy ngồi vào giữa ghế, cân hai vai, đối diện màn hình.",
    "LEAN_BACK": "Người đang ngả ra sau, xa màn hình. Hãy ngồi thẳng lưng, tựa nhẹ ghế.",
    "SLOUCH": "Lưng đang gù, vai đổ về trước. Hãy ngồi thẳng lưng, mở vai, kéo người lên sát lưng ghế.",
}
CALIBRATION_MESSAGE = "Đang hiệu chỉnh, hãy ngồi thẳng vài giây."
CALIBRATION_RETRY_MESSAGE = ("Chưa nhận ra tư thế ngồi thẳng. Hãy ngồi thẳng lưng, đầu thẳng trên vai, "
                             "nhìn thẳng màn hình để hiệu chỉnh lại.")

CALIBRATION_SAMPLES = 15        # khoảng 1-2 giây ở 15 fps
CALIBRATION_TIMEOUT = 4.0       # giây, tính từ khung hợp lệ đầu tiên của phiên
MIN_GOOD_CALIBRATION = 5        # hết giờ mà có ít nhất chừng này khung GOOD thì chỉ dùng chúng
# Kiểm tra mốc bằng chính model: P(GOOD) trung bình của các khung hiệu chỉnh (so với mốc vừa lập)
# thấp hơn ngưỡng thì coi là người dùng đang ngồi sai, bỏ mốc và hiệu chỉnh lại.
# Ngưỡng chọn bằng thử nghiệm để riêng từng người, xem results/calibration_check.txt.
MIN_CALIBRATION_GOOD = 0.4
MAX_CALIBRATION_ATTEMPTS = 3    # lần thứ 3 vẫn nhận mốc để không kẹt ở bước hiệu chỉnh
WINDOW_SECONDS = 2.0
MIN_SAMPLES = 3
MIN_CONFIDENCE = 0.6

_POINTS = {"left_eye": LEFT_EYE, "right_eye": RIGHT_EYE,
           "left_shoulder": LEFT_SHOULDER, "right_shoulder": RIGHT_SHOULDER}
_OPTIONAL_POINTS = {"left_ear": LEFT_EAR, "right_ear": RIGHT_EAR}  # thiếu thì vẫn chạy
_NECK = GEOMETRIC_FEATURE_NAMES.index("neck_lateral_deg")
_GOOD = POSTURE_TYPES.index("GOOD")


_RAW_ONLY_POINTS = (NOSE, MOUTH_LEFT, MOUTH_RIGHT)  # chỉ có trong FramePacket.raw_landmarks


def _packet_to_array(packet):
    """Mắt, tai, vai từ packet.landmarks; mũi và miệng lấy thêm từ packet.raw_landmarks (33 điểm)
    nếu có. Thiếu mắt hoặc vai thì None."""
    arr = None if packet.landmarks is None else _landmarks_to_array(packet.landmarks)
    raw = getattr(packet, "raw_landmarks", None)
    if arr is not None and raw:
        for idx in _RAW_ONLY_POINTS:
            if idx < len(raw) and raw[idx] is not None:
                point = raw[idx]
                arr[idx] = (point.x, point.y, 0.0, point.visibility)
    return arr


def _landmarks_to_array(pose):
    """PoseLandmarks -> mảng (13, 4). Thiếu mắt hoặc vai thì None; thiếu tai thì để visibility 0."""
    arr = np.zeros((max(_POINTS.values()) + 1, 4), dtype=np.float32)
    for name, idx in _POINTS.items():
        point = getattr(pose, name)
        if point is None:
            return None
        arr[idx] = (point.x, point.y, 0.0, point.visibility)
    for name, idx in _OPTIONAL_POINTS.items():
        point = getattr(pose, name, None)
        if point is not None:
            arr[idx] = (point.x, point.y, 0.0, point.visibility)
    return arr


class Posture6Classifier:
    def __init__(self, model_path=DEFAULT_POSTURE6_MODEL_PATH, fallback=None,
                 min_calibration_good=MIN_CALIBRATION_GOOD):
        self.model_path = Path(model_path)
        self.fallback = fallback if fallback is not None else RuleBasedPostureClassifier()
        self.min_calibration_good = min_calibration_good
        self._model = None
        self._load_failed = False
        self._reset_session()

    def _reset_session(self):
        self._calib_attempts = 0
        self._reset_calibration()
        self._baseline = None
        self._history = deque()  # (timestamp, vector xác suất theo POSTURE_TYPES)

    def _reset_calibration(self):
        self._calib = []        # khung bộ dự phòng cho là GOOD
        self._calib_all = []    # mọi khung hợp lệ, dùng khi hết giờ hiệu chỉnh
        self._calib_start = None

    def _calibration_good_probability(self, frames, baseline):
        """P(GOOD) trung bình của các khung hiệu chỉnh khi so với mốc lập từ chính chúng.
        Các feature tương đối (độ rộng, độ tụt, độ dịch vai) gần như trung tính, nên model
        dựa vào các feature tuyệt đối (góc nghiêng, mắt/tai/miệng so với vai, độ lệch mũi)."""
        good = self._order[_GOOD]
        if good is None:
            return 1.0
        return float(np.mean([self._probabilities(feature_vector(r, baseline).astype(np.float64))[_GOOD]
                              for r in frames]))

    @property
    def calibrated(self):
        return self._baseline is not None

    def _get_model(self):
        if self._model is None and not self._load_failed:
            try:
                bundle = joblib.load(self.model_path)
                pipeline = bundle["pipeline"]
                classes = [str(c) for c in pipeline.classes_]
                if list(bundle.get("feature_names", [])) != list(FEATURE_NAMES):
                    raise ValueError("model train với bộ feature cũ, hãy chạy lại train_posture_model.py")
                if not set(classes) <= set(POSTURE_TYPES):
                    raise ValueError(f"model có nhãn lạ: {classes}")
                self._model = pipeline
                self._order = [classes.index(p) if p in classes else None for p in POSTURE_TYPES]
            except Exception as error:  # file thiếu, khác phiên bản sklearn...
                self._load_failed = True
                logger.warning("Không tải được model tư thế %s: %s. Dùng luật dự phòng.",
                               self.model_path, error)
        return self._model

    def _probabilities(self, x):
        raw = self._model.predict_proba(x.reshape(1, -1))[0]
        return np.array([raw[i] if i is not None else 0.0 for i in self._order])

    def analyze(self, packet):
        model = self._get_model()
        fallback = self.fallback.analyze(packet)
        if model is None:
            return fallback

        def unknown(message=""):
            return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN,
                                 0.0, message=message)

        arr = _packet_to_array(packet)
        height, width = packet.frame.shape[:2]
        raw = None if arr is None else raw_features(arr, width, height)
        if raw is None:
            return unknown()
        neck = float(raw.geometric[_NECK])

        if self._baseline is None:
            if self._calib_start is None:
                self._calib_start = packet.timestamp
            self._calib_all.append(raw)
            if fallback.label == PostureLabel.GOOD:
                self._calib.append(raw)
            timed_out = packet.timestamp - self._calib_start >= CALIBRATION_TIMEOUT
            if len(self._calib) < CALIBRATION_SAMPLES and not timed_out:
                message = CALIBRATION_RETRY_MESSAGE if self._calib_attempts else CALIBRATION_MESSAGE
                return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN,
                                     0.0, neck_angle=neck, message=message)
            frames = (self._calib if len(self._calib) >= MIN_GOOD_CALIBRATION
                      else self._calib_all)
            baseline = make_baseline(frames)
            self._reset_calibration()
            self._calib_attempts += 1
            p_good = self._calibration_good_probability(frames, baseline)
            if p_good < self.min_calibration_good and self._calib_attempts < MAX_CALIBRATION_ATTEMPTS:
                logger.info("Bỏ mốc hiệu chỉnh lần %d: P(GOOD) %.2f < %.2f",
                            self._calib_attempts, p_good, self.min_calibration_good)
                return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN,
                                     0.0, neck_angle=neck, message=CALIBRATION_RETRY_MESSAGE)
            self._baseline = baseline
            logger.info("Đã hiệu chỉnh từ %d khung (lần %d, P(GOOD) %.2f): %s",
                        len(frames), self._calib_attempts, p_good, self._baseline)

        x = feature_vector(raw, self._baseline).astype(np.float64)
        now = packet.timestamp
        self._history.append((now, self._probabilities(x)))
        while self._history and now - self._history[0][0] > WINDOW_SECONDS:
            self._history.popleft()
        if len(self._history) < MIN_SAMPLES:
            return unknown()

        mean = np.mean([p for _, p in self._history], axis=0)
        # Quyết định GOOD/BAD trước: so P(GOOD) với tổng xác suất các tư thế xấu, để khi
        # xác suất bị chia cho nhiều tư thế xấu gần nhau (lệch vai / dịch người) vẫn báo BAD.
        p_good = float(np.clip(mean[_GOOD], 0.0, 1.0))
        p_bad = float(np.clip(1.0 - p_good, 0.0, 1.0))
        if max(p_good, p_bad) < MIN_CONFIDENCE:
            return unknown()
        if p_good >= p_bad:
            posture, label, confidence = "GOOD", PostureLabel.GOOD, p_good
        else:
            bad = mean.copy()
            bad[_GOOD] = -1.0
            posture, label, confidence = POSTURE_TYPES[int(np.argmax(bad))], PostureLabel.BAD, p_bad
        return PostureResult(packet.frame_id, packet.timestamp, label, confidence,
                             neck_angle=neck,
                             message=POSTURE_MESSAGES.get(posture, ""),
                             posture_type=posture)

    def recalibrate(self):
        """Bắt đầu hiệu chỉnh lại (ví dụ khi đổi người hoặc dời camera)."""
        self._reset_session()

    def close(self):
        self._model = None
        self._load_failed = False
        self._reset_session()
        if hasattr(self.fallback, "close"):
            self.fallback.close()
