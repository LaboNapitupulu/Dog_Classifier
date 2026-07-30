# Canine Intelligence

A local portfolio application that detects dogs in a photo, estimates one of
133 breed classes, and visualizes four facial-expression categories. YOLOv8
locates up to five dogs; MobileNetV2 and EfficientNetB3 analyze each crop.

> The expression output is a visual pattern estimate. It is not a veterinary,
> behavioral, or medical assessment of a dog's actual emotional state.

## Highlights

- Photo upload and webcam capture
- Multi-dog detection with a bounding box for every result
- Top-three breed candidates and low-certainty indicators
- Four expression scores shown in the original model class order
- Sequential webcam polling, so expensive inference requests never overlap
- In-memory image processing with format, byte-size, and pixel-count validation
- Local model readiness endpoint at `GET /health`
- Accessible modal controls, status messages, and keyboard dismissal

## Architecture

```text
JPG / PNG / WEBP
        |
        v
YOLOv8n dog detector (COCO class 16, max 5 dogs)
        |
        +-------------------------+
        |                         |
        v                         v
MobileNetV2                  EfficientNetB3
133 breed classes           4 expression classes
        |                         |
        +------------+------------+
                     v
          Per-dog JSON + uncertainty
```

## Local setup

Use Python 3.11 for the pinned portfolio environment.

```powershell
git clone https://github.com/LaboNapitupulu/Dog_Classifier.git
cd Dog_Classifier
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The runtime requirements are intentionally kept separate from notebook-only
packages. Install the optional training environment only when retraining or
evaluating models:

```powershell
pip install -r requirements-training.txt
```

Add the following local artifacts:

```text
models/
├── best_dog_breed_model.h5
└── best_dog_emotion_model.h5

yolov8n.pt
```

These files are intentionally ignored by Git. See
[`models/README.md`](models/README.md) for details.

Run the checks and application:

```powershell
python scripts/validate_label_order.py
python -m unittest discover -s tests -v
python app.py
```

Open <http://127.0.0.1:5000>. Model readiness is available at
<http://127.0.0.1:5000/health>.

Debug mode is disabled by default. For local debugging only:

```powershell
$env:DOG_CLASSIFIER_DEBUG='true'
python app.py
```

## API contract

`POST /predict` expects multipart field `file`. A successful response stores
predictions inside `results`, including:

- detector, breed, and expression scores;
- `breed_uncertain` and `emotion_uncertain`;
- the three highest-scoring breed candidates;
- the bounding box for each detected dog.

Images are limited to 16 MB and 25 million decoded pixels. Supported formats
are JPG, PNG, and WEBP.

## Model evaluation status

The repository does not currently claim production-grade accuracy. The
available breed training log is a validation log rather than an independent
benchmark, and the emotion notebook evaluates the same validation split used
during model selection. Before publishing accuracy or macro-F1 figures:

1. Retrain with reproducible train/validation/test manifests.
2. Keep the test set isolated from model and threshold selection.
3. Report per-class precision, recall, F1, confusion matrices, and data counts.
4. Check for duplicate images and group images of the same dog/source in only
   one split.
5. Evaluate mixed breeds, difficult lighting, pose changes, and out-of-domain
   photos; calibrate uncertainty thresholds from validation data only.

The local emotion dataset is imbalanced, so macro-F1 and per-class recall are
more informative than accuracy alone. Existing `.h5` models remain usable for
the portfolio demo, but they should be retrained before presenting independent
test metrics.

## Project structure

```text
Dog_Classifier/
├── app.py
├── src/
│   ├── inference.py
│   └── breeds.py
├── static/
├── templates/
├── tests/
├── scripts/
│   └── validate_label_order.py
├── notebooks/
├── models/                 # local .h5 files, ignored by Git
└── data/                   # local datasets, ignored by Git
```

## License

[MIT](LICENSE)
