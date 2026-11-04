import unittest
from unittest.mock import patch

import numpy as np

from AI_ML.baseline_model import TrainedModel, predict
from AI_ML.feature_builder import GEOMETRIC_FEATURE_DIM, build_geometric_features
from AI_ML.model_service import ModelService
from backend.contracts import FramePacket, Landmark, PoseLandmarks, PostureLabel


class FakePipeline:
    """Luôn trả một xác suất BAD cố định, không cần file model thật."""

    def __init__(self, prob_bad):
        self.classes_ = [0, 1]
        self.prob_bad = prob_bad

    def predict_proba(self, X):
        return np.array([[1.0 - self.prob_bad, self.prob_bad]] * len(X))


def fake_model(prob_bad=0.9, feature_type="geometric"):
    return TrainedModel(
        pipeline=FakePipeline(prob_bad),
        feature_dim=GEOMETRIC_FEATURE_DIM,
        feature_type=feature_type,
    )


def make_pose(**overrides):
    points = {
        "left_eye": Landmark(0.54, 0.26, 0.99),
        "right_eye": Landmark(0.46, 0.26, 0.99),
        "left_shoulder": Landmark(0.70, 0.60, 0.99),
        "right_shoulder": Landmark(0.30, 0.62, 0.99),
    }
    points.update(overrides)
    return PoseLandmarks(**points)


def make_packet(pose, timestamp=0.0, frame_id=7):
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    return FramePacket(frame_id, timestamp, frame, pose)


class ModelServiceTests(unittest.TestCase):
    def make_service(self, prob_bad=0.9):
        patcher = patch("AI_ML.model_service.load_model", return_value=fake_model(prob_bad))
        self.load_model = patcher.start()
        self.addCleanup(patcher.stop)
        return ModelService()

    def warmed_up_result(self, service, pose=None):
        # TemporalSmoother cần 3 khung hợp lệ mới trả nhãn.
        pose = pose or make_pose()
        result = None
        for i in range(3):
            result = service.analyze(make_packet(pose, timestamp=i * 0.1))
        return result

    def assert_unknown(self, result):
        self.assertEqual(result.label, PostureLabel.UNKNOWN)
        self.assertEqual(result.confidence, 0.0)
        self.assertIsNone(result.neck_angle)
        self.assertIsNone(result.back_angle)

    def test_no_person(self):
        result = self.make_service().analyze(make_packet(None, timestamp=5.0, frame_id=9))
        self.assert_unknown(result)
        self.assertEqual(result.timestamp, 5.0)
        self.assertEqual(result.frame_id, 9)

    def test_missing_required_landmark(self):
        for name in ("left_eye", "right_eye", "left_shoulder", "right_shoulder"):
            service = self.make_service()
            self.assert_unknown(service.analyze(make_packet(make_pose(**{name: None}))))

    def test_unknown_until_enough_frames(self):
        service = self.make_service()
        for i in range(2):
            self.assert_unknown(service.analyze(make_packet(make_pose(), timestamp=i * 0.1)))
        self.assertEqual(service.analyze(make_packet(make_pose(), timestamp=0.2)).label, PostureLabel.BAD)

    def test_bad_result(self):
        result = self.warmed_up_result(self.make_service(prob_bad=0.9))
        self.assertEqual(result.label, PostureLabel.BAD)
        self.assertAlmostEqual(result.confidence, 0.9)
        self.assertIsInstance(result.neck_angle, float)
        self.assertIsNone(result.back_angle)

    def test_good_result(self):
        result = self.warmed_up_result(self.make_service(prob_bad=0.1))
        self.assertEqual(result.label, PostureLabel.GOOD)
        self.assertAlmostEqual(result.confidence, 0.9)

    def test_low_confidence_is_unknown(self):
        result = self.warmed_up_result(self.make_service(prob_bad=0.5))
        self.assertEqual(result.label, PostureLabel.UNKNOWN)
        self.assertLess(result.confidence, 0.55)

    def test_back_angle_when_hips_visible(self):
        pose = make_pose(
            left_shoulder=Landmark(0.70, 0.40, 0.99),
            right_shoulder=Landmark(0.30, 0.40, 0.99),
            left_hip=Landmark(0.70, 0.80, 0.99),
            right_hip=Landmark(0.30, 0.80, 0.99),
        )
        result = self.warmed_up_result(self.make_service(), pose)
        self.assertAlmostEqual(result.back_angle, 0.0, places=4)

    def test_old_samples_leave_the_window(self):
        service = self.make_service()
        self.warmed_up_result(service)
        self.assert_unknown(service.analyze(make_packet(make_pose(), timestamp=100.0)))

    def test_person_leaving_returns_unknown_immediately(self):
        service = self.make_service()
        self.warmed_up_result(service)
        self.assert_unknown(service.analyze(make_packet(None, timestamp=0.3)))

    def test_missing_model_file_does_not_crash(self):
        service = ModelService("models/khong_ton_tai.joblib")
        with self.assertLogs("AI_ML.model_service", level="WARNING"):
            self.assert_unknown(service.analyze(make_packet(make_pose())))

    def test_wrong_model_type_is_rejected(self):
        with patch("AI_ML.model_service.load_model", return_value=fake_model(feature_type="hog")):
            with self.assertLogs("AI_ML.model_service", level="WARNING"):
                self.assert_unknown(ModelService().analyze(make_packet(make_pose())))

    def test_model_loaded_once(self):
        service = self.make_service()
        self.warmed_up_result(service)
        self.assertEqual(self.load_model.call_count, 1)

    def test_load_failure_not_retried_every_frame(self):
        with patch("AI_ML.model_service.load_model", side_effect=OSError("mất file")) as load:
            service = ModelService()
            with self.assertLogs("AI_ML.model_service", level="WARNING"):
                for i in range(3):
                    service.analyze(make_packet(make_pose(), timestamp=float(i)))
        self.assertEqual(load.call_count, 1)

    def test_close_clears_history_and_reloads_model(self):
        service = self.make_service()
        self.warmed_up_result(service)
        service.close()
        self.assert_unknown(service.analyze(make_packet(make_pose(), timestamp=0.3)))
        self.assertEqual(self.load_model.call_count, 2)

    def test_features_match_training_format(self):
        # Feature lúc chạy phải giống hệt lúc train (mảng 33 điểm từ webcam_collector).
        pose = make_pose()
        full = np.zeros((33, 4), dtype=np.float32)
        for name, idx in {"left_eye": 2, "right_eye": 5, "left_shoulder": 11, "right_shoulder": 12}.items():
            point = getattr(pose, name)
            full[idx] = (point.x, point.y, 0.0, point.visibility)
        expected = build_geometric_features(full, (640, 480))

        service = self.make_service()
        with patch("AI_ML.model_service.predict", wraps=predict) as spy:
            service.analyze(make_packet(pose))
        np.testing.assert_array_equal(spy.call_args.args[1], expected)


if __name__ == "__main__":
    unittest.main()
