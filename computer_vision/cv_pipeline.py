"""Kết nối tiền xử lý ảnh và trích xuất landmarks để tạo FramePacket."""

import time
import numpy as np

from backend.contracts import FramePacket
from computer_vision.frame_preprocessor import FramePreprocessor
from computer_vision.pose_landmark_extractor import PoseLandmarkExtractor

class CVPipeline:
    """Điều phối xử lý ảnh và landmarks, không mở camera hoặc gọi AI/UI."""

    def __init__(self, preprocessor=None, extractor=None):
        """Nhận các thành phần xử lý hoặc tự tạo khi tham số là None.

        Args:
            preprocessor: Đối tượng có pre_process() và prepare_for_pose().
                Mặc định tạo FramePreprocessor để kiểm tra ảnh, giữ bản sao cho
                FramePacket và thu nhỏ ảnh trước khi chuyển sang RGB.
            extractor: Đối tượng có extract() và close(). Mặc định tạo
                PoseLandmarkExtractor; có thể truyền đối tượng giả khi test.
        """
        self._preprocessor = (
            preprocessor
            if preprocessor is not None
            else FramePreprocessor()
        )
        self._extractor = (
            extractor
            if extractor is not None
            else PoseLandmarkExtractor()
        )
        self._frame_id = 0

    def process(self, frame: np.ndarray) -> FramePacket:
        """Xử lý frame BGR và đóng gói kết quả trích xuất điểm mốc.

        Args:
            frame: Ảnh BGR dạng numpy.ndarray, uint8, có ba kênh màu.

        Returns:
            FramePacket chứa ảnh BGR đã tiền xử lý, landmarks hoặc None,
            ID bắt đầu từ 0 và timestamp lấy lúc bắt đầu xử lý (giây).
            ID chỉ tăng sau khi tạo packet thành công.

        Raises:
            ValueError: Nếu frame không hợp lệ.

        Lỗi từ các thành phần xử lý được chuyển tới bên gọi.
        """
        timestamp = time.time()

        processed_frame = self._preprocessor.pre_process(frame)

        rgb_frame = self._preprocessor.prepare_for_pose(processed_frame)

        landmarks = self._extractor.extract(rgb_frame)

        packet = FramePacket(
            frame_id=self._frame_id,
            timestamp=timestamp,
            frame=processed_frame,
            landmarks=landmarks,

            raw_landmarks=getattr(self._extractor, "raw_landmarks", None)
        )

        self._frame_id += 1

        return packet

    def close(self):
        """Giải phóng extractor; không đóng camera do Backend quản lý."""
        self._extractor.close()