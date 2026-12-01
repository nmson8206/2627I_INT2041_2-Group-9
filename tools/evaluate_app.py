"""Đánh giá mô hình tư thế theo đúng quy trình app (không mở webcam).

Khác với kiểm định chéo trong train_posture_model.py (mốc lấy từ MỌI khung GOOD có nhãn
thật, đánh giá từng khung), script này phát lại landmark đã thu trong
data/posture_landmarks_6/*.csv qua chính AI_ML.posture6_service.Posture6Classifier:
- hiệu chỉnh đầu phiên bằng luật V0 (15 khung, timeout 4 s),
- làm mượt xác suất 2 s, trả UNKNOWN khi độ tin cậy < 0.6,
- landmark có visibility < 0.5 bị loại như computer_vision/pose_landmark_extractor.py.

Để riêng từng người (LeaveOneGroupOut): mỗi fold train Logistic Regression trên người
khác bằng train_posture_model.build_features, rồi phát lại từng file CSV của người để riêng
như một phiên app. Trước mỗi phiên có một đoạn "hiệu chỉnh" dài PREFIX_SECONDS lấy từ lượt
thu đầu tiên của một tư thế (kịch bản):
- calib_GOOD: người dùng ngồi thẳng lúc bắt đầu (trường hợp lý tưởng),
- calib_<tư thế xấu>: người dùng bắt đầu phiên khi đang ngồi sai.
Khung của đoạn hiệu chỉnh không được tính điểm.

Chạy ở thư mục gốc repo:
    python tools/evaluate_app.py                    # ghi results/app_sim.{json,txt} và PNG
    python tools/evaluate_app.py --tag after_fix    # ghi results/after_fix.*

Giới hạn đã biết: dữ liệu thu ở khoảng 4 khung/giây, 1280x720, còn app chạy 15 khung/giây
và thu nhỏ còn 640 px trước MediaPipe; ở đây chỉ mô phỏng phần logic sau MediaPipe.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sklearn.metrics import confusion_matrix, f1_score  # noqa: E402

from AI_ML.posture6_service import Posture6Classifier  # noqa: E402
from AI_ML.posture_features import FEATURE_NAMES  # noqa: E402
from backend.contracts import FramePacket, Landmark, PoseLandmarks, PostureLabel  # noqa: E402
from train_posture_model import (  # noqa: E402
    LM_COLS,
    MERGED_POSTURES,
    TRAIN_POSTURES,
    build_features,
    candidates,
)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PREFIX_SECONDS = 8.0     # đủ dài để bước hiệu chỉnh (tối đa 4 s) kết thúc
BAD_POSTURES = [p for p in TRAIN_POSTURES if p != "GOOD"]
SCENARIOS = ["GOOD"] + BAD_POSTURES
_EMPTY = Landmark(x=0.0, y=0.0, visibility=0.0)
# Chỉ số MediaPipe Pose
_POSE_POINTS = {"left_eye": 2, "right_eye": 5, "left_ear": 7, "right_ear": 8,
                "left_shoulder": 11, "right_shoulder": 12}


def _landmark(x, y, v):
    """Giống PoseLandmarkExtractor._to_landmark: ngoài ảnh hoặc visibility < 0.5 thì None."""
    if not (np.isfinite(x) and np.isfinite(y) and np.isfinite(v)):
        return None
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0) or not (0.5 <= v <= 1.0):
        return None
    return Landmark(x=float(x), y=float(y), visibility=float(v))


def _raw_landmark(x, y, z, v):
    """Giống PoseLandmarkExtractor._to_raw_landmark."""
    if not all(np.isfinite(t) for t in (x, y, z, v)) or not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        return _EMPTY
    return Landmark(x=float(x), y=float(y), visibility=float(min(max(v, 0.0), 1.0)), z=float(z))


def to_packets(df: pd.DataFrame):
    """Mỗi dòng CSV -> FramePacket như CVPipeline tạo ra (frame chỉ dùng để lấy kích thước)."""
    frames = {}
    lm = df[LM_COLS].to_numpy(dtype=np.float64).reshape(len(df), 33, 4)
    packets = []
    for i, (w, h, ts) in enumerate(zip(df["frame_w"], df["frame_h"], df["timestamp"])):
        key = (int(h), int(w))
        if key not in frames:
            frames[key] = np.zeros((key[0], key[1], 3), dtype=np.uint8)
        pts = lm[i]
        pose = PoseLandmarks(**{name: _landmark(pts[j, 0], pts[j, 1], pts[j, 3])
                                for name, j in _POSE_POINTS.items()})
        raw = tuple(_raw_landmark(*pts[j]) for j in range(33))
        packets.append(FramePacket(frame_id=i, timestamp=float(ts), frame=frames[key],
                                   landmarks=pose, raw_landmarks=raw))
    return packets


def shifted(packets, t_end):
    """Bản sao packets với timestamp dời để kết thúc ngay trước t_end."""
    offset = t_end - 0.5 - packets[-1].timestamp
    return [FramePacket(p.frame_id, p.timestamp + offset, p.frame, p.landmarks, p.raw_landmarks)
            for p in packets]


def prefix_for(person_df, posture, prefer_file):
    """PREFIX_SECONDS đầu tiên của lượt đầu tiên có tư thế này của người đó (ưu tiên cùng file)."""
    cand = person_df[person_df["posture"] == posture]
    if cand.empty:
        return None
    same = cand[cand["file"] == prefer_file]
    cand = same if not same.empty else cand
    first = cand[cand["lượt"] == cand["lượt"].iloc[0]].sort_values("timestamp")
    first = first[first["timestamp"] - first["timestamp"].iloc[0] <= PREFIX_SECONDS]
    return first


def replay(model_path, prefix_df, stream_df):
    """Một phiên app: recalibrate, phát đoạn hiệu chỉnh rồi phát cả file. Trả về dự đoán của file."""
    clf = Posture6Classifier(model_path=model_path)
    clf.recalibrate()
    stream = to_packets(stream_df)
    for packet in shifted(to_packets(prefix_df), stream[0].timestamp):
        clf.analyze(packet)
    labels, types, calibrating = [], [], 0
    for packet in stream:
        if not clf.calibrated:
            calibrating += 1
        r = clf.analyze(packet)
        labels.append(r.label.value if hasattr(r.label, "value") else str(r.label))
        types.append(r.posture_type if r.label != PostureLabel.UNKNOWN else "UNKNOWN")
    return np.array(labels), np.array(types, dtype=object), calibrating


def summarize(y, labels, types):
    """y: tư thế thật (đã gộp nhãn); labels: GOOD/BAD/UNKNOWN; types: tư thế app báo."""
    label_up = np.char.upper(labels.astype(str))
    decided = label_up != "UNKNOWN"
    yb = np.where(y == "GOOD", "GOOD", "BAD")
    out = {"n_frames": int(len(y)), "unknown_rate": float(np.mean(~decided))}
    if decided.any():
        d_yb, d_pb = yb[decided], label_up[decided]
        out["good_bad_accuracy_decided"] = float(np.mean(d_yb == d_pb))
        for cls in ("GOOD", "BAD"):
            m = d_yb == cls
            out[f"recall_{cls}_decided"] = float(np.mean(d_pb[m] == cls)) if m.any() else None
        present = [p for p in TRAIN_POSTURES if p in set(y[decided])]
        out["f1_macro_5class_decided"] = float(
            f1_score(y[decided], types[decided].astype(str), average="macro", labels=present,
                     zero_division=0))
    # UNKNOWN tính là sai
    out["good_bad_accuracy_all"] = float(np.mean(yb == label_up))
    out["accuracy_5class_all"] = float(np.mean(y == types.astype(str)))
    return out


def mean_std(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return (float(np.mean(vals)), float(np.std(vals))) if vals else (None, None)


def save_confusion_png(cm, labels, cols, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    norm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=30, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, f"{cm[i, j]}\n{norm[i, j]:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if norm[i, j] > 0.5 else "black")
    ax.set_xlabel("App báo")
    ax.set_ylabel("Tư thế thật")
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=ROOT / "data/posture_landmarks_6")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    ap.add_argument("--tag", default="app_sim", help="tiền tố tên file kết quả")
    ap.add_argument("--model", default="logistic_regression", choices=list(candidates()))
    ap.add_argument("--scenarios", nargs="+", default=SCENARIOS, choices=SCENARIOS)
    args = ap.parse_args()
    t_start = time.perf_counter()

    files = sorted(args.data.glob("*.csv"))
    df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True)
    df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
    df["posture"] = df["posture"].replace(MERGED_POSTURES)
    X, y, sub = build_features(df, "posture", "person", "file")
    persons = sorted(sub["person"].unique())
    print(f"Đã nạp {len(y)} khung, {len(persons)} người: {', '.join(persons)}")

    per_person = {s: [] for s in args.scenarios}
    per_person_frame = []
    cm_rows = {s: ([], []) for s in args.scenarios}
    with tempfile.TemporaryDirectory() as tmp:
        for person in persons:
            test = sub["person"].values == person
            pipe = candidates()[args.model].fit(X[~test], y[~test])
            model_path = Path(tmp) / f"fold_{person}.joblib"
            joblib.dump({"pipeline": pipe, "labels": TRAIN_POSTURES,
                         "feature_names": list(FEATURE_NAMES)}, model_path)

            # Tham chiếu: đánh giá từng khung với mốc lấy từ mọi khung GOOD (như train_posture_model.py)
            frame_pred = pipe.predict(X[test])
            per_person_frame.append({"person": person, **summarize(
                y[test], np.where(frame_pred == "GOOD", "GOOD", "BAD"), frame_pred.astype(object))})

            pdf = sub[test]
            for scen in args.scenarios:
                ys, ls, ts, calib = [], [], [], 0
                for f, stream in pdf.groupby("file", sort=True):
                    stream = stream.sort_values("timestamp")
                    prefix = prefix_for(pdf, scen, f)
                    if prefix is None:
                        continue
                    labels, types, c = replay(model_path, prefix, stream)
                    ys.append(stream["posture"].to_numpy())
                    ls.append(labels)
                    ts.append(types)
                    calib += c
                if not ys:
                    print(f"  [{person}] không có lượt {scen}, bỏ kịch bản này")
                    continue
                yy, ll, tt = np.concatenate(ys), np.concatenate(ls), np.concatenate(ts)
                row = {"person": person, **summarize(yy, ll, tt),
                       "frames_still_calibrating": int(calib)}
                per_person[scen].append(row)
                cm_rows[scen][0].append(yy)
                cm_rows[scen][1].append(tt.astype(str))
                print(f"  [{person}] calib_{scen:<13} UNKNOWN {row['unknown_rate']:.3f}  "
                      f"GOOD/BAD acc {row.get('good_bad_accuracy_decided', float('nan')):.3f}  "
                      f"recall GOOD {row.get('recall_GOOD_decided') or float('nan'):.3f}  "
                      f"F1 5 lớp {row.get('f1_macro_5class_decided', float('nan')):.3f}")

    keys = ["unknown_rate", "good_bad_accuracy_decided", "recall_GOOD_decided",
            "recall_BAD_decided", "f1_macro_5class_decided", "good_bad_accuracy_all",
            "accuracy_5class_all"]
    result = {
        "generated_by": "tools/evaluate_app.py",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": args.model, "cv": "LeaveOneGroupOut theo người",
        "n_frames": int(len(y)), "persons": persons, "prefix_seconds": PREFIX_SECONDS,
        "frame_level_reference": {"per_person": per_person_frame,
                                  "mean_std": {k: mean_std(per_person_frame, k) for k in keys}},
        "scenarios": {f"calib_{s}": {"per_person": rows,
                                      "mean_std": {k: mean_std(rows, k) for k in keys}}
                      for s, rows in per_person.items()},
    }

    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / args.tag
    stem.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                         encoding="utf-8")

    def fmt(ms):
        m, s = ms
        return "   n/a      " if m is None else f"{m:.3f}±{s:.3f}"

    lines = [
        f"Đánh giá mô phỏng app ({result['generated_at']}), sinh bởi tools/evaluate_app.py",
        f"Dữ liệu: {len(y)} khung, {len(persons)} người ({', '.join(persons)}); "
        f"mô hình {args.model}; để riêng từng người.",
        "Số liệu: trung bình ± độ lệch chuẩn theo người (4 fold). 'decided' = chỉ tính khung app "
        "không trả UNKNOWN; 'all' = UNKNOWN tính là sai.",
        "",
        f"{'Kịch bản':<26}{'UNKNOWN':>14}{'GOOD/BAD acc':>14}{'recall GOOD':>14}"
        f"{'recall BAD':>14}{'F1 5 lớp':>14}{'GOOD/BAD all':>14}",
    ]
    def row_line(name, ms):
        return (f"{name:<26}{fmt(ms['unknown_rate']):>14}{fmt(ms['good_bad_accuracy_decided']):>14}"
                f"{fmt(ms['recall_GOOD_decided']):>14}{fmt(ms['recall_BAD_decided']):>14}"
                f"{fmt(ms['f1_macro_5class_decided']):>14}{fmt(ms['good_bad_accuracy_all']):>14}")
    lines.append(row_line("từng khung, mốc oracle", result["frame_level_reference"]["mean_std"]))
    for name, block in result["scenarios"].items():
        lines.append(row_line(name, block["mean_std"]))
    lines += ["", "Theo người, kịch bản calib_GOOD (F1 5 lớp, decided):"]
    for r in per_person.get("GOOD", []):
        lines.append(f"  {r['person']:<8} {r.get('f1_macro_5class_decided', float('nan')):.3f}  "
                     f"(UNKNOWN {r['unknown_rate']:.3f})")
    lines += ["", "Giới hạn: dữ liệu khoảng 4 khung/giây, 1280x720; app 15 khung/giây, ảnh thu nhỏ "
              "640 px. Chỉ mô phỏng phần sau MediaPipe."]

    cols = TRAIN_POSTURES + ["UNKNOWN"]
    for scen, (ys, ts) in cm_rows.items():
        if not ys:
            continue
        cm = confusion_matrix(np.concatenate(ys), np.concatenate(ts), labels=cols)[:len(TRAIN_POSTURES)]
        png = args.out / f"{args.tag}_cm_calib_{scen}.png"
        save_confusion_png(cm, TRAIN_POSTURES, cols, png,
                           f"Mô phỏng app, hiệu chỉnh khi {scen}, để riêng từng người")
        result["scenarios"][f"calib_{scen}"]["confusion_matrix"] = {
            "rows": TRAIN_POSTURES, "cols": cols, "values": cm.tolist(), "png": png.name}
        if scen == "GOOD":
            lines += ["", "Ma trận nhầm lẫn calib_GOOD (hàng: thật, cột: app báo):",
                      pd.DataFrame(cm, index=TRAIN_POSTURES, columns=[c[:9] for c in cols]).to_string()]
    stem.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    lines.append(f"\nThời gian chạy: {time.perf_counter() - t_start:.1f} s")
    stem.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines))
    print(f"\n[✓] Đã ghi {stem}.txt / .json và PNG ma trận nhầm lẫn")


if __name__ == "__main__":
    main()
