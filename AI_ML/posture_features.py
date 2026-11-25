"""Feature cho mô hình nhiều tư thế (dùng chung khi train và khi chạy app).

Mỗi khung hình tính ra RawFeatures (không phụ thuộc người), rồi so với mốc
lúc ngồi GOOD của chính người đó (Baseline) để ra vector FEATURE_NAMES.

Điểm MediaPipe dùng: mũi 0; mắt 2, 5; tai 7, 8; miệng 9, 10; vai 11, 12.
Mũi, tai, miệng không bắt buộc: thiếu thì feature tương ứng lấy giá trị lúc hiệu chỉnh.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from AI_ML.feature_builder import build_geometric_features

NOSE = 0
LEFT_EAR, RIGHT_EAR = 7, 8
MOUTH_LEFT, MOUTH_RIGHT = 9, 10
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
VIS_THRESHOLD = 0.5

FEATURE_NAMES = (
    "shoulder_tilt_deg",     # 5 feature hình học của feature_builder
    "eye_tilt_deg",
    "neck_lateral_deg",
    "eye_height",
    "face_scale",
    "rel_shoulder_width",    # độ rộng vai / lúc GOOD: nhỏ lại khi ngả ra sau
    "rel_shoulder_drop",     # (y giữa vai - y lúc GOOD) / độ rộng vai lúc GOOD: tăng khi gù lưng
    "ear_shoulder_height",   # (y giữa vai - y giữa tai) / độ rộng vai: giảm khi khom, rụt cổ
    "rel_shoulder_shift",    # |x giữa vai - x lúc GOOD| / độ rộng vai lúc GOOD: tăng khi dịch người sang bên
    "head_offset",           # |x mũi - x giữa vai| / độ rộng vai: đầu lệch khỏi giữa hai vai
    "mouth_shoulder_height", # (y giữa vai - y giữa miệng) / độ rộng vai: gần 0 khi gục đầu, gù
)


@dataclass(frozen=True)
class RawFeatures:
    geometric: np.ndarray            # 5 feature của build_geometric_features
    shoulder_width: float            # độ rộng vai (pixel) / chiều rộng khung hình
    shoulder_y: float                # y giữa hai vai (pixel) / chiều rộng khung hình
    ear_height: Optional[float]      # (y giữa vai - y giữa tai) / độ rộng vai; None nếu không thấy tai
    shoulder_x: float = 0.5          # x giữa hai vai (pixel) / chiều rộng khung hình
    head_offset: Optional[float] = None    # |x mũi - x giữa vai| / độ rộng vai; None nếu không thấy mũi
    mouth_height: Optional[float] = None   # (y giữa vai - y giữa miệng) / độ rộng vai; None nếu không thấy miệng


@dataclass(frozen=True)
class Baseline:
    shoulder_width: float
    shoulder_y: float
    ear_height: float
    shoulder_x: float = 0.5
    head_offset: float = 0.0
    mouth_height: float = 0.45


def _visible(arr: np.ndarray, idx: int) -> bool:
    return (arr.shape[0] > idx and arr[idx, 3] >= VIS_THRESHOLD
            and 0.0 <= arr[idx, 0] <= 1.0 and 0.0 <= arr[idx, 1] <= 1.0)


def raw_features(arr: np.ndarray, width: int, height: int) -> Optional[RawFeatures]:
    """arr: mảng (>=13, 4) gồm x, y, z, visibility theo chỉ số MediaPipe."""
    geo = build_geometric_features(arr, (width, height))
    if geo is None:
        return None
    ls = np.array([arr[LEFT_SHOULDER, 0] * width, arr[LEFT_SHOULDER, 1] * height])
    rs = np.array([arr[RIGHT_SHOULDER, 0] * width, arr[RIGHT_SHOULDER, 1] * height])
    sw = float(np.linalg.norm(ls - rs))
    mid_y = float((ls[1] + rs[1]) / 2)
    mid_x = float((ls[0] + rs[0]) / 2)

    ears = [arr[i, 1] * height for i in (LEFT_EAR, RIGHT_EAR) if _visible(arr, i)]
    ear_h = (mid_y - float(np.mean(ears))) / sw if ears else None
    head = abs(float(arr[NOSE, 0]) * width - mid_x) / sw if _visible(arr, NOSE) else None
    mouth = ((mid_y - float(arr[MOUTH_LEFT, 1] + arr[MOUTH_RIGHT, 1]) / 2 * height) / sw
             if _visible(arr, MOUTH_LEFT) and _visible(arr, MOUTH_RIGHT) else None)
    return RawFeatures(np.asarray(geo, dtype=np.float64), sw / width, mid_y / width, ear_h,
                       mid_x / width, head, mouth)


def make_baseline(raws: Sequence[RawFeatures]) -> Baseline:
    """Mốc của một người từ các khung hình ngồi GOOD (trung vị)."""
    if not raws:
        raise ValueError("cần ít nhất một khung hình GOOD để làm mốc")

    def med(values, default):
        values = [v for v in values if v is not None]
        return float(np.median(values)) if values else default

    return Baseline(
        shoulder_width=float(np.median([r.shoulder_width for r in raws])),
        shoulder_y=float(np.median([r.shoulder_y for r in raws])),
        # Không thấy tai/mũi/miệng lúc hiệu chỉnh thì dùng giá trị điển hình (feature coi như trung tính)
        ear_height=med([r.ear_height for r in raws], 0.8),
        shoulder_x=float(np.median([r.shoulder_x for r in raws])),
        head_offset=med([r.head_offset for r in raws], 0.0),
        mouth_height=med([r.mouth_height for r in raws], 0.45),
    )


def feature_vector(raw: RawFeatures, base: Baseline) -> np.ndarray:
    def pick(value, default):
        return value if value is not None else default

    return np.concatenate([
        raw.geometric,
        [raw.shoulder_width / base.shoulder_width,
         (raw.shoulder_y - base.shoulder_y) / base.shoulder_width,
         pick(raw.ear_height, base.ear_height),
         abs(raw.shoulder_x - base.shoulder_x) / base.shoulder_width,
         pick(raw.head_offset, base.head_offset),
         pick(raw.mouth_height, base.mouth_height)],
    ])
