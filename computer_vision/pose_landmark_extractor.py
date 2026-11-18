"""Trích xuất các điểm mắt, tai và vai từ ảnh RGB bằng MediaPipe Pose."""
from math import isfinite

import mediapipe as mp
import numpy as np

from backend.contracts import Landmark,PoseLandmarks
from computer_vision.frame_preprocessor import FramePreprocessor

_EMPTY_LANDMARK = Landmark(x=0.0, y=0.0, visibility=0.0, z=0.0)


class PoseLandmarkExtractor:
    """Lấy điểm mốc cơ thể; không mở camera hoặc phân loại tư thế.

    Gọi close() khi không còn sử dụng để giải phóng tài nguyên MediaPipe.
    """
    def __init__(self):
        """Khởi tạo bộ kiểm tra ảnh và MediaPipe Pose cho chuỗi frame video."""
        self._frame_preprocessor = FramePreprocessor()
        self._pose_module = mp.solutions.pose
        self._pose = self._pose_module.Pose(
            static_image_mode=False,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.raw_landmarks : tuple[Landmark, ...] | None = None


    def _to_raw_landmark(self, point) -> Landmark:
        x = float(point.x)
        y = float(point.y)
        z = float(getattr(point, "z", 0.0))
        visibility = float(point.visibility)

        if not all(isfinite(value) for value in (x, y, z, visibility)):
            return _EMPTY_LANDMARK
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            return _EMPTY_LANDMARK

        return Landmark(
            x=x, y=y, visibility=min(max(visibility, 0.0), 1.0), z=z
        )



    def _to_landmark(self, point) -> Landmark | None :
        """Chuyển điểm MediaPipe thành Landmark hoặc None nếu không hợp lệ.

        Chỉ nhận x, y hữu hạn trong [0, 1] và visibility trong [0.5, 1].
        Điểm có tọa độ ngoài ảnh hoặc độ tin cậy thấp được loại bỏ.
        """
        x = float(point.x)
        y = float(point.y)
        visibility = float(point.visibility)

        if not all(isfinite(valute) for valute in (x, y, visibility)):
            return None

        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            return None

        if not (0.5 <= visibility <= 1.0):
            return None

        return Landmark(x=x, y=y, visibility=visibility)

    def extract(self, frame: np.ndarray) -> PoseLandmarks | None:
        """Trích xuất sáu điểm mắt, tai và vai từ một frame RGB.

        Args:
            frame: Ảnh RGB dạng numpy.ndarray, uint8, có dạng (H, W, 3).
                Bên gọi phải chuyển BGR sang RGB trước khi gọi hàm.

        Returns:
            PoseLandmarks nếu phát hiện người; điểm không hợp lệ là None.
            Trả None nếu MediaPipe không phát hiện được người.

        Raises:
            ValueError: Nếu frame sai định dạng.

        Lỗi thực thi của MediaPipe được chuyển tới bên gọi, không bị che giấu.
        """
        self.raw_landmarks = None
        self._frame_preprocessor.validate_frame(frame)

        result = self._pose.process(frame)

        if result.pose_landmarks is None:
            return None

        points = result.pose_landmarks.landmark
        indices = self._pose_module.PoseLandmark

        self.raw_landmarks = tuple(
            self._to_raw_landmark(point) for point in points
        )

        return PoseLandmarks(
            left_eye=self._to_landmark(points[indices.LEFT_EYE.value]),
            right_eye=self._to_landmark(points[indices.RIGHT_EYE.value]),
            left_ear=self._to_landmark(points[indices.LEFT_EAR.value]),
            right_ear=self._to_landmark(points[indices.RIGHT_EAR.value]),
            left_shoulder=self._to_landmark(points[indices.LEFT_SHOULDER.value]),
            right_shoulder=self._to_landmark(points[indices.RIGHT_SHOULDER.value]),
        )

    def close(self) -> None:
        """Giải phóng tài nguyên MediaPipe khi kết thúc sử dụng extractor."""
        self._pose.close()
