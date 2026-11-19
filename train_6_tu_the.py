"""Train mô hình 6 tư thế từ dữ liệu của AI_ML/webcam_collector.py.

Chạy ở thư mục gốc repo (chỗ có thư mục AI_ML/):
    python train_6_tu_the.py        # đọc data/posture_landmarks_6/*.csv

Feature: 5 feature hình học của app + rel_shoulder_width (độ rộng vai trên khung
hình chia cho mốc lúc ngồi GOOD của chính người đó). Feature thứ 6 cần mốc GOOD,
nên lúc chạy app phải có bước hiệu chỉnh: người dùng ngồi thẳng vài giây.

Đánh giá:
- Theo khối thời gian: mỗi lượt chia 5 khối liên tiếp, để riêng từng khối.
- Theo lượt (khi mỗi tư thế có >= 2 lượt) và theo người (khi có >= 2 người).
Mô hình ghi ra models/posture6.joblib (dict: pipeline, labels, feature_names).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
from AI_ML.webcam_collector import POSTURES, geometric_features  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

LM_COLS = [f"lm{i}_{c}" for i in range(33) for c in "xyzv"]
FEATURE_NAMES = ["shoulder_tilt_deg", "eye_tilt_deg", "neck_lateral_deg",
                 "eye_height", "face_scale", "rel_shoulder_width"]


def shoulder_width_ratio(arr, w, h):
    return float(np.hypot((arr[11, 0] - arr[12, 0]) * w, (arr[11, 1] - arr[12, 1]) * h) / w)


def build_features(df: pd.DataFrame, label_col: str, person_col: str):
    """Trả về X (n, 6), y, nhóm người, chỉ số dòng hợp lệ."""
    feats, sws, keep = [], [], []
    for i, r in enumerate(df.itertuples(index=False)):
        r = r._asdict()
        arr = np.array([r[c] for c in LM_COLS], dtype=np.float32).reshape(33, 4)
        w, h = int(r["frame_w"]), int(r["frame_h"])
        f = geometric_features(arr, w, h)
        if f is None:
            continue
        feats.append(f)
        sws.append(shoulder_width_ratio(arr, w, h))
        keep.append(i)
    sub = df.iloc[keep].reset_index(drop=True)
    F, sws = np.array(feats), np.array(sws)
    rel = np.empty(len(sub))
    for person, idx in sub.groupby(person_col).indices.items():
        good = idx[sub[label_col].values[idx] == "GOOD"]
        base = np.median(sws[good]) if len(good) else np.median(sws[idx])
        rel[idx] = sws[idx] / base
    return np.c_[F, rel], sub[label_col].values, sub


def candidates():
    return {
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=5000, class_weight="balanced")),
        "svm_rbf": make_pipeline(
            StandardScaler(), SVC(C=3.0, gamma="scale", class_weight="balanced", probability=True)),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced", random_state=42),
    }


def report(title, y, pred, labels):
    print(f"\n--- {title}: acc={np.mean(y == pred):.3f}  F1 macro={f1_score(y, pred, average='macro', labels=sorted(set(y))):.3f}")
    cm = pd.DataFrame(confusion_matrix(y, pred, labels=labels), index=labels,
                      columns=[l[:9] for l in labels])
    print(cm[cm.sum(axis=1) > 0].to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=Path("data/posture_landmarks_6"))
    ap.add_argument("--out", type=Path, default=Path("models/posture6.joblib"))
    ap.add_argument("--model", choices=list(candidates()), help="cố định mô hình (mặc định tự chọn)")
    args = ap.parse_args()

    files = sorted(args.data.glob("*.csv"))
    if not files:
        raise SystemExit(f"Không có CSV trong {args.data}")
    df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True)
    df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
    X, y, sub = build_features(df, "posture", "person")
    labels = list(POSTURES)
    print(f"Đã nạp {len(y)} mẫu, {sub['person'].nunique()} người, {sub['lượt'].nunique()} lượt")
    print(sub.groupby("posture").agg(mẫu=("lượt", "size"), lượt=("lượt", "nunique")).reindex(labels).to_string())

    # Nhóm đánh giá: theo người nếu >= 2 người, theo lượt nếu mỗi tư thế >= 2 lượt, không thì theo khối thời gian
    if sub["person"].nunique() >= 2:
        groups, how = sub["person"].values, "để riêng từng người"
    elif sub.groupby("posture")["lượt"].nunique().min() >= 2:
        groups, how = sub["lượt"].values, "để riêng từng lượt"
    else:
        block = np.zeros(len(sub), int)
        for _, idx in sub.groupby("lượt").indices.items():
            block[idx] = np.arange(len(idx)) * 5 // len(idx)
        groups, how = block, "để riêng từng khối 1/5 thời gian của mỗi lượt (lạc quan: cùng người, cùng lượt)"
    print(f"\nKiểm định chéo: {how}")

    scores, preds = {}, {}
    for name, pipe in candidates().items():
        p = cross_val_predict(pipe, X, y, groups=groups, cv=LeaveOneGroupOut())
        scores[name], preds[name] = f1_score(y, p, average="macro"), p
        print(f"  {name:<20} acc={np.mean(p == y):.3f}  F1 macro={scores[name]:.3f}")
    best = args.model or max(scores, key=scores.get)
    report(f"{best}, kiểm định chéo", y, preds[best], labels)

    model = candidates()[best].fit(X, y)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "pipeline": model, "labels": labels, "feature_names": FEATURE_NAMES,
        "model": best, "cv": how, "cv_f1_macro": {k: round(v, 4) for k, v in scores.items()},
        "n_samples": int(len(y)), "persons": sorted(sub["person"].unique().tolist()),
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": "rel_shoulder_width cần mốc độ rộng vai lúc GOOD của người dùng (hiệu chỉnh).",
    }, args.out)
    print(f"\n[✓] Đã lưu {best} vào {args.out}")


if __name__ == "__main__":
    main()
