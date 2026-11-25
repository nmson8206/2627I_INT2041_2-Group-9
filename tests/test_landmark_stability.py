import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from AI_ML.landmark_stability import LANDMARKS, measure, run, session_jitter

HEADER = (["session_id", "label", "timestamp", "frame_w", "frame_h"]
          + [f"lm{i}_{c}" for i in range(33) for c in ("x", "y", "z", "v")]
          + ["person", "lighting", "posture"])


def make_session(session, posture="GOOD", n=10, step=0.0, lighting="den_tran", t0=0.0, vis=0.99):
    """Vai rộng 0.4 * 1000 px = 400 px; mỗi mẫu mọi điểm dịch sang phải `step` (toạ độ chuẩn hoá)."""
    rows = []
    for k in range(n):
        arr = np.zeros((33, 4))
        arr[:, 3] = vis
        for idx in LANDMARKS.values():
            arr[idx, :2] = (0.5, 0.3)
        arr[11, :2] = (0.7, 0.6)
        arr[12, :2] = (0.3, 0.6)
        arr[:, 0] += step * k
        rows.append([session, posture, t0 + 0.2 * k, 1000, 500, *arr.reshape(-1),
                     "p01", lighting, posture])
    return pd.DataFrame(rows, columns=HEADER).assign(file="p01_test")


class SessionJitterTests(unittest.TestCase):
    def test_still_landmarks_have_zero_jitter(self):
        jit = session_jitter(make_session(0))
        for name in LANDMARKS:
            self.assertEqual(len(jit[name]["px"]), 9)
            self.assertTrue(np.allclose(jit[name]["px"], 0.0))

    def test_jitter_in_pixels_and_shoulder_width(self):
        jit = session_jitter(make_session(0, step=0.002))   # 2 px mỗi mẫu, vai 400 px
        self.assertTrue(np.allclose(jit["nose"]["px"], 2.0))
        self.assertTrue(np.allclose(jit["nose"]["rel"], 2.0 / 400))

    def test_low_visibility_and_long_gaps_are_skipped(self):
        df = pd.concat([make_session(0, n=3), make_session(0, n=3, t0=10.0)])
        jit = session_jitter(df)
        self.assertEqual(len(jit["nose"]["px"]), 4)     # bỏ cặp cách nhau ~9.6 giây
        jit = session_jitter(make_session(0, vis=0.2))
        self.assertEqual(len(jit["nose"]["px"]), 0)


class MeasureTests(unittest.TestCase):
    def test_only_good_by_default_and_by_lighting(self):
        df = pd.concat([make_session(0, step=0.001, lighting="toi"),
                        make_session(1, posture="SLOUCH", step=0.05),
                        make_session(2, step=0.001, lighting="ban_ngay")])
        res = measure(df)
        self.assertEqual(res["n_sessions"], 2)
        self.assertAlmostEqual(res["landmarks"]["nose"]["jitter_px"], 1.0, places=3)
        self.assertEqual(set(res["by_lighting"]), {"toi", "ban_ngay"})
        self.assertEqual(measure(df, None)["n_sessions"], 3)

    def test_run_writes_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p01.csv"
            make_session(0, step=0.001).drop(columns="file").to_csv(path, index=False)
            run([path], Path(tmp) / "out" / "stab")
            self.assertTrue((Path(tmp) / "out" / "stab.txt").is_file())
            self.assertTrue((Path(tmp) / "out" / "stab.json").is_file())


if __name__ == "__main__":
    unittest.main()
