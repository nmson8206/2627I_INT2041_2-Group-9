"""Đo A/B chi phí một khung hình khi giới hạn kích thước ảnh cho MediaPipe.

Chạy: python tools/cv_benchmark.py --camera 0 --frames 150
"""
from __future__ import annotations

import argparse
import statistics
import time

from computer_vision.camera_manager import CameraManager
from computer_vision.frame_preprocessor import FramePreprocessor
from computer_vision.pose_landmark_extractor import PoseLandmarkExtractor


def _p95(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(0.95 * len(values))) - 1)]


def measure(max_side, frames, warm, camera_index):
    pre = FramePreprocessor(max_side=max_side)
    ext = PoseLandmarkExtractor()
    cam = CameraManager(camera_index)
    if not cam.open():
        raise SystemExit(f"Không mở được camera {camera_index}")
    read_ms, copy_ms, prep_ms, pose_ms, total_ms = [], [], [], [], []
    try:
        for i in range(warm + frames):
            t0 = time.perf_counter()
            ok, frame = cam.read()
            t1 = time.perf_counter()
            if not ok:
                continue
            processed = pre.pre_process(frame)      # cho packet
            t2 = time.perf_counter()
            rgb = pre.prepare_for_pose(processed)   # cho MediaPipe
            t3 = time.perf_counter()
            ext.extract(rgb)
            t4 = time.perf_counter()
            if i >= warm:
                read_ms.append((t1 - t0) * 1e3)
                copy_ms.append((t2 - t1) * 1e3)
                prep_ms.append((t3 - t2) * 1e3)
                pose_ms.append((t4 - t3) * 1e3)
                total_ms.append((t4 - t0) * 1e3)
    finally:
        ext.close()
        cam.release()
    return read_ms, copy_ms, prep_ms, pose_ms, total_ms


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--frames", type=int, default=150)
    parser.add_argument("--warm", type=int, default=30)
    args = parser.parse_args()

    for max_side in (0, 640):
        read_ms, copy_ms, prep_ms, pose_ms, total_ms = measure(
            max_side, args.frames, args.warm, args.camera)
        name = "không giới hạn" if not max_side else f"max_side={max_side}"
        total = statistics.median(total_ms)
        print(f"[{name}] {len(total_ms)} khung")
        for label, series in (
            ("read", read_ms), ("copy(cho packet)", copy_ms),
            ("resize+cvt", prep_ms), ("pose", pose_ms),
        ):
            print(f"  {label:<18} p50 {statistics.median(series):6.2f}  "
                  f"p95 {_p95(series):6.2f} ms")
        print(f"  {'TỔNG':<18} p50 {total:6.2f}  p95 {_p95(total_ms):6.2f} ms"
              f"  -> trần {1000 / total:.1f} FPS\n")


if __name__ == "__main__":
    main()