#contracts.py là hàm định nghĩa các kiểu dữ liệu, class để giao tiếp giữa các module

from dataclasses import dataclass
from enum import Enum
from math import isfinite

import numpy as np

#Định nghĩa các label
class PostureLabel(str, Enum):
    GOOD = "GOOD"
    BAD = "BAD"
    UNKNOWN = "UNKNOWN"

#Các trạng thái của ứng dụng 
class AppState(str, Enum):
    IDLE = "IDLE"  #Ứng dụng đang chờ (chưa khởi động)
    MONITORING = "MONITORING"   #đang theo dõi tư thế
    PAUSED = "PAUSED"    #tạm dừng theo dõi
    ERROR = "ERROR"    #lỗi

#tọa độ của 1 điểm
@dataclass(frozen=True)
class Landmark:
    x: float
    y: float
    visibility: float = 1.0   #độ nhìn thấy được (ảnh có bị che khuất hay ko)
    z: float = 0.0

#tập hợp các landmark để mô tả 1 bộ phận nào đó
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

#chứa toàn bộ thông tin của 1 bức ảnh
@dataclass
class FramePacket:
    frame_id: int
    timestamp: float  # thời điểm chụp
    frame: np.ndarray
    landmarks: PoseLandmarks | None = None
    raw_landmarks: tuple[Landmark, ...] | None = None

#định nghĩa cấu trúc trả về từ dự đoán cả ML
@dataclass(frozen=True)
class PostureResult:
    frame_id: int
    timestamp: float
    label: PostureLabel
    confidence: float
    neck_angle: float | None = None
    back_angle: float | None = None
    message: str = ""
    # Tư thế chi tiết của mô hình 6 tư thế (GOOD, FORWARD_HEAD, HEAD_TILT,
    # SHOULDER_LEAN, LEAN_SIDE, LEAN_BACK); None nếu bộ phân loại chỉ có GOOD/BAD
    posture_type: str | None = None

    def __post_init__(self):
        if not isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")

#lưu toàn bộ số liệu thống kê của 1 phiên theo dõi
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

#lưu cấu trúc hoạt động của ứng dụng, nó lưu cách mà ứng dụng hoạt động
@dataclass
class AppSettings:
    camera_index: int = 0
    warning_after_seconds: float = 5.0
    target_fps: int = 15
    model_path: str = "models/posture_model.joblib"
    enable_system_tray: bool = False
    warning_cooldown_seconds: float = 30.0

    def __post_init__(self):
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")

        if not isfinite(self.warning_after_seconds) or self.warning_after_seconds < 0:
            raise ValueError("warning_after_seconds must be >= 0")

        if not isfinite(self.warning_cooldown_seconds) or self.warning_cooldown_seconds < 0:
            raise ValueError("warning_cooldown_seconds must be >= 0")

        if self.target_fps <= 0:
            raise ValueError("target_fps must be > 0")

        if not self.model_path:
            raise ValueError("model_path cannot be empty")
