import time
from collections import Counter

import cv2

import AI_ML.posture6_service as service

from backend.paths import resource_path
from backend.contracts import PostureLabel
from computer_vision.camera_manager import CameraManager
from computer_vision.cv_pipeline import CVPipeline
from backend.alert_policy import AlertPolicy


camera = CameraManager(0)
pipeline = CVPipeline()

engine = service.Posture6Classifier(
    model_path=resource_path("models/posture6.joblib")
)

counts = Counter()
policy = AlertPolicy(time=3.0, cooldown=10.0)
bad_since = None
interrupted = False

try:
    if not camera.open():
        raise RuntimeError("Cannot open camera")

    start = time.monotonic()

    while time.monotonic() - start < 25:
        frame_start = time.monotonic()

        success, frame = camera.read()

        if not success or frame is None:
            counts["CAMERA_FAILURE"] += 1
            continue

        packet = pipeline.process(frame)
        result = engine.analyze(packet)
        now = time.monotonic()

        if result.label == PostureLabel.BAD:
            if bad_since is None:
                bad_since = now
                interrupted = False
                print("BAD posture detected")

        elif result.label == PostureLabel.GOOD:
            bad_since = None
            interrupted = False

        elif bad_since is not None:
            interrupted = True

        if policy.update(result, now=now):
            if bad_since is not None:
                delay = now - bad_since

                print(f"ALERT DELAY: {delay:.3f}s")
                print(f"Interrupted by UNKNOWN: {interrupted}")

        if engine._load_failed:
            reason = f"FALLBACK_{result.label.name}"

        elif result.label != PostureLabel.UNKNOWN:
            reason = result.label.name

        elif packet.landmarks is None:
            reason = "NO_LANDMARKS"

        else:
            arr = service._packet_to_array(packet)
            height, width = packet.frame.shape[:2]

            raw = (
                None if arr is None
                else service.raw_features(arr, width, height)
            )

            if arr is None:
                reason = "MISSING_REQUIRED_POINTS"

            elif raw is None:
                reason = "INVALID_FEATURES"

            elif not engine.calibrated:
                reason = "CALIBRATING"

            elif len(engine._history) < service.MIN_SAMPLES:
                reason = "INSUFFICIENT_HISTORY"

            else:
                reason = "LOW_CONFIDENCE"

        counts[reason] += 1

        cv2.putText(
            frame,
            reason,
            (15, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )

        cv2.imshow("PostureAI Debug", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

        elapsed = time.monotonic() - frame_start
        time.sleep(max(0, 1 / 15 - elapsed))

finally:
    camera.release()
    engine.close()
    pipeline.close()
    cv2.destroyAllWindows()

print("\n========== DIAGNOSTIC SUMMARY ==========")

total = sum(counts.values())

for reason, count in counts.most_common():
    print(f"{reason}: {count} ({count / total:.2%})")