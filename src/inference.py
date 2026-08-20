import json
import logging
import os
from pathlib import Path
from threading import RLock

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(PROJECT_ROOT / ".ultralytics"))

import tensorflow as tf
from PIL import Image
from tensorflow.keras.applications.efficientnet import (
    preprocess_input as emotion_preprocess,
)
from tensorflow.keras.applications.mobilenet_v2 import (
    preprocess_input as mobilenet_preprocess,
)
from tensorflow.keras.preprocessing import image
from ultralytics import YOLO

from src.breeds import BREED_NAMES, EMOTION_NAMES, format_breed_name

YOLO_MODEL_PATH = PROJECT_ROOT / "yolov8n.pt"
MODEL_METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"
MODEL_METADATA = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
DETECTION_CONFIDENCE = MODEL_METADATA["detector"]["primary_threshold"]
FALLBACK_DETECTION_CONFIDENCE = MODEL_METADATA["detector"]["low_confidence_retry_threshold"]
MAX_DETECTED_DOGS = 5
BREED_IMAGE_SIZE = (224, 224)
EMOTION_IMAGE_SIZE = (300, 300)

logger = logging.getLogger(__name__)
yolo_model = None
_yolo_lock = RLock()
_prediction_lock = RLock()


def load_yolo_model():
    global yolo_model
    with _yolo_lock:
        if yolo_model is None:
            if not YOLO_MODEL_PATH.is_file():
                raise FileNotFoundError(f"Missing YOLO weights at {YOLO_MODEL_PATH}")
            logger.info("Loading YOLOv8 dog detector")
            yolo_model = YOLO(str(YOLO_MODEL_PATH))
    return yolo_model


def yolo_is_loaded():
    return yolo_model is not None


def _collect_dog_detections(results, img_pil, source):
    dogs = []
    for result in results:
        for box in result.boxes:
            if int(box.cls[0].item()) != 16:
                continue

            x1, y1, x2, y2 = box.xyxy[0].tolist()
            x1, y1 = int(np.floor(x1)), int(np.floor(y1))
            x2, y2 = int(np.ceil(x2)), int(np.ceil(y2))
            width, height = x2 - x1, y2 - y1
            pad_x, pad_y = int(width * 0.1), int(height * 0.1)
            x1 = max(0, x1 - pad_x)
            y1 = max(0, y1 - pad_y)
            x2 = min(img_pil.width, x2 + pad_x)
            y2 = min(img_pil.height, y2 + pad_y)

            if x2 <= x1 or y2 <= y1:
                continue

            dogs.append(
                {
                    "crop": img_pil.crop((x1, y1, x2, y2)),
                    "box": [x1, y1, x2, y2],
                    "detection_confidence": float(box.conf[0].item()),
                    "detection_source": source,
                    "detection_uncertain": source != "yolo_primary",
                }
            )

    # Stable reading order makes Dog 1/Dog 2 consistent between requests.
    return sorted(dogs, key=lambda dog: (dog["box"][1], dog["box"][0]))


def detect_and_crop_dogs(img_pil, max_dogs=MAX_DETECTED_DOGS):
    """Detect dogs and retry difficult portraits at a lower confidence."""
    model = load_yolo_model()
    with _prediction_lock:
        primary_results = model(
            img_pil,
            classes=[16],
            conf=DETECTION_CONFIDENCE,
            max_det=max_dogs,
            verbose=False,
        )

    dogs = _collect_dog_detections(primary_results, img_pil, "yolo_primary")
    if dogs:
        return dogs[:max_dogs]

    # A second, lower-confidence pass improves recall while remaining backed by
    # an actual dog detection. The API labels these results as uncertain.
    with _prediction_lock:
        fallback_results = model(
            img_pil,
            classes=[16],
            conf=FALLBACK_DETECTION_CONFIDENCE,
            imgsz=960,
            max_det=max_dogs,
            verbose=False,
        )
    return _collect_dog_detections(fallback_results, img_pil, "yolo_low_confidence")[:max_dogs]


def full_image_candidate(img_pil):
    """Build an explicitly uncertain crop for classifier-backed fallback."""
    return {
        "crop": img_pil.copy(),
        "box": [0, 0, img_pil.width, img_pil.height],
        "detection_confidence": None,
        "detection_source": "full_image_fallback",
        "detection_uncertain": True,
    }


def load_doggo_model(model_path):
    model = tf.keras.models.load_model(model_path, compile=False)
    validate_model_output(model, len(EMOTION_NAMES), "emotion")
    return model


def load_breed_model(model_path):
    model = tf.keras.models.load_model(model_path, compile=False)
    validate_model_output(model, len(BREED_NAMES), "breed")
    return model


def validate_model_output(model, expected_classes, model_name):
    """Fail early when a model and its persisted label count do not match."""
    output_shape = model.output_shape
    if isinstance(output_shape, list):
        output_shape = output_shape[0]
    actual_classes = output_shape[-1]
    if actual_classes != expected_classes:
        raise ValueError(
            f"{model_name.title()} model has {actual_classes} outputs; "
            f"expected {expected_classes} labels."
        )


def _validated_probability_batch(model, img_array, expected_classes, model_name):
    with _prediction_lock:
        predictions = np.asarray(model.predict(img_array, verbose=0), dtype=np.float64)

    expected_shape = (len(img_array), expected_classes)
    if predictions.shape != expected_shape:
        raise ValueError(
            f"{model_name.title()} model returned shape {predictions.shape}; "
            f"expected {expected_shape}."
        )
    if not np.all(np.isfinite(predictions)):
        raise ValueError(f"{model_name.title()} model returned invalid probabilities.")
    if np.any(predictions < -1e-6) or np.any(predictions > 1 + 1e-6):
        raise ValueError(f"{model_name.title()} model returned values outside [0, 1].")
    return predictions


def _prepare_batch(images, target_size, preprocess):
    arrays = []
    for img_pil in images:
        resized = img_pil.resize(target_size, Image.Resampling.LANCZOS)
        if resized.mode != "RGB":
            resized = resized.convert("RGB")
        arrays.append(image.img_to_array(resized))
    return preprocess(np.stack(arrays, axis=0))


def predict_emotions(model, images, class_names=EMOTION_NAMES):
    if not images:
        return []
    batch = _prepare_batch(images, EMOTION_IMAGE_SIZE, emotion_preprocess)
    predictions = _validated_probability_batch(model, batch, len(class_names), "emotion")

    results = []
    for row in predictions:
        best_index = int(np.argmax(row))
        results.append(
            (
                class_names[best_index],
                float(row[best_index]),
                {class_names[index]: float(row[index]) for index in range(len(class_names))},
            )
        )
    return results


def predict_breeds(model, images):
    if not images:
        return []
    batch = _prepare_batch(images, BREED_IMAGE_SIZE, mobilenet_preprocess)
    predictions = _validated_probability_batch(model, batch, len(BREED_NAMES), "breed")

    results = []
    for row in predictions:
        top_indices = np.argsort(row)[-3:][::-1]
        top_predictions = [
            {
                "breed": format_breed_name(BREED_NAMES[index]),
                "confidence": float(row[index]),
            }
            for index in top_indices
        ]
        best = top_predictions[0]
        margin = best["confidence"] - top_predictions[1]["confidence"]
        results.append(
            (
                best["breed"],
                best["confidence"],
                top_predictions,
                float(margin),
            )
        )
    return results


def predict_emotion(model, img_pil, class_names=EMOTION_NAMES):
    return predict_emotions(model, [img_pil], class_names)[0]


def predict_breed(model, img_pil):
    breed, confidence, top_predictions, _margin = predict_breeds(model, [img_pil])[0]
    return breed, confidence, top_predictions


def warmup_models(emotion_model, breed_model):
    """Compile inference graphs before the first user request."""
    sample = Image.new("RGB", (320, 320), color=(127, 127, 127))
    predict_breeds(breed_model, [sample])
    predict_emotions(emotion_model, [sample])
    model = load_yolo_model()
    with _prediction_lock:
        model(sample, classes=[16], conf=DETECTION_CONFIDENCE, verbose=False)
