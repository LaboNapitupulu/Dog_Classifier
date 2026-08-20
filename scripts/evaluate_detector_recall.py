"""Smoke-test dog-detector recall on a directory known to contain dogs."""

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

from PIL import Image, UnidentifiedImageError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.inference import detect_and_crop_dogs

SUPPORTED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def collect_images(root):
    return sorted(path for path in root.rglob("*") if path.suffix.lower() in SUPPORTED_SUFFIXES)


def evaluate(paths):
    source_counts = {
        "yolo_primary": 0,
        "yolo_low_confidence": 0,
        "missed": 0,
        "invalid": 0,
    }
    latencies = []
    misses = []
    for path in paths:
        try:
            with Image.open(path) as candidate:
                image = candidate.convert("RGB")
        except (OSError, UnidentifiedImageError):
            source_counts["invalid"] += 1
            continue

        started = time.perf_counter()
        detections = detect_and_crop_dogs(image)
        latencies.append((time.perf_counter() - started) * 1000)
        if detections:
            source_counts[detections[0]["detection_source"]] += 1
        else:
            source_counts["missed"] += 1
            misses.append(str(path.relative_to(PROJECT_ROOT)))

    valid_count = len(paths) - source_counts["invalid"]
    detected = valid_count - source_counts["missed"]
    return {
        "sample_size": len(paths),
        "valid_images": valid_count,
        "detected_images": detected,
        "recall": round(detected / valid_count, 4) if valid_count else 0.0,
        "source_counts": source_counts,
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "p95": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 2)
            if latencies
            else 0.0,
        },
        "misses": misses,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "dataset",
        type=Path,
        help="Directory containing images that are known to include a dog.",
    )
    parser.add_argument("--sample", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-recall", type=float, default=0.0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    dataset = args.dataset.resolve()
    paths = collect_images(dataset)
    if not paths:
        raise SystemExit(f"No supported images found under {dataset}")
    if args.sample and len(paths) > args.sample:
        paths = random.Random(args.seed).sample(paths, args.sample)

    report = evaluate(paths)
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if report["recall"] < args.min_recall:
        raise SystemExit(f"Detector recall {report['recall']:.3f} is below {args.min_recall:.3f}.")


if __name__ == "__main__":
    main()
