import signal
import sys
import time

from PySide6.QtCore import QCoreApplication, QTimer

from backend.app_controller import AppController
from backend.monitor_worker import MonitorWorker
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.model_service import RuleBasedPostureClassifier

def main():
    app = QCoreApplication(sys.argv)
    cv_pipeline = CVPipeline()
    ai_engine = RuleBasedPostureClassifier()
    #khoi tao backend
    worker = MonitorWorker(
        camera_index=0,
        target_fps=15,
        cv_pipeline=cv_pipeline,
        ai_engine= ai_engine,
        w_time=2.0,  #set tam sau sua laio
        cooldown_s= 5.0  # set tam de test
    )

    last_print = 0.0

    #nhan ket qua AI
    def on_posture(result):
        nonlocal last_print

        now = time.monotonic()
        if now - last_print>= 1:
            print(
                f"Posture: {result.label.value} | "
                f"Confidence: {result.confidence:.2%}",
                flush=True
                )
            last_print = now

    # Nhận cảnh báo
    def on_alert(message):
        print(f"[CANH BAO] {message}", flush=True)

    def on_error(message):
        print(f"[LOI] {message}", flush=True)
        worker.stop()

    # Kết nối các tín hiệu
    worker.posture_ready.connect(on_posture)
    worker.alert_triggered.connect(on_alert)
    worker.error_occurred.connect(on_error)
    worker.finished.connect(app.quit)

    # Cho phép Ctrl+C để dừng
    signal.signal(signal.SIGINT, lambda *_: worker.stop())

    timer = QTimer()
    timer.timeout.connect(lambda: None)
    timer.start(100)

    print("PostureAI dang chay...")
    worker.start()

    try:
        app.exec()
    finally:
        worker.stop()
        worker.wait()
        cv_pipeline.close()
        if hasattr(ai_engine, "close"):
            ai_engine.close()

    return 0
if __name__ == "__main__":
    sys.exit(main())
