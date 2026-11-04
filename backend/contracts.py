
from dataclasses import dataclass
from enum import Enum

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
    left_hip: Landmark | None = None
    right_hip: Landmark | None = None


@dataclass
class FramePacket:
    frame_id: int
    timestamp: float
    frame: np.ndarray
    landmarks: PoseLandmarks | None = None


@dataclass
class PostureResult:
    frame_id: int
    timestamp: float
    label: PostureLabel
    confidence: float
    neck_angle: float | None = None
    back_angle: float | None = None
    message: str = ""

    def __post_init__(self):
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
