"""Tạo feature cho các mô hình tư thế.

Có hai loại feature:
- Feature hình học từ mặt và vai (build_geometric_features): dùng cho webcam
  laptop, nơi camera thường chỉ thấy từ vai trở lên. Xem GEOMETRIC_FEATURE_NAMES.
- Feature HOG từ ảnh khung xương (phần bên dưới): dùng cho tập SPD-YOLO.

Tập SPD-YOLO (data/detect_dataset_blk) gồm ảnh khung xương MediaPipe Pose
(33 điểm) vẽ trên nền đen: đường nối màu xám sáng, khớp là chấm đỏ viền trắng.
Lúc chạy thật, ta vẽ landmarks MediaPipe của khung hình webcam theo cùng kiểu
(render_skeleton) rồi đi qua đúng một hàm tiền xử lý (skeleton_to_features),
nên feature lúc train và lúc chạy luôn cùng thứ tự và cùng kích thước.

Quy trình tạo feature:
1. Chuyển ảnh sang ảnh xám, lấy hộp bao các pixel khác nền đen.
2. Nới hộp bao thêm MARGIN, đệm thành hình vuông (giữ nguyên tỉ lệ để
   không làm méo góc nghiêng), resize về IMAGE_SIZE x IMAGE_SIZE.
3. Tính HOG (cv2.HOGDescriptor) -> vector độ dài FEATURE_DIM.
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

import cv2
import numpy as np

# Kích thước ảnh gốc của dataset (1440x1080, tỉ lệ 4:3)
CANVAS_SIZE: Tuple[int, int] = (1440, 1080)

IMAGE_SIZE = 128
MARGIN = 0.08
FOREGROUND_THRESHOLD = 20

# Màu và nét vẽ (BGR) đo từ ảnh dataset ở độ phân giải 1440x1080
LINE_COLOR = (224, 224, 224)
LINE_THICKNESS = 2
POINT_COLOR = (0, 0, 255)
POINT_RADIUS = 4
POINT_BORDER_COLOR = (255, 255, 255)
VISIBILITY_THRESHOLD = 0.5

# Hai vai (11, 12) phải thấy rõ thì mới dự đoán
REQUIRED_LANDMARKS = (11, 12)

# Giống mediapipe.solutions.pose.POSE_CONNECTIONS, viết sẵn để không phụ thuộc
# vào mediapipe khi chỉ cần train / đánh giá.
POSE_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 7), (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10), (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
    (17, 19), (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    (11, 23), (12, 24), (23, 24), (23, 25), (24, 26), (25, 27), (26, 28),
    (27, 29), (28, 30), (29, 31), (30, 32), (27, 31), (28, 32),
)

_HOG = cv2.HOGDescriptor(
    (IMAGE_SIZE, IMAGE_SIZE),  # winSize
    (16, 16),                  # blockSize
    (8, 8),                    # blockStride
    (8, 8),                    # cellSize
    9,                         # nbins
)
FEATURE_DIM = int(_HOG.getDescriptorSize())


def render_skeleton(
    landmarks: Sequence,
    canvas_size: Tuple[int, int] = CANVAS_SIZE,
) -> np.ndarray:
    """Vẽ 33 landmarks MediaPipe Pose thành ảnh khung xương cùng kiểu dataset.

    Args:
        landmarks: Danh sách 33 điểm, mỗi điểm có thuộc tính x, y (chuẩn hóa
            0.0 - 1.0) và visibility, ví dụ results.pose_landmarks.landmark.
        canvas_size: (rộng, cao) của ảnh vẽ ra.

    Returns:
        Ảnh BGR nền đen. Điểm có visibility < VISIBILITY_THRESHOLD bị bỏ qua,
        giống cách mediapipe.solutions.drawing_utils vẽ dataset.
    """
    width, height = canvas_size
    canvas = np.zeros((height, width, 3), dtype=np.uint8)

    points = {}
    for idx, lm in enumerate(landmarks):
        if getattr(lm, "visibility", 1.0) < VISIBILITY_THRESHOLD:
            continue
        if not (0.0 <= lm.x <= 1.0 and 0.0 <= lm.y <= 1.0):
            continue
        points[idx] = (int(round(lm.x * width)), int(round(lm.y * height)))

    for start, end in POSE_CONNECTIONS:
        if start in points and end in points:
            cv2.line(canvas, points[start], points[end], LINE_COLOR, LINE_THICKNESS, cv2.LINE_AA)

    for point in points.values():
        cv2.circle(canvas, point, POINT_RADIUS + 1, POINT_BORDER_COLOR, -1, cv2.LINE_AA)
        cv2.circle(canvas, point, POINT_RADIUS, POINT_COLOR, -1, cv2.LINE_AA)

    return canvas


def crop_skeleton(image: np.ndarray) -> Optional[np.ndarray]:
    """Cắt vùng khung xương, đệm vuông và resize về IMAGE_SIZE (ảnh xám).

    Trả về None nếu ảnh không có khung xương (toàn nền đen).
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    ys, xs = np.nonzero(gray > FOREGROUND_THRESHOLD)
    if len(xs) == 0:
        return None

    x0, x1 = xs.min(), xs.max() + 1
    y0, y1 = ys.min(), ys.max() + 1
    side = int(max(x1 - x0, y1 - y0) * (1.0 + 2 * MARGIN))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    square = np.zeros((side, side), dtype=np.uint8)
    src_x0, src_y0 = cx - side // 2, cy - side // 2
    sx0, sy0 = max(src_x0, 0), max(src_y0, 0)
    sx1, sy1 = min(src_x0 + side, gray.shape[1]), min(src_y0 + side, gray.shape[0])
    square[sy0 - src_y0 : sy1 - src_y0, sx0 - src_x0 : sx1 - src_x0] = gray[sy0:sy1, sx0:sx1]

    return cv2.resize(square, (IMAGE_SIZE, IMAGE_SIZE), interpolation=cv2.INTER_AREA)


def skeleton_to_features(image: np.ndarray) -> Optional[np.ndarray]:
    """Ảnh khung xương (BGR hoặc xám) -> vector HOG float32 độ dài FEATURE_DIM.

    Trả về None nếu không tìm thấy khung xương.
    """
    crop = crop_skeleton(image)
    if crop is None:
        return None
    return _HOG.compute(crop).reshape(-1).astype(np.float32)


def build_features_from_landmarks(
    landmarks: Sequence,
    frame_size: Optional[Tuple[int, int]] = None,
) -> Optional[np.ndarray]:
    """Landmarks MediaPipe -> vector HOG, dùng với mô hình HOG + SVM.

    Args:
        landmarks: 33 điểm MediaPipe Pose (tọa độ chuẩn hóa theo khung hình).
        frame_size: (rộng, cao) của khung hình gốc. Cần truyền để vẽ đúng tỉ lệ,
            vì webcam thường là 16:9 còn dataset là 4:3; nếu vẽ thẳng lên canvas
            4:3 thì khung xương bị bóp ngang và các góc nghiêng bị sai.

    Returns:
        None nếu thiếu landmarks hoặc không thấy cả hai vai (ảnh dataset luôn
        có vai, thiếu vai thì mô hình đoán không có ý nghĩa).
    """
    if landmarks is None or len(landmarks) <= max(REQUIRED_LANDMARKS):
        return None
    for idx in REQUIRED_LANDMARKS:
        lm = landmarks[idx]
        if getattr(lm, "visibility", 1.0) < VISIBILITY_THRESHOLD or not (
            0.0 <= lm.x <= 1.0 and 0.0 <= lm.y <= 1.0
        ):
            return None

    canvas_size = CANVAS_SIZE
    if frame_size is not None:
        frame_w, frame_h = frame_size
        canvas_h = CANVAS_SIZE[1]
        canvas_size = (int(round(canvas_h * frame_w / frame_h)), canvas_h)
    return skeleton_to_features(render_skeleton(landmarks, canvas_size))


# =======================================================================
# Feature hình học từ mặt và vai (webcam laptop)
# =======================================================================

NOSE, LEFT_EYE, RIGHT_EYE = 0, 2, 5
MOUTH_LEFT, MOUTH_RIGHT = 9, 10
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
GEOMETRIC_REQUIRED = (NOSE, LEFT_EYE, RIGHT_EYE, MOUTH_LEFT, MOUTH_RIGHT,
                      LEFT_SHOULDER, RIGHT_SHOULDER)

# Thứ tự cố định, lúc train và lúc chạy phải giống nhau.
# Khoảng cách chia cho độ rộng vai (sw) để không phụ thuộc người ngồi xa hay gần.
GEOMETRIC_FEATURE_NAMES = (
    "shoulder_tilt_deg",    # |góc nghiêng đường nối hai vai|
    "eye_tilt_deg",         # |góc nghiêng đường nối hai mắt| (nghiêng đầu)
    "neck_lateral_deg",     # |góc lệch của đoạn giữa vai -> giữa mắt so với phương thẳng đứng|
    "nose_height",          # (y giữa vai - y mũi) / sw: giảm khi cúi đầu, gù lưng
    "eye_height",           # (y giữa vai - y giữa mắt) / sw
    "mouth_height",         # (y giữa vai - y giữa miệng) / sw
    "head_offset_x",        # |x mũi - x giữa vai| / sw: đầu lệch sang bên
    "face_scale",           # khoảng cách hai mắt / sw: tăng khi đưa đầu về trước
    "head_depth",           # (z mũi - z trung bình hai vai) quy về đơn vị sw
    "shoulder_width_ratio", # sw / chiều rộng khung hình: ngồi gần hay xa camera
)
GEOMETRIC_FEATURE_DIM = len(GEOMETRIC_FEATURE_NAMES)


def landmarks_to_array(landmarks: Sequence) -> np.ndarray:
    """Danh sách landmarks MediaPipe -> mảng (33, 4) gồm x, y, z, visibility."""
    return np.array(
        [[lm.x, lm.y, lm.z, getattr(lm, "visibility", 1.0)] for lm in landmarks],
        dtype=np.float32,
    )


def _angle_deg(dx: float, dy: float) -> float:
    """Góc của vector (dx, dy) so với phương ngang, quy về [0, 90]."""
    angle = abs(np.degrees(np.arctan2(dy, dx)))
    return float(min(angle, 180.0 - angle))


def build_geometric_features(
    landmarks: Sequence | np.ndarray,
    frame_size: Tuple[int, int],
) -> Optional[np.ndarray]:
    """Landmarks MediaPipe -> vector feature hình học theo GEOMETRIC_FEATURE_NAMES.

    Args:
        landmarks: 33 điểm MediaPipe Pose, hoặc mảng (33, 4) từ landmarks_to_array.
        frame_size: (rộng, cao) của khung hình, để tính góc đúng tỉ lệ.

    Returns:
        None nếu thiếu mũi, mắt, miệng hoặc một trong hai vai.
    """
    if landmarks is None:
        return None
    arr = landmarks if isinstance(landmarks, np.ndarray) else landmarks_to_array(landmarks)
    if arr.shape[0] <= max(GEOMETRIC_REQUIRED):
        return None
    for idx in GEOMETRIC_REQUIRED:
        x, y, _, vis = arr[idx]
        if vis < VISIBILITY_THRESHOLD or not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            return None

    width, height = frame_size
    px = arr[:, 0] * width
    py = arr[:, 1] * height
    pz = arr[:, 2] * width  # z của MediaPipe cùng thang đo với x

    def point(idx: int) -> np.ndarray:
        return np.array([px[idx], py[idx]])

    l_sh, r_sh = point(LEFT_SHOULDER), point(RIGHT_SHOULDER)
    l_eye, r_eye = point(LEFT_EYE), point(RIGHT_EYE)
    nose = point(NOSE)
    mid_sh = (l_sh + r_sh) / 2
    mid_eye = (l_eye + r_eye) / 2
    mid_mouth = (point(MOUTH_LEFT) + point(MOUTH_RIGHT)) / 2

    sw = float(np.linalg.norm(l_sh - r_sh))
    if sw < 1e-3:
        return None

    neck = mid_eye - mid_sh
    features = [
        _angle_deg(*(l_sh - r_sh)),
        _angle_deg(*(l_eye - r_eye)),
        float(abs(np.degrees(np.arctan2(neck[0], -neck[1])))),
        (mid_sh[1] - nose[1]) / sw,
        (mid_sh[1] - mid_eye[1]) / sw,
        (mid_sh[1] - mid_mouth[1]) / sw,
        abs(nose[0] - mid_sh[0]) / sw,
        float(np.linalg.norm(l_eye - r_eye)) / sw,
        (pz[NOSE] - (pz[LEFT_SHOULDER] + pz[RIGHT_SHOULDER]) / 2) / sw,
        sw / width,
    ]
    return np.asarray(features, dtype=np.float32)
