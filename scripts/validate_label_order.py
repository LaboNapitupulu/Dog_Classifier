"""Validate that tracked model labels match the local training directories."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.breeds import BREED_NAMES, EMOTION_NAMES


def directory_names(path):
    if not path.is_dir():
        raise FileNotFoundError(f'Missing dataset directory: {path}')
    return sorted(item.name for item in path.iterdir() if item.is_dir())


def main():
    breed_directories = directory_names(PROJECT_ROOT / 'data' / 'breeds' / 'train')
    emotion_directories = directory_names(PROJECT_ROOT / 'data' / 'emotion')

    errors = []
    if breed_directories != list(BREED_NAMES):
        errors.append(
            'Breed folder order differs from BREED_NAMES. Export the new '
            'class_indices before using a retrained model.'
        )
    if emotion_directories != sorted(EMOTION_NAMES):
        errors.append(
            'Emotion folders differ from EMOTION_NAMES. Update the persisted '
            'label list and retrain before inference.'
        )

    if errors:
        raise SystemExit('\n'.join(errors))

    print(
        f'Label order is valid: {len(BREED_NAMES)} breeds and '
        f'{len(EMOTION_NAMES)} expression classes.'
    )


if __name__ == '__main__':
    main()
