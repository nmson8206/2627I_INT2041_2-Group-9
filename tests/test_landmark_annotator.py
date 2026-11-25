import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from AI_ML import landmark_annotator as la


def gt_row(offset=0.0):
    # mũi, 2 mắt, 2 tai, 2 vai; vai rộng 200 px
    pts = [(320, 200), (340, 190), (300, 190), (360, 200), (280, 200), (420, 300), (220, 300)]
    return [v + offset for p in pts for v in p]


class ComputeErrorsTests(unittest.TestCase):
    def test_perfect_prediction_has_zero_error(self):
        g = gt_row()
        pred = np.array([[g[2 * k], g[2 * k + 1], 0.99] for k in range(7)])
        res = la.compute_errors({"a.png": g}, {"a.png": pred})
        self.assertEqual(res["overall"]["mae_px"], 0.0)
        self.assertEqual(res["overall"]["pck_0.05"], 1.0)

    def test_offset_gives_mae_bias_and_relative_error(self):
        g = gt_row()
        pred = np.array([[g[2 * k] + 3, g[2 * k + 1] + 4, 0.99] for k in range(7)])
        res = la.compute_errors({"a.png": g}, {"a.png": pred})
        v = res["points"]["nose"]
        self.assertAlmostEqual(v["mae_px"], 5.0)
        self.assertAlmostEqual(v["rmse_px"], 5.0)
        self.assertAlmostEqual(v["bias_dx_px"], 3.0)
        self.assertAlmostEqual(v["bias_dy_px"], 4.0)
        self.assertAlmostEqual(v["mae_rel_shoulder"], 5.0 / 200, places=4)

    def test_hidden_gt_point_skipped_and_low_visibility_counted_as_missed(self):
        g = gt_row()
        g[6:8] = [None, None]                      # tai trái không thấy
        pred = np.array([[g[2 * k] or 0, g[2 * k + 1] or 0, 0.99] for k in range(7)])
        pred[0, 2] = 0.1                           # mũi visibility thấp
        res = la.compute_errors({"a.png": g}, {"a.png": pred, "b.png": None})
        self.assertEqual(res["points"]["left_ear"]["n"], 0)
        self.assertEqual(res["points"]["nose"]["missed"], 1)
        self.assertEqual(res["n_images"], 1)

    def test_no_person_counts_every_visible_point_as_missed(self):
        res = la.compute_errors({"a.png": gt_row()}, {"a.png": None})
        self.assertEqual(res["no_person"], 1)
        self.assertEqual(res["overall"]["missed"], 7)


class LabelFileTests(unittest.TestCase):
    def test_save_and_load_round_trip_with_missing_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(la, "GT_DIR", Path(tmp)), \
                 mock.patch.object(la, "LABEL_FILE", Path(tmp) / "labels.csv"):
                g = gt_row()
                g[0:2] = [None, None]
                la.save_labels({"a.png": g})
                back = la.load_labels()["a.png"]
        self.assertIsNone(back[0])
        self.assertAlmostEqual(back[2], 340.0)


class MediapipeSmokeTests(unittest.TestCase):
    def test_blank_image_has_no_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blank.png"
            cv2.imwrite(str(path), np.zeros((480, 640, 3), np.uint8))
            out = la.mediapipe_points([path])
        self.assertIsNone(out["blank.png"])


if __name__ == "__main__":
    unittest.main()
