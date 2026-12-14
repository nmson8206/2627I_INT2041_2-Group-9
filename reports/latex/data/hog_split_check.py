"""Kiểm tra khung liên tiếp giữa tập train và test của baseline HOG+SVM (SPD-YOLO).

Dùng đúng cách chia và loại ảnh trùng của AI_ML/baseline_model.py. Tên ảnh MVI_XXXXNNNN là khung
NNNN của video XXXX; ảnh IMG_N là ảnh chụp đánh số liên tục. Cần data/detect_dataset_blk (không có trong repo).
Chạy ở thư mục gốc repo: python reports/latex/data/hog_split_check.py
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from AI_ML.baseline_model import remove_duplicates  # noqa: E402
from AI_ML.dataset_loader import DatasetLoader  # noqa: E402


def key(sample):
    """(nguồn, số thứ tự) lấy từ tên ảnh."""
    name = sample.image_path.stem
    m = re.fullmatch(r"(MVI_\d{4})(\d{4})", name) or re.fullmatch(r"(IMG)_(\d+)", name)
    if m is None:
        raise ValueError(f"Tên ảnh lạ: {name}")
    return m[1], int(m[2])


loader = DatasetLoader()
train, val, test = loader.split_by_subset(
    loader.load_dataset(ROOT / "data/detect_dataset_blk", exclude_unknown=True))
train = remove_duplicates(train, val + test)
numbers = defaultdict(list)
for s in train:
    src, n = key(s)
    numbers[src].append(n)

keys = [key(s) for s in test]
video = [(src, n) for src, n in keys if src != "IMG"]
photo = [(src, n) for src, n in keys if src == "IMG"]


def gaps(items):
    return [min(abs(n - t) for t in numbers[src]) for src, n in items if src in numbers]


gv, gp = gaps(video), gaps(photo)
text = "\n".join([
    "Sinh bởi reports/latex/data/hog_split_check.py",
    f"Train sau khi loại ảnh trùng: {len(train)}; test: {len(test)}",
    f"Ảnh test cắt từ video: {len(video)}; có khung cùng video trong train: {len(gv)}; "
    f"cách khung train gần nhất đúng 1 khung: {sum(g <= 1 for g in gv)}",
    f"Ảnh test còn lại (IMG): {len(photo)}; có số thứ tự liền kề một ảnh train: {sum(g <= 1 for g in gp)}",
]) + "\n"
(Path(__file__).parent / "hog_split_check.txt").write_text(text, encoding="utf-8")
print(text)
