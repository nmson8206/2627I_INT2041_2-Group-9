"""Mô hình baseline phân loại tư thế GOOD / BAD.

Có hai mô hình, cùng dùng predict / save_model / load_model:
- "geometric": feature hình học từ mắt và vai (feature_builder.build_geometric_features),
  train trên CSV landmarks tự thu bằng webcam (data/webcam_landmarks). Đây là mô
  hình dùng cho app, vì webcam laptop thường chỉ thấy từ vai trở lên.
- "hog": HOG + SVM trên ảnh khung xương SPD-YOLO, nhãn lấy từ dataset_loader
  (lớp 0 normal_sitting là GOOD, lớp 1-8 là BAD).

Hàm theo đặc tả AI_ML_MODULE_SPEC.md:
    train(train_data) -> TrainedModel
    predict(model, features) -> Prediction
    save_model(model, path) -> None
    load_model(path) -> TrainedModel

Huấn luyện chạy riêng bằng lệnh:
    python -m AI_ML.baseline_model --webcam [file.csv ...]   # mô hình geometric
    python -m AI_ML.baseline_model [đường_dẫn_dataset]       # mô hình HOG
"""

from __future__ import annotations

import hashlib
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from AI_ML.dataset_loader import DatasetLoader, PostureSample
from AI_ML.feature_builder import (
    FEATURE_DIM,
    GEOMETRIC_FEATURE_DIM,
    GEOMETRIC_FEATURE_NAMES,
    build_geometric_features,
    skeleton_to_features,
)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_MODEL_PATH = Path("models/baseline_hog_svm.joblib")
DEFAULT_DATA_PATH = Path("data/detect_dataset_blk")

# Lớp dương của bài toán là BAD (tư thế cần nhắc nhở)
LABELS = ("GOOD", "BAD")
C_GRID = (0.1, 0.3, 1.0, 3.0, 10.0)


@dataclass
class TrainedModel:
    """Mô hình đã huấn luyện kèm thông tin cần để dùng lại."""
    pipeline: Pipeline
    feature_dim: int = FEATURE_DIM
    labels: Tuple[str, ...] = LABELS
    metadata: Dict = field(default_factory=dict)
    feature_type: str = "hog"   # "hog" | "geometric"


@dataclass
class Prediction:
    """Kết quả dự đoán của một mẫu."""
    label: str            # "GOOD" | "BAD" | "UNKNOWN"
    confidence: float     # Xác suất của nhãn được chọn, 0.0 - 1.0
    prob_bad: Optional[float] = None


def _load_image(path: Path) -> Optional[np.ndarray]:
    # cv2.imread không đọc được đường dẫn có dấu tiếng Việt trên Windows
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def samples_to_xy(
    samples: Sequence[PostureSample],
    augment_flip: bool = False,
) -> Tuple[np.ndarray, np.ndarray, List[PostureSample]]:
    """Đọc ảnh, tính HOG và trả về (X, y, các mẫu dùng được).

    augment_flip: thêm ảnh lật ngang. Lật ngang đổi trái thành phải nhưng
    không đổi GOOD / BAD, nên chỉ dùng được cho bài toán nhị phân.
    """
    features, targets, kept = [], [], []
    for s in samples:
        if s.label not in LABELS:
            continue
        image = _load_image(s.image_path)
        if image is None:
            print(f"[!] Không đọc được ảnh: {s.image_path}")
            continue
        vec = skeleton_to_features(image)
        if vec is None:
            print(f"[!] Ảnh không có khung xương: {s.image_path}")
            continue
        y = LABELS.index(s.label)
        features.append(vec)
        targets.append(y)
        kept.append(s)
        if augment_flip:
            features.append(skeleton_to_features(cv2.flip(image, 1)))
            targets.append(y)

    X = np.stack(features) if features else np.empty((0, FEATURE_DIM), np.float32)
    return X, np.asarray(targets, dtype=np.int64), kept


def remove_duplicates(
    samples: Sequence[PostureSample],
    reference: Sequence[PostureSample],
) -> List[PostureSample]:
    """Bỏ khỏi samples các ảnh trùng byte với ảnh trong reference.

    SPD-YOLO có thư mục val là bản sao của một phần thư mục train (136/136 ảnh
    trùng y hệt), nên phải lọc trước khi train để val / test còn ý nghĩa.
    """
    def digest(path: Path) -> str:
        return hashlib.md5(path.read_bytes()).hexdigest()

    ref_hashes = {digest(s.image_path) for s in reference}
    kept = [s for s in samples if digest(s.image_path) not in ref_hashes]
    if len(kept) < len(samples):
        print(f"[i] Bỏ {len(samples) - len(kept)} ảnh train trùng với tập val/test.")
    return kept


def _make_pipeline(C: float) -> Pipeline:
    svm = SVC(kernel="rbf", C=C, gamma="scale", class_weight="balanced", random_state=42)
    return Pipeline([
        ("scaler", StandardScaler()),
        ("svm", CalibratedClassifierCV(svm, ensemble=False)),
    ])


def train(
    train_data: Sequence[PostureSample],
    val_data: Optional[Sequence[PostureSample]] = None,
    augment_flip: bool = True,
) -> TrainedModel:
    """Huấn luyện SVM trên HOG. Có val_data thì chọn C theo F1 macro trên val."""
    X_train, y_train, _ = samples_to_xy(train_data, augment_flip=augment_flip)
    if len(set(y_train.tolist())) < 2:
        raise ValueError("Tập train cần có cả mẫu GOOD và BAD!")

    best_C, scores = 1.0, {}
    if val_data:
        X_val, y_val, _ = samples_to_xy(val_data)
        for C in C_GRID:
            pipe = _make_pipeline(C).fit(X_train, y_train)
            scores[C] = f1_score(y_val, pipe.predict(X_val), average="macro")
            print(f"    C={C:<5} F1 macro (val) = {scores[C]:.4f}")
        best_C = max(scores, key=scores.get)
        print(f"[✓] Chọn C={best_C}")

    pipeline = _make_pipeline(best_C).fit(X_train, y_train)
    return TrainedModel(
        pipeline=pipeline,
        metadata={
            "model": "HOG + SVM (RBF)",
            "C": best_C,
            "val_f1_macro_by_C": {str(k): round(v, 4) for k, v in scores.items()},
            "n_train_images": int(len(y_train)),
            "augment_flip": augment_flip,
            "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


def predict_proba_bad(model: TrainedModel, X: np.ndarray) -> np.ndarray:
    """Xác suất BAD cho một ma trận feature (n_samples, feature_dim)."""
    bad_col = list(model.pipeline.classes_).index(LABELS.index("BAD"))
    return model.pipeline.predict_proba(X)[:, bad_col]


def predict(model: TrainedModel, features: Optional[np.ndarray]) -> Prediction:
    """Dự đoán một vector feature. Thiếu feature thì trả UNKNOWN."""
    if features is None or features.size != model.feature_dim:
        return Prediction(label="UNKNOWN", confidence=0.0)
    prob_bad = float(predict_proba_bad(model, features.reshape(1, -1))[0])
    label = "BAD" if prob_bad >= 0.5 else "GOOD"
    confidence = prob_bad if label == "BAD" else 1.0 - prob_bad
    return Prediction(label=label, confidence=confidence, prob_bad=prob_bad)


def save_model(model: TrainedModel, path: str | Path = DEFAULT_MODEL_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    print(f"[✓] Đã lưu model: {path}")


def load_model(path: str | Path = DEFAULT_MODEL_PATH) -> TrainedModel:
    model = joblib.load(Path(path))
    expected_dim = {"hog": FEATURE_DIM, "geometric": GEOMETRIC_FEATURE_DIM}
    if (
        not isinstance(model, TrainedModel)
        or model.feature_dim != expected_dim.get(model.feature_type)
    ):
        raise ValueError(f"File model không hợp lệ hoặc khác cấu hình feature: {path}")
    return model


# =======================================================================
# Mô hình feature hình học trên dữ liệu webcam tự thu
# =======================================================================

DEFAULT_GEOMETRIC_MODEL_PATH = Path("models/geometric_posture.joblib")
DEFAULT_WEBCAM_DATA_DIR = Path("data/webcam_landmarks")
# Mô hình dùng cho app, chọn bằng cách để riêng lần lượt 9 cặp lượt GOOD + BAD rồi
# làm mượt 2 giây: logistic_regression F1 macro 0.84 (cặp thấp nhất 0.75), svm_rbf
# 0.84 (thấp nhất 0.63). So sánh lại khi có thêm lượt thu, nhất là của người khác.
DEFAULT_GEOMETRIC_MODEL = "logistic_regression"
# Số mẫu làm mượt khi đánh giá: dữ liệu thu 5 mẫu/giây nên 10 mẫu = 2 giây,
# khớp với posture_classifier.DEFAULT_WINDOW_SECONDS lúc chạy thật
EVAL_SMOOTH_WINDOW = 10


@dataclass
class WebcamDataset:
    X: np.ndarray        # (n, GEOMETRIC_FEATURE_DIM)
    y: np.ndarray        # 0 = GOOD, 1 = BAD
    groups: np.ndarray   # "<file>:<session_id>", mỗi lượt thu là một nhóm


def load_webcam_dataset(csv_paths: Sequence[str | Path]) -> WebcamDataset:
    """Đọc các file CSV landmarks (data/webcam_landmarks) và tính lại feature hình học."""
    import pandas as pd

    lm_cols = [f"lm{i}_{c}" for i in range(33) for c in ("x", "y", "z", "v")]
    features, targets, groups = [], [], []
    for path in csv_paths:
        df = pd.read_csv(path)
        for row in df.itertuples(index=False):
            row = row._asdict()
            arr = np.array([row[c] for c in lm_cols], dtype=np.float32).reshape(33, 4)
            vec = build_geometric_features(arr, (int(row["frame_w"]), int(row["frame_h"])))
            if vec is None or row["label"] not in LABELS:
                continue
            features.append(vec)
            targets.append(LABELS.index(row["label"]))
            groups.append(f"{Path(path).stem}:{row['session_id']}")

    if not features:
        raise ValueError(f"Không có mẫu hợp lệ trong {list(map(str, csv_paths))}")
    data = WebcamDataset(np.stack(features), np.asarray(targets), np.asarray(groups))
    n_bad = int(data.y.sum())
    print(f"[✓] Đã nạp {len(data.y)} mẫu ({len(data.y) - n_bad} GOOD, {n_bad} BAD) "
          f"từ {len(set(groups))} lượt thu")
    return data


def split_by_session(
    data: WebcamDataset,
    test_ratio: float = 0.25,
    random_seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray]:
    """Chia chỉ số train / test theo lượt thu, phân tầng theo nhãn của lượt.

    Cả lượt nằm trọn trong train hoặc test, vì các khung hình trong một lượt
    gần như giống nhau; chia lẫn sẽ làm điểm test cao ảo.
    """
    rng = np.random.default_rng(random_seed)
    test_groups = []
    for label in range(len(LABELS)):
        sessions = sorted(set(data.groups[data.y == label]))
        rng.shuffle(sessions)
        n_test = max(1, int(round(len(sessions) * test_ratio))) if len(sessions) > 1 else 0
        test_groups.extend(sessions[:n_test])
    is_test = np.isin(data.groups, test_groups)
    return np.flatnonzero(~is_test), np.flatnonzero(is_test)


def _geometric_candidates() -> Dict[str, Pipeline]:
    return {
        "logistic_regression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=1000)),
        ]),
        "svm_rbf": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", CalibratedClassifierCV(
                SVC(kernel="rbf", C=1.0, gamma="scale", class_weight="balanced"),
                ensemble=False,
            )),
        ]),
        "random_forest": Pipeline([
            ("clf", RandomForestClassifier(n_estimators=200, min_samples_leaf=3,
                                           class_weight="balanced", random_state=42)),
        ]),
    }


def train_geometric(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    model_name: Optional[str] = None,
) -> TrainedModel:
    """Train mô hình feature hình học.

    model_name: tên trong _geometric_candidates() để dùng cố định. Mặc định
    None: tự chọn mô hình có F1 macro cao nhất khi kiểm định chéo theo lượt thu.
    Lưu ý: với 2 lượt mỗi nhãn, random forest từng dẫn đầu nhưng sụp hẳn
    (nhận đúng GOOD 61%) khi thêm một lượt GOOD ngồi thẳng hơn, vì cây quyết
    định không ngoại suy được ra ngoài vùng đã thấy. Đừng cố định mô hình khi
    dữ liệu còn ít lượt.
    """
    if len(set(y.tolist())) < 2:
        raise ValueError("Cần có cả mẫu GOOD và BAD!")
    n_splits = min(5, len(set(groups[y == 0])), len(set(groups[y == 1])))

    scores = {}
    if n_splits >= 2:
        for name, pipe in _geometric_candidates().items():
            cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=42)
            scores[name] = float(np.mean(cross_val_score(
                pipe, X, y, groups=groups, cv=cv, scoring="f1_macro"
            )))
            print(f"    {name:<20} F1 macro (CV theo lượt) = {scores[name]:.4f}")

    if model_name is not None:
        best = model_name
    elif scores:
        best = max(scores, key=scores.get)
    else:
        best = DEFAULT_GEOMETRIC_MODEL
        print("[!] Mỗi nhãn cần ít nhất 2 lượt thu để tự chọn mô hình")
    print(f"[✓] Dùng {best}")

    pipeline = _geometric_candidates()[best].fit(X, y)
    return TrainedModel(
        pipeline=pipeline,
        feature_dim=GEOMETRIC_FEATURE_DIM,
        feature_type="geometric",
        metadata={
            "model": f"Feature hình học mắt + vai, {best}",
            "feature_names": list(GEOMETRIC_FEATURE_NAMES),
            "cv_f1_macro": {k: round(v, 4) for k, v in scores.items()},
            "n_train_samples": int(len(y)),
            "n_train_sessions": int(len(set(groups))),
            "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


if __name__ == "__main__":
    # Gọi qua tên module đầy đủ để pickle lưu lớp AI_ML.baseline_model.TrainedModel
    # thay vì __main__.TrainedModel (nếu không, nơi khác sẽ không load được model).
    from AI_ML import baseline_model as bm
    from AI_ML.evaluator import evaluate, evaluate_arrays

    if len(sys.argv) > 1 and sys.argv[1] == "--webcam":
        csv_paths = sys.argv[2:] or sorted(DEFAULT_WEBCAM_DATA_DIR.glob("*.csv"))
        data = bm.load_webcam_dataset(csv_paths)
        train_idx, test_idx = bm.split_by_session(data)
        y_train = data.y[train_idx]
        if len(test_idx) == 0 or len(set(y_train.tolist())) < 2:
            print("[!] Chưa đủ lượt thu để để riêng tập test (mỗi nhãn cần >= 2 lượt), "
                  "bỏ qua bước đánh giá.")
        else:
            print(f"[✓] Train {len(train_idx)} mẫu / Test {len(test_idx)} mẫu "
                  f"({len(set(data.groups[test_idx]))} lượt thu để riêng)")

            print("\n=== HUẤN LUYỆN MÔ HÌNH FEATURE HÌNH HỌC ===")
            model = bm.train_geometric(data.X[train_idx], y_train, data.groups[train_idx],
                                       model_name=DEFAULT_GEOMETRIC_MODEL)

            print("\n=== ĐÁNH GIÁ TRÊN CÁC LƯỢT THU ĐỂ RIÊNG (từng khung) ===")
            evaluate_arrays(model, data.X[test_idx], data.y[test_idx],
                            groups=data.groups[test_idx], report_name="geometric_posture_eval")

            print(f"\n=== ĐÁNH GIÁ SAU KHI LÀM MƯỢT {EVAL_SMOOTH_WINDOW} MẪU (2 GIÂY) ===")
            evaluate_arrays(model, data.X[test_idx], data.y[test_idx],
                            groups=data.groups[test_idx], smooth_window=EVAL_SMOOTH_WINDOW,
                            report_name="geometric_posture_eval_smoothed")

        print("\n=== HUẤN LUYỆN MODEL CUỐI TRÊN TOÀN BỘ DỮ LIỆU ===")

        # Model dùng cho app được train lại trên toàn bộ dữ liệu
        final = bm.train_geometric(data.X, data.y, data.groups,
                                   model_name=DEFAULT_GEOMETRIC_MODEL)
        bm.save_model(final, DEFAULT_GEOMETRIC_MODEL_PATH)
        sys.exit(0)

    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DATA_PATH
    loader = DatasetLoader()
    samples = loader.load_dataset(data_path, exclude_unknown=True)
    train_set, val_set, test_set = loader.split_by_subset(samples)
    train_set = bm.remove_duplicates(train_set, val_set + test_set)

    print("\n=== HUẤN LUYỆN HOG + SVM ===")
    trained = bm.train(train_set, val_set)
    bm.save_model(trained)

    print("\n=== ĐÁNH GIÁ TRÊN TẬP TEST ===")
    evaluate(trained, test_set)
