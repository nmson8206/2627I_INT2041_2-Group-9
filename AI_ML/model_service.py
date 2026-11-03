"""V0 rule-based baseline; NOT a trained machine learning model."""
import math
from backend.contracts import PostureLabel, PostureResult

class RuleBasedPostureClassifier:
    def __init__(self, shoulder_threshold_deg=12.0, eye_threshold_deg=15.0):
        self.shoulder_threshold_deg = shoulder_threshold_deg
        self.eye_threshold_deg = eye_threshold_deg

    def analyze(self, packet):
        pose = packet.landmarks
        def unknown():
            return PostureResult(packet.frame_id, packet.timestamp, PostureLabel.UNKNOWN, 0.0)
        if pose is None:
            return unknown()
        points = (pose.left_eye, pose.right_eye, pose.left_shoulder, pose.right_shoulder)
        if any(p is None for p in points):
            return unknown()
        left_eye, right_eye, left_sh, right_sh = points
        height, width = packet.frame.shape[:2]
        def tilt(a, b):
            dx = (b.x - a.x) * width
            dy = (b.y - a.y) * height
            if abs(dx) < 1e-6:
                return None
            return math.degrees(math.atan2(abs(dy), abs(dx)))
        shoulder = tilt(left_sh, right_sh)
        eye = tilt(left_eye, right_eye)
        if shoulder is None or eye is None:
            return unknown()
        bad = shoulder > self.shoulder_threshold_deg or eye > self.eye_threshold_deg
        # Baseline confidence is a heuristic, not calibrated probability.
        confidence = min(p.visibility for p in points)
        return PostureResult(packet.frame_id, packet.timestamp,
                             PostureLabel.BAD if bad else PostureLabel.GOOD,
                             float(confidence))

ModelService = RuleBasedPostureClassifier  # V0 compatibility alias; replace when trained model is available
