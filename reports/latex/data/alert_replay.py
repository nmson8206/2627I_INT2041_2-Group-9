"""Mô phỏng độ trễ nhắc và nhắc sai trên dữ liệu điểm mốc đã thu (không mở webcam).

Để riêng từng người: mô hình huấn luyện trên 3 người, phát lại từng đoạn 30 giây của người còn lại
qua Posture6Classifier + AlertPolicy của ứng dụng. Trước mỗi đoạn là 8 giây ngồi đúng của chính
người đó để hiệu chỉnh. Đoạn GOOD dùng làm đoạn hiệu chỉnh thì bỏ 8 giây đầu khi tính nhắc sai.
Chạy ở thư mục gốc repo: python reports/latex/data/alert_replay.py
"""
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import joblib  # noqa: E402
import pandas as pd  # noqa: E402
from evaluate_app import (FEATURE_NAMES, MERGED_POSTURES, PREFIX_SECONDS, TRAIN_POSTURES,  # noqa: E402
                          Posture6Classifier, build_features, candidates, prefix_for, shifted, to_packets)
from backend.alert_policy import AlertPolicy  # noqa: E402

PRESETS = {"Nhạy": (3, 10), "Cân bằng": (5, 30), "Ít làm phiền": (10, 60)}

df = pd.concat([pd.read_csv(f).assign(file=f.stem)
                for f in sorted((ROOT / "data/posture_landmarks_6").glob("*.csv"))], ignore_index=True).copy()
df["lượt"] = df["file"] + ":" + df["session_id"].astype(str)
df["posture"] = df["posture"].replace(MERGED_POSTURES)
X, y, sub = build_features(df, "posture", "person", "file")
rows = []
with tempfile.TemporaryDirectory() as tmp:
    for person in sorted(sub["person"].unique()):
        test = sub["person"].values == person
        model = Path(tmp) / f"{person}.joblib"
        joblib.dump({"pipeline": candidates()["logistic_regression"].fit(X[~test], y[~test]),
                     "labels": TRAIN_POSTURES, "feature_names": list(FEATURE_NAMES)}, model)
        pdf = sub[test]
        for (file, lượt), seg in pdf.groupby(["file", "lượt"], sort=True):
            seg = seg.sort_values("timestamp")
            posture = seg["posture"].iloc[0]
            prefix = prefix_for(pdf, "GOOD", file)
            if posture == "GOOD" and prefix["lượt"].iloc[0] == lượt:
                seg = seg[seg["timestamp"] - seg["timestamp"].iloc[0] > PREFIX_SECONDS]
            clf = Posture6Classifier(model_path=model)
            clf.recalibrate()
            stream = to_packets(seg)
            start = stream[0].timestamp
            policies = {k: AlertPolicy(*v) for k, v in PRESETS.items()}
            for p in shifted(to_packets(prefix), start):
                r = clf.analyze(p)
                for pol in policies.values():
                    pol.update(r, now=p.timestamp)
            hits = {k: [] for k in PRESETS}
            for p in stream:
                r = clf.analyze(p)
                for k, pol in policies.items():
                    if pol.update(r, now=p.timestamp):
                        hits[k].append((p.timestamp - start, r.posture_type))
            for k, h in hits.items():
                rows.append({"person": person, "posture": posture, "preset": k,
                             "dur": stream[-1].timestamp - start, "n": len(h),
                             "delay": h[0][0] if h else None, "type_ok": bool(h) and h[0][1] == posture})
d = pd.DataFrame(rows)
out = [f"Sinh bởi reports/latex/data/alert_replay.py; {len(d) // 3} đoạn, {d['person'].nunique()} người"]
for k in PRESETS:
    s = d[d.preset == k]
    b, g = s[s.posture != "GOOD"], s[s.posture == "GOOD"]
    dl = b.delay.dropna()
    out.append(f"\n[{k} T={PRESETS[k][0]} C={PRESETS[k][1]}]")
    out.append(f"BAD: {len(b)} đoạn, có nhắc {len(dl)} ({len(dl)/len(b):.1%}); trễ trung vị {statistics.median(dl):.2f}s, "
               f"P90 {dl.quantile(.9):.2f}s, lớn nhất {dl.max():.2f}s; nhắc lần đầu đúng kiểu {int(b.type_ok.sum())}/{len(dl)}")
    out.append(f"GOOD: {len(g)} đoạn, {g.dur.sum()/60:.2f} phút; có nhắc sai {int((g.n > 0).sum())} đoạn, tổng {g.n.sum()} lần")
    for name, grp in b.groupby("posture"):
        out.append(f"   {name:<13} có nhắc {grp.delay.notna().sum()}/{len(grp)}, trễ trung vị {grp.delay.median():.2f}s")
    for name, grp in s.groupby("person"):
        gg, bb = grp[grp.posture == "GOOD"], grp[grp.posture != "GOOD"]
        out.append(f"   {name}: BAD có nhắc {bb.delay.notna().sum()}/{len(bb)}; GOOD nhắc sai {(gg.n > 0).sum()}/{len(gg)}"
                   f", {gg.n.sum()} lần trong {gg.dur.sum()/60:.2f} phút")
    hit = b.assign(h=b.delay.notna()).groupby("person").h.mean().mean()
    out.append(f"   Đoạn BAD có nhắc, trung bình theo người: {hit:.1%}; "
               f"nhắc sai {g.n.sum()/(g.dur.sum()/60):.2f} lần/phút ngồi đúng; "
               f"tổng lời nhắc: {b.n.sum()} khi BAD, {g.n.sum()} khi GOOD")
text = "\n".join(out) + "\n"
(Path(__file__).parent / "alert_replay.txt").write_text(text, encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
print(text)
