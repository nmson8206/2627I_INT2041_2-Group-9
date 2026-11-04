
import argparse
import math
import time

import cv2

from AI_ML.model_service import ModelService, RuleBasedPostureClassifier
from computer_vision.camera_manager import CameraManager
from posture_pipeline import PosturePipeline


WINDOW_NAME = "PostureAI - Debug Camera"


def calculate_tilt(a, b, width, height):
    if a is None or b is None:
        return None

    dx = (b.x - a.x) * width
    dy = (b.y - a.y) * height

    if abs(dx) < 1e-6:
        return None

    return math.degrees(math.atan2(abs(dy), abs(dx)))


def draw_debug(frame, packet, result, fps):
    height, width = frame.shape[:2]

    # Draw MediaPipe upper-body landmarks
    points = packet.raw_landmarks

    if points is not None and len(points) >= 13:
        connections = [
            (2, 5),    # Eyes
            (7, 11),   # Left ear to shoulder
            (8, 12),   # Right ear to shoulder
            (11, 12),  # Shoulders
        ]

        for a, b in connections:
            p1 = points[a]
            p2 = points[b]

            if min(p1.visibility, p2.visibility) < 0.5:
                continue

            start = (
                int(p1.x * width),
                int(p1.y * height),
            )
            end = (
                int(p2.x * width),
                int(p2.y * height),
            )

            cv2.line(frame, start, end, (0, 255, 0), 2)

        for index in [2, 5, 7, 8, 11, 12]:
            point = points[index]

            if point.visibility >= 0.5:
                center = (
                    int(point.x * width),
                    int(point.y * height),
                )
                cv2.circle(
                    frame, center, 5, (0, 255, 255), -1
                )

    # Calculate geometric measurements
    shoulder_tilt = None
    eye_tilt = None

    pose = packet.landmarks

    if pose is not None:
        shoulder_tilt = calculate_tilt(
            pose.left_shoulder,
            pose.right_shoulder,
            width,
            height,
        )

        eye_tilt = calculate_tilt(
            pose.left_eye,
            pose.right_eye,
            width,
            height,
        )

    label = result.label.value

    colors = {
        "GOOD": (0, 220, 0),
        "BAD": (0, 0, 255),
        "UNKNOWN": (0, 220, 255),
    }

    color = colors.get(label, (255, 255, 255))

    # Draw information panel
    cv2.rectangle(
        frame, (0, 0), (350, 195),
        (25, 25, 25), -1
    )

    def metric(name, value, y, text_color=(255, 255, 255)):
        cv2.putText(
            frame,
            f"{name}: {value}",
            (12, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            text_color,
            2,
        )

    metric("Posture", label, 30, color)
    metric("FPS", f"{fps:.1f}", 60)
    metric("Confidence", f"{result.confidence:.2f}", 90)

    metric(
        "Shoulder tilt",
        f"{shoulder_tilt:.1f} deg"
        if shoulder_tilt is not None else "N/A",
        120,
    )

    metric(
        "Eye tilt",
        f"{eye_tilt:.1f} deg"
        if eye_tilt is not None else "N/A",
        150,
    )

    metric("Frame", packet.frame_id, 180)

    cv2.putText(
        frame,
        "Press Q to quit | D: toggle overlay",
        (12, height - 15),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (255, 255, 255),
        2,
    )

    return frame


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--camera", type=int, default=0
    )
    parser.add_argument(
        "--seconds", type=float, default=0
    )
    parser.add_argument(
        "--no-preview", action="store_true"
    )
    parser.add_argument(
        "--classifier", choices=["model", "rule"], default="model",
        help="model: model da train; rule: luat V0 theo do nghieng",
    )

    args = parser.parse_args()

    camera = CameraManager(args.camera)

    if not camera.open():
        raise SystemExit(
            f"Cannot open camera {args.camera}"
        )

    pipeline = None
    overlay_enabled = True

    try:
        classifier = (
            ModelService() if args.classifier == "model"
            else RuleBasedPostureClassifier()
        )
        pipeline = PosturePipeline(classifier=classifier)

        start_time = time.monotonic()
        previous_time = start_time
        last_print = 0.0

        if not args.no_preview:
            cv2.namedWindow(
                WINDOW_NAME, cv2.WINDOW_NORMAL
            )
            cv2.resizeWindow(
                WINDOW_NAME, 960, 540
            )
            cv2.moveWindow(
                WINDOW_NAME, 100, 100
            )

        while True:
            now = time.monotonic()

            if (
                args.seconds > 0
                and now - start_time >= args.seconds
            ):
                break

            success, frame = camera.read()

            if not success:
                print("Camera read failed")
                break

            # CV -> landmarks -> classifier
            packet = pipeline.cv_pipeline.process(frame)
            result = pipeline.classifier.analyze(packet)

            now = time.monotonic()
            fps = 1.0 / max(
                now - previous_time, 1e-6
            )
            previous_time = now

            # Print results periodically
            if now - last_print >= 0.5:
                print(
                    f"frame={result.frame_id} "
                    f"posture={result.label.value} "
                    f"confidence={result.confidence:.2f}"
                )
                last_print = now

            # Show camera preview
            if not args.no_preview:
                preview = frame.copy()

                if overlay_enabled:
                    preview = draw_debug(
                        preview, packet, result, fps
                    )

                cv2.imshow(WINDOW_NAME, preview)

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    break

                if key == ord("d"):
                    overlay_enabled = not overlay_enabled

    finally:
        if pipeline is not None:
            pipeline.close()

        camera.release()
        cv2.destroyAllWindows()

        print("Pipeline stopped.")


if __name__ == "__main__":
    main()
