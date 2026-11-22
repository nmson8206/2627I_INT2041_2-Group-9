"""Feature cho mô hình nhiều tư thế (dùng chung khi train và khi chạy app).

Mỗi khung hình tính ra RawFeatures (không phụ thuộc người), rồi so với mốc
lúc ngồi GOOD của chính người đó (Baseline) để ra vector FEATURE_NAMES.

Điểm MediaPipe dùng: mắt 2, 5; tai 7, 8; vai 11, 12.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from AI_ML.feature_builder import build_geometric_features

LEFT_EAR, RIGHT_EAR = 7, 8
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
)


@dataclass(frozen=True)
class RawFeatures:
    geometric: np.ndarray            # 5 feature của build_geometric_features
    shoulder_width: float            # độ rộng vai (pixel) / chiều rộng khung hình
    shoulder_y: float                # y giữa hai vai (pixel) / chiều rộng khung hình
    ear_height: Optional[float]      # (y giữa vai - y giữa tai) / độ rộng vai; None nếu không thấy tai


@dataclass(frozen=True)
class Baseline:
    shoulder_width: float
    shoulder_y: float
    ear_height: float


def raw_features(arr: np.ndarray, width: int, height: int) -> Optional[RawFeatures]:
    """arr: mảng (>=13, 4) gồm x, y, z, visibility theo chỉ số MediaPipe."""
    geo = build_geometric_features(arr, (width, height))
    if geo is None:
        return None
    ls = np.array([arr[LEFT_SHOULDER, 0] * width, arr[LEFT_SHOULDER, 1] * height])
    rs = np.array([arr[RIGHT_SHOULDER, 0] * width, arr[RIGHT_SHOULDER, 1] * height])
    sw = float(np.linalg.norm(ls - rs))
    mid_y = float((ls[1] + rs[1]) / 2)

    ears = [arr[i, 1] * height for i in (LEFT_EAR, RIGHT_EAR)
            if arr.shape[0] > i and arr[i, 3] >= VIS_THRESHOLD and 0.0 <= arr[i, 1] <= 1.0]
    ear_h = (mid_y - float(np.mean(ears))) / sw if ears else None
    return RawFeatures(np.asarray(geo, dtype=np.float64), sw / width, mid_y / width, ear_h)


def make_baseline(raws: Sequence[RawFeatures]) -> Baseline:
    """Mốc của một người từ các khung hình ngồi GOOD (trung vị)."""
    if not raws:
        raise ValueError("cần ít nhất một khung hình GOOD để làm mốc")
    ears = [r.ear_height for r in raws if r.ear_height is not None]
    return Baseline(
        shoulder_width=float(np.median([r.shoulder_width for r in raws])),
        shoulder_y=float(np.median([r.shoulder_y for r in raws])),
        # Không thấy tai lúc hiệu chỉnh thì dùng giá trị điển hình, feature này coi như trung tính
        ear_height=float(np.median(ears)) if ears else 0.8,
    )


def feature_vector(raw: RawFeatures, base: Baseline) -> np.ndarray:
    ear_h = raw.ear_height if raw.ear_height is not None else base.ear_height
    return np.concatenate([
        raw.geometric,
        [raw.shoulder_width / base.shoulder_width,
         (raw.shoulder_y - base.shoulder_y) / base.shoulder_width,
         ear_h],
    ])
