import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from AI_ML.evaluate_webcam import load_raw_sessions, rule_predict, run
from AI_ML.feature_builder import GEOMETRIC_FEATURE_DIM, GEOMETRIC_FEATURE_NAMES
# Định dạng cột CSV landmarks (giống AI_ML/webcam_collector.py, bỏ các cột person/lighting/posture)
HEADER = ["session_id", "label", "timestamp", "frame_w", "frame_h"] + [
    f"lm{i}_{c}" for i in range(33) for c in ("x", "y", "z", "v")
]


def make_row(session, label, ts, rng):
    # GOOD: đầu cao, mắt ngang. BAD: đầu thấp, nghiêng rõ.
    arr = np.zeros((33, 4), dtype=np.float32)
    arr[:, 3] = 0.99
    eye_y, tilt = (0.25, 0.0) if label == "GOOD" else (0.45, 0.06)
    noise = rng.normal(0, 0.004, size=2)
    arr[2, :2] = (0.55, eye_y + tilt + noise[0])
    arr[5, :2] = (0.45, eye_y + noise[1])
    arr[11, :2] = (0.70, 0.60)
    arr[12, :2] = (0.30, 0.60)
    return dict(zip(HEADER, [session, label, ts, 1280, 720, *arr.reshape(-1).tolist()]))


def write_csv(folder, name="son"):
    rng = np.random.default_rng(0)
    rows = []
    for session, label in enumerate(["GOOD", "BAD", "GOOD", "BAD"]):
        rows += [make_row(session, label, session * 100 + 0.2 * i, rng) for i in range(12)]
    path = Path(folder) / f"{name}.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


class RulePredictTests(unittest.TestCase):
    def test_tilt_over_threshold_is_bad(self):
        X = np.zeros((3, GEOMETRIC_FEATURE_DIM))
        X[1, GEOMETRIC_FEATURE_NAMES.index("shoulder_tilt_deg")] = 12.5
        X[2, GEOMETRIC_FEATURE_NAMES.index("eye_tilt_deg")] = 15.5
        self.assertEqual(rule_predict(X).tolist(), [0, 1, 1])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def test_load_raw_sessions_keeps_groups_and_labels(self):
        raw = load_raw_sessions([write_csv(self.folder)])
        self.assertEqual(raw.landmarks.shape, (48, 33, 4))
        self.assertEqual(sorted(set(raw.groups.tolist())), ["son:0", "son:1", "son:2", "son:3"])
        self.assertEqual(int(raw.y.sum()), 24)

    def test_run_writes_report_with_all_sections(self):
        result = run([write_csv(self.folder)], report_dir=self.folder / "out")
        self.assertEqual(result["n_pairs"], 4)
        self.assertEqual(set(result["cross_session"]), {"logistic_regression", "svm_rbf", "random_forest"})
        self.assertGreater(result["cross_session"]["logistic_regression"]["smoothed"]["f1_macro"], 0.9)
        # Luật chỉ thấy độ nghiêng; dữ liệu giả có BAD nghiêng rõ nên phải nhận được.
        self.assertGreater(result["rule_v0"]["bad_recall"], 0.9)
        self.assertEqual(len(result["framings"]), 4)
        saved = json.loads((self.folder / "out" / "geometric_posture_cv.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["n_samples"], 48)
        self.assertTrue((self.folder / "out" / "geometric_posture_cv.txt").is_file())

    def test_framing_stays_stable_for_scale_invariant_features(self):
        result = run([write_csv(self.folder)], report_dir=self.folder / "out")
        recalls = {m["good_recall"] for m in result["framings"].values()}
        self.assertEqual(len(recalls), 1)

    def test_too_few_sessions_is_clear_error(self):
        rng = np.random.default_rng(0)
        rows = [make_row(s, label, 0.2 * i, rng) for s, label in enumerate(["GOOD", "BAD"]) for i in range(5)]
        path = self.folder / "it.csv"
        pd.DataFrame(rows).to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "2 lượt thu"):
            run([path], report_dir=self.folder / "out")


if __name__ == "__main__":
    unittest.main()
