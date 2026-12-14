"""So sánh có và không hiệu chỉnh theo người, và giá trị điển hình của đặc trưng theo từng tư thế.

Để riêng từng người, chấm từng khung, Logistic Regression như models/posture6.joblib.
- mốc riêng: trung vị các khung GOOD trong cùng tệp của chính người đó (như train_posture_model.py);
- mốc chung: trung vị các khung GOOD của những người huấn luyện, tức là không hiệu chỉnh theo người.
Chạy ở thư mục gốc repo: python reports/latex/data/calib_compare.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from AI_ML.posture_features import FEATURE_NAMES, feature_vector, make_baseline  # noqa: E402
from data_limits import MODEL, arrays, features, load, raws_of, scores  # noqa: E402
from train_posture_model import candidates  # noqa: E402

df = load(ROOT / "data/posture_landmarks_6")
y, f, p = (df[c].to_numpy(object) for c in ("posture", "file", "person"))
raws = raws_of(arrays(df), df.frame_w.to_numpy(), df.frame_h.to_numpy())
X, ok = features(raws, y, f, p)
own, common = np.empty(len(y), object), np.empty(len(y), object)
for q in np.unique(p):
    tr, te = ok & (p != q), ok & (p == q)
    own[te] = candidates()[MODEL].fit(X[tr], y[tr]).predict(X[te])
    base = make_baseline([raws[i] for i in np.where(tr & (y == "GOOD"))[0]])
    Z = np.array([feature_vector(r, base) if r is not None else np.full(len(FEATURE_NAMES), np.nan) for r in raws])
    common[te] = candidates()[MODEL].fit(Z[tr], y[tr]).predict(Z[te])

out = [f"Sinh bởi reports/latex/data/calib_compare.py; {ok.sum()} khung, {len(np.unique(p))} người", "",
       "1. Có và không hiệu chỉnh theo người"]
for name, pred in (("mốc riêng", own), ("mốc chung", common)):
    s = scores(y[ok], pred[ok])
    out.append(f"{name}: F1 5 lớp {s['f1_5']:.3f} | GOOD/BAD acc {s['acc_gb']:.3f} | recall GOOD {s['recall_good']:.3f} | recall BAD {s['recall_bad']:.3f}")
    for q in np.unique(p):
        m = ok & (p == q)
        t = scores(y[m], pred[m])
        out.append(f"   {q}: F1 {t['f1_5']:.3f} | recall GOOD {t['recall_good']:.3f} | recall BAD {t['recall_bad']:.3f}")
out += ["", "2. Trung vị [tứ phân vị 25, 75] của đặc trưng theo tư thế (mốc riêng)"]
T = pd.DataFrame(X[ok], columns=FEATURE_NAMES)
T["posture"] = y[ok]
for c in FEATURE_NAMES:
    out.append(c)
    for name, g in T.groupby("posture")[c]:
        a, b, d = np.percentile(g, [25, 50, 75])
        out.append(f"   {name:<13} {b:6.2f} [{a:.2f}, {d:.2f}]")
text = "\n".join(out) + "\n"
(Path(__file__).parent / "calib_compare.txt").write_text(text, encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
print(text)
