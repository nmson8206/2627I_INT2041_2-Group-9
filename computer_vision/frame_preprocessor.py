"""Kiểm tra frame, tạo bản sao cho FramePacket và chuẩn bị ảnh RGB cho MediaPipe."""

import cv2
import numpy as np


class FramePreprocessor:
    """Cung cấp các thao tác tiền xử lý không sửa trực tiếp ảnh đầu vào."""

    def __init__(self, max_side: int | None = 640) -> None:
        """Khởi tạo bộ tiền xử lý.

        Args:
            max_side: Cạnh dài tối đa (pixel) của ảnh đưa vào MediaPipe. Ảnh lớn
                hơn được thu nhỏ giữ nguyên tỉ lệ; ảnh nhỏ hơn giữ nguyên kích
                thước. ``0`` hoặc ``None`` để tắt thu nhỏ.

        Raises:
            ValueError: Nếu max_side là số âm.
        """
        if max_side is not None and max_side < 0:
            raise ValueError("max_side must be >= 0 or None.")
        self.max_side = max_side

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
            raise ValueError("Frame phai co kieu du lieu la uint8.")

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

    def _resize_long_side(self, frame: np.ndarray, max_side: int | None) -> np.ndarray:
        """Thu nhỏ ảnh để cạnh dài không vượt quá max_side, giữ nguyên tỉ lệ.

        Args:
            frame: Ảnh BGR dạng numpy.ndarray, uint8, có ba kênh màu.
            max_side: Giới hạn cạnh dài; ``0`` hoặc ``None`` để tắt thu nhỏ.

        Returns:
            Ảnh đã thu nhỏ, hoặc chính frame khi không cần thu nhỏ.
        """
        if not max_side:
            return frame

        height, width = frame.shape[:2]
        longest = max(height, width)

        if longest <= max_side:
            return frame

        scale = max_side / longest
        new_size = (
            max(1, int(round(width * scale))),
            max(1, int(round(height * scale))),
        )

        return cv2.resize(frame, new_size, interpolation=cv2.INTER_AREA)

    def prepare_for_pose(
        self, frame: np.ndarray, max_side: int | None = None
    ) -> np.ndarray:
        """Chuẩn bị ảnh BGR cho MediaPipe: thu nhỏ (nếu cần) rồi đổi sang RGB.

        Chỉ dùng cho nhánh inference. ``FramePacket.frame`` vẫn phải là ảnh gốc
        đủ kích thước, nên hàm này không thay thế ``pre_process``.

        Args:
            frame: Ảnh BGR dạng numpy.ndarray, uint8, có ba kênh màu.
            max_side: Ghi đè ``self.max_side`` cho riêng lần gọi này (``0`` = tắt).

        Returns:
            Ảnh RGB, giữ nguyên tỉ lệ, cạnh dài không vượt quá giới hạn.

        Raises:
            ValueError: Nếu frame không hợp lệ.
        """
        self.validate_frame(frame)
        limit = self.max_side if max_side is None else max_side
        frame = self._resize_long_side(frame, limit)
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
