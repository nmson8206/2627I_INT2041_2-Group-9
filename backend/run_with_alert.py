"""Chay Camera -> CV -> AI -> canh bao tren terminal, khong can UI.

Chay tu thu muc goc project:
    python -m backend.run_with_alert --camera 0 --classifier rule
"""
import argparse
import time

import cv2

from AI_ML.model_service import ModelService, RuleBasedPostureClassifier
from backend.alert_policy import AlertPolicy
from computer_vision.camera_manager import CameraManager
from posture_pipeline import PosturePipeline
from run_pipeline_v0 import WINDOW_NAME, draw_debug


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--classifier", choices=["rule", "model"], default="rule")
    parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()

    camera = CameraManager(args.camera)
    if not camera.open():
        raise SystemExit(f"Khong mo duoc camera {args.camera}")

    pipeline = None
    try:
        classifier = (
            RuleBasedPostureClassifier()
            if args.classifier == "rule"
            else ModelService()
        )
        pipeline = PosturePipeline(classifier=classifier)
        alert = AlertPolicy(time=5.0, cooldown=30.0)

        start = time.monotonic()
        last_print = start - 1.0
        previous_frame = start

        if not args.no_preview:
            cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(WINDOW_NAME, 960, 540)

        print("Dang theo doi tu the. BAD lien tuc 5 giay se in canh bao. Nhan Q de thoat.", flush=True)
        while True:
            if args.seconds > 0 and time.monotonic() - start >= args.seconds:
                break

            success, frame = camera.read()
            if not success or frame is None:
                print("Khong doc duoc frame tu camera.", flush=True)
                break

            packet = pipeline.cv_pipeline.process(frame)
            result = pipeline.classifier.analyze(packet)

            if alert.update(result):
                print("\n[CANH BAO] Tu the can dieu chinh da keo dai it nhat 5 giay!\n", flush=True)

            now = time.monotonic()
            if now - last_print >= 0.5:
                print(f"frame={result.frame_id} posture={result.label.value}", flush=True)
                last_print = now

            if not args.no_preview:
                fps = 1.0 / max(now - previous_frame, 1e-6)
                preview = draw_debug(frame.copy(), packet, result, fps)
                cv2.imshow(WINDOW_NAME, preview)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            previous_frame = now

    finally:
        try:
            if pipeline is not None:
                try:
                    close_ai = getattr(
                        pipeline.classifier, "close", None
                    )

                    if callable(close_ai):
                        close_ai()
                finally:
                    pipeline.close()
        finally:
            try:
                camera.release()
            finally:
                cv2.destroyAllWindows()

        print("Pipeline stopped.", flush=True)


if __name__ == "__main__":
    main()
