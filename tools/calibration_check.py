"""Chọn ngưỡng kiểm tra mốc hiệu chỉnh (AI_ML/posture6_service.MIN_CALIBRATION_GOOD).

Với mỗi người để riêng (LeaveOneGroupOut), train Logistic Regression trên người khác, rồi với
mỗi lượt thu của người đó lấy CALIBRATION_SAMPLES khung đầu tiên làm "khung hiệu chỉnh",
lập mốc từ chính chúng và tính P(GOOD) trung bình, đúng như Posture6Classifier làm khi chốt mốc.
Một ngưỡng tốt: lượt GOOD gần như luôn qua, lượt tư thế xấu bị loại nhiều nhất có thể.

Lưu ý: ngưỡng được chọn trên chính 4 người này (không có tập hold-out riêng), nên tỉ lệ dưới
đây là lạc quan.

Chạy ở thư mục gốc repo:
    python tools/calibration_check.py     # ghi results/calibration_check.{txt,json}
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from AI_ML.posture6_service import CALIBRATION_SAMPLES, MIN_CALIBRATION_GOOD  # noqa: E402
from AI_ML.posture_features import feature_vector, make_baseline, raw_features  # noqa: E402
from train_posture_model import LM_COLS, MERGED_POSTURES, build_features, candidates  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

THRESHOLDS = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7)


def main():
    files = sorted((ROOT / "data/posture_landmarks_6").glob("*.csv"))
    df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True).copy()
    df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
    df["posture"] = df["posture"].replace(MERGED_POSTURES)
    X, y, sub = build_features(df, "posture", "person", "file")

    rows = []
    for person in sorted(sub["person"].unique()):
        test = sub["person"].values == person
        pipe = candidates()["logistic_regression"].fit(X[~test], y[~test])
        good = list(pipe.classes_).index("GOOD")
        for lượt, g in sub[test].groupby("lượt"):
            g = g.sort_values("timestamp").head(CALIBRATION_SAMPLES)
            lm = g[LM_COLS].to_numpy(dtype=np.float32).reshape(len(g), 33, 4)
            raws = [raw_features(a, int(w), int(h)) for a, w, h in zip(lm, g["frame_w"], g["frame_h"])]
            raws = [r for r in raws if r is not None]
            if not raws:
                continue
            base = make_baseline(raws)
            p = pipe.predict_proba(np.array([feature_vector(r, base) for r in raws]))[:, good]
            rows.append({"person": person, "lượt": lượt, "posture": g["posture"].iloc[0],
                         "p_good_mean": round(float(np.mean(p)), 4)})

    r = pd.DataFrame(rows)
    is_good = r["posture"] == "GOOD"
    table = []
    for t in THRESHOLDS:
        entry = {"threshold": t, "good_pass_rate": round(float((r.loc[is_good, "p_good_mean"] >= t).mean()), 3)}
        for posture, s in r[~is_good].groupby("posture")["p_good_mean"]:
            entry[f"reject_{posture}"] = round(float((s < t).mean()), 3)
        table.append(entry)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    info = {"generated_by": "tools/calibration_check.py",
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "calibration_samples": CALIBRATION_SAMPLES, "chosen_threshold": MIN_CALIBRATION_GOOD,
            "n_lượt": int(len(r)), "thresholds": table, "per_lượt": rows}
    (out / "calibration_check.json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                                encoding="utf-8")
    summary = r.groupby("posture")["p_good_mean"].describe()[["count", "min", "25%", "50%", "75%", "max"]]
    lines = [
        f"Kiểm tra mốc hiệu chỉnh ({info['generated_at']}), sinh bởi tools/calibration_check.py",
        f"{len(r)} lượt thu, {CALIBRATION_SAMPLES} khung đầu mỗi lượt, để riêng từng người.",
        "P(GOOD) trung bình của khung hiệu chỉnh (so với mốc lập từ chính chúng):",
        summary.round(3).to_string(),
        "",
        "Tỉ lệ lượt GOOD được nhận và lượt tư thế xấu bị loại theo ngưỡng:",
        pd.DataFrame(table).to_string(index=False),
        "",
        f"Ngưỡng đang dùng trong app: {MIN_CALIBRATION_GOOD}",
        "Ngưỡng chọn trên chính dữ liệu này, không có tập hold-out: tỉ lệ trên là lạc quan.",
    ]
    (out / "calibration_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
