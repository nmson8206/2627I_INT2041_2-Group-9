"""Thu dữ liệu tư thế ngồi bằng webcam: GOOD và 6 tư thế xấu (FORWARD_HEAD,
HEAD_TILT, SHOULDER_LEAN, LEAN_SIDE, LEAN_BACK, SLOUCH).

Thu riêng 6 tư thế để dữ liệu đa dạng; khi train (train_posture_model.MERGED_POSTURES)
SHOULDER_LEAN được gộp vào LEAN_SIDE và SLOUCH vào FORWARD_HEAD, nên app chỉ báo 4 tư thế xấu.

Chạy (trong venv của dự án, ở thư mục gốc repo):
    python -m AI_ML.webcam_collector --person p01 --lighting den_tran
    python -m AI_ML.webcam_collector --summary
    python -m AI_ML.webcam_collector --nop --person p01      # đẩy CSV của p01 lên nhánh data

Phím trong cửa sổ xem trước:
    1 GOOD  2 FORWARD_HEAD  3 HEAD_TILT  4 SHOULDER_LEAN  5 LEAN_SIDE  6 LEAN_BACK  7 SLOUCH
    d  xoá lượt vừa ghi      q / Esc  thoát

Mỗi lượt: đếm ngược 3 giây rồi ghi --duration giây, 5 mẫu mỗi giây.
Nên quay GOOD đầu tiên: script lấy lượt GOOD làm mốc của người đó, rồi hiện
ngay trên màn hình tư thế đang ngồi có khớp tiêu chí không (dòng "Luat:").

File ra: data/posture_landmarks_6/<person>_<lighting>_<thời gian>.csv
Cột giống posture_recorder cũ (session_id, label GOOD/BAD, timestamp, frame_w,
frame_h, lm0_x..lm32_v, person, lighting, posture) và thêm rule_label: nhãn mà
luật hình học gán cho khung hình đó, để lọc khung hình chưa vào tư thế.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_OUT_DIR = Path("data/posture_landmarks_6")
SAMPLE_INTERVAL = 0.2
COUNTDOWN_SECONDS = 3
N_LANDMARKS = 33
VIS_THRESHOLD = 0.5
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             "pose_landmarker_full/float16/latest/pose_landmarker_full.task")

POSTURE_KEYS = {
    ord("1"): "GOOD",           # lưng thẳng, vai cân, đầu giữa hai vai
    ord("2"): "FORWARD_HEAD",   # đưa đầu về phía màn hình: mắt hạ thấp, mặt to hơn
    ord("3"): "HEAD_TILT",      # nghiêng đầu sang một bên, vai vẫn cân
    ord("4"): "SHOULDER_LEAN",  # một vai cao một vai thấp (tì một bên tay ghế)
    ord("5"): "LEAN_SIDE",      # dịch cả người sang một bên, đầu vẫn tương đối thẳng
    ord("6"): "LEAN_BACK",      # ngả ra sau: mắt cao hơn, mặt nhỏ lại
    ord("7"): "SLOUCH",         # gù / khom lưng: vai đổ về trước, cả người tụt xuống
}
POSTURES = tuple(POSTURE_KEYS.values())
HINTS = {
    "GOOD": "Ngoi thang, vai can, nhin ngang man hinh",
    "FORWARD_HEAD": "Dua dau ve phia man hinh, lung van tua ghe",
    "HEAD_TILT": "Nghieng dau 15-30 do, giu vai can (doi ben giua cac luot)",
    "SHOULDER_LEAN": "Ha mot vai xuong, dau di theo than",
    "LEAN_SIDE": "Dich ca nguoi sang mot ben, dau giu thang",
    "LEAN_BACK": "Nga lung ra sau ghe, xa camera hon",
    "SLOUCH": "Gu lung, vai do ve truoc, nguoi tut xuong ghe",
}
HEADER = (["session_id", "label", "timestamp", "frame_w", "frame_h"]
          + [f"lm{i}_{c}" for i in range(N_LANDMARKS) for c in ("x", "y", "z", "v")]
          + ["person", "lighting", "posture", "rule_label"])

# Ngưỡng giống hci-dataset/relabel6.py
TH = dict(eye_tilt=12.0, sh_tilt=6.0, neck=25.0, fwd_drop=0.20, fwd_face=1.05,
          back_rise=0.10, back_face=0.92, slouch_drop=0.15)


def _angle(dx, dy):
    a = abs(np.degrees(np.arctan2(dy, dx)))
    return float(min(a, 180.0 - a))


def geometric_features(arr, w, h):
    """Giống AI_ML.feature_builder.build_geometric_features:
    [shoulder_tilt, eye_tilt, neck_lateral, eye_height, face_scale] hoặc None."""
    for i in (2, 5, 11, 12):
        x, y, _, v = arr[i]
        if v < VIS_THRESHOLD or not (0 <= x <= 1 and 0 <= y <= 1):
            return None
    p = lambda i: np.array([arr[i, 0] * w, arr[i, 1] * h])
    ls, rs, le, re_ = p(11), p(12), p(2), p(5)
    sw = float(np.linalg.norm(ls - rs))
    if sw < 1e-3:
        return None
    msh, meye = (ls + rs) / 2, (le + re_) / 2
    neck = meye - msh
    return [_angle(*(ls - rs)), _angle(*(le - re_)),
            float(abs(np.degrees(np.arctan2(neck[0], -neck[1])))),
            (msh[1] - meye[1]) / sw, float(np.linalg.norm(le - re_)) / sw]


def shoulder_drop(arr, w, h, base_sh):
    """Vai tụt xuống bao nhiêu so với lúc GOOD, tính theo độ rộng vai lúc GOOD.

    base_sh = (y giữa vai, độ rộng vai) theo pixel lúc GOOD. Giống rel_shoulder_drop
    trong AI_ML/posture_features.py."""
    if base_sh is None:
        return 0.0
    y0, sw0 = base_sh
    return float(((arr[11, 1] + arr[12, 1]) / 2 * h - y0) / sw0)


def shoulder_pos(arr, w, h):
    return ((arr[11, 1] + arr[12, 1]) / 2 * h,
            float(np.hypot((arr[11, 0] - arr[12, 0]) * w, (arr[11, 1] - arr[12, 1]) * h)))


def rule_label(f, base, drop=0.0):
    """Nhãn theo luật; base = (eye_height, face_scale) trung vị lúc GOOD, None nếu chưa có.
    drop: vai tụt so với lúc GOOD (shoulder_drop)."""
    sh, eye, neck, eh, fs = f
    if eye >= TH["eye_tilt"] and eye >= 1.5 * sh:
        return "HEAD_TILT"
    if sh >= TH["sh_tilt"]:
        return "SHOULDER_LEAN"
    s = {"LEAN_SIDE": max(0.0, neck - eye) / TH["neck"] * 2}
    if base is not None:
        beh, bfs = base
        s["FORWARD_HEAD"] = max((beh - eh) / (TH["fwd_drop"] * beh),
                                (fs / bfs - 1) / (TH["fwd_face"] - 1) if eh < beh else 0.0)
        s["LEAN_BACK"] = (eh - beh) / (TH["back_rise"] * beh) if fs < TH["back_face"] * bfs else 0.0
        s["SLOUCH"] = drop / TH["slouch_drop"]
    k = max(s, key=s.get)
    if s[k] >= 1:
        return k
    return "GOOD" if base is not None else "?"


class Pose:
    """mp.solutions.pose nếu có (mediapipe 0.10.x), không thì Tasks API."""

    def __init__(self, model_path="pose_landmarker_full.task"):
        import mediapipe as mp
        self.mp = mp
        self.legacy = hasattr(mp, "solutions")
        if self.legacy:
            self.pose = mp.solutions.pose.Pose(model_complexity=1)
            return
        from mediapipe.tasks.python import BaseOptions, vision
        if not os.path.exists(model_path):
            import urllib.request
            print(f"Đang tải model về {model_path} ...")
            urllib.request.urlretrieve(MODEL_URL, model_path)
        self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO))
        self.t0 = time.monotonic()

    def detect(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        if self.legacy:
            res = self.pose.process(rgb)
            lms = res.pose_landmarks.landmark if res.pose_landmarks else None
        else:
            img = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
            res = self.pose.detect_for_video(img, int((time.monotonic() - self.t0) * 1000))
            lms = res.pose_landmarks[0] if res.pose_landmarks else None
        if lms is None:
            return None
        return np.array([[l.x, l.y, getattr(l, "z", 0.0),
                          getattr(l, "visibility", None) or 1.0] for l in lms], dtype=np.float32)

    def close(self):
        self.pose.close()


def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)


def _draw(view, arr):
    h, w = view.shape[:2]
    for i in (0, 2, 5, 7, 8, 11, 12):
        cv2.circle(view, (int(arr[i, 0] * w), int(arr[i, 1] * h)), 4, (0, 255, 0), -1)
    for a, b in ((11, 12), (2, 5)):
        cv2.line(view, (int(arr[a, 0] * w), int(arr[a, 1] * h)),
                 (int(arr[b, 0] * w), int(arr[b, 1] * h)), (0, 255, 0), 2)


def _text(view, s, y, color=(255, 255, 255), scale=0.6):
    cv2.putText(view, s, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4)
    cv2.putText(view, s, (10, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2)


def collect(person, lighting, duration, camera, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{person}_{lighting}_{datetime.now():%Y%m%d_%H%M%S}.csv"
    cap = cv2.VideoCapture(camera, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(camera)
    if not cap.isOpened():
        raise SystemExit(f"Không mở được webcam {camera}")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    pose = Pose()
    rows, sessions = [], []          # sessions: (id, posture, số mẫu, số mẫu khớp luật)
    good_feats = []                  # feature các lượt GOOD, làm mốc cho người này
    good_sh = []                     # (y giữa vai, độ rộng vai) lúc GOOD
    base = base_sh = None
    state, posture, sid = "idle", None, -1
    phase_end = last_saved = 0.0
    n_ses = n_match = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        now = time.time()
        arr = pose.detect(frame)
        feats = geometric_features(arr, w, h) if arr is not None else None
        drop = shoulder_drop(arr, w, h, base_sh) if feats is not None else 0.0
        live = rule_label(feats, base, drop) if feats is not None else None

        if state == "countdown" and now >= phase_end:
            state, phase_end, n_ses, n_match = "recording", now + duration, 0, 0
            sid += 1
        if state == "recording" and feats is not None and now - last_saved >= SAMPLE_INTERVAL:
            rows.append([sid, "GOOD" if posture == "GOOD" else "BAD", f"{now:.3f}", w, h]
                        + [f"{v:.5f}" for v in arr.reshape(-1)]
                        + [person, lighting, posture, live])
            n_ses += 1
            n_match += live == posture
            last_saved = now
            if posture == "GOOD":
                good_feats.append(feats)
                good_sh.append(shoulder_pos(arr, w, h))
        if state == "recording" and now >= phase_end:
            sessions.append((sid, posture, n_ses, n_match))
            _write(out_path, rows)
            if good_feats:
                g = np.array(good_feats)
                base = (float(np.median(g[:, 3])), float(np.median(g[:, 4])))
                base_sh = tuple(float(v) for v in np.median(np.array(good_sh), axis=0))
            pct = f"{100 * n_match / n_ses:.0f}%" if n_ses else "-"
            print(f"[✓] Lượt {sid} {posture}: {n_ses} mẫu, khớp luật {n_match} ({pct})")
            state = "idle"

        view = frame.copy()
        if arr is not None:
            _draw(view, arr)
        view = cv2.flip(view, 1)  # hiện kiểu gương, dữ liệu lưu không lật
        if state == "idle":
            _text(view, "1 GOOD 2 FORWARD_HEAD 3 HEAD_TILT 4 SHOULDER_LEAN 5 LEAN_SIDE 6 LEAN_BACK 7 SLOUCH",
                  28, scale=0.5)
            _text(view, "d xoa luot vua ghi | q thoat" + ("" if base else " | Nen quay GOOD truoc"), 56, scale=0.55)
        else:
            color = (0, 200, 255) if state == "countdown" else (0, 0, 255)
            label = "CHUAN BI" if state == "countdown" else "DANG GHI"
            _text(view, f"{label} {posture} {max(0.0, phase_end - now):.1f}s", 30, color, 0.8)
            _text(view, HINTS[posture], 60, scale=0.55)
        if feats is None:
            _text(view, "Khong thay du 2 mat va 2 vai - khong ghi", 92, (0, 165, 255))
        else:
            sh, eye, neck, eh, fs = feats
            ok_col = (0, 255, 0) if state != "idle" and live == posture else (255, 255, 255)
            _text(view, f"Luat: {live}", 92, ok_col, 0.7)
            _text(view, f"vai {sh:4.1f}  mat {eye:4.1f}  co {neck:4.1f}  cao_mat {eh:.2f}  "
                        f"co_mat {fs:.2f}  vai_tut {drop:+.2f}", 120, scale=0.5)
        _text(view, f"{person} | {lighting} | {len(rows)} mau", view.shape[0] - 12, scale=0.55)
        cv2.imshow("Thu du lieu tu the", view)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if state == "idle" and key in POSTURE_KEYS:
            posture, state, phase_end = POSTURE_KEYS[key], "countdown", now + COUNTDOWN_SECONDS
        elif state == "idle" and key == ord("d") and sessions:
            dropped, p, n, _ = sessions.pop()
            rows = [r for r in rows if r[0] != dropped]
            _write(out_path, rows)
            print(f"[i] Đã xoá lượt {dropped} ({p}, {n} mẫu)")

    cap.release()
    cv2.destroyAllWindows()
    pose.close()
    if rows:
        print(f"[✓] Đã lưu {len(rows)} mẫu vào {out_path}")
    elif out_path.is_file():
        out_path.unlink()


def summary(folder):
    counts, match, light = defaultdict(Counter), Counter(), Counter()
    for path in sorted(Path(folder).glob("*.csv")):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                counts[r["person"]][r["posture"]] += 1
                match[r["posture"]] += r["rule_label"] == r["posture"]
                light[r["lighting"]] += 1
    print("person".ljust(10) + "".join(p.rjust(15) for p in POSTURES))
    for person in sorted(counts):
        print(person.ljust(10) + "".join(str(counts[person][p]).rjust(15) for p in POSTURES))
    total = Counter()
    for c in counts.values():
        total.update(c)
    print("khop luat".ljust(10) + "".join(
        (f"{100 * match[p] / total[p]:.0f}%" if total[p] else "-").rjust(15) for p in POSTURES))
    print("Theo ánh sáng:", dict(light))


DATA_BRANCH = "data"


def _git(*args, cwd=None, check=True):
    import subprocess
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    if check and res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} lỗi:\n{res.stderr.strip() or res.stdout.strip()}")
    return res


def nop(person, folder, branch=DATA_BRANCH):
    """Đẩy các CSV của một người lên nhánh `branch` trên GitHub.

    Dùng một worktree tạm nên không đụng tới nhánh và file đang sửa của người chạy.
    File đã có trên nhánh thì bỏ qua; tên file khác nhau nên không xung đột.
    """
    import shutil
    import tempfile

    files = sorted(Path(folder).glob(f"{person}_*.csv"))
    if not files:
        raise SystemExit(f"Không có file {person}_*.csv trong {folder}")
    root = Path(_git("rev-parse", "--show-toplevel").stdout.strip())
    rel_dir = Path(folder).resolve().relative_to(root)
    print(f"[i] Tìm thấy {len(files)} file của {person}. Đang lấy nhánh {branch} từ GitHub...")
    _git("fetch", "origin")
    has_branch = _git("ls-remote", "--exit-code", "--heads", "origin", branch, check=False).returncode == 0
    base = f"origin/{branch}" if has_branch else "origin/main"

    tmp = Path(tempfile.mkdtemp(prefix="nop_du_lieu_"))
    wt = tmp / "wt"
    _git("worktree", "add", "--detach", str(wt), base)
    try:
        for attempt in range(3):
            target = wt / rel_dir
            target.mkdir(parents=True, exist_ok=True)
            new = []
            for f in files:
                dst = target / f.name
                if not dst.exists() or dst.read_bytes() != f.read_bytes():
                    shutil.copy2(f, dst)
                    new.append(str((rel_dir / f.name).as_posix()))
            if not new:
                print("[✓] Tất cả file đã có trên GitHub, không cần nộp thêm.")
                return
            _git("add", "-f", "--", *new, cwd=wt)
            _git("commit", "-m", f"Thêm dữ liệu {person} ({len(new)} file)", cwd=wt)
            push = _git("push", "origin", f"HEAD:refs/heads/{branch}", cwd=wt, check=False)
            if push.returncode == 0:
                print(f"[✓] Đã nộp {len(new)} file lên nhánh {branch}:")
                for n in new:
                    print("    ", n)
                return
            # Có người vừa push trước: lấy bản mới rồi thử lại
            print("[i] Nhánh vừa có người cập nhật, đang thử lại...")
            _git("fetch", "origin", branch, cwd=wt)
            _git("reset", "--hard", f"origin/{branch}", cwd=wt)
        raise SystemExit(f"Push thất bại:\n{push.stderr.strip()}")
    finally:
        _git("worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--person", help="mã người, ví dụ p01 (không dùng tên thật)")
    ap.add_argument("--lighting", default="ban_ngay", help="ban_ngay, den_tran, toi")
    ap.add_argument("--duration", type=float, default=30.0, help="số giây mỗi lượt")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--summary", action="store_true", help="đếm số mẫu trong --out rồi thoát")
    ap.add_argument("--nop", action="store_true",
                    help="đẩy các CSV của --person lên nhánh data trên GitHub rồi thoát")
    a = ap.parse_args()
    if a.nop:
        if not a.person:
            ap.error("--nop cần --person")
        nop(a.person, a.out)
    elif a.summary:
        summary(a.out)
    elif not a.person:
        ap.error("cần --person")
    else:
        collect(a.person, a.lighting, a.duration, a.camera, a.out)
