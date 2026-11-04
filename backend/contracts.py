
from dataclasses import dataclass
from enum import Enum

import numpy as np


# ================= COMPUTER VISION =================

@dataclass(frozen=True)
class Landmark:
    x: float
    y: float
    visibility: float


@dataclass(frozen=True)
class PoseLandmarks:
    left_eye: Landmark | None = None
    right_eye: Landmark | None = None

    left_ear: Landmark | None = None
    right_ear: Landmark | None = None

    left_shoulder: Landmark | None = None
    right_shoulder: Landmark | None = None

    left_hip: Landmark | None = None
    right_hip: Landmark | None = None


@dataclass
class FramePacket:
    frame_id: int
    timestamp: float
    frame: np.ndarray
    landmarks: PoseLandmarks | None
    raw_landmarks: tuple[Landmark, ...] | None = None


# ================= AI =================

class PostureLabel(str, Enum):
    GOOD = "GOOD"
    BAD = "BAD"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class PostureResult:
    frame_id: int
    timestamp: float
    label: PostureLabel
    confidence: float

    neck_angle: float | None = None
    back_angle: float | None = None


# ================= BACKEND =================

class AppState(str, Enum):
    IDLE = "IDLE"
    MONITORING = "MONITORING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"
