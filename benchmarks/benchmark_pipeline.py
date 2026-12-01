import argparse
import csv
import math
import statistics
import time

from datetime import datetime
from pathlib import Path

from backend.paths import resource_path
from computer_vision.camera_manager import CameraManager
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.posture6_service import Posture6Classifier


def percentile(values, p):
    ordered = sorted(values)
    index = math.ceil(len(ordered) * p / 100) - 1
    return ordered[max(0, index)]


def benchmark(duration, warmup, target_fps, camera_index):
    camera = None
    cv_pipeline = None
    ai_engine = None

    records = []
    failed_frames = 0
    frame_interval = 1.0 / target_fps

    try:
        model_path = resource_path("models/posture6.joblib")

        if not model_path.is_file():
            raise FileNotFoundError(model_path)

        cv_pipeline = CVPipeline()

        ai_engine = Posture6Classifier(
            model_path=model_path
        )

        camera = CameraManager(camera_index)

        if not camera.open():
            raise RuntimeError("Cannot open camera")

        print(f"Model: {model_path}")
        print(f"Target FPS: {target_fps}")
        print(f"Warm-up: {warmup}s")
        print(f"Duration: {duration}s")
        print("Look at the camera during the benchmark.")

        # Warm-up
        warmup_end = time.perf_counter() + warmup

        while time.perf_counter() < warmup_end:
            started = time.perf_counter()

            success, frame = camera.read()

            if success and frame is not None:
                packet = cv_pipeline.process(frame)
                ai_engine.analyze(packet)

            elapsed = time.perf_counter() - started

            time.sleep(max(0, frame_interval - elapsed))

        print("\nBenchmark started...\n")

        # Benchmark
        benchmark_start = time.perf_counter()
        last_report = benchmark_start

        while time.perf_counter() - benchmark_start < duration:

            frame_start = time.perf_counter()

            success, frame = camera.read()
            capture_end = time.perf_counter()

            if success and frame is not None:

                packet = cv_pipeline.process(frame)
                cv_end = time.perf_counter()

                result = ai_engine.analyze(packet)
                ai_end = time.perf_counter()

                records.append({
                    "frame_id": len(records) + 1,

                    "elapsed_seconds":
                        ai_end - benchmark_start,

                    "capture_ms":
                        (capture_end - frame_start) * 1000,

                    "cv_ms":
                        (cv_end - capture_end) * 1000,

                    "ai_ms":
                        (ai_end - cv_end) * 1000,

                    "processing_ms":
                        (ai_end - capture_end) * 1000,

                    "pipeline_ms":
                        (ai_end - frame_start) * 1000,

                    "label": result.label.name
                })

            else:
                failed_frames += 1

            now = time.perf_counter()

            if now - last_report >= 5:
                elapsed = now - benchmark_start
                fps = len(records) / elapsed

                print(
                    f"[{elapsed:.1f}s] "
                    f"Frames: {len(records)} | "
                    f"FPS: {fps:.2f}"
                )

                last_report = now

            elapsed = time.perf_counter() - frame_start

            time.sleep(max(0, frame_interval - elapsed))

        total_time = time.perf_counter() - benchmark_start

    finally:
        try:
            if camera is not None:
                camera.release()
        finally:
            try:
                if ai_engine is not None:
                    close_ai = getattr(ai_engine, "close", None)

                    if callable(close_ai):
                        close_ai()
            finally:
                if cv_pipeline is not None:
                    cv_pipeline.close()

    if not records:
        raise RuntimeError("No frames were processed")

    output_dir = Path(__file__).resolve().parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"pipeline_{timestamp}.csv"

    with output_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=records[0].keys()
        )

        writer.writeheader()
        writer.writerows(records)

    print("\n========== BENCHMARK SUMMARY ==========")

    print(f"Duration: {total_time:.2f}s")
    print(f"Target FPS: {target_fps}")
    print(f"Processed frames: {len(records)}")
    print(f"Failed frames: {failed_frames}")
    print(f"Actual FPS: {len(records) / total_time:.2f}")

    unknown_frames = sum(
        r["label"] == "UNKNOWN" for r in records
    )

    print(f"UNKNOWN frames: {unknown_frames}")

    for key in [
        "capture_ms",
        "cv_ms",
        "ai_ms",
        "processing_ms",
        "pipeline_ms"
    ]:
        values = [r[key] for r in records]

        print(f"\n{key}:")
        print(f"  Average: {statistics.mean(values):.3f} ms")
        print(f"  P95: {percentile(values, 95):.3f} ms")
        print(f"  Maximum: {max(values):.3f} ms")

    print(f"\nSaved to: {output_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--duration", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--fps", type=int, default=15)
    parser.add_argument("--camera", type=int, default=0)

    args = parser.parse_args()

    if args.duration <= 0 or args.warmup < 0 or args.fps <= 0:
        parser.error("Invalid benchmark settings")

    benchmark(
        duration=args.duration,
        warmup=args.warmup,
        target_fps=args.fps,
        camera_index=args.camera
    )