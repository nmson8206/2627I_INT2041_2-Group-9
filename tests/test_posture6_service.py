import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

from AI_ML.posture_features import FEATURE_NAMES
from AI_ML.posture6_service import (
    CALIBRATION_MESSAGE,
    CALIBRATION_SAMPLES,
    POSTURE_MESSAGES,
    Posture6Classifier,
)
from backend.contracts import FramePacket, Landmark, PoseLandmarks, PostureLabel, PostureResult


class FakePipeline:
    """Luôn trả xác suất cao cho một tư thế; ghi lại feature nhận được."""

    classes_ = np.array(["FORWARD_HEAD", "GOOD", "HEAD_TILT", "LEAN_BACK", "LEAN_SIDE",
                         "SHOULDER_LEAN", "SLOUCH"])

    def __init__(self, posture="HEAD_TILT", prob=0.9):
        self.posture, self.prob, self.seen = posture, prob, []

    def predict_proba(self, X):
        self.seen.append(np.array(X[0]))
        rest = (1.0 - self.prob) / (len(self.classes_) - 1)
        return np.array([[self.prob if c == self.posture else rest for c in self.classes_]])


class FakeFallback:
    def __init__(self, label=PostureLabel.GOOD):
        self.label = label
        self.closed = False

    def analyze(self, packet):
        return PostureResult(packet.frame_id, packet.timestamp, self.label, 0.8)

    def close(self):
        self.closed = True


def make_pose(shoulder_half_width=0.20, shoulder_y=0.60, ears=True):
    ear = (dict(left_ear=Landmark(0.58, 0.30, 0.99), right_ear=Landmark(0.42, 0.30, 0.99))
           if ears else {})
    return PoseLandmarks(
        left_eye=Landmark(0.54, 0.26, 0.99), right_eye=Landmark(0.46, 0.26, 0.99),
        left_shoulder=Landmark(0.5 + shoulder_half_width, shoulder_y, 0.99),
        right_shoulder=Landmark(0.5 - shoulder_half_width, shoulder_y, 0.99),
        **ear,
    )


def make_raw(nose_x=0.50, mouth_y=0.40):
    """33 điểm như CV gửi trong raw_landmarks; chỉ mũi (0) và miệng (9, 10) dùng tới."""
    raw = [Landmark(0.0, 0.0, 0.0)] * 33
    raw[0] = Landmark(nose_x, 0.33, 0.99)
    raw[9] = Landmark(0.52, mouth_y, 0.99)
    raw[10] = Landmark(0.48, mouth_y, 0.99)
    return tuple(raw)


def packet(i, pose=None, raw=None):
    return FramePacket(i, i * 0.1, np.zeros((480, 640, 3), np.uint8), pose or make_pose(),
                       raw_landmarks=raw)


class Posture6ClassifierTests(unittest.TestCase):
    def make(self, pipeline, fallback=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "posture6.joblib"
        joblib.dump({"pipeline": pipeline, "feature_names": list(FEATURE_NAMES)}, path)
        return Posture6Classifier(path, fallback=fallback or FakeFallback())

    def run_frames(self, service, n, start=0, pose=None, raw=None):
        return [service.analyze(packet(start + i, pose, raw)) for i in range(n)]

    def test_missing_model_uses_fallback(self):
        service = Posture6Classifier("khong_co.joblib", fallback=FakeFallback(PostureLabel.BAD))
        result = service.analyze(packet(0))
        self.assertEqual(result.label, PostureLabel.BAD)
        self.assertIsNone(result.posture_type)

    def test_calibration_then_detailed_bad_posture(self):
        service = self.make(FakePipeline("HEAD_TILT"))
        calib = self.run_frames(service, CALIBRATION_SAMPLES - 1)
        self.assertTrue(all(r.message == CALIBRATION_MESSAGE for r in calib))
        self.assertFalse(service.calibrated)
        results = self.run_frames(service, 5, start=CALIBRATION_SAMPLES - 1)
        self.assertTrue(service.calibrated)
        last = results[-1]
        self.assertEqual(last.label, PostureLabel.BAD)
        self.assertEqual(last.posture_type, "HEAD_TILT")
        self.assertEqual(last.message, POSTURE_MESSAGES["HEAD_TILT"])

    def test_good_posture_maps_to_good(self):
        service = self.make(FakePipeline("GOOD"))
        last = self.run_frames(service, CALIBRATION_SAMPLES + 5)[-1]
        self.assertEqual(last.label, PostureLabel.GOOD)
        self.assertEqual(last.posture_type, "GOOD")

    def test_low_confidence_is_unknown(self):
        # GOOD 0.5, các tư thế xấu cộng lại 0.5: không bên nào đủ 0.6
        service = self.make(FakePipeline("GOOD", prob=0.5))
        last = self.run_frames(service, CALIBRATION_SAMPLES + 5)[-1]
        self.assertEqual(last.label, PostureLabel.UNKNOWN)

    def test_bad_probability_split_over_postures_is_still_bad(self):
        # HEAD_TILT chỉ 0.4 nhưng GOOD chỉ 0.1: tổng tư thế xấu 0.9 -> BAD, chi tiết HEAD_TILT
        service = self.make(FakePipeline("HEAD_TILT", prob=0.4))
        last = self.run_frames(service, CALIBRATION_SAMPLES + 5)[-1]
        self.assertEqual(last.label, PostureLabel.BAD)
        self.assertEqual(last.posture_type, "HEAD_TILT")
        self.assertAlmostEqual(last.confidence, 0.9, places=5)

    def test_calibration_waits_for_good_frames(self):
        service = self.make(FakePipeline("GOOD"), fallback=FakeFallback(PostureLabel.BAD))
        self.run_frames(service, CALIBRATION_SAMPLES * 2)
        self.assertFalse(service.calibrated)

    def test_relative_shoulder_width_feature(self):
        service = self.make(FakePipeline("LEAN_BACK"))
        self.run_frames(service, CALIBRATION_SAMPLES, pose=make_pose(0.20))
        self.run_frames(service, 1, start=100, pose=make_pose(0.14))
        # model đã nạp lại từ file nên đọc từ service
        self.assertAlmostEqual(service._model.seen[-1][5], 0.14 / 0.20, places=3)

    def test_shoulder_drop_feature_for_slouch(self):
        service = self.make(FakePipeline("SLOUCH"))
        self.run_frames(service, CALIBRATION_SAMPLES, pose=make_pose(shoulder_y=0.60))
        results = self.run_frames(service, 5, start=100, pose=make_pose(shoulder_y=0.68))
        x = service._model.seen[-1]
        # vai tụt 0.08 * 480 px, độ rộng vai mốc 0.40 * 640 px
        self.assertAlmostEqual(x[FEATURE_NAMES.index("rel_shoulder_drop")], 0.08 * 480 / (0.40 * 640), places=3)
        self.assertEqual(results[-1].posture_type, "SLOUCH")
        self.assertIn("gù", results[-1].message)

    def test_side_shift_head_offset_and_mouth_features(self):
        service = self.make(FakePipeline("LEAN_SIDE"))
        self.run_frames(service, CALIBRATION_SAMPLES, raw=make_raw())
        # cả người dịch sang phải 0.05, mũi lệch khỏi giữa vai, miệng sát vai
        pose = PoseLandmarks(
            left_eye=Landmark(0.59, 0.26, 0.99), right_eye=Landmark(0.51, 0.26, 0.99),
            left_ear=Landmark(0.63, 0.30, 0.99), right_ear=Landmark(0.47, 0.30, 0.99),
            left_shoulder=Landmark(0.75, 0.60, 0.99), right_shoulder=Landmark(0.35, 0.60, 0.99))
        results = self.run_frames(service, 5, start=100, pose=pose, raw=make_raw(nose_x=0.65, mouth_y=0.58))
        x = service._model.seen[-1]
        sw = 0.40 * 640
        self.assertAlmostEqual(x[FEATURE_NAMES.index("rel_shoulder_shift")], 0.05 * 640 / sw, places=3)
        self.assertAlmostEqual(x[FEATURE_NAMES.index("head_offset")], 0.10 * 640 / sw, places=3)
        self.assertAlmostEqual(x[FEATURE_NAMES.index("mouth_shoulder_height")], 0.02 * 480 / sw, places=3)
        self.assertEqual(results[-1].posture_type, "LEAN_SIDE")

    def test_without_raw_landmarks_face_features_use_calibration(self):
        service = self.make(FakePipeline("GOOD"))
        self.run_frames(service, CALIBRATION_SAMPLES, raw=make_raw(mouth_y=0.42))
        self.run_frames(service, 3, start=100)   # CV không gửi raw_landmarks
        x = service._model.seen[-1]
        self.assertAlmostEqual(x[FEATURE_NAMES.index("mouth_shoulder_height")], 0.18 * 480 / (0.40 * 640), places=3)
        self.assertAlmostEqual(x[FEATURE_NAMES.index("head_offset")], 0.0, places=3)

    def test_missing_ears_still_works(self):
        service = self.make(FakePipeline("GOOD"))
        last = self.run_frames(service, CALIBRATION_SAMPLES + 5, pose=make_pose(ears=False))[-1]
        self.assertEqual(last.label, PostureLabel.GOOD)
        self.assertTrue(np.all(np.isfinite(service._model.seen[-1])))

    def test_old_six_feature_model_falls_back(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "old.joblib"
        joblib.dump({"pipeline": FakePipeline("GOOD"), "feature_names": ["f"] * 6}, path)
        service = Posture6Classifier(path, fallback=FakeFallback(PostureLabel.BAD))
        result = service.analyze(packet(0))
        self.assertEqual(result.label, PostureLabel.BAD)
        self.assertIsNone(result.posture_type)

    def test_missing_landmarks_is_unknown(self):
        service = self.make(FakePipeline())
        pose = PoseLandmarks(left_eye=Landmark(0.5, 0.3, 0.99))
        self.assertEqual(service.analyze(packet(0, pose)).label, PostureLabel.UNKNOWN)

    def test_recalibrate_and_close(self):
        fallback = FakeFallback()
        service = self.make(FakePipeline("GOOD"), fallback)
        self.run_frames(service, CALIBRATION_SAMPLES + 1)
        service.recalibrate()
        self.assertFalse(service.calibrated)
        service.close()
        self.assertTrue(fallback.closed)


if __name__ == "__main__":
    unittest.main()
