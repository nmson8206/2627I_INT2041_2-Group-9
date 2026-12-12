"""Ước lượng hiện diện từ kết quả CV sẵn có, độc lập nhãn tư thế của AI."""

from math import isfinite

import numpy as np

from backend.contracts import FramePacket, PresenceState


def classify_presence(packet: FramePacket) -> PresenceState:
    frame = packet.frame
    if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
            or frame.ndim != 3 or frame.shape[2] != 3 or not frame.size):
        return PresenceState.UNKNOWN
    # Lấy mẫu nhỏ để tránh coi ảnh quá tối/đồng màu là bằng chứng rời chỗ.
    # Đây chỉ là kiểm tra chất lượng ảnh, không phát hiện được mọi kiểu che camera.
    sample = frame[::max(1, frame.shape[0] // 32), ::max(1, frame.shape[1] // 32)]
    brightness = sample.mean(axis=2)
    if brightness.mean() < 15 or brightness.std() < 2:
        return PresenceState.UNKNOWN
    pose = packet.landmarks
    if pose is None:
        return PresenceState.ABSENT

    def visible(point):
        return (point is not None
                and all(isfinite(value) for value in (point.x, point.y, point.visibility))
                and 0 <= point.x <= 1 and 0 <= point.y <= 1
                and 0.5 <= point.visibility <= 1)

    shoulders = visible(pose.left_shoulder) and visible(pose.right_shoulder)
    head_points = sum(visible(point) for point in (
        pose.left_eye, pose.right_eye, pose.left_ear, pose.right_ear
    ))
    if shoulders or head_points >= 2:
        return PresenceState.PRESENT
    # Có pose nhưng thiếu điểm đáng tin: không tự kết luận người đã rời ghế.
    return PresenceState.UNKNOWN
