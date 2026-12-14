"""Chụp giao diện thật và đo độ trễ CV + AI mà không mở webcam.

capture: chạy MainWindow, phát lại điểm mốc đã thu của p03 (GOOD rồi FORWARD_HEAD) thay cho camera;
         vùng camera là ảnh trống. Trang Thống kê đọc bản sao của data/sessions.db.
bench:   chạy MonitorWorker với 50 ảnh 640x480 trong data/landmark_gt/images thay cho camera
         (mỗi ảnh giữ 1 giây), đo thời gian CVPipeline.process và Posture6Classifier.analyze.
Không ghi gì ngoài reports/latex/. Chạy ở gốc repo: python reports/latex/data/ui_capture.py capture|bench
"""
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import backend.monitor_worker as mw  # noqa: E402
import backend.session_repository as sr  # noqa: E402
import backend.settings as st  # noqa: E402
from AI_ML.posture6_service import Posture6Classifier  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
TMP = Path(tempfile.mkdtemp())
shutil.copy(ROOT / "data/sessions.db", TMP / "sessions.db")
sr.user_data_dir = st.user_data_dir = lambda: TMP
MODEL = ROOT / "models/posture6.joblib"
mode = sys.argv[1]


class FakeCamera:
    frames, hold = [], 15

    def __init__(self, _index):
        self.i = 0

    def open(self):
        return True

    def read(self):
        f = self.frames[(self.i // self.hold) % len(self.frames)]
        self.i += 1
        return True, f.copy()

    def release(self):
        pass


mw.CameraManager = FakeCamera
app = QApplication([])


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


if mode == "capture":
    from evaluate_app import to_packets
    import pandas as pd
    from dataclasses import replace
    from ui.main_window import MainWindow
    from ui.eye_break_dialog import EyeBreakDialog

    df = pd.read_csv(ROOT / "data/posture_landmarks_6/p03_den_tran_20261119_180203.csv")
    good = to_packets(df[df.posture == "GOOD"].sort_values("timestamp"))[:32]
    bad = to_packets(df[df.posture == "FORWARD_HEAD"].sort_values("timestamp"))[:60]
    packets = good + bad
    FakeCamera.frames = [np.full((480, 640, 3), 70, np.uint8)]

    # Ảnh nhiễu để classify_presence không coi khung là đồng màu; chỉ dùng trong gói dữ liệu, không hiển thị.
    TEXTURE = np.random.default_rng(0).integers(0, 255, (480, 640, 3), dtype=np.uint8)

    class Replay:
        i = 0

        def process(self, _frame):
            p = packets[min(self.i, len(packets) - 1)]
            self.i += 1
            return replace(p, frame=TEXTURE, frame_id=self.i, timestamp=time.time())

        def close(self):
            pass

    win = MainWindow(Replay(), Posture6Classifier(model_path=MODEL),
                     QSettings(str(TMP / "ui.ini"), QSettings.Format.IniFormat))
    from dataclasses import replace as rp
    win.controller.settings = rp(win.controller.settings, target_fps=4)
    win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    win.resize(1280, 820)
    win.show()
    out = ROOT / "reports/latex/figures"

    def shot(w, name):
        wait(0.6)
        w.grab().save(str(out / name))

    def warned():
        return win.status_card.state_label.text(), win.status_card.state_detail.text()

    def theme_to(t):
        win.page_settings.set_appearance(t, 'standard')
        win._change_appearance(t, 'standard')

    alerts = []
    win.controller.warning_triggered.connect(lambda m: alerts.append((time.monotonic(), m)))
    win._on_start()
    t0 = time.monotonic()
    while not alerts and time.monotonic() - t0 < 40:
        wait(0.1)
    print(alerts, warned())
    shot(win, "ui_theo_doi_sang.png")
    theme_to("dark")
    shot(win, "ui_theo_doi_toi.png")
    dlg = EyeBreakDialog(win)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    theme_to("light")
    dlg.show()
    shot(dlg, "ui_nghi_mat_sang.png")
    theme_to("dark")
    shot(dlg, "ui_nghi_mat_toi.png")
    dlg.close()
    for theme, sfx in (("light", "sang"), ("dark", "toi")):
        theme_to(theme)
        for idx, name in ((1, "thong_ke"), (2, "cai_dat")):
            win.sidebar._on_nav_clicked(idx)
            win.resize(1280, 1340 if idx == 2 else 820)
            shot(win, f"ui_{name}_{sfx}.png")
    win._confirm_exit = False
    print("shutdown", win.controller.shutdown())
    wait(1)
else:
    from computer_vision.cv_pipeline import CVPipeline
    from backend.app_controller import AppController
    files = sorted((ROOT / "data/landmark_gt/images").glob("*.png"))
    FakeCamera.frames = [cv2.imread(str(f)) for f in files]
    cv, ai = CVPipeline(), Posture6Classifier(model_path=MODEL)
    t_cv, t_ai, stamps = [], [], []
    p0, a0 = cv.process, ai.analyze

    def process(f):
        s = time.perf_counter(); r = p0(f); t_cv.append((time.perf_counter() - s) * 1e3); return r

    def analyze(p):
        s = time.perf_counter(); r = a0(p); t_ai.append((time.perf_counter() - s) * 1e3)
        stamps.append(time.perf_counter()); return r

    cv.process, ai.analyze = process, analyze
    w = mw.MonitorWorker(settings=AppController.default_settings(), cv_pipeline=cv, ai_engine=ai)
    w.start(); wait(5); n0 = len(stamps); wait(50); n1 = len(stamps)
    w.stop_event.set(); w.wait(5000); cv.close()
    both = sorted(a + b for a, b in zip(t_cv[n0:n1], t_ai[n0:n1]))
    fps = (n1 - n0 - 1) / (stamps[n1 - 1] - stamps[n0])
    text = (f"Sinh bởi reports/latex/data/ui_capture.py bench; HP Victus 16-e0xxx, AMD Ryzen 5 5600H\n"
            f"{n1 - n0} khung, 50 ảnh tĩnh 640x480 (mỗi ảnh lặp {FakeCamera.hold} khung), bỏ 5 giây đầu\n"
            f"FPS {fps:.2f} (mục tiêu 15)\nCV trung bình {statistics.mean(t_cv[n0:n1]):.2f} ms\n"
            f"AI trung bình {statistics.mean(t_ai[n0:n1]):.2f} ms\n"
            f"CV+AI trung bình {statistics.mean(both):.2f} ms, P95 {both[int(np.ceil(len(both) * .95)) - 1]:.2f} ms, "
            f"lớn nhất {both[-1]:.2f} ms\n")
    (Path(__file__).parent / "bench_ryzen.txt").write_text(text, encoding="utf-8")
    print(text)
shutil.rmtree(TMP, ignore_errors=True)
os._exit(0)
