"""Fit temperature and suggest an abstention threshold from saved predictions."""

import argparse
import json
from pathlib import Path

import numpy as np


def normalize_rows(values):
    values = np.clip(values, 1e-9, None)
    return values / values.sum(axis=1, keepdims=True)


def apply_temperature(probabilities, temperature):
    logits = np.log(np.clip(probabilities, 1e-9, 1.0)) / temperature
    logits -= logits.max(axis=1, keepdims=True)
    return normalize_rows(np.exp(logits))


def negative_log_likelihood(probabilities, labels):
    selected = probabilities[np.arange(len(labels)), labels]
    return float(-np.log(np.clip(selected, 1e-9, 1.0)).mean())


def expected_calibration_error(probabilities, labels, bins=15):
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    error = 0.0
    edges = np.linspace(0, 1, bins + 1)
    for lower, upper in zip(edges[:-1], edges[1:], strict=False):
        members = (confidence > lower) & (confidence <= upper)
        if members.any():
            error += members.mean() * abs(correct[members].mean() - confidence[members].mean())
    return float(error)


def choose_threshold(probabilities, labels, target_accuracy):
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    candidates = sorted(set(np.round(confidence, 4)))
    best = {"threshold": 1.0, "coverage": 0.0, "selective_accuracy": 0.0}
    for threshold in candidates:
        selected = confidence >= threshold
        if not selected.any():
            continue
        accuracy = correct[selected].mean()
        coverage = selected.mean()
        if accuracy >= target_accuracy and coverage > best["coverage"]:
            best = {
                "threshold": float(threshold),
                "coverage": float(coverage),
                "selective_accuracy": float(accuracy),
            }
    return best


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions", type=Path, help="NPZ with probabilities and labels arrays.")
    parser.add_argument("--target-accuracy", type=float, default=0.8)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    data = np.load(args.predictions)
    probabilities = normalize_rows(np.asarray(data["probabilities"], dtype=np.float64))
    labels = np.asarray(data["labels"], dtype=np.int64)
    if probabilities.ndim != 2 or labels.shape != (len(probabilities),):
        raise SystemExit("Expected probabilities [N, C] and labels [N].")

    temperatures = np.geomspace(0.05, 5.0, 240)
    losses = [
        negative_log_likelihood(apply_temperature(probabilities, value), labels)
        for value in temperatures
    ]
    temperature = float(temperatures[int(np.argmin(losses))])
    calibrated = apply_temperature(probabilities, temperature)
    report = {
        "sample_size": len(labels),
        "temperature": temperature,
        "nll_before": negative_log_likelihood(probabilities, labels),
        "nll_after": negative_log_likelihood(calibrated, labels),
        "ece_before": expected_calibration_error(probabilities, labels),
        "ece_after": expected_calibration_error(calibrated, labels),
        "recommended_abstention": choose_threshold(calibrated, labels, args.target_accuracy),
        "target_selective_accuracy": args.target_accuracy,
    }
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
