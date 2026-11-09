"""Kiểm tra định dạng frame và chuyển ảnh BGR sang RGB cho MediaPipe."""

import cv2
import numpy as np

from backend.contracts import FramePacket


class FramePreprocessor:
    """Cung cấp các thao tác tiền xử lý không sửa trực tiếp ảnh đầu vào."""

    def validate_frame(self, frame):
        """Kiểm tra frame là mảng uint8 không rỗng, có dạng (H, W, 3).

        Hàm không xác định thứ tự màu BGR/RGB và không thay đổi dữ liệu.

        Args:
            frame: Ảnh cần kiểm tra.

        Raises:
            ValueError: Nếu frame sai kiểu, rỗng, sai số chiều, số kênh
                hoặc không có kiểu dữ liệu uint8.
        """
        if not isinstance(frame, np.ndarray):
            raise ValueError("Frame must be of type np.ndarray.")
        if frame.size == 0:
            raise ValueError("Frame cannot be empty.")
        if frame.ndim != 3:
            raise ValueError("Frame must have 3 dimensions.")

        if frame.shape[2] != 3:
            raise ValueError("Frame phai co 3 kenh mau.")
        if frame.dtype != np.uint8:
            raise ValueError("Frame phai co kieu du lieu la uin8.")

    def pre_process(self, frame):
        """Kiểm tra và trả bản sao ảnh BGR, không resize hoặc lật ảnh.

        Args:
            frame: Ảnh BGR dạng numpy.ndarray, uint8, có ba kênh màu.

        Returns:
            Bản sao độc lập, giữ nguyên kích thước và nội dung ảnh đầu vào.

        Raises:
            ValueError: Nếu frame không hợp lệ.
        """
        self.validate_frame(frame)

        return frame.copy()

    def to_rgb(self, frame: np.ndarray) -> np.ndarray:
        """Chuyển ảnh BGR sang RGB mà không sửa ảnh đầu vào.

        Args:
            frame: Ảnh BGR dạng numpy.ndarray, uint8, có ba kênh màu.

        Returns:
            Ảnh RGB cùng kích thước và kiểu dữ liệu với frame đầu vào.

        Raises:
            ValueError: Nếu frame không hợp lệ.
        """
        self.validate_frame(frame)
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
