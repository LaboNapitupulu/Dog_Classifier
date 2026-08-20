# Local model artifacts

Large model files are intentionally ignored by Git. Place the following artifacts locally:

- `best_dog_breed_model.h5` — MobileNetV2, 133 outputs.
- `best_dog_emotion_model.h5` — EfficientNetB3 multi-scale head, 4 outputs.
- `../yolov8n.pt` — YOLOv8n COCO detector.

`model_metadata.json` tracks the expected architecture, input size, preprocessing, class-label hash, thresholds, and SHA-256 for the current portfolio artifacts.

Validate labels only:

```powershell
python scripts/validate_model_metadata.py
```

Validate labels and ignored local files:

```powershell
python scripts/validate_model_metadata.py --verify-artifacts
```

After retraining or converting a model:

1. Keep the independent test set untouched until final evaluation.
2. Export validation/test probabilities and run `scripts/calibrate_confidence.py`.
3. Update the artifact, architecture, preprocessing, label hash, artifact SHA-256, calibrated thresholds, and `calibration_status` in `model_metadata.json`.
4. Run metadata validation, unit tests, detector recall evaluation, and end-to-end smoke tests.
5. Do not commit model weights or datasets to Git.
