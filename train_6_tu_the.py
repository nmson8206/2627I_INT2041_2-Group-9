"""Train mô hình tư thế (GOOD + 6 tư thế xấu) từ dữ liệu của AI_ML/webcam_collector.py.

Chạy ở thư mục gốc repo (chỗ có thư mục AI_ML/):
    python train_6_tu_the.py        # đọc data/posture_landmarks_6/*.csv

Feature: AI_ML/posture_features.FEATURE_NAMES (8 feature): 5 feature hình học
của app + độ rộng vai, độ tụt vai so với mốc lúc ngồi GOOD của chính người đó
+ khoảng cách tai - vai. Vì cần mốc GOOD, lúc chạy app có bước hiệu chỉnh:
người dùng ngồi thẳng vài giây. Tư thế nào chưa có dữ liệu thì mô hình bỏ qua.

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
from AI_ML.posture_features import FEATURE_NAMES, feature_vector, make_baseline, raw_features  # noqa: E402
from AI_ML.webcam_collector import POSTURES  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

LM_COLS = [f"lm{i}_{c}" for i in range(33) for c in "xyzv"]
def build_features(df: pd.DataFrame, label_col: str, person_col: str):
    """Trả về X (n, len(FEATURE_NAMES)), y, các dòng hợp lệ.

    Mốc của mỗi người lấy từ các khung GOOD của người đó (như bước hiệu chỉnh trong app).
    """
    raws, keep = [], []
    for i, r in enumerate(df.itertuples(index=False)):
        r = r._asdict()
        arr = np.array([r[c] for c in LM_COLS], dtype=np.float32).reshape(33, 4)
        raw = raw_features(arr, int(r["frame_w"]), int(r["frame_h"]))
        if raw is None:
            continue
        raws.append(raw)
        keep.append(i)
    sub = df.iloc[keep].reset_index(drop=True)
    X = np.empty((len(sub), len(FEATURE_NAMES)))
    for _, idx in sub.groupby(person_col).indices.items():
        good = [raws[i] for i in idx if sub[label_col].values[i] == "GOOD"]
        base = make_baseline(good or [raws[i] for i in idx])
        for i in idx:
            X[i] = feature_vector(raws[i], base)
    return X, sub[label_col].values, sub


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
    print(sub.groupby("posture").agg(mẫu=("lượt", "size"), lượt=("lượt", "nunique")).reindex(labels).fillna(0).astype(int).to_string())
    missing = [p for p in labels if p not in set(y)]
    if missing:
        print(f"[!] Chưa có dữ liệu cho {', '.join(missing)}: mô hình sẽ không nhận ra các tư thế này")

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
        "pipeline": model, "labels": labels, "feature_names": list(FEATURE_NAMES),
        "model": best, "cv": how, "cv_f1_macro": {k: round(v, 4) for k, v in scores.items()},
        "n_samples": int(len(y)), "persons": sorted(sub["person"].unique().tolist()),
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": "rel_shoulder_width cần mốc độ rộng vai lúc GOOD của người dùng (hiệu chỉnh).",
    }, args.out)
    print(f"\n[✓] Đã lưu {best} vào {args.out}")


if __name__ == "__main__":
    main()
