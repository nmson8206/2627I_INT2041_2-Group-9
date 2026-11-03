from backend.contracts import Landmark, PoseLandmarks

class PoseLandmarkExtractor:
    """MediaPipe solutions Pose; requires mediapipe with mp.solutions.pose."""
    def __init__(self, min_detection_confidence=0.5, min_tracking_confidence=0.5):
        import mediapipe as mp
        if not hasattr(mp, "solutions"):
            raise RuntimeError("Installed MediaPipe lacks solutions API; install compatible version (e.g. 0.10.21)")
        self._pose = mp.solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def extract(self, rgb_frame):
        result = self._pose.process(rgb_frame)
        if result.pose_landmarks is None:
            return None, None
        raw = tuple(Landmark(float(p.x), float(p.y), float(p.visibility)) for p in result.pose_landmarks.landmark)
        def point(index):
            p = raw[index]
            return p if p.visibility >= 0.5 and 0 <= p.x <= 1 and 0 <= p.y <= 1 else None
        named = PoseLandmarks(
            left_eye=point(2), right_eye=point(5),
            left_ear=point(7), right_ear=point(8),
            left_shoulder=point(11), right_shoulder=point(12),
            left_hip=point(23), right_hip=point(24),
        )
        return named, raw

    def close(self):
        self._pose.close()
