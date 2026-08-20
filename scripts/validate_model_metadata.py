"""Validate persisted labels and, optionally, local model artifact hashes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.breeds import BREED_NAMES, EMOTION_NAMES

METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"


def sha256_text(items):
    return hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_metadata(verify_artifacts=False):
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    errors = []

    expected = {
        "breed": (BREED_NAMES, len(BREED_NAMES)),
        "expression": (EMOTION_NAMES, len(EMOTION_NAMES)),
    }
    for section, (labels, count) in expected.items():
        model = metadata[section]
        if model["class_count"] != count:
            errors.append(f"{section} class_count is {model['class_count']}; expected {count}.")
        actual_hash = sha256_text(labels)
        if model["labels_sha256"].lower() != actual_hash:
            errors.append(f"{section} label hash differs from src/breeds.py.")

    if verify_artifacts:
        for section in ("detector", "breed", "expression"):
            model = metadata[section]
            artifact = PROJECT_ROOT / model["artifact"]
            if not artifact.is_file():
                errors.append(f"Missing {section} artifact: {artifact}")
                continue
            if sha256_file(artifact) != model["artifact_sha256"].lower():
                errors.append(f"{section} artifact SHA-256 does not match metadata.")

    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--verify-artifacts",
        action="store_true",
        help="Hash the local ignored model files as well as tracked labels.",
    )
    args = parser.parse_args()
    errors = validate_metadata(args.verify_artifacts)
    if errors:
        raise SystemExit("\n".join(errors))
    suffix = " and artifacts" if args.verify_artifacts else ""
    print(f"Model metadata, labels{suffix} are consistent.")


if __name__ == "__main__":
    main()
