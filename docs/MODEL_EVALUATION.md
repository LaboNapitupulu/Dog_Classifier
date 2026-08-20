# Model evaluation protocol

Use this protocol before publishing accuracy, F1, or confidence claims.

## 1. Create reproducible manifests

Store a CSV/JSONL manifest containing relative image path, class, source, dog identity when known, split, and a content hash. Split by dog/source rather than only by filename so near-duplicate photos of the same animal cannot cross train, validation, and test.

The test manifest must remain frozen and must not influence architecture, augmentation, epoch, threshold, temperature, or fallback selection.

## 2. Validate the complete pipeline

Classifier accuracy alone omits detector failures. Report:

- Detector recall on dog images and false-positive rate on non-dog images.
- End-to-end coverage: fraction of inputs receiving a prediction.
- End-to-end Top-1 and Top-3 breed accuracy, counting detector misses.
- Macro/weighted precision, recall, F1, balanced accuracy, and per-class support.
- Expression macro-F1, per-class recall, and confusion matrix.
- Results for close-up, full-body, multi-dog, blur, low light, occlusion, mixed-breed, and out-of-domain subsets.
- Mean, median, and p95 latency after warm-up plus cold-start latency.

`scripts/evaluate_detector_recall.py` is a smoke test for directories already known to contain dogs; it is not a bounding-box mAP evaluation. A production detector still needs annotated boxes and precision/recall/mAP reporting.

## 3. Calibrate and allow abstention

Export model probabilities and integer labels from the validation set into an NPZ:

```python
np.savez("breed_predictions.npz", probabilities=probabilities, labels=labels)
```

Run:

```powershell
python scripts/calibrate_confidence.py breed_predictions.npz --target-accuracy 0.80
```

Record the fitted temperature, Expected Calibration Error before/after, coverage, and selective accuracy. Select thresholds using validation data only. Re-run the frozen test set once with the chosen configuration.

The current UI says “model score” because checked-in outputs are not yet calibrated probabilities.

## 4. Fine-tune carefully

Both notebooks include a second stage that opens only the top backbone layers with a learning rate of `1e-5` and keeps Batch Normalization frozen. Compare the frozen-head baseline against fine-tuning using the same manifest and validation protocol. Retain the simpler model if improvements are not repeatable.

## 5. Version every release

For each model release, retain:

- Git commit and environment/lock information.
- Dataset manifest hashes and dataset license/source.
- Model artifact SHA-256 and `models/model_metadata.json`.
- Training curves, selected epoch, calibration report, and final test report.
- Known limitations, failed slices, and intended/non-intended uses.

Do not use the expression model for veterinary, emotional, behavioral, welfare, or medical decisions.
