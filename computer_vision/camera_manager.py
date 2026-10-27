"""Quản lý vòng đời webcam; không xử lý ảnh hoặc cập nhật giao diện."""

from __future__ import annotations

import cv2
import numpy as np


class CameraManager:
    """Đọc frame BGR từ một camera do backend sở hữu.

    Gọi các phương thức trên cùng một luồng (thường là monitor worker).
    Constructor không mở thiết bị; backend phải gọi ``open()`` trước ``read()``.
    """

    def __init__(self, camera_index: int = 0) -> None:
        self.camera_index = camera_index
        self._capture: cv2.VideoCapture | None = None

    def open(self) -> bool:
        """Mở camera; gọi lại khi camera đã mở không tạo thêm thiết bị."""
        try:
            if self._capture is not None and self._capture.isOpened():
                return True
            self.release()
            self._capture = cv2.VideoCapture(self.camera_index)
            if self._capture.isOpened():
                return True
        except cv2.error:
            pass
        self.release()
        return False

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Trả frame BGR gốc; khi chưa mở hoặc đọc lỗi trả ``(False, None)``."""
        if self._capture is None:
            return False, None
        try:
            if not self._capture.isOpened():
                return False, None
            success, frame = self._capture.read()
        except cv2.error:
            return False, None
        if not success or frame is None or frame.size == 0:
            return False, None
        return True, frame

    def release(self) -> None:
        """Đóng camera an toàn, kể cả khi chưa mở hoặc đã đóng trước đó."""
        capture, self._capture = self._capture, None
        if capture is not None:
            try:
                capture.release()
            except cv2.error:
                # Không giữ handle lỗi và không làm gián đoạn quá trình shutdown.
                pass
