"""So sánh posture6 với các baseline trên cùng bộ dữ liệu data/posture_landmarks_6.

Chấm từng khung, không làm mượt; mô hình học máy để riêng từng người (LOPO).
- Luật V0 dùng ngưỡng của app: nghiêng vai > 12 độ hoặc nghiêng mắt > 15 độ là BAD, không cần huấn luyện.
- 5 đặc trưng: năm đặc trưng hình học đầu trong FEATURE_NAMES, không dùng mốc cá nhân.
Chạy ở thư mục gốc repo: python reports/latex/data/baseline_same_data.py
"""
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict  # noqa: E402
from AI_ML.model_service import RuleBasedPostureClassifier  # noqa: E402
from AI_ML.posture_features import FEATURE_NAMES  # noqa: E402
from train_posture_model import MERGED_POSTURES, build_features, candidates  # noqa: E402

files = sorted((ROOT / "data/posture_landmarks_6").glob("*.csv"))
df = pd.concat([pd.read_csv(f).assign(file=f.stem) for f in files], ignore_index=True).copy()
df["take"] = df["file"] + ":" + df["session_id"].astype(str)
df["posture"] = df["posture"].replace(MERGED_POSTURES)
X, y, sub = build_features(df, "posture", "person", "file")
person = sub["person"].to_numpy()
good = y == "GOOD"


def lopo(cols):
    return cross_val_predict(candidates()["logistic_regression"], X[:, :cols], y,
                             groups=person, cv=LeaveOneGroupOut())


rule = RuleBasedPostureClassifier()
tilt = np.abs(X[:, [FEATURE_NAMES.index("shoulder_tilt_deg"), FEATURE_NAMES.index("eye_tilt_deg")]])
v0 = ~((tilt[:, 0] > rule.shoulder_threshold_deg) | (tilt[:, 1] > rule.eye_threshold_deg))
lr5, lr11 = lopo(5), lopo(len(FEATURE_NAMES))

out = [f"Sinh bởi reports/latex/data/baseline_same_data.py; {len(y)} khung, {len(files)} tệp (buổi thu), "
       f"{sub['take'].nunique()} lượt, {len(np.unique(person))} người; BAD chiếm {np.mean(~good):.3f}", "",
       f"{'Phương pháp':<24}{'acc':>7}{'F1 G/B':>8}{'R GOOD':>8}{'R BAD':>8}{'F1 5 lớp':>10}"]
for name, pred, five in (("Luôn đoán BAD", np.zeros(len(y), bool), None), ("Luật V0", v0, None),
                         ("LR, 5 đặc trưng", lr5 == "GOOD", lr5), ("LR, 11 đặc trưng", lr11 == "GOOD", lr11)):
    f5 = "-" if five is None else f"{f1_score(y, five, average='macro'):.3f}"
    out.append(f"{name:<24}{np.mean(pred == good):>7.3f}{f1_score(good, pred, average='macro'):>8.3f}"
               f"{pred[good].mean():>8.3f}{(~pred[~good]).mean():>8.3f}{f5:>10}")
out += ["", "Người có dữ liệu theo ánh sáng:"]
light = sub["file"].str.extract(r"^p\d+_(.+)_\d{8}_\d{6}$")[0]
for name, g in sub.groupby(light):
    out.append(f"   {name}: {', '.join(sorted(g['person'].unique()))} ({len(g)} khung)")
text = "\n".join(out) + "\n"
(Path(__file__).parent / "baseline_same_data.txt").write_text(text, encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
print(text)
