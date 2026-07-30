# Local model artifacts

This portfolio project intentionally keeps large model files out of Git.
Before running the application, place these files in this directory:

- `best_dog_breed_model.h5` — MobileNetV2, 133 outputs
- `best_dog_emotion_model.h5` — EfficientNetB3, 4 outputs

Also place `yolov8n.pt` in the project root. The application validates that all
three files exist and that each classifier output count matches the tracked
label order. `GET /health` returns HTTP 200 only when the required local files
are present.

After retraining, run:

```powershell
python scripts/validate_label_order.py
python -m unittest discover -s tests -v
```

Do not commit model artifacts or datasets to Git.
