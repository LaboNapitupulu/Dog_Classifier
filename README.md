# Canine Intelligence

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?style=flat-square&logo=flask&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.17-FF6F00?style=flat-square&logo=tensorflow&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.5-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)

Canine Intelligence is a local-first computer-vision application that locates up to five dogs, predicts one of 133 breed labels, and estimates four visible expression patterns. It supports image upload, drag and drop, camera capture, and adaptive live-camera polling.

> Expression output describes visual patterns only. It is not a veterinary, emotional, medical, or behavioral assessment.

## What is included

- YOLOv8 dog detection with a lower-confidence retry for difficult portraits.
- Explicitly marked full-image fallback when detector recall is insufficient and the breed classifier is highly decisive.
- Batched breed and expression inference for multi-dog images.
- Top-three breed candidates, Top-1/Top-2 margin, and separate detector/breed/expression uncertainty.
- Interactive bounding boxes and result cards with per-dog crop thumbnails.
- Responsive offline UI with English/Indonesian switching, keyboard navigation, focus-trapped modal, search, and reduced-motion support.
- Strict decoded-image validation, pixel/byte limits, request IDs, security headers, and in-process inference rate limiting.
- Separate liveness and readiness endpoints, model warm-up, structured timing data, and a production Waitress entrypoint.
- Unit/contract tests, GitHub Actions, Dependabot, Docker assets, detector recall evaluation, and confidence calibration tooling.

## Inference architecture

```text
JPG / PNG / WEBP
        │
        ▼
Validate bytes, decoded format, EXIF orientation, and pixel count
        │
        ▼
YOLOv8n dog detector (COCO class 16)
        │
        ├── primary detection ≥ 0.35
        ├── low-confidence retry ≥ 0.10 (marked uncertain)
        └── optional full-image candidate
                  │ accepted only by a high breed score + margin
                  ▼
       Batch all dog crops once per classifier
        ├── MobileNetV2 → 133 breed labels + Top 3 + margin
        └── EfficientNetB3 → 4 visual expression scores
                  │
                  ▼
       Versioned JSON + uncertainty + per-stage timings
```

The full-image fallback is deliberately labeled `detection_uncertain`. It improves portfolio usability but is not a substitute for a separately validated dog/non-dog or fine-tuned detection model.

## Local setup

Use Python 3.11.

```powershell
git clone https://github.com/LaboNapitupulu/Dog_Classifier.git
cd Dog_Classifier
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Place the ignored artifacts at:

```text
Dog_Classifier/
├── yolov8n.pt
└── models/
    ├── best_dog_breed_model.h5
    └── best_dog_emotion_model.h5
```

Validate the tracked labels, metadata, and local artifact hashes:

```powershell
python scripts/validate_label_order.py
python scripts/validate_model_metadata.py --verify-artifacts
python -m unittest discover -s tests -v
```

Development server:

```powershell
python app.py
```

Production-style local server:

```powershell
python scripts/run_production.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

## Health endpoints

| Endpoint | Meaning |
|---|---|
| `GET /health/live` | Process is alive; does not load models. |
| `GET /health/ready` | Loads, validates, and optionally warms every model; returns 503 until ready. |
| `GET /health` | Backward-compatible alias for readiness. |

## Prediction API

`POST /predict` expects multipart field `file` with JPG, PNG, or WEBP content.

Successful API v2 responses contain:

- `results[]` with stable per-dog IDs and bounding boxes.
- detector source, detector confidence, and `detection_uncertain`.
- breed score, Top-1/Top-2 margin, Top 3 candidates, and `breed_uncertain`.
- expression scores and `emotion_uncertain`.
- `fallback_used`, `calibration_status`, and stage-level `timings_ms`.

When no dog can be located confidently, the API returns HTTP 422 with `code: no_dog_detected` and actionable capture suggestions. Malformed files return 400, unavailable models return 503, and rate limiting returns 429.

## Configuration

Copy `.env.example` values into your environment as needed. Important options:

| Variable | Default | Purpose |
|---|---:|---|
| `DOG_CLASSIFIER_WARMUP` | `true` | Compile model inference graphs before serving traffic. |
| `DOG_CLASSIFIER_FULL_IMAGE_FALLBACK` | `true` | Allow explicitly uncertain full-image fallback. |
| `DOG_CLASSIFIER_RATE_LIMIT` | `true` | Enable the local sliding-window limiter. |
| `DOG_CLASSIFIER_RATE_LIMIT_REQUESTS` | `120` | Requests allowed per window/IP/process. |
| `DOG_CLASSIFIER_RATE_LIMIT_WINDOW` | `60` | Rate-limit window in seconds. |
| `WEB_THREADS` | `4` | Waitress request threads. Model execution remains protected by locks. |

For multi-instance public deployment, enforce rate limits at the gateway or a shared store; the built-in limiter is intentionally process-local.

## Evaluation and calibration

The repository does **not** claim production-grade accuracy. Existing model weights are portfolio artifacts and the checked-in thresholds are explicitly marked uncalibrated.

The training notebooks now include a low-learning-rate fine-tuning stage with frozen Batch Normalization. Breed training uses train/validation/test directories. Expression training requires an independent `data/emotion_test/<class>` set before final reporting.

Detector recall smoke test on a known-dog directory:

```powershell
python scripts/evaluate_detector_recall.py data/breeds/test --sample 100 --seed 42
```

Fit temperature scaling and suggest an abstention threshold from an NPZ containing `probabilities [N,C]` and integer `labels [N]`:

```powershell
python scripts/calibrate_confidence.py evaluation/breed_predictions.npz --target-accuracy 0.80 --output evaluation/breed_calibration.json
```

See [Model evaluation guide](docs/MODEL_EVALUATION.md) before publishing accuracy or confidence claims.

## Docker

Model artifacts are excluded from the build context. Supply them from a trusted artifact store or mount them at runtime.

```powershell
docker build -t canine-intelligence .
docker run --rm -p 5000:5000 `
  -v "${PWD}\models:/app/models:ro" `
  -v "${PWD}\yolov8n.pt:/app/yolov8n.pt:ro" `
  canine-intelligence
```

See [Deployment guide](docs/DEPLOYMENT.md) for readiness, resources, logging, reverse proxies, and model artifact handling.

## Project structure

```text
Dog_Classifier/
├── app.py                         # Flask API, safety controls, readiness
├── src/
│   ├── inference.py               # Detection, batching, fallback, warm-up
│   └── breeds.py                  # Persisted label order
├── templates/ + static/           # Offline bilingual accessible UI
├── models/model_metadata.json     # Labels, preprocessing, hashes, thresholds
├── notebooks/                     # Reproducible training/fine-tuning flows
├── scripts/                       # Validation, calibration, evaluation, serving
├── tests/                         # API and frontend contracts
├── .github/                       # CI and dependency updates
└── Dockerfile
```

## Privacy and security

Uploaded images are decoded in memory and are not intentionally persisted. Avoid logging images, raw multipart data, or personal metadata. Public deployments should terminate TLS at a reverse proxy, add shared rate limiting, monitor resource use, and keep model artifacts read-only.

See [SECURITY.md](SECURITY.md) for reporting and deployment boundaries.

## License

[MIT](LICENSE)
