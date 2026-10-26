"""Module nạp và tiền xử lý tập dữ liệu tư thế ngồi (SPD-YOLO).

Tuân thủ đặc tả AI_ML_MODULE_SPEC.md:
- Đọc dữ liệu ảnh và nhãn dạng YOLO từ thư mục dataset hoặc file nén .zip.
- Hỗ trợ đa cấu trúc thư mục (Ultralytics, Roboflow, Flat directory).
- Quy đổi nhãn về GOOD / BAD / UNKNOWN theo chuẩn hệ thống.
- Cung cấp cơ chế chia tập train / validation / test cân bằng theo cả 9 lớp tư thế.
- Độc lập hoàn toàn với camera và giao diện UI.
"""

from __future__ import annotations

import random
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Đảm bảo in tiếng Việt trên console Windows không bị lỗi cp1252
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


@dataclass
class BoundingBox:
    """Tọa độ hộp bao người ngồi (chuẩn hóa 0.0 - 1.0 theo chuẩn YOLO)."""
    class_id: int
    x_center: float
    y_center: float
    width: float
    height: float

    @property
    def area(self) -> float:
        """Tính diện tích tương đối của hộp bao."""
        return self.width * self.height

    def is_valid(self) -> bool:
        """Kiểm tra tọa độ YOLO có hợp lệ trong khoảng (0.0, 1.0] hay không."""
        return (
            0.0 <= self.x_center <= 1.0
            and 0.0 <= self.y_center <= 1.0
            and 0.0 < self.width <= 1.0
            and 0.0 < self.height <= 1.0
        )


@dataclass
class PostureSample:
    """Đại diện cho một mẫu dữ liệu trong dataset."""
    image_path: Path
    class_id: int
    label: str          # "GOOD" | "BAD" | "UNKNOWN"
    class_name: str     # Tên chi tiết của tư thế
    bbox: Optional[BoundingBox] = None
    subset: Optional[str] = None  # "train" | "val" | "test" theo thư mục gốc của dataset


# 9 lớp tư thế trong tập dữ liệu SPD-YOLO (Sitting Posture Detection)
CLASS_NAMES: Dict[int, str] = {
    0: "normal_sitting",     # Ngồi thẳng chuẩn công thái học
    1: "head_left_tilt",     # Nghiêng đầu sang trái
    2: "head_right_tilt",    # Nghiêng đầu sang phải
    3: "leaning_forward",    # Cúi đầu / ngả người về trước
    4: "slouching",          # Gù lưng / khom lưng
    5: "leaning_backward",   # Ngả lưng quá mức ra sau
    6: "torso_left_lean",    # Nghiêng thân sang trái
    7: "torso_right_lean",   # Nghiêng thân sang phải
    8: "crossed_legs",       # Vắt chân / tư thế lệch khác
}

# Ánh xạ về nhãn phân loại chuẩn của hệ thống (GOOD / BAD)
DEFAULT_LABEL_MAP: Dict[int, str] = {
    0: "GOOD",  # Duy nhất lớp 0 là tư thế chuẩn
    1: "BAD",
    2: "BAD",
    3: "BAD",
    4: "BAD",
    5: "BAD",
    6: "BAD",
    7: "BAD",
    8: "BAD",
}

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# Tên thư mục tập con thường gặp trong dataset YOLO -> tên chuẩn của hệ thống
SUBSET_ALIASES: Dict[str, str] = {
    "train": "train",
    "val": "val",
    "valid": "val",
    "validation": "val",
    "test": "test",
}


def _extract_if_zip(path: Path) -> Path:
    """Giải nén tự động nếu đầu vào là file .zip."""
    if path.is_file() and path.suffix.lower() == ".zip":
        extract_dir = path.parent / path.stem
        if not extract_dir.exists() or not any(extract_dir.iterdir()):
            print(f"[...] Đang giải nén {path.name} -> {extract_dir.name}...")
            extract_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(path, "r") as zip_ref:
                zip_ref.extractall(extract_dir)
            print(f"[✓] Giải nén thành công: {extract_dir.name}")
        else:
            print(f"[i] Dữ liệu đã được giải nén sẵn tại: {extract_dir}")
        return extract_dir
    return path


class DatasetLoader:
    """Bộ nạp và xử lý tập dữ liệu tư thế ngồi."""

    def __init__(
        self,
        label_map: Optional[Dict[int, str]] = None,
        class_names: Optional[Dict[int, str]] = None,
    ) -> None:
        self.label_map = label_map or DEFAULT_LABEL_MAP
        self.class_names = class_names or CLASS_NAMES

    def _parse_yolo_label_file(self, label_file: Path) -> List[BoundingBox]:
        """Đọc, kiểm tra tính hợp lệ và trích xuất bounding box từ file nhãn YOLO (.txt)."""
        boxes: List[BoundingBox] = []
        if not label_file.is_file() or label_file.stat().st_size == 0:
            return boxes

        try:
            with open(label_file, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        bbox = BoundingBox(
                            class_id=int(parts[0]),
                            x_center=float(parts[1]),
                            y_center=float(parts[2]),
                            width=float(parts[3]),
                            height=float(parts[4]),
                        )
                        if bbox.is_valid():
                            boxes.append(bbox)
        except (ValueError, OSError) as err:
            print(f"[!] Lỗi khi đọc file nhãn {label_file.name}: {err}")

        return boxes

    @staticmethod
    def _resolve_label_path(img_path: Path, root: Path) -> Optional[Path]:
        """Tự động dò tìm file nhãn (.txt) tương ứng với mọi cấu trúc thư mục YOLO.
        
        Hỗ trợ:
        1. Chuẩn Roboflow / YOLO: .../train/images/a.jpg -> .../train/labels/a.txt
        2. Chuẩn Ultralytics:     .../images/train/a.jpg -> .../labels/train/a.txt
        3. Cùng thư mục (Flat):   .../data/a.jpg         -> .../data/a.txt
        4. Thư mục labels gốc:    .../root/labels/a.txt
        """
        candidates: List[Path] = []

        # Cách 1 & 2: Đổi thư mục 'images' gần nhất thành 'labels'
        parts = list(img_path.parts)
        for i in range(len(parts) - 1, -1, -1):
            if parts[i].lower() == "images":
                label_parts = parts.copy()
                label_parts[i] = "labels"
                candidates.append(Path(*label_parts).with_suffix(".txt"))
                break

        # Cách 3: File .txt nằm ngay cạnh file ảnh
        candidates.append(img_path.with_suffix(".txt"))

        # Cách 4: Tìm trực tiếp trong root/labels/<tên_file>.txt
        candidates.append(root / "labels" / f"{img_path.stem}.txt")

        for candidate in candidates:
            if candidate.is_file():
                return candidate

        return None

    @staticmethod
    def _detect_subset(img_path: Path, root: Path) -> Optional[str]:
        """Xác định ảnh thuộc tập train / val / test dựa vào thư mục chứa nó.

        Hỗ trợ cả .../images/train/a.jpg (Ultralytics) và .../train/images/a.jpg (Roboflow).
        """
        try:
            rel_parts = img_path.relative_to(root).parts[:-1]
        except ValueError:
            rel_parts = img_path.parts[:-1]

        for part in reversed(rel_parts):
            subset = SUBSET_ALIASES.get(part.lower())
            if subset:
                return subset
        return None

    def load_dataset(
        self,
        data_path: str | Path,
        exclude_unknown: bool = False,
    ) -> List[PostureSample]:
        """Nạp toàn bộ ảnh và nhãn từ đường dẫn chỉ định (hỗ trợ cả file .zip hoặc thư mục).

        Args:
            data_path: Đường dẫn thư mục dataset hoặc file .zip.
            exclude_unknown: Nếu True, loại bỏ các mẫu có nhãn UNKNOWN khỏi kết quả.

        Returns:
            Danh sách các PostureSample hợp lệ.
        """
        root = _extract_if_zip(Path(data_path))

        if not root.exists():
            raise FileNotFoundError(f"Không tìm thấy thư mục hoặc file: {root.resolve()}")

        samples: List[PostureSample] = []
        skipped_no_label = 0
        skipped_unknown = 0

        # Sắp xếp danh sách file để thứ tự duyệt luôn cố định trên mọi hệ điều hành
        all_files = sorted(root.rglob("*"))

        for img_path in all_files:
            if not img_path.is_file() or img_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
                continue

            label_path = self._resolve_label_path(img_path, root)
            if label_path is None:
                skipped_no_label += 1
                continue

            boxes = self._parse_yolo_label_file(label_path)
            if not boxes:
                skipped_no_label += 1
                continue

            # Chọn box có diện tích lớn nhất nếu ảnh có nhiều hơn 1 người
            primary_box = max(boxes, key=lambda b: b.area)
            class_id = primary_box.class_id

            # Ánh xạ sang nhãn hệ thống (mặc định UNKNOWN nếu class_id nằm ngoài từ điển)
            label = self.label_map.get(class_id, "UNKNOWN")
            if exclude_unknown and label == "UNKNOWN":
                skipped_unknown += 1
                continue

            class_name = self.class_names.get(class_id, f"unknown_class_{class_id}")

            samples.append(
                PostureSample(
                    image_path=img_path,
                    class_id=class_id,
                    label=label,
                    class_name=class_name,
                    bbox=primary_box,
                    subset=self._detect_subset(img_path, root),
                )
            )

        self._print_dataset_summary(root, samples, skipped_no_label, skipped_unknown)
        return samples

    def _print_dataset_summary(
        self,
        root: Path,
        samples: List[PostureSample],
        skipped_no_label: int,
        skipped_unknown: int,
    ) -> None:
        """In báo cáo thống kê chi tiết tập dữ liệu sau khi nạp."""
        print(f"[✓] Đã nạp thành công {len(samples)} mẫu từ: {root}")
        if skipped_no_label > 0:
            print(f"[i] Bỏ qua {skipped_no_label} ảnh do thiếu, rỗng hoặc sai tọa độ file nhãn.")
        if skipped_unknown > 0:
            print(f"[i] Bỏ qua {skipped_unknown} ảnh có nhãn UNKNOWN.")

        if not samples:
            return

        counter = Counter(s.label for s in samples)
        class_counter = Counter(s.class_id for s in samples)
        subset_counter = Counter(s.subset or "không rõ" for s in samples)
        print(f"    - Phân bố theo thư mục gốc: {dict(subset_counter)}")
        print(f"    - Phân bố nhãn chuẩn: {dict(counter)}")
        print("    - Phân bố chi tiết theo từng lớp tư thế:")
        for cls_id in sorted(set(self.class_names.keys()) | set(class_counter.keys())):
            name = self.class_names.get(cls_id, f"unknown_class_{cls_id}")
            sys_label = self.label_map.get(cls_id, "UNKNOWN")
            count = class_counter[cls_id]
            print(f"      • [{cls_id}] {name:<20} ({sys_label:<7}): {count:>5} mẫu")

    def split_dataset(
        self,
        samples: List[PostureSample],
        train_ratio: float = 0.7,
        val_ratio: float = 0.15,
        test_ratio: float = 0.15,
        random_seed: int = 42,
        stratify_by: str = "class_id",
    ) -> Tuple[List[PostureSample], List[PostureSample], List[PostureSample]]:
        """Chia dataset thành 3 tập train, validation và test (Stratified Split).

        Args:
            samples: Danh sách mẫu đầu vào.
            train_ratio: Tỉ lệ tập huấn luyện.
            val_ratio: Tỉ lệ tập kiểm định.
            test_ratio: Tỉ lệ tập kiểm thử.
            random_seed: Hạt giống ngẫu nhiên giúp tái lập kết quả.
            stratify_by: Tiêu chí phân tầng ("class_id" để cân bằng cả 9 lớp, hoặc "label").
        """
        if not samples:
            raise ValueError("Dataset rỗng, không thể chia tập!")

        if any(r < 0 for r in (train_ratio, val_ratio, test_ratio)):
            raise ValueError("Tỉ lệ chia tập không được là số âm!")

        total_ratio = train_ratio + val_ratio + test_ratio
        if abs(total_ratio - 1.0) > 1e-4:
            raise ValueError(f"Tổng tỉ lệ phải bằng 1.0 (Hiện tại: {total_ratio:.4f})")

        # Gom nhóm theo class_id (mặc định) để mọi kiểu tư thế sai đều xuất hiện đều ở 3 tập
        grouped: Dict[int | str, List[PostureSample]] = defaultdict(list)
        for s in samples:
            key = s.class_id if stratify_by == "class_id" else s.label
            grouped[key].append(s)

        train_set: List[PostureSample] = []
        val_set: List[PostureSample] = []
        test_set: List[PostureSample] = []

        rng = random.Random(random_seed)

        for _, group in sorted(grouped.items(), key=lambda x: str(x[0])):
            group_copy = group.copy()
            rng.shuffle(group_copy)

            n_total = len(group_copy)
            n_train = int(round(n_total * train_ratio))
            n_val = int(round(n_total * val_ratio))

            # Đảm bảo không vượt quá tổng số mẫu do làm tròn
            if n_train + n_val > n_total:
                n_val = max(0, n_total - n_train)

            train_set.extend(group_copy[:n_train])
            val_set.extend(group_copy[n_train : n_train + n_val])
            test_set.extend(group_copy[n_train + n_val :])

        rng.shuffle(train_set)
        rng.shuffle(val_set)
        rng.shuffle(test_set)

        print(
            f"[✓] Kết quả chia tập (Stratified by {stratify_by}): "
            f"Train={len(train_set)}, Val={len(val_set)}, Test={len(test_set)}"
        )
        return train_set, val_set, test_set

    def split_by_subset(
        self,
        samples: List[PostureSample],
        test_from_val: float = 0.5,
        random_seed: int = 42,
    ) -> Tuple[List[PostureSample], List[PostureSample], List[PostureSample]]:
        """Chia tập theo đúng thư mục train / val / test có sẵn của dataset.

        Tập train luôn giữ nguyên. Nếu dataset có sẵn thư mục test thì dùng luôn;
        nếu không (như SPD-YOLO chỉ có train/ và val/), tách một phần tập val
        làm tập test, phân tầng theo class_id.

        Args:
            samples: Danh sách mẫu đầu vào (đã có trường subset).
            test_from_val: Tỉ lệ của tập val được tách ra làm test khi dataset
                không có thư mục test. Đặt 0.0 để giữ nguyên tập val và tập test rỗng.
            random_seed: Hạt giống ngẫu nhiên giúp tái lập kết quả.
        """
        if not samples:
            raise ValueError("Dataset rỗng, không thể chia tập!")

        if not 0.0 <= test_from_val < 1.0:
            raise ValueError("test_from_val phải nằm trong khoảng [0.0, 1.0)!")

        missing = sum(1 for s in samples if s.subset is None)
        if missing:
            raise ValueError(
                f"Có {missing} mẫu không nằm trong thư mục train/val/test, "
                "hãy dùng split_dataset() để chia theo tỉ lệ."
            )

        train_set = [s for s in samples if s.subset == "train"]
        val_set = [s for s in samples if s.subset == "val"]
        test_set = [s for s in samples if s.subset == "test"]

        if not test_set and test_from_val > 0.0:
            grouped: Dict[int, List[PostureSample]] = defaultdict(list)
            for s in val_set:
                grouped[s.class_id].append(s)

            rng = random.Random(random_seed)
            val_set, test_set = [], []
            for _, group in sorted(grouped.items()):
                group_copy = group.copy()
                rng.shuffle(group_copy)
                n_test = int(round(len(group_copy) * test_from_val))
                test_set.extend(group_copy[:n_test])
                val_set.extend(group_copy[n_test:])

        print(
            f"[✓] Kết quả chia tập (theo thư mục dataset): "
            f"Train={len(train_set)}, Val={len(val_set)}, Test={len(test_set)}"
        )
        return train_set, val_set, test_set

    @staticmethod
    def compute_class_weights(
        samples: List[PostureSample],
        by: str = "label",
    ) -> Dict[str | int, float]:
        """Tính trọng số cân bằng lớp (Balanced Class Weights) phục vụ huấn luyện.
        
        Công thức: weight = total_samples / (num_classes * class_count)
        Giúp khắc phục hiện tượng lệch nhãn (1 GOOD : 8 BAD) của SPD-YOLO.
        """
        if not samples:
            return {}

        counts = Counter(s.label if by == "label" else s.class_id for s in samples)
        total = len(samples)
        n_classes = len(counts)

        return {
            cls_key: round(total / (n_classes * count), 4)
            for cls_key, count in counts.items()
            if count > 0
        }


# =======================================================================
# Các hàm độc lập bắt buộc theo đặc tả AI_ML_MODULE_SPEC.md
# =======================================================================

def load_dataset(path: str | Path) -> List[PostureSample]:
    """Nạp dataset từ đường dẫn theo đặc tả interface."""
    loader = DatasetLoader()
    return loader.load_dataset(path)


def split_dataset(
    dataset: List[PostureSample],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> Tuple[List[PostureSample], List[PostureSample], List[PostureSample]]:
    """Chia dataset thành train / val / test theo đặc tả interface."""
    loader = DatasetLoader()
    return loader.split_dataset(dataset, train_ratio, val_ratio, test_ratio)


def split_by_subset(
    dataset: List[PostureSample],
    test_from_val: float = 0.5,
) -> Tuple[List[PostureSample], List[PostureSample], List[PostureSample]]:
    """Chia dataset theo thư mục train / val có sẵn (xem DatasetLoader.split_by_subset)."""
    loader = DatasetLoader()
    return loader.split_by_subset(dataset, test_from_val)


if __name__ == "__main__":
    # Mặc định kiểm tra thư mục data/detect_dataset_blk
    default_path = Path("data/detect_dataset_blk")
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path

    print("=== KIỂM TRA THỬ NGHIỆM DATASET LOADER (SPD-YOLO) ===")
    print(f"Đường dẫn mục tiêu: {target}")

    try:
        loader = DatasetLoader()
        loaded_samples = loader.load_dataset(target)
        if loaded_samples:
            train_s, val_s, test_s = loader.split_by_subset(loaded_samples)
            weights = loader.compute_class_weights(train_s, by="label")

            sample = train_s[0]
            print("\n--- Trọng số cân bằng nhãn gợi ý cho tập Train ---")
            print(f"Class Weights (GOOD/BAD): {weights}")

            print("\n--- Mẫu dữ liệu ví dụ trong tập Train ---")
            print(f"File ảnh     : {sample.image_path}")
            print(f"Class ID     : {sample.class_id} ({sample.class_name})")
            print(f"Nhãn hệ thống: {sample.label}")
            print(f"Bounding Box : {sample.bbox} (Diện tích: {sample.bbox.area:.4f})")
    except Exception as exc:
        print(f"[!] Gặp lỗi khi nạp dataset: {exc}")