"""Phân tích giới hạn dữ liệu (chỉ dùng dữ liệu đã thu, không thu thêm, không đổi model của app).

Chạy ở thư mục gốc repo:
    python tools/data_limits.py            # ghi results/data_limits.{txt,json}

Ba phần, đều để riêng từng người (người test không có trong dữ liệu train), mô hình
logistic_regression như models/posture6.joblib, mốc hiệu chỉnh lấy như train_posture_model.py:
1. Đường cong học: train trên 1, 2, 3 người (mọi tổ hợp), so với train trên 3 người nhưng
   chỉ giữ một phần số khung. Tách được "thêm người" với "thêm khung".
2. Khoảng tin cậy 95% bằng bootstrap: lấy mẫu lại theo người và theo lượt thu.
3. Độ bền khi camera khác lúc thu: biến đổi landmark (xa/gần, khung 4:3, xoay, nhiễu, dịch
   ghế sau khi hiệu chỉnh) rồi đo lại; thử train kèm dữ liệu tăng cường.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI_ML.posture_features import FEATURE_NAMES, feature_vector, make_baseline, raw_features  # noqa: E402
from train_posture_model import LM_COLS, MERGED_POSTURES, candidates  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

MODEL = "logistic_regression"
SEED = 0


# ---------------------------------------------------------------- dữ liệu

def load(data_dir: Path) -> pd.DataFrame:
    files = sorted(data_dir.glob("*.csv"))
    df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True)
    df = df.copy()
    df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
    df["posture"] = df["posture"].replace(MERGED_POSTURES)
    return df


def arrays(df: pd.DataFrame) -> np.ndarray:
    return df[LM_COLS].to_numpy(np.float64).reshape(len(df), 33, 4)


def raws_of(arrs: np.ndarray, w: np.ndarray, h: np.ndarray):
    return [raw_features(a, int(wi), int(hi)) for a, wi, hi in zip(arrs, w, h)]


def features(raws, labels, files, persons, base_raws=None):
    """Vector feature với mốc từ khung GOOD của cùng file (như train_posture_model.build_features).

    base_raws: nếu có, mốc lấy từ danh sách này (ví dụ landmark trước khi dịch ghế), còn
    feature lấy từ raws. Trả về X và mặt nạ các khung hợp lệ.
    """
    base_raws = raws if base_raws is None else base_raws
    ok = np.array([r is not None and b is not None for r, b in zip(raws, base_raws)])
    X = np.full((len(raws), len(FEATURE_NAMES)), np.nan)
    person_good = {p: [base_raws[i] for i in np.where((persons == p) & ok)[0] if labels[i] == "GOOD"]
                   for p in np.unique(persons)}
    for f in np.unique(files):
        idx = np.where((files == f) & ok)[0]
        if len(idx) == 0:
            continue
        # Như train_posture_model.build_features: GOOD của file, không có thì GOOD của người đó
        good = ([base_raws[i] for i in idx if labels[i] == "GOOD"]
                or person_good[persons[idx[0]]] or [base_raws[i] for i in idx])
        base = make_baseline(good)
        for i in idx:
            X[i] = feature_vector(raws[i], base)
    return X, ok


# ---------------------------------------------------------------- biến đổi landmark

def transform(arrs, w, h, *, scale=1.0, dx=0.0, aspect=None, roll_deg=0.0, noise_px=0.0, rng=None):
    """Biến đổi tọa độ chuẩn hoá [0,1] như khi camera đặt khác đi.

    scale > 1: người gần camera hơn (to ra quanh tâm khung); dx: dịch ngang (theo chiều rộng);
    aspect: cắt giữa khung về tỉ lệ này (ví dụ 4/3); roll_deg: camera xoay; noise_px: nhiễu Gauss.
    """
    a = arrs.copy()
    W = w.astype(np.float64)
    H = h.astype(np.float64)
    px = a[:, :, 0] * W[:, None]
    py = a[:, :, 1] * H[:, None]
    cx, cy = W[:, None] / 2, H[:, None] / 2
    px, py = cx + (px - cx) * scale, cy + (py - cy) * scale
    if roll_deg:
        t = np.deg2rad(roll_deg)
        rx, ry = px - cx, py - cy
        px, py = cx + rx * np.cos(t) - ry * np.sin(t), cy + rx * np.sin(t) + ry * np.cos(t)
    px = px + dx * W[:, None]
    if noise_px:
        px = px + rng.normal(0, noise_px, px.shape)
        py = py + rng.normal(0, noise_px, py.shape)
    W2 = W.copy()
    if aspect is not None:
        W2 = np.minimum(W, np.round(H * aspect))
        px = px - (W - W2)[:, None] / 2
    a[:, :, 0] = px / W2[:, None]
    a[:, :, 1] = py / H[:, None]
    return a, W2.astype(int), h


# ---------------------------------------------------------------- đo

def scores(y, pred):
    yb, pb = y == "GOOD", pred == "GOOD"
    return {"f1_5": float(f1_score(y, pred, average="macro", labels=sorted(set(y)))),
            "acc_gb": float(np.mean(yb == pb)),
            "recall_good": float(np.mean(pb[yb])) if yb.any() else float("nan"),
            "recall_bad": float(np.mean(~pb[~yb])) if (~yb).any() else float("nan")}


def lopo_predict(X, y, persons, X_test=None, extra=None):
    """Để riêng từng người. X_test: feature khác cho người test (khi đổi điều kiện camera).
    extra: (X_aug, y_aug, persons_aug) thêm vào dữ liệu train (tăng cường)."""
    X_test = X if X_test is None else X_test
    pred = np.empty(len(y), dtype=object)
    for p in np.unique(persons):
        test = persons == p
        Xtr, ytr = X[~test], y[~test]
        if extra is not None:
            Xa, ya, pa = extra
            Xtr, ytr = np.vstack([Xtr, Xa[pa != p]]), np.concatenate([ytr, ya[pa != p]])
        model = candidates()[MODEL].fit(Xtr, ytr)
        pred[test] = model.predict(X_test[test])
    return pred


def learning_curve(X, y, persons, rng):
    ppl = sorted(np.unique(persons))
    rows = []
    for test_p in ppl:
        others = [p for p in ppl if p != test_p]
        test = persons == test_p
        for k in range(1, len(others) + 1):
            for combo in itertools.combinations(others, k):
                tr = np.isin(persons, combo)
                model = candidates()[MODEL].fit(X[tr], y[tr])
                rows.append({"test": test_p, "k": k, "train": "+".join(combo), "n_train": int(tr.sum()),
                             **scores(y[test], model.predict(X[test]))})
        # Cùng 3 người nhưng ít khung hơn: lấy ngẫu nhiên theo tỉ lệ (giữ tỉ lệ từng người)
        tr_all = np.where(~test)[0]
        for frac in (0.1, 0.25, 0.5):
            for rep in range(3):
                pick = rng.choice(tr_all, int(len(tr_all) * frac), replace=False)
                model = candidates()[MODEL].fit(X[pick], y[pick])
                rows.append({"test": test_p, "k": f"3 người, {int(frac * 100)}% khung", "train": f"rep{rep}",
                             "n_train": int(len(pick)), **scores(y[test], model.predict(X[test]))})
    return pd.DataFrame(rows)


def bootstrap(y, pred, groups, n=2000, rng=None):
    """Khoảng tin cậy 95% bằng cách lấy mẫu lại các nhóm (người hoặc lượt) có hoàn lại."""
    uniq = np.unique(groups)
    idx_of = {g: np.where(groups == g)[0] for g in uniq}
    out = {"f1_5": [], "acc_gb": []}
    for _ in range(n):
        idx = np.concatenate([idx_of[g] for g in rng.choice(uniq, len(uniq), replace=True)])
        s = scores(y[idx], pred[idx])
        out["f1_5"].append(s["f1_5"])
        out["acc_gb"].append(s["acc_gb"])
    return {k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for k, v in out.items()}


# ---------------------------------------------------------------- chính

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=ROOT / "data/posture_landmarks_6")
    ap.add_argument("--out", type=Path, default=ROOT / "results/data_limits")
    args = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(SEED)

    df = load(args.data)
    A = arrays(df)
    W, H = df["frame_w"].to_numpy(), df["frame_h"].to_numpy()
    y_all, files_all = df["posture"].to_numpy(object), df["file"].to_numpy(object)
    persons_all = df["person"].to_numpy(object)
    raws = raws_of(A, W, H)
    X_all, ok = features(raws, y_all, files_all, persons_all)
    X, y, persons = X_all[ok], y_all[ok], df["person"].to_numpy(object)[ok]
    luot = df["lượt"].to_numpy(object)[ok]
    print(f"Đã nạp {len(y)} khung hợp lệ, {len(np.unique(persons))} người, {len(np.unique(luot))} lượt")
    info = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "model": MODEL,
            "n_frames": int(len(y)), "persons": sorted(np.unique(persons).tolist()),
            "n_sessions": int(len(np.unique(luot)))}

    # 1. Đường cong học
    lc = learning_curve(X, y, persons, rng)
    lc_sum = (lc.groupby("k", sort=False)
              .agg(n_runs=("f1_5", "size"), n_train=("n_train", "mean"),
                   f1_5=("f1_5", "mean"), f1_5_std=("f1_5", "std"),
                   acc_gb=("acc_gb", "mean"), acc_gb_std=("acc_gb", "std"),
                   f1_5_min=("f1_5", "min")))
    info["learning_curve"] = lc_sum.reset_index().to_dict("records")
    info["learning_curve_runs"] = lc.to_dict("records")
    print("\n1. Đường cong học\n" + lc_sum.round(3).to_string())

    # 2. Bootstrap
    pred = lopo_predict(X, y, persons)
    base = scores(y, pred)
    per_person = {p: scores(y[persons == p], pred[persons == p]) for p in np.unique(persons)}
    ci_person = bootstrap(y, pred, persons, rng=rng)
    ci_luot = bootstrap(y, pred, luot, rng=rng)
    info["lopo"] = base
    info["lopo_per_person"] = per_person
    info["ci95_by_person"] = ci_person
    info["ci95_by_session"] = ci_luot
    print(f"\n2. LOPO: F1 5 lớp {base['f1_5']:.3f}, GOOD/BAD acc {base['acc_gb']:.3f}")
    print(f"   KTC 95% theo người: F1 {ci_person['f1_5']}, acc {ci_person['acc_gb']}")
    print(f"   KTC 95% theo lượt:  F1 {ci_luot['f1_5']}, acc {ci_luot['acc_gb']}")

    # 3. Độ bền với điều kiện camera
    # (tên, tham số biến đổi, True nếu mốc hiệu chỉnh lấy TRƯỚC khi biến đổi = đổi sau khi hiệu chỉnh)
    scen = [
        ("xa camera hơn 20% (cả phiên)", dict(scale=0.8), False),
        ("gần camera hơn 25% (cả phiên)", dict(scale=1.25), False),
        ("khung 4:3 thay 16:9 (cả phiên)", dict(aspect=4 / 3), False),
        ("camera xoay 5 độ (cả phiên)", dict(roll_deg=5.0), False),
        ("nhiễu landmark 3 px", dict(noise_px=3.0), False),
        ("lùi ghế 10% sau khi hiệu chỉnh", dict(scale=0.9), True),
        ("kéo ghế gần 10% sau khi hiệu chỉnh", dict(scale=1.1), True),
        ("dịch ngang 5% sau khi hiệu chỉnh", dict(dx=0.05), True),
    ]
    test_feats = {}
    for name, kw, after_calib in scen:
        At, Wt, Ht = transform(A, W, H, rng=rng, **kw)
        r2 = raws_of(At, Wt, Ht)
        Xt, okt = features(r2, y_all, files_all, persons_all, base_raws=raws if after_calib else None)
        Xt = Xt[ok]
        bad_rows = np.isnan(Xt).any(axis=1)
        Xt[bad_rows] = X[bad_rows]      # khung mất landmark khi biến đổi: giữ nguyên (hiếm)
        test_feats[name] = (Xt, int(bad_rows.sum()))

    # Tăng cường khi train: thêm bản sao xa/gần/xoay/nhiễu/dịch (mốc theo đúng cách tương ứng)
    aug_X, aug_y, aug_p = [], [], []
    for kw, after_calib in [(dict(scale=0.85), False), (dict(scale=1.15), False),
                            (dict(roll_deg=-3.0), False), (dict(noise_px=2.0), False),
                            (dict(scale=0.95), True), (dict(scale=1.05), True), (dict(dx=-0.03), True)]:
        At, Wt, Ht = transform(A, W, H, rng=rng, **kw)
        Xa, oka = features(raws_of(At, Wt, Ht), y_all, files_all, persons_all, base_raws=raws if after_calib else None)
        keep = ok & oka & ~np.isnan(Xa).any(axis=1)
        aug_X.append(Xa[keep]), aug_y.append(y_all[keep]), aug_p.append(persons_all[keep])
    extra = (np.vstack(aug_X), np.concatenate(aug_y), np.concatenate(aug_p))

    rob = []
    pred_aug_clean = lopo_predict(X, y, persons, extra=extra)
    rob.append({"scenario": "như lúc thu (không đổi)", "lost": 0, "plain": base, "augmented": scores(y, pred_aug_clean)})
    for name, (Xt, lost) in test_feats.items():
        rob.append({"scenario": name, "lost": lost,
                    "plain": scores(y, lopo_predict(X, y, persons, X_test=Xt)),
                    "augmented": scores(y, lopo_predict(X, y, persons, X_test=Xt, extra=extra))})
    info["robustness"] = rob
    info["augmentation"] = ("train thêm bản sao: xa 15%, gần 15%, xoay -3 độ, nhiễu 2 px (cả phiên); "
                            "lùi 5%, gần 5%, dịch 3% (sau khi hiệu chỉnh). Biến đổi khi test khác biến đổi khi train.")
    print("\n3. Độ bền (F1 5 lớp / GOOD-BAD acc; thường → có tăng cường)")
    for r in rob:
        p, a = r["plain"], r["augmented"]
        print(f"   {r['scenario']:<40} {p['f1_5']:.3f}/{p['acc_gb']:.3f} → {a['f1_5']:.3f}/{a['acc_gb']:.3f}")

    info["runtime_s"] = round(time.time() - t0, 1)
    write(args.out, info, lc_sum)
    print(f"\n[✓] Đã ghi {args.out}.txt / .json ({info['runtime_s']} s)")


def write(stem: Path, info: dict, lc_sum: pd.DataFrame):
    stem.parent.mkdir(parents=True, exist_ok=True)
    stem.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=2, default=str),
                                         encoding="utf-8")
    L = [f"Phân tích giới hạn dữ liệu ({info['generated_at']}), sinh bởi tools/data_limits.py",
         f"Dữ liệu: {info['n_frames']} khung, {len(info['persons'])} người ({', '.join(info['persons'])}), "
         f"{info['n_sessions']} lượt; mô hình {info['model']}; người test luôn không có trong dữ liệu train.",
         "Số liệu theo từng khung, mốc hiệu chỉnh từ mọi khung GOOD của file (như train_posture_model.py),",
         "chưa làm mượt 2 s: so sánh tương đối giữa các dòng, không thay cho results/app_sim_after.txt.",
         "",
         "1. Đường cong học (trung bình ± độ lệch chuẩn qua người test và tổ hợp người train)",
         f"{'Dữ liệu train':<26}{'số lần':>7}{'số khung':>10}{'F1 5 lớp':>16}{'F1 thấp nhất':>14}{'GOOD/BAD acc':>16}"]
    for k, r in lc_sum.iterrows():
        label = f"{k} người" if isinstance(k, (int, np.integer)) else str(k)
        L.append(f"{label:<26}{int(r.n_runs):>7}{r.n_train:>10.0f}{r.f1_5:>9.3f} ± {r.f1_5_std:.3f}"
                 f"{r.f1_5_min:>14.3f}{r.acc_gb:>9.3f} ± {r.acc_gb_std:.3f}")
    b, cp, cl = info["lopo"], info["ci95_by_person"], info["ci95_by_session"]
    L += ["", "2. Khoảng tin cậy 95% (bootstrap 2000 lần, để riêng từng người)",
          f"F1 5 lớp {b['f1_5']:.3f}: theo người [{cp['f1_5'][0]:.3f}, {cp['f1_5'][1]:.3f}], "
          f"theo lượt [{cl['f1_5'][0]:.3f}, {cl['f1_5'][1]:.3f}]",
          f"GOOD/BAD acc {b['acc_gb']:.3f}: theo người [{cp['acc_gb'][0]:.3f}, {cp['acc_gb'][1]:.3f}], "
          f"theo lượt [{cl['acc_gb'][0]:.3f}, {cl['acc_gb'][1]:.3f}]",
          "Theo người: chỉ có 4 người nên khoảng này rộng và vẫn lạc quan; theo lượt: hẹp hơn nhưng bỏ qua",
          "việc các lượt của cùng một người giống nhau.",
          "Từng người: " + ", ".join(f"{p} {s['f1_5']:.3f}" for p, s in info["lopo_per_person"].items()),
          "", "3. Độ bền khi camera khác lúc thu (F1 5 lớp | GOOD/BAD acc | recall GOOD)",
          f"{'Kịch bản':<40}{'thường':>26}{'có tăng cường':>28}"]
    for r in info["robustness"]:
        p, a = r["plain"], r["augmented"]
        L.append(f"{r['scenario']:<40}{p['f1_5']:>8.3f} | {p['acc_gb']:.3f} | {p['recall_good']:.3f}"
                 f"{a['f1_5']:>10.3f} | {a['acc_gb']:.3f} | {a['recall_good']:.3f}")
    L += [f"Tăng cường: {info['augmentation']}"]
    stem.with_suffix(".txt").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
