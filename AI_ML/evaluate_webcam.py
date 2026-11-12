"""Đánh giá mô hình feature hình học trên dữ liệu webcam, số liệu dùng cho báo cáo.

Khác với báo cáo lúc train (chỉ một cặp lượt thu), file này đo trên mọi cặp lượt
GOOD + BAD để riêng, so với luật V0, và mô phỏng đổi khung hình để phát hiện mô
hình phụ thuộc cách đặt camera. Chạy riêng, không ghi đè model:
    python -m AI_ML.evaluate_webcam [file.csv ...]

Kết quả lưu vào reports/geometric_posture_cv.json và .txt.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import time
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np
from sklearn.metrics import f1_score, recall_score

from AI_ML.baseline_model import (
    DEFAULT_GEOMETRIC_MODEL,
    DEFAULT_WEBCAM_DATA_DIR,
    EVAL_SMOOTH_WINDOW,
    LABELS,
    TrainedModel,
    _geometric_candidates,
    predict_proba_bad,
)
from AI_ML.evaluator import DEFAULT_REPORT_DIR, evaluate_arrays
from AI_ML.feature_builder import GEOMETRIC_FEATURE_NAMES, build_geometric_features

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ngưỡng của RuleBasedPostureClassifier trong model_service
RULE_SHOULDER_DEG = 12.0
RULE_EYE_DEG = 15.0


@dataclass
class RawSessions:
    landmarks: np.ndarray    # (n, 33, 4): x, y, z, visibility
    frame_sizes: np.ndarray  # (n, 2): rộng, cao
    y: np.ndarray            # 0 = GOOD, 1 = BAD
    groups: np.ndarray       # "<file>:<session_id>"


def load_raw_sessions(csv_paths: Sequence[str | Path]) -> RawSessions:
    """Đọc landmarks thô để còn biến đổi được khung hình trước khi tính feature."""
    import pandas as pd

    lm_cols = [f"lm{i}_{c}" for i in range(33) for c in ("x", "y", "z", "v")]
    parts = []
    for path in csv_paths:
        df = pd.read_csv(path)
        df = df[df["label"].isin(LABELS)]
        parts.append((
            df[lm_cols].to_numpy(dtype=np.float32).reshape(-1, 33, 4),
            df[["frame_w", "frame_h"]].to_numpy(dtype=np.int64),
            df["label"].map(LABELS.index).to_numpy(dtype=np.int64),
            np.asarray([f"{Path(path).stem}:{s}" for s in df["session_id"]]),
        ))
    if not parts:
        raise ValueError("Không có file CSV nào để đánh giá")
    return RawSessions(*(np.concatenate(column) for column in zip(*parts)))


def build_feature_matrix(
    raw: RawSessions,
    transform: Callable[[np.ndarray], np.ndarray] | None = None,
    frame_size: Tuple[int, int] | None = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Trả (X, mask): mask đánh dấu các mẫu tính được feature."""
    rows, mask = [], np.zeros(len(raw.y), dtype=bool)
    for i, (arr, size) in enumerate(zip(raw.landmarks, raw.frame_sizes)):
        arr = arr if transform is None else transform(arr.copy())
        vec = build_geometric_features(arr, tuple(frame_size or size))
        if vec is not None:
            rows.append(vec)
            mask[i] = True
    if not rows:
        raise ValueError("Không tính được feature cho mẫu nào")
    return np.stack(rows), mask


def rule_predict(X: np.ndarray) -> np.ndarray:
    """Luật V0: nghiêng vai hoặc nghiêng mắt quá ngưỡng là BAD."""
    shoulder = X[:, GEOMETRIC_FEATURE_NAMES.index("shoulder_tilt_deg")]
    eye = X[:, GEOMETRIC_FEATURE_NAMES.index("eye_tilt_deg")]
    return ((shoulder > RULE_SHOULDER_DEG) | (eye > RULE_EYE_DEG)).astype(np.int64)


def _session_pairs(y: np.ndarray, groups: np.ndarray) -> List[Tuple[str, str]]:
    good = sorted(set(groups[y == LABELS.index("GOOD")].tolist()))
    bad = sorted(set(groups[y == LABELS.index("BAD")].tolist()))
    if len(good) < 2 or len(bad) < 2:
        raise ValueError("Mỗi nhãn cần ít nhất 2 lượt thu để để riêng từng cặp")
    return list(product(good, bad))


def _quiet_report(model: TrainedModel, X, y, groups, smooth_window: int = 1):
    with contextlib.redirect_stdout(io.StringIO()):
        return evaluate_arrays(model, X, y, groups, report_dir=None, smooth_window=smooth_window)


def _summarize(rows: List[Dict[str, float]]) -> Dict[str, float]:
    summary = {key: round(float(np.mean([r[key] for r in rows])), 4) for key in rows[0]}
    summary["f1_macro_min"] = round(float(min(r["f1_macro"] for r in rows)), 4)
    return summary


def cross_session(X: np.ndarray, y: np.ndarray, groups: np.ndarray) -> Dict[str, Dict]:
    """Với mỗi mô hình, lần lượt để riêng từng cặp lượt GOOD + BAD làm tập test."""
    results = {}
    pairs = _session_pairs(y, groups)
    for name in _geometric_candidates():
        per_frame, smoothed = [], []
        for pair in pairs:
            is_test = np.isin(groups, pair)
            pipeline = _geometric_candidates()[name].fit(X[~is_test], y[~is_test])
            model = TrainedModel(pipeline=pipeline, feature_dim=X.shape[1], feature_type="geometric")
            for rows, window in ((per_frame, 1), (smoothed, EVAL_SMOOTH_WINDOW)):
                report = _quiet_report(model, X[is_test], y[is_test], groups[is_test], window)
                rows.append({
                    "f1_macro": report.macro_f1,
                    "good_precision": report.per_label["GOOD"]["precision"],
                    "good_recall": report.per_label["GOOD"]["recall"],
                    "bad_precision": report.per_label["BAD"]["precision"],
                    "bad_recall": report.per_label["BAD"]["recall"],
                })
        results[name] = {"per_frame": _summarize(per_frame), "smoothed": _summarize(smoothed)}
    return results


def evaluate_rule(X: np.ndarray, y: np.ndarray, groups: np.ndarray) -> Dict[str, float]:
    """Luật V0 trên cùng các cặp lượt, từng khung hình (luật không làm mượt)."""
    pred = rule_predict(X)
    bad = LABELS.index("BAD")
    rows = []
    for pair in _session_pairs(y, groups):
        is_test = np.isin(groups, pair)
        rows.append({
            "f1_macro": float(f1_score(y[is_test], pred[is_test], average="macro", zero_division=0)),
            "good_recall": float(recall_score(y[is_test], pred[is_test], pos_label=1 - bad, zero_division=0)),
            "bad_recall": float(recall_score(y[is_test], pred[is_test], pos_label=bad, zero_division=0)),
        })
    return _summarize(rows)


def _crop_to_4_3(arr: np.ndarray) -> np.ndarray:
    """Cùng cảnh 16:9 bị cắt thành 4:3: x giãn ra quanh tâm ảnh."""
    arr[:, 0] = 0.5 + (arr[:, 0] - 0.5) * (16 / 9) / (4 / 3)
    return arr


def _zoom(scale: float) -> Callable[[np.ndarray], np.ndarray]:
    """Phóng to quanh tâm ảnh, giống người ngồi gần hoặc xa camera hơn."""
    def transform(arr: np.ndarray) -> np.ndarray:
        arr[:, :2] = 0.5 + (arr[:, :2] - 0.5) * scale
        return arr
    return transform


FRAMINGS = {
    "Như lúc thu": (None, None),
    "Khung 4:3, 640x480": (_crop_to_4_3, (640, 480)),
    "Ngồi xa hơn 20%": (_zoom(0.8), None),
    "Ngồi gần hơn 15%": (_zoom(1.15), None),
}


def evaluate_framings(raw: RawSessions, X: np.ndarray, y: np.ndarray) -> Dict[str, Dict[str, float]]:
    """Mô hình dùng cho app qua các kiểu khung hình. Đo trên chính dữ liệu đã học,
    nên chỉ dùng để xem kết quả có ổn định không, không phải độ chính xác thật."""
    pipeline = _geometric_candidates()[DEFAULT_GEOMETRIC_MODEL].fit(X, y)
    model = TrainedModel(pipeline=pipeline, feature_dim=X.shape[1], feature_type="geometric")
    results = {}
    for name, (transform, frame_size) in FRAMINGS.items():
        X_view, mask = build_feature_matrix(raw, transform, frame_size)
        pred = (predict_proba_bad(model, X_view) >= 0.5).astype(np.int64)
        truth = raw.y[mask]
        results[name] = {
            "n_samples": int(mask.sum()),
            "good_recall": round(float((pred[truth == 0] == 0).mean()), 4),
            "bad_recall": round(float((pred[truth == 1] == 1).mean()), 4),
        }
    return results


def to_text(result: Dict) -> str:
    lines = [
        f"Số mẫu: {result['n_samples']}, {result['n_sessions']} lượt thu, "
        f"{result['n_pairs']} cặp lượt GOOD + BAD để riêng",
        f"Mô hình dùng cho app: {result['app_model']}",
        f"Feature: {', '.join(result['feature_names'])}",
        "",
        f"Làm mượt {EVAL_SMOOTH_WINDOW} mẫu (2 giây), trung bình các cặp:",
        f"{'Mô hình':<21} {'F1':>6} {'F1 min':>7} {'P GOOD':>7} {'R GOOD':>7} {'P BAD':>7} {'R BAD':>7} {'F1 từng khung':>14}",
    ]
    for name, m in result["cross_session"].items():
        s = m["smoothed"]
        lines.append(
            f"{name:<21} {s['f1_macro']:>6.3f} {s['f1_macro_min']:>7.3f} "
            f"{s['good_precision']:>7.3f} {s['good_recall']:>7.3f} "
            f"{s['bad_precision']:>7.3f} {s['bad_recall']:>7.3f} {m['per_frame']['f1_macro']:>14.3f}"
        )
    rule = result["rule_v0"]
    lines += [
        "",
        f"Luật V0 (từng khung, không làm mượt): F1 {rule['f1_macro']:.3f}, "
        f"thấp nhất {rule['f1_macro_min']:.3f}, R GOOD {rule['good_recall']:.3f}, R BAD {rule['bad_recall']:.3f}",
        "",
        "Đổi khung hình (mô phỏng trên dữ liệu đã học, chỉ để xem độ ổn định):",
    ]
    for name, m in result["framings"].items():
        lines.append(f"  {name:<20} R GOOD {m['good_recall']:.3f} | R BAD {m['bad_recall']:.3f} | {m['n_samples']} mẫu")
    return "\n".join(lines)


def run(csv_paths: Sequence[str | Path], report_dir: str | Path = DEFAULT_REPORT_DIR) -> Dict:
    raw = load_raw_sessions(csv_paths)
    X, mask = build_feature_matrix(raw)
    y, groups = raw.y[mask], raw.groups[mask]
    result = {
        "evaluated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "n_samples": int(len(y)),
        "n_sessions": len(set(groups.tolist())),
        "n_pairs": len(_session_pairs(y, groups)),
        "app_model": DEFAULT_GEOMETRIC_MODEL,
        "feature_names": list(GEOMETRIC_FEATURE_NAMES),
        "cross_session": cross_session(X, y, groups),
        "rule_v0": evaluate_rule(X, y, groups),
        "framings": evaluate_framings(raw, X, y),
    }
    text = to_text(result)
    print(text)

    report_dir = Path(report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "geometric_posture_cv.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    (report_dir / "geometric_posture_cv.txt").write_text(
        f"Đánh giá lúc {result['evaluated_at']}\n\n{text}\n", encoding="utf-8",
    )
    print(f"\n[✓] Đã lưu báo cáo: {report_dir / 'geometric_posture_cv'}.json / .txt")
    return result


if __name__ == "__main__":
    run(sys.argv[1:] or sorted(DEFAULT_WEBCAM_DATA_DIR.glob("*.csv")))
