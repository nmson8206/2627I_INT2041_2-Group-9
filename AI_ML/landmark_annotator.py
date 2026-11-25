"""Đo sai số toạ độ điểm mốc MediaPipe so với điểm do người click tay (MAE/RMSE).

Ba bước, chạy ở thư mục gốc repo:
    python -m AI_ML.landmark_annotator chup --n 50       # chụp ảnh webcam (Space chụp, q thoát)
    python -m AI_ML.landmark_annotator gan               # click 7 điểm trên từng ảnh
    python -m AI_ML.landmark_annotator danh_gia          # so MediaPipe với điểm click, ghi reports/

Ảnh và nhãn nằm trong data/landmark_gt/ (bị .gitignore, không lên GitHub vì có mặt người).
Lúc click, tool KHÔNG hiện điểm MediaPipe để người gán không bị ảnh hưởng.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001, S110
        pass

GT_DIR = Path("data/landmark_gt")
IMAGE_DIR = GT_DIR / "images"
LABEL_FILE = GT_DIR / "labels.csv"
REPORT_STEM = Path("reports/landmark_error")

# Thứ tự click. Tên tiếng Việt kèm bên trái/phải CỦA NGƯỜI TRONG ẢNH (không phải bên màn hình).
POINTS = [
    ("nose", 0, "MUI (dau mui)"),
    ("left_eye", 2, "MAT TRAI cua nguoi (ben PHAI man hinh) - giua con nguoi"),
    ("right_eye", 5, "MAT PHAI cua nguoi (ben TRAI man hinh) - giua con nguoi"),
    ("left_ear", 7, "TAI TRAI cua nguoi (ben PHAI man hinh) - lo tai"),
    ("right_ear", 8, "TAI PHAI cua nguoi (ben TRAI man hinh) - lo tai"),
    ("left_shoulder", 11, "VAI TRAI cua nguoi (ben PHAI man hinh) - dinh khop vai"),
    ("right_shoulder", 12, "VAI PHAI cua nguoi (ben TRAI man hinh) - dinh khop vai"),
]
NAMES = [p[0] for p in POINTS]
LABEL_HEADER = ["image"] + [f"{n}_{c}" for n in NAMES for c in ("x", "y")]
VIS_THRESHOLD = 0.5


# ---------------------------------------------------------------- chụp ảnh
def capture(n: int, camera: int, width: int, height: int, interval: float) -> None:
    """Space: chụp 1 ảnh; a: bật/tắt tự chụp mỗi `interval` giây; q/Esc: thoát."""
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(camera, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(camera)
    if not cap.isOpened():
        raise SystemExit(f"Không mở được webcam {camera}")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    taken = len(list(IMAGE_DIR.glob("*.png")))
    auto, last = False, 0.0
    print(f"Đã có {taken} ảnh. Space: chụp | a: tự chụp mỗi {interval:g}s | q: thoát")
    while taken < n:
        ok, frame = cap.read()
        if not ok:
            break
        now = time.time()
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("a"):
            auto, last = not auto, now
        if key == ord(" ") or (auto and now - last >= interval):
            last = now
            path = IMAGE_DIR / f"img_{datetime_stamp()}_{taken:03d}.png"
            cv2.imwrite(str(path), frame)
            taken += 1
            print(f"[✓] {path.name} ({taken}/{n})")
        view = cv2.flip(frame, 1)
        msg = f"{taken}/{n} anh | Space chup | a tu chup: {'BAT' if auto else 'tat'} | q thoat"
        cv2.putText(view, msg, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
        cv2.putText(view, msg, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.putText(view, "Doi tu the giua cac anh: thang, cui, nghieng, lech vai, nga sau, gu",
                    (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.imshow("Chup anh gan diem", view)
    cap.release()
    cv2.destroyAllWindows()
    print(f"Xong: {taken} ảnh trong {IMAGE_DIR}")


def datetime_stamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


# ---------------------------------------------------------------- click điểm
def load_labels() -> Dict[str, List[Optional[float]]]:
    if not LABEL_FILE.is_file():
        return {}
    out = {}
    with open(LABEL_FILE, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["image"]] = [float(r[c]) if r[c] not in ("", None) else None for c in LABEL_HEADER[1:]]
    return out


def save_labels(labels: Dict[str, List[Optional[float]]]) -> None:
    GT_DIR.mkdir(parents=True, exist_ok=True)
    with open(LABEL_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(LABEL_HEADER)
        for img in sorted(labels):
            w.writerow([img] + ["" if v is None else f"{v:.2f}" for v in labels[img]])


def annotate(scale: float, redo: bool) -> None:
    """Click lần lượt 7 điểm. z: xoá điểm vừa click; x: điểm này không thấy (bỏ qua);
    Enter/Space: ảnh tiếp (khi đủ 7 điểm); b: ảnh trước; q/Esc: lưu và thoát."""
    images = sorted(IMAGE_DIR.glob("*.png"))
    if not images:
        raise SystemExit(f"Chưa có ảnh trong {IMAGE_DIR}. Chạy bước 'chup' trước.")
    labels = load_labels()
    todo = images if redo else [p for p in images if p.name not in labels]
    if not todo:
        print("Tất cả ảnh đã được gán. Dùng --lam_lai để gán lại từ đầu.")
        return
    print(f"{len(todo)} ảnh cần gán. z: xoá điểm vừa click | x: điểm không thấy | "
          "Enter: ảnh tiếp | b: ảnh trước | q: lưu và thoát")
    win = "Gan diem (click chuot trai)"
    cv2.namedWindow(win, cv2.WINDOW_AUTOSIZE)
    state = {"pts": []}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(state["pts"]) < len(POINTS):
            state["pts"].append((x / scale, y / scale))

    cv2.setMouseCallback(win, on_mouse)
    i = 0
    while 0 <= i < len(todo):
        path = todo[i]
        img = cv2.imread(str(path))
        old = labels.get(path.name)
        state["pts"] = ([None if old[2 * k] is None else (old[2 * k], old[2 * k + 1])
                         for k in range(len(POINTS))] if old else [])
        while True:
            view = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
            for k, p in enumerate(state["pts"]):
                if p is None:
                    continue
                c = (int(p[0] * scale), int(p[1] * scale))
                cv2.drawMarker(view, c, (0, 255, 0), cv2.MARKER_CROSS, 14, 1)
                cv2.putText(view, str(k + 1), (c[0] + 5, c[1] - 5), cv2.FONT_HERSHEY_SIMPLEX,
                            0.45, (0, 255, 0), 1)
            k = len(state["pts"])
            head = f"Anh {i + 1}/{len(todo)} {path.name}"
            task = (f"Click {k + 1}/7: {POINTS[k][2]}   (x: khong thay)" if k < len(POINTS)
                    else "Du 7 diem. Enter: anh tiep | z: sua diem cuoi")
            for y0, s in ((22, head), (46, task)):
                cv2.putText(view, s, (10, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
                cv2.putText(view, s, (10, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            cv2.imshow(win, view)
            key = cv2.waitKey(20) & 0xFF
            if key in (ord("q"), 27):
                if len(state["pts"]) == len(POINTS):
                    labels[path.name] = _flatten(state["pts"])
                save_labels(labels)
                cv2.destroyAllWindows()
                print(f"Đã lưu {len(labels)} ảnh vào {LABEL_FILE}")
                return
            if key == ord("z") and state["pts"]:
                state["pts"].pop()
            elif key == ord("x") and len(state["pts"]) < len(POINTS):
                state["pts"].append(None)
            elif key in (13, 10, ord(" ")) and len(state["pts"]) == len(POINTS):
                labels[path.name] = _flatten(state["pts"])
                save_labels(labels)
                i += 1
                break
            elif key == ord("b") and i > 0:
                i -= 1
                break
    cv2.destroyAllWindows()
    print(f"Xong. Đã lưu {len(labels)} ảnh vào {LABEL_FILE}")


def _flatten(pts) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for p in pts:
        out += [None, None] if p is None else [float(p[0]), float(p[1])]
    return out


# ---------------------------------------------------------------- đánh giá
def mediapipe_points(images: List[Path], model_complexity: int = 1) -> Dict[str, np.ndarray]:
    """Toạ độ pixel (7, 3: x, y, visibility) của MediaPipe Pose, cùng cấu hình mô hình với app."""
    import mediapipe as mp
    out = {}
    with mp.solutions.pose.Pose(static_image_mode=True, model_complexity=model_complexity,
                                min_detection_confidence=0.5) as pose:
        for path in images:
            img = cv2.imread(str(path))
            h, w = img.shape[:2]
            res = pose.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            if not res.pose_landmarks:
                out[path.name] = None
                continue
            lm = res.pose_landmarks.landmark
            out[path.name] = np.array([[lm[i].x * w, lm[i].y * h, lm[i].visibility]
                                       for _, i, _ in POINTS])
    return out


def compute_errors(gt: Dict[str, List[Optional[float]]], pred: Dict[str, Optional[np.ndarray]]) -> Dict:
    """MAE, RMSE (pixel), độ lệch trung bình dx/dy, sai số theo độ rộng vai, PCK."""
    per = {n: {"err": [], "dx": [], "dy": [], "rel": []} for n in NAMES}
    missed = {n: 0 for n in NAMES}
    n_images = n_no_person = 0
    for img, vals in gt.items():
        if img not in pred:
            continue
        n_images += 1
        p = pred[img]
        g = np.array([[np.nan if v is None else v for v in vals[2 * k:2 * k + 2]]
                      for k in range(len(NAMES))], dtype=float)
        sw = float(np.linalg.norm(g[5] - g[6])) if not np.isnan(g[5:7]).any() else np.nan
        if p is None:
            n_no_person += 1
        for k, n in enumerate(NAMES):
            if np.isnan(g[k]).any():
                continue
            if p is None or p[k, 2] < VIS_THRESHOLD:
                missed[n] += 1
                continue
            d = p[k, :2] - g[k]
            e = float(np.hypot(*d))
            per[n]["err"].append(e)
            per[n]["dx"].append(float(d[0]))
            per[n]["dy"].append(float(d[1]))
            if np.isfinite(sw) and sw > 1:
                per[n]["rel"].append(e / sw)

    def summ(v, miss):
        err, rel = np.array(v["err"]), np.array(v["rel"])
        if len(err) == 0:
            return {"n": 0, "missed": miss}
        return {
            "n": int(len(err)), "missed": miss,
            "mae_px": round(float(err.mean()), 2),
            "rmse_px": round(float(np.sqrt((err ** 2).mean())), 2),
            "median_px": round(float(np.median(err)), 2),
            "bias_dx_px": round(float(np.mean(v["dx"])), 2),
            "bias_dy_px": round(float(np.mean(v["dy"])), 2),
            "mae_rel_shoulder": round(float(rel.mean()), 4) if len(rel) else None,
            "pck_0.05": round(float(np.mean(rel <= 0.05)), 4) if len(rel) else None,
            "pck_0.10": round(float(np.mean(rel <= 0.10)), 4) if len(rel) else None,
        }

    per_point = {n: summ(per[n], missed[n]) for n in NAMES}
    all_v = {k: sum((per[n][k] for n in NAMES), []) for k in ("err", "dx", "dy", "rel")}
    return {"n_images": n_images, "no_person": n_no_person, "points": per_point,
            "overall": summ(all_v, sum(missed.values()))}


def to_text(res: Dict) -> str:
    lines = [
        "Sai số toạ độ điểm mốc MediaPipe Pose (model_complexity=1 như app) so với điểm click tay",
        f"{res['n_images']} ảnh, {res['no_person']} ảnh MediaPipe không thấy người",
        "MAE = trung bình khoảng cách Euclid; bias = MediaPipe - click tay (dx > 0: lệch phải, dy > 0: lệch xuống)",
        "rel = chia cho độ rộng vai click tay; PCK@0.05 = tỉ lệ điểm sai dưới 5% độ rộng vai",
        "",
        f"{'Điểm':<16}{'n':>4}{'MAE':>8}{'RMSE':>8}{'trung vị':>10}{'dx':>7}{'dy':>7}"
        f"{'MAE rel':>9}{'PCK.05':>8}{'PCK.10':>8}{'trượt':>7}",
    ]
    rows = list(res["points"].items()) + [("TẤT CẢ", res["overall"])]
    for n, v in rows:
        if v["n"] == 0:
            lines.append(f"{n:<16}{0:>4}{'-':>8}")
            continue
        rel = lambda k: "-" if v[k] is None else f"{v[k]:.3f}"  # noqa: E731
        lines.append(f"{n:<16}{v['n']:>4}{v['mae_px']:>8.2f}{v['rmse_px']:>8.2f}{v['median_px']:>10.2f}"
                     f"{v['bias_dx_px']:>7.1f}{v['bias_dy_px']:>7.1f}{rel('mae_rel_shoulder'):>9}"
                     f"{rel('pck_0.05'):>8}{rel('pck_0.10'):>8}{v['missed']:>7}")
    lines += ["", "Lưu ý: điểm click tay cũng có sai số của người gán (thường 2–3 pixel), "
                  "nhất là tai bị tóc che và khớp vai dưới áo."]
    return "\n".join(lines) + "\n"


def evaluate(report_stem: Path = REPORT_STEM) -> Dict:
    labels = load_labels()
    if not labels:
        raise SystemExit(f"Chưa có nhãn trong {LABEL_FILE}. Chạy bước 'gan' trước.")
    images = [IMAGE_DIR / name for name in sorted(labels) if (IMAGE_DIR / name).is_file()]
    res = compute_errors(labels, mediapipe_points(images))
    res["image_size"] = list(cv2.imread(str(images[0])).shape[1::-1]) if images else None
    report_stem.parent.mkdir(parents=True, exist_ok=True)
    report_stem.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    text = to_text(res)
    report_stem.with_suffix(".txt").write_text(text, encoding="utf-8")
    print(text)
    print(f"[✓] Đã ghi {report_stem}.txt / .json")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("chup", help="chụp ảnh webcam")
    c.add_argument("--n", type=int, default=50, help="tổng số ảnh cần có")
    c.add_argument("--camera", type=int, default=0)
    c.add_argument("--width", type=int, default=640)
    c.add_argument("--height", type=int, default=480)
    c.add_argument("--interval", type=float, default=2.0, help="số giây giữa 2 ảnh khi tự chụp")
    g = sub.add_parser("gan", help="click 7 điểm trên từng ảnh")
    g.add_argument("--scale", type=float, default=1.5, help="phóng ảnh khi hiện để click chính xác hơn")
    g.add_argument("--lam_lai", action="store_true", help="gán lại cả các ảnh đã gán")
    sub.add_parser("danh_gia", help="tính MAE/RMSE, ghi reports/landmark_error.*")
    a = ap.parse_args()
    if a.cmd == "chup":
        capture(a.n, a.camera, a.width, a.height, a.interval)
    elif a.cmd == "gan":
        annotate(a.scale, a.lam_lai)
    else:
        evaluate()
