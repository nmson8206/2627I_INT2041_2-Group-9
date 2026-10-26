"""Công cụ thu dữ liệu tư thế bằng webcam để train mô hình feature hình học.

Chạy riêng, không gọi khi mở ứng dụng:
    python -m AI_ML.webcam_collector --person minh

Trong cửa sổ xem trước:
    g      bắt đầu / dừng ghi nhãn GOOD
    b      bắt đầu / dừng ghi nhãn BAD
    space  dừng ghi
    q/Esc  thoát và lưu

Mỗi lần bấm g hoặc b là một "lượt" (session_id riêng). Khi đánh giá, cả lượt
được đưa chung vào train hoặc test, để các khung hình liền nhau gần như giống
hệt không bị chia sang hai tập. Mỗi dòng CSV lưu landmarks thô (33 điểm x, y,
z, visibility) nên sau này đổi công thức feature vẫn tính lại được.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp

from AI_ML.feature_builder import build_geometric_features, landmarks_to_array

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_OUT_DIR = Path("data/webcam_landmarks")
SAMPLE_INTERVAL = 0.2  # giây giữa hai mẫu, tránh lưu quá nhiều khung gần giống nhau
N_LANDMARKS = 33
HEADER = ["session_id", "label", "timestamp", "frame_w", "frame_h"] + [
    f"lm{i}_{c}" for i in range(N_LANDMARKS) for c in ("x", "y", "z", "v")
]
LABEL_COLORS = {"GOOD": (0, 200, 0), "BAD": (0, 0, 255)}


def _next_session_id(path: Path) -> int:
    if not path.is_file():
        return 0
    with open(path, encoding="utf-8") as f:
        ids = [int(row["session_id"]) for row in csv.DictReader(f)]
    return max(ids, default=-1) + 1


def collect(person: str, camera: int = 0, out_dir: Path = DEFAULT_OUT_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{person}.csv"
    session_id = _next_session_id(out_path)
    is_new = not out_path.is_file()

    cap = cv2.VideoCapture(camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise RuntimeError(f"Không mở được webcam {camera}")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    counts = {"GOOD": 0, "BAD": 0}
    recording, last_saved = None, 0.0
    drawer, pose_module = mp.solutions.drawing_utils, mp.solutions.pose

    with open(out_path, "a", newline="", encoding="utf-8") as f, \
            pose_module.Pose(model_complexity=1) as pose:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(HEADER)

        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            view = cv2.flip(frame, 1)  # hiển thị kiểu gương cho dễ ngồi, dữ liệu lưu không lật
            valid = False
            if res.pose_landmarks:
                arr = landmarks_to_array(res.pose_landmarks.landmark)
                valid = build_geometric_features(arr, (w, h)) is not None
                drawn = frame.copy()
                drawer.draw_landmarks(drawn, res.pose_landmarks, pose_module.POSE_CONNECTIONS)
                view = cv2.flip(drawn, 1)

                now = time.time()
                if recording and valid and now - last_saved >= SAMPLE_INTERVAL:
                    writer.writerow([session_id, recording, f"{now:.3f}", w, h]
                                    + [f"{v:.5f}" for v in arr.reshape(-1)])
                    counts[recording] += 1
                    last_saved = now

            status = f"DANG GHI {recording}" if recording else "Dung (g=GOOD, b=BAD, space=dung, q=thoat)"
            color = LABEL_COLORS.get(recording, (255, 255, 255))
            cv2.putText(view, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            cv2.putText(view, f"GOOD: {counts['GOOD']}  BAD: {counts['BAD']}", (10, 62),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            if not valid:
                cv2.putText(view, "Khong thay du mat va 2 vai - khong ghi", (10, 94),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 165, 255), 2)
            cv2.imshow("Thu du lieu tu the", view)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            new_state = recording
            if key == ord("g"):
                new_state = None if recording == "GOOD" else "GOOD"
            elif key == ord("b"):
                new_state = None if recording == "BAD" else "BAD"
            elif key == ord(" "):
                new_state = None
            if new_state != recording:
                if recording:
                    session_id += 1
                recording = new_state
                f.flush()

    cap.release()
    cv2.destroyAllWindows()
    print(f"[✓] Đã lưu vào {out_path}: GOOD={counts['GOOD']}, BAD={counts['BAD']} mẫu mới")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--person", required=True, help="Tên người ngồi, dùng làm tên file CSV")
    parser.add_argument("--camera", type=int, default=0)
    args = parser.parse_args()
    collect(args.person, args.camera)
