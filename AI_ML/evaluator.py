"""Đánh giá mô hình baseline trên tập test.

Hàm theo đặc tả AI_ML_MODULE_SPEC.md:
    evaluate(model, test_data) -> EvaluationReport

Tính Accuracy, Precision, Recall, F1 (theo từng nhãn GOOD / BAD và macro),
ma trận nhầm lẫn và tỉ lệ đoán đúng theo từng lớp tư thế gốc (0-8).
Kết quả lưu vào reports/ dưới dạng .json và .txt. Chạy riêng, không gọi
trong vòng lặp theo dõi thời gian thực.
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from AI_ML.baseline_model import LABELS, TrainedModel, predict_proba_bad, samples_to_xy
from AI_ML.dataset_loader import PostureSample

DEFAULT_REPORT_DIR = Path("reports")


@dataclass
class EvaluationReport:
    n_samples: int
    accuracy: float
    per_label: Dict[str, Dict[str, float]]    # GOOD / BAD -> precision, recall, f1, support
    macro_f1: float
    confusion_matrix: List[List[int]]         # Hàng = nhãn thật, cột = dự đoán, theo LABELS
    per_class_accuracy: Dict[str, Dict]       # class_name -> {label, correct, total, accuracy}
    model_metadata: Dict = field(default_factory=dict)

    def to_text(self) -> str:
        lines = [
            f"Số mẫu test: {self.n_samples}",
            f"Accuracy   : {self.accuracy:.4f}",
            f"F1 macro   : {self.macro_f1:.4f}",
            "",
            f"{'Nhãn':<6} {'Precision':>9} {'Recall':>7} {'F1':>7} {'Số mẫu':>7}",
        ]
        for name, m in self.per_label.items():
            lines.append(
                f"{name:<6} {m['precision']:>9.4f} {m['recall']:>7.4f} "
                f"{m['f1']:>7.4f} {m['support']:>7}"
            )
        lines += ["", "Ma trận nhầm lẫn (hàng = thật, cột = dự đoán):",
                  f"{'':<6} " + " ".join(f"{n:>6}" for n in LABELS)]
        for name, row in zip(LABELS, self.confusion_matrix):
            lines.append(f"{name:<6} " + " ".join(f"{v:>6}" for v in row))
        lines += ["", "Tỉ lệ đúng theo nhóm (lớp tư thế gốc hoặc lượt thu webcam):"]
        for name, m in self.per_class_accuracy.items():
            lines.append(
                f"  {name:<20} ({m['label']:<4}): {m['correct']:>3}/{m['total']:<3} "
                f"= {m['accuracy']:.2f}"
            )
        return "\n".join(lines)


def evaluate(
    model: TrainedModel,
    test_data: Sequence[PostureSample],
    report_dir: str | Path | None = DEFAULT_REPORT_DIR,
    report_name: str = "baseline_hog_svm_eval",
) -> EvaluationReport:
    """Đánh giá model HOG trên test_data (ảnh SPD-YOLO), in kết quả và lưu vào report_dir."""
    X, y_true, kept = samples_to_xy(test_data)
    groups = np.asarray([s.class_name for s in kept])
    return evaluate_arrays(model, X, y_true, groups, report_dir, report_name)


def evaluate_arrays(
    model: TrainedModel,
    X: np.ndarray,
    y_true: np.ndarray,
    groups: np.ndarray,
    report_dir: str | Path | None = DEFAULT_REPORT_DIR,
    report_name: str = "baseline_eval",
    smooth_window: int = 1,
) -> EvaluationReport:
    """Đánh giá trên ma trận feature có sẵn.

    groups: tên nhóm của từng mẫu (lớp tư thế gốc, hoặc lượt thu webcam), để
    báo tỉ lệ đúng theo từng nhóm trong per_class_accuracy.
    smooth_window: > 1 thì lấy trung bình xác suất BAD của smooth_window mẫu
    gần nhất trong cùng nhóm trước khi gán nhãn, mô phỏng TemporalSmoother.
    Chỉ có nghĩa khi mẫu trong mỗi nhóm xếp theo thời gian (lượt thu webcam).
    """
    if len(y_true) == 0:
        raise ValueError("Tập test rỗng, không thể đánh giá!")

    prob_bad = predict_proba_bad(model, X)
    if smooth_window > 1:
        prob_bad = prob_bad.copy()
        for g in set(groups.tolist()):
            idx = np.flatnonzero(groups == g)
            cumsum = np.cumsum(np.insert(prob_bad[idx], 0, 0.0))
            ends = np.arange(1, len(idx) + 1)
            starts = np.maximum(ends - smooth_window, 0)
            prob_bad[idx] = (cumsum[ends] - cumsum[starts]) / (ends - starts)
    y_pred = (prob_bad >= 0.5).astype(np.int64) * LABELS.index("BAD")
    label_ids = list(range(len(LABELS)))

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=label_ids, zero_division=0
    )
    per_label = {
        name: {
            "precision": round(float(precision[i]), 4),
            "recall": round(float(recall[i]), 4),
            "f1": round(float(f1[i]), 4),
            "support": int(support[i]),
        }
        for i, name in enumerate(LABELS)
    }

    by_group: Dict[str, List[bool]] = defaultdict(list)
    group_label: Dict[str, str] = {}
    for g, t, p in zip(groups, y_true, y_pred):
        by_group[str(g)].append(bool(t == p))
        group_label[str(g)] = LABELS[int(t)]
    per_class_accuracy = {
        g: {
            "label": group_label[g],
            "correct": sum(hits),
            "total": len(hits),
            "accuracy": round(sum(hits) / len(hits), 4),
        }
        for g, hits in sorted(by_group.items(), key=lambda kv: (group_label[kv[0]] != "GOOD", kv[0]))
    }

    report = EvaluationReport(
        n_samples=int(len(y_true)),
        accuracy=round(float(accuracy_score(y_true, y_pred)), 4),
        per_label=per_label,
        macro_f1=round(float(np.mean(f1)), 4),
        confusion_matrix=confusion_matrix(y_true, y_pred, labels=label_ids).tolist(),
        per_class_accuracy=per_class_accuracy,
        model_metadata=model.metadata,
    )

    text = report.to_text()
    print(text)

    if report_dir is not None:
        report_dir = Path(report_dir)
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        (report_dir / f"{report_name}.json").write_text(
            json.dumps({"evaluated_at": stamp, **asdict(report)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (report_dir / f"{report_name}.txt").write_text(
            f"Đánh giá {model.metadata.get('model', 'model')} lúc {stamp}\n\n{text}\n",
            encoding="utf-8",
        )
        print(f"\n[✓] Đã lưu báo cáo: {report_dir / report_name}.json / .txt")

    return report
