import argparse
import csv
import time
import statistics
from pathlib import Path
from datetime import datetime

import psutil


def benchmark(pid, mode, duration, warmup):
    process = psutil.Process(pid)
    logical_cpus = psutil.cpu_count(logical=True) or 1

    output_dir = Path(__file__).resolve().parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{mode}_{timestamp}.csv"

    print(f"Process ID: {pid}")
    print(f"Mode: {mode}")
    print(f"Logical CPUs: {logical_cpus}")
    print(f"Warm-up: {warmup}s")
    print(f"Duration: {duration}s")

    time.sleep(warmup)

    process.cpu_percent(interval=None)

    records = []
    started_at = time.monotonic()

    for _ in range(duration):
        cpu_raw = process.cpu_percent(interval=1.0)
        cpu_normalized = cpu_raw / logical_cpus

        ram_mb = process.memory_info().rss / (1024 ** 2)

        elapsed = time.monotonic() - started_at

        record = {
            "elapsed_seconds": round(elapsed, 3),
            "mode": mode,
            "cpu_raw_percent": round(cpu_raw, 3),
            "cpu_percent": round(cpu_normalized, 3),
            "ram_mib": round(ram_mb, 3),
        }

        records.append(record)

        print(
            f"[{elapsed:6.1f}s] "
            f"CPU: {cpu_normalized:6.2f}% | "
            f"RAM: {ram_mb:7.2f} MiB"
        )

    with output_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=records[0].keys()
        )

        writer.writeheader()
        writer.writerows(records)

    cpu_values = [r["cpu_percent"] for r in records]
    ram_values = [r["ram_mib"] for r in records]

    print("\n========== BENCHMARK SUMMARY ==========")
    print(f"Mode: {mode}")
    print(f"Samples: {len(records)}")

    print(f"Average CPU: {statistics.mean(cpu_values):.2f}%")
    print(f"Maximum CPU: {max(cpu_values):.2f}%")

    print(f"Average RAM: {statistics.mean(ram_values):.2f} MiB")
    print(f"Maximum RAM: {max(ram_values):.2f} MiB")

    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--pid", type=int, required=True)

    parser.add_argument(
        "--mode",
        choices=["idle", "foreground", "background"],
        required=True
    )

    parser.add_argument("--duration", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=10)

    args = parser.parse_args()

    if args.duration <= 0 or args.warmup < 0:
        parser.error("Invalid duration or warmup")

    try:
        benchmark(
            args.pid,
            args.mode,
            args.duration,
            args.warmup
        )
    except psutil.NoSuchProcess:
        parser.exit(1, "Process does not exist or has exited.\n")