"""Train mô hình tư thế (GOOD + 4 tư thế xấu sau khi gộp nhãn) từ dữ liệu của AI_ML/webcam_collector.py.

Chạy ở thư mục gốc repo (chỗ có thư mục AI_ML/):
    python train_posture_model.py        # đọc data/posture_landmarks_6/*.csv

Feature: AI_ML/posture_features.FEATURE_NAMES (11 feature): 5 feature hình học
của app + độ rộng vai, độ tụt vai, độ dịch ngang của vai so với mốc lúc ngồi GOOD
+ khoảng cách tai - vai, mũi lệch khỏi giữa vai, khoảng cách miệng - vai.
SHOULDER_LEAN được gộp vào LEAN_SIDE ("lệch người"), SLOUCH gộp vào FORWARD_HEAD
("cúi / gù người về trước"), xem MERGED_POSTURES.
Vì cần mốc GOOD, lúc chạy app có bước hiệu chỉnh:
người dùng ngồi thẳng vài giây. Tư thế nào chưa có dữ liệu thì mô hình bỏ qua.

Đánh giá:
- Theo khối thời gian: mỗi lượt chia 5 khối liên tiếp, để riêng từng khối.
- Theo lượt (khi mỗi tư thế có >= 2 lượt) và theo người (khi có >= 2 người).
Mô hình ghi ra models/posture6.joblib (dict: pipeline, labels, feature_names).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support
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
# Tư thế gộp khi train: lệch vai và dịch người sang bên mỗi người làm một kiểu, hay lẫn
# với nhau, nên gộp thành một tư thế "lệch người" (LEAN_SIDE). Gù lưng nhìn từ webcam trước mặt
# (chỉ thấy từ vai trở lên) gần như trùng đầu đưa ra trước, nên gộp SLOUCH vào FORWARD_HEAD
# ("cúi / gù người về trước"). Dữ liệu vẫn thu riêng từng phím.
MERGED_POSTURES = {"SHOULDER_LEAN": "LEAN_SIDE", "SLOUCH": "FORWARD_HEAD"}
TRAIN_POSTURES = [p for p in POSTURES if p not in MERGED_POSTURES]
def build_features(df: pd.DataFrame, label_col: str, person_col: str, session_col: str | None = None):
    """Trả về X (n, len(FEATURE_NAMES)), y, các dòng hợp lệ.

    Mốc lấy từ các khung GOOD (như bước hiệu chỉnh trong app). Có session_col (ví dụ
    cột file: mỗi lần chạy collector) thì mỗi phiên dùng GOOD của chính phiên đó, vì
    app cũng hiệu chỉnh lại mỗi phiên; phiên không có GOOD thì dùng GOOD của cả người đó.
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
    labels, persons = sub[label_col].values, sub[person_col].values
    person_good = {p: [raws[i] for i in idx if labels[i] == "GOOD"]
                   for p, idx in sub.groupby(person_col).indices.items()}
    for _, idx in sub.groupby(session_col or person_col).indices.items():
        good = ([raws[i] for i in idx if labels[i] == "GOOD"]
                or person_good[persons[idx[0]]] or [raws[i] for i in idx])
        base = make_baseline(good)
        for i in idx:
            X[i] = feature_vector(raws[i], base)
    return X, labels, sub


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


def metrics(y, pred, labels):
    """Precision / Recall / F1 từng tư thế, macro, và GOOD/BAD như PostureResult.label."""
    present = [l for l in labels if l in set(y)]
    p, r, f, s = precision_recall_fscore_support(y, pred, labels=present, zero_division=0)
    yb = np.where(y == "GOOD", "GOOD", "BAD")
    pb = np.where(pred == "GOOD", "GOOD", "BAD")
    bp, br, bf, bs = precision_recall_fscore_support(yb, pb, labels=["GOOD", "BAD"], zero_division=0)
    return {
        "accuracy": round(float(np.mean(y == pred)), 4),
        "f1_macro": round(float(f1_score(y, pred, average="macro", labels=present)), 4),
        "per_class": {l: {"precision": round(float(p[i]), 4), "recall": round(float(r[i]), 4),
                          "f1": round(float(f[i]), 4), "support": int(s[i])}
                      for i, l in enumerate(present)},
        "good_bad": {l: {"precision": round(float(bp[i]), 4), "recall": round(float(br[i]), 4),
                         "f1": round(float(bf[i]), 4), "support": int(bs[i])}
                     for i, l in enumerate(["GOOD", "BAD"])},
        "good_bad_f1_macro": round(float(np.mean(bf)), 4),
        "labels": labels,
        "confusion_matrix": confusion_matrix(y, pred, labels=labels).tolist(),
    }


def write_report(path_stem, info):
    """Ghi reports/<stem>.json và .txt."""
    path_stem.parent.mkdir(parents=True, exist_ok=True)
    path_stem.with_suffix(".json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    m = info["metrics"]
    lines = [
        f"Mô hình tư thế: {info['model']} ({info['trained_at']})",
        f"Dữ liệu: {info['n_samples']} mẫu, người: {', '.join(info['persons'])}",
        f"Kiểm định chéo: {info['cv']}",
        "F1 macro các mô hình: " + ", ".join(f"{k} {v:.3f}" for k, v in info["cv_f1_macro"].items()),
        "",
        f"Accuracy {m['accuracy']:.3f}  F1 macro {m['f1_macro']:.3f}",
        f"{'Tư thế':<15}{'Precision':>10}{'Recall':>10}{'F1':>10}{'Số mẫu':>10}",
    ]
    for name, v in m["per_class"].items():
        lines.append(f"{name:<15}{v['precision']:>10.3f}{v['recall']:>10.3f}{v['f1']:>10.3f}{v['support']:>10}")
    lines += ["", f"Gộp GOOD/BAD (nhãn app nhận): F1 macro {m['good_bad_f1_macro']:.3f}"]
    for name, v in m["good_bad"].items():
        lines.append(f"{name:<15}{v['precision']:>10.3f}{v['recall']:>10.3f}{v['f1']:>10.3f}{v['support']:>10}")
    cm = pd.DataFrame(m["confusion_matrix"], index=m["labels"], columns=[l[:9] for l in m["labels"]])
    lines += ["", "Ma trận nhầm lẫn (hàng: thật, cột: dự đoán):", cm.to_string()]
    if info.get("missing"):
        lines += ["", f"Chưa có dữ liệu: {', '.join(info['missing'])}"]
    path_stem.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[✓] Đã ghi báo cáo {path_stem}.txt / .json")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=Path("data/posture_landmarks_6"))
    ap.add_argument("--out", type=Path, default=Path("models/posture6.joblib"))
    ap.add_argument("--model", choices=list(candidates()), help="cố định mô hình (mặc định tự chọn)")
    ap.add_argument("--report", type=Path, default=Path("reports/posture6_cv"),
                    help="nơi ghi báo cáo Precision/Recall/F1 (.txt và .json)")
    args = ap.parse_args()

    files = sorted(args.data.glob("*.csv"))
    if not files:
        raise SystemExit(f"Không có CSV trong {args.data}")
    df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True)
    df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
    df["posture"] = df["posture"].replace(MERGED_POSTURES)
    X, y, sub = build_features(df, "posture", "person", "file")
    labels = TRAIN_POSTURES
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
    info = {
        "model": best, "cv": how, "cv_f1_macro": {k: round(v, 4) for k, v in scores.items()},
        "n_samples": int(len(y)), "persons": sorted(sub["person"].unique().tolist()),
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    joblib.dump({
        "pipeline": model, "labels": labels, "feature_names": list(FEATURE_NAMES), **info,
        "note": "rel_shoulder_width cần mốc độ rộng vai lúc GOOD của người dùng (hiệu chỉnh).",
    }, args.out)
    print(f"\n[✓] Đã lưu {best} vào {args.out}")
    write_report(args.report, {**info, "model_path": str(args.out), "missing": missing,
                               "metrics": metrics(y, preds[best], labels)})


if __name__ == "__main__":
    main()
