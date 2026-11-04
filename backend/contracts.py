
from dataclasses import dataclass
from enum import Enum

from math import isfinite


import numpy as np


class PostureLabel(str, Enum):
    GOOD = "GOOD"
    BAD = "BAD"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Landmark:
    x: float
    y: float

    visibility: float = 1.0
    z: float = 0.0


@dataclass
class PoseLandmarks:
    left_eye: Landmark | None = None
    right_eye: Landmark | None = None
    left_shoulder: Landmark | None = None
    right_shoulder: Landmark | None = None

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

    landmarks: PoseLandmarks | None = None


@dataclass

    landmarks: PoseLandmarks | None
    raw_landmarks: tuple[Landmark, ...] | None = None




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
    message: str = ""

    def __post_init__(self):
        if not isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")


@dataclass
class SessionStatistics:
    started_at: float | None = None
    ended_at: float | None = None

    total_seconds: float = 0.0
    good_seconds: float = 0.0
    bad_seconds: float = 0.0
    unknown_seconds: float = 0.0

    warning_count: int = 0
    good_percentage: float = 0.0


@dataclass
class AppSettings:
    camera_index: int = 0
    warning_after_seconds: float = 5.0
    target_fps: int = 15
    model_path: str = "models/posture_model.joblib"
    enable_system_tray: bool = False

    def __post_init__(self):
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")

        if self.warning_after_seconds < 0:
            raise ValueError("warning_after_seconds must be >= 0")

        if self.target_fps <= 0:
            raise ValueError("target_fps must be > 0")

        if not self.model_path:
            raise ValueError("model_path cannot be empty")


    neck_angle: float | None = None
    back_angle: float | None = None



class AppState(str, Enum):
    IDLE = "IDLE"
    MONITORING = "MONITORING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"

