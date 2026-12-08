"""Kiểm chứng ngoài: chạy model của app (models/posture6.joblib) trên dataset MultiPosture.

MultiPosture (Carneros-Prado et al., IEEE Access 2024; Zenodo 10.5281/zenodo.14230872,
CC BY 4.0): 13 người không thuộc nhóm, landmark MediaPipe dạng tọa độ thế giới (mét, gốc ở hông),
nhãn thân trên TUP (thẳng), TLF (ngả trước), TLB (ngả sau), TLL / TLR (nghiêng trái / phải).
File dữ liệu KHÔNG nằm trong repo; tải data.csv (~9 MB) từ Zenodo rồi chạy:
    python tools/external_multiposture.py --csv đường/dẫn/data.csv   # ghi results/external_multiposture.*

Cách chuyển dữ liệu: với mỗi người, xoay quanh trục đứng để hai vai lúc ngồi thẳng song song mặt
phẳng ảnh (camera của dataset đặt chéo), rồi chiếu tọa độ thế giới (x, y) lên một khung 1280x720 giả, chọn tỉ lệ sao cho
độ rộng vai và vị trí vai trung vị giống dữ liệu của nhóm (mọi feature đều chia cho độ rộng vai nên
không phụ thuộc tỉ lệ này). Không có phép chiếu phối cảnh và không có độ tin cậy (visibility = 1).
Ánh xạ nhãn: TUP→GOOD, TLF→FORWARD_HEAD, TLB→LEAN_BACK, TLL/TLR→LEAN_SIDE (không có HEAD_TILT).
Mốc hiệu chỉnh của mỗi người: trung vị các khung TUP của người đó (giống cách train).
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
from sklearn.metrics import confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI_ML.posture_features import feature_vector, make_baseline, raw_features  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

LABEL_MAP = {"TUP": "GOOD", "TLF": "FORWARD_HEAD", "TLB": "LEAN_BACK", "TLL": "LEAN_SIDE", "TLR": "LEAN_SIDE"}
# Thứ tự 33 điểm MediaPipe Pose
MP_NAMES = ["nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye",
            "right_eye_outer", "left_ear", "right_ear", "mouth_left", "mouth_right", "left_shoulder",
            "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_pinky",
            "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb", "left_hip", "right_hip",
            "left_knee", "right_knee", "left_ankle", "right_ankle", "left_heel", "right_heel",
            "left_foot_index", "right_foot_index"]
W, H = 1280, 720
TARGET_SW = 0.374      # độ rộng vai / chiều rộng khung, trung vị khung GOOD của nhóm
TARGET_SH_Y = 0.857    # y giữa vai / chiều cao khung, trung vị khung GOOD của nhóm


def to_image(df: pd.DataFrame) -> np.ndarray:
    xs = np.stack([df[f"{n}_x"].to_numpy(float) for n in MP_NAMES], axis=1)
    ys = np.stack([df[f"{n}_y"].to_numpy(float) for n in MP_NAMES], axis=1)
    zs = np.stack([df[f"{n}_z"].to_numpy(float) for n in MP_NAMES], axis=1)
    good = df["upperbody_label"].to_numpy() == "TUP"
    # Camera của MultiPosture không đặt thẳng trước mặt: xoay quanh trục đứng cho mỗi người
    # sao cho đường hai vai lúc ngồi thẳng (TUP) song song mặt phẳng ảnh, như webcam đặt trước mặt.
    subj = df["subject"].to_numpy()
    for s in np.unique(subj):
        m = subj == s
        g = m & good
        t = np.arctan2(np.median(zs[g, 11] - zs[g, 12]), np.median(xs[g, 11] - xs[g, 12]))
        c, si = np.cos(t), np.sin(t)
        xs[m], zs[m] = xs[m] * c + zs[m] * si, -xs[m] * si + zs[m] * c
    sw_m = np.median(np.hypot(xs[good, 11] - xs[good, 12], ys[good, 11] - ys[good, 12]))
    k = TARGET_SW * W / sw_m                                   # pixel trên mét
    sh_y_m = np.median((ys[good, 11] + ys[good, 12]) / 2)
    px = W / 2 + xs * k
    py = TARGET_SH_Y * H + (ys - sh_y_m) * k
    arr = np.zeros((len(df), 33, 4))
    arr[:, :, 0], arr[:, :, 1], arr[:, :, 3] = px / W, py / H, 1.0
    return arr


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", type=Path, required=True, help="data.csv của MultiPosture")
    ap.add_argument("--model", type=Path, default=ROOT / "models/posture6.joblib")
    ap.add_argument("--out", type=Path, default=ROOT / "results/external_multiposture")
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    bundle = joblib.load(args.model)
    pipe = bundle["pipeline"]
    arr = to_image(df)
    raws = [raw_features(a, W, H) for a in arr]
    ok = np.array([r is not None for r in raws])
    y = df["upperbody_label"].map(LABEL_MAP).to_numpy(object)
    subj = df["subject"].to_numpy()
    X = np.full((len(df), 11), np.nan)
    for s in np.unique(subj):
        idx = np.where((subj == s) & ok)[0]
        base = make_baseline([raws[i] for i in idx if y[i] == "GOOD"])
        for i in idx:
            X[i] = feature_vector(raws[i], base)
    X, y, subj = X[ok], y[ok], subj[ok]
    pred = pipe.predict(X)
    print(f"{ok.sum()}/{len(ok)} khung dùng được, {len(np.unique(subj))} người")

    labels = ["GOOD", "FORWARD_HEAD", "LEAN_SIDE", "LEAN_BACK", "HEAD_TILT"]
    present = ["GOOD", "FORWARD_HEAD", "LEAN_SIDE", "LEAN_BACK"]

    def sc(yy, pp):
        gb_t, gb_p = yy == "GOOD", pp == "GOOD"
        return {"acc_gb": float(np.mean(gb_t == gb_p)),
                "recall_good": float(np.mean(gb_p[gb_t])) if gb_t.any() else float("nan"),
                "recall_bad": float(np.mean(~gb_p[~gb_t])) if (~gb_t).any() else float("nan"),
                "f1_4": float(f1_score(yy, pp, labels=[l for l in present if l in set(yy)], average="macro")),
                "recall": {l: float(np.mean(pp[yy == l] == l)) for l in present if (yy == l).any()}}

    overall = sc(y, pred)
    per = {int(s): sc(y[subj == s], pred[subj == s]) for s in np.unique(subj)}
    agg = {k: (float(np.mean([v[k] for v in per.values()])), float(np.std([v[k] for v in per.values()])))
           for k in ("acc_gb", "recall_good", "recall_bad", "f1_4")}
    cm = confusion_matrix(y, pred, labels=labels)
    info = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "model": str(args.model.relative_to(ROOT)),
            "n_frames": int(len(y)), "n_subjects": int(len(per)), "overall": overall,
            "per_subject_mean_std": agg, "per_subject": per, "labels": labels, "confusion_matrix": cm.tolist(),
            "source": "MultiPosture, Carneros-Prado et al., IEEE Access 2024, doi:10.5281/zenodo.14230872, CC BY 4.0"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    L = [f"Kiểm chứng ngoài trên MultiPosture ({info['generated_at']}), sinh bởi tools/external_multiposture.py",
         f"Model: {info['model']} (model của app, train trên 4 người của nhóm, không train lại).",
         f"Dữ liệu: {info['n_frames']} khung, {info['n_subjects']} người ngoài nhóm. Nguồn: {info['source']}.",
         "Lưu ý: tọa độ thế giới chiếu lên khung giả (không phối cảnh, không visibility), mốc từ mọi khung TUP",
         "của mỗi người, không làm mượt; không có HEAD_TILT. Coi là kiểm tra tham khảo, không thay đánh giá trên webcam.",
         "",
         f"Toàn bộ: GOOD/BAD acc {overall['acc_gb']:.3f}, recall GOOD {overall['recall_good']:.3f}, "
         f"recall BAD {overall['recall_bad']:.3f}, F1 4 lớp {overall['f1_4']:.3f}",
         "Theo người (trung bình ± độ lệch chuẩn): " + ", ".join(
             f"{k} {m:.3f} ± {s:.3f}" for k, (m, s) in agg.items()),
         "Recall từng tư thế: " + ", ".join(f"{k} {v:.3f}" for k, v in overall["recall"].items()),
         "", "Ma trận nhầm lẫn (hàng: thật, cột: dự đoán):",
         pd.DataFrame(cm, index=labels, columns=[l[:9] for l in labels]).loc[present].to_string(),
         "", "Theo người (GOOD/BAD acc, F1 4 lớp): " + ", ".join(
             f"{s}: {v['acc_gb']:.2f}/{v['f1_4']:.2f}" for s, v in per.items())]
    # Chẩn đoán lệch miền dữ liệu: so feature lúc ngồi thẳng với dữ liệu nhóm (trung vị khung GOOD của nhóm,
    # tính bằng train_posture_model.build_features: shoulder_tilt 1.95, eye_tilt 2.11, face_scale 0.205)
    g = y == "GOOD"
    med = np.median(X[g], axis=0)
    L += ["", "Vì sao model của app không dùng được trên dataset này: lúc ngồi thẳng, trung vị "
          f"shoulder_tilt {med[0]:.1f}° (nhóm 1.9°), eye_tilt {med[1]:.1f}° (nhóm 2.1°), "
          f"khoảng cách hai mắt / độ rộng vai {med[4]:.3f} (nhóm 0.205).",
          "Camera của dataset đặt chéo và tọa độ thế giới của vùng mặt khác hẳn ảnh webcam trước mặt, nên các",
          "góc nghiêng tuyệt đối bị đọc thành HEAD_TILT. Phần A chỉ cho thấy lệch miền dữ liệu, không đo được độ",
          "chính xác trên người lạ; phần B mới là phép thử phương pháp."]

    # B. Cùng phương pháp (11 feature + mốc theo người + logistic_regression) train lại trên MultiPosture,
    # để riêng từng người: phương pháp có tổng quát ra 13 người lạ không, và cần bao nhiêu người train.
    from train_posture_model import candidates
    rng = np.random.default_rng(0)
    ppl = np.unique(subj)
    loso = np.empty(len(y), dtype=object)
    for s in ppl:
        t = subj == s
        loso[t] = candidates()["logistic_regression"].fit(X[~t], y[~t]).predict(X[t])
    loso_overall = sc(y, loso)
    loso_per = [sc(y[subj == s], loso[subj == s]) for s in ppl]
    curve = []
    for k in (1, 2, 3, 4, 6, 9, 12):
        runs = []
        for s in ppl:
            others = ppl[ppl != s]
            for _ in range(5 if k < 12 else 1):
                tr = np.isin(subj, rng.choice(others, k, replace=False))
                m = candidates()["logistic_regression"].fit(X[tr], y[tr])
                runs.append(sc(y[subj == s], m.predict(X[subj == s])))
        curve.append({"k": k, "n_runs": len(runs),
                      **{f"{key}_mean": float(np.mean([r[key] for r in runs])) for key in ("f1_4", "acc_gb")},
                      **{f"{key}_std": float(np.std([r[key] for r in runs])) for key in ("f1_4", "acc_gb")}})
    info["retrained_loso"] = {"overall": loso_overall,
                              "per_subject_f1_4": [float(r["f1_4"]) for r in loso_per],
                              "learning_curve": curve}
    args.out.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    f1s = [r["f1_4"] for r in loso_per]
    L += ["", "B. Cùng phương pháp, train lại trên MultiPosture, để riêng từng người (13 fold)",
          f"GOOD/BAD acc {loso_overall['acc_gb']:.3f}, recall GOOD {loso_overall['recall_good']:.3f}, "
          f"recall BAD {loso_overall['recall_bad']:.3f}, F1 4 lớp {loso_overall['f1_4']:.3f} "
          f"(theo người {np.mean(f1s):.3f} ± {np.std(f1s):.3f}, thấp nhất {np.min(f1s):.3f})",
          "Recall từng tư thế: " + ", ".join(f"{k} {v:.3f}" for k, v in loso_overall["recall"].items()),
          "Đường cong học (số người train → F1 4 lớp | GOOD/BAD acc trên người để riêng):"]
    L += [f"  {c['k']:>2} người: {c['f1_4_mean']:.3f} ± {c['f1_4_std']:.3f} | "
          f"{c['acc_gb_mean']:.3f} ± {c['acc_gb_std']:.3f}" for c in curve]
    args.out.with_suffix(".txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
