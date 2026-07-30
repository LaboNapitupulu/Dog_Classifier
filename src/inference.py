import os
import numpy as np
import tensorflow as tf
from pathlib import Path
from threading import RLock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(PROJECT_ROOT / ".ultralytics"))

# pyrefly: ignore [missing-import]
from tensorflow.keras.preprocessing import image
# pyrefly: ignore [missing-import]
from tensorflow.keras.applications.efficientnet import preprocess_input as emotion_preprocess
# pyrefly: ignore [missing-import]
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input as mobilenet_preprocess

from ultralytics import YOLO

from PIL import Image
from src.breeds import BREED_NAMES, EMOTION_NAMES, format_breed_name

YOLO_MODEL_PATH = PROJECT_ROOT / 'yolov8n.pt'
DETECTION_CONFIDENCE = 0.35
MAX_DETECTED_DOGS = 5

yolo_model = None
_yolo_lock = RLock()
_prediction_lock = RLock()

def load_yolo_model():
    global yolo_model
    with _yolo_lock:
        if yolo_model is None:
            if not YOLO_MODEL_PATH.is_file():
                raise FileNotFoundError(
                    f"Missing YOLO weights at {YOLO_MODEL_PATH}"
                )
            print("Loading YOLOv8 Dog Detector...")
            yolo_model = YOLO(str(YOLO_MODEL_PATH))
    return yolo_model

def detect_and_crop_dogs(img_pil, max_dogs=MAX_DETECTED_DOGS):
    """
    Uses YOLOv8 to detect dogs (class 16 in COCO dataset).
    Returns a list of dicts: {'crop': PIL_Image, 'box': [x1, y1, x2, y2]}
    """
    model = load_yolo_model()
    with _prediction_lock:
        results = model(
            img_pil,
            classes=[16],
            conf=DETECTION_CONFIDENCE,
            max_det=max_dogs,
            verbose=False
        )
    
    dogs = []
    for r in results:
        boxes = r.boxes
        for box in boxes:
            cls = int(box.cls[0].item())
            if cls == 16:  # COCO class for dog is 16
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                
                # Expand box slightly (10%) for better context
                w, h = x2 - x1, y2 - y1
                pad_x, pad_y = int(w * 0.1), int(h * 0.1)
                x1_p = max(0, x1 - pad_x)
                y1_p = max(0, y1 - pad_y)
                x2_p = min(img_pil.width, x2 + pad_x)
                y2_p = min(img_pil.height, y2 + pad_y)
                
                crop = img_pil.crop((x1_p, y1_p, x2_p, y2_p))
                dogs.append({
                    'crop': crop,
                    'box': [x1_p, y1_p, x2_p, y2_p],
                    'detection_confidence': float(box.conf[0].item())
                })
                
    return dogs

def load_doggo_model(model_path):
    """Load the trained emotion model"""
    model = tf.keras.models.load_model(model_path)
    validate_model_output(model, len(EMOTION_NAMES), 'emotion')
    return model
    
def load_breed_model(model_path):
    """Load the trained breed model"""
    model = tf.keras.models.load_model(model_path)
    validate_model_output(model, len(BREED_NAMES), 'breed')
    return model

def validate_model_output(model, expected_classes, model_name):
    """Fail early when a model and its persisted label order do not match."""
    output_shape = model.output_shape
    if isinstance(output_shape, list):
        output_shape = output_shape[0]
    actual_classes = output_shape[-1]
    if actual_classes != expected_classes:
        raise ValueError(
            f"{model_name.title()} model has {actual_classes} outputs; "
            f"expected {expected_classes} labels."
        )


def _validated_probabilities(model, img_array, expected_classes, model_name):
    with _prediction_lock:
        predictions = np.asarray(model.predict(img_array, verbose=0)[0], dtype=np.float64)

    if predictions.ndim != 1 or predictions.size != expected_classes:
        raise ValueError(
            f"{model_name.title()} model returned shape {predictions.shape}; "
            f"expected ({expected_classes},)."
        )
    if not np.all(np.isfinite(predictions)):
        raise ValueError(f"{model_name.title()} model returned invalid probabilities.")
    return predictions


def predict_emotion(model, img_pil, class_names=EMOTION_NAMES):
    """Predict emotion from a PIL image using EfficientNet"""
    img = img_pil.resize((300, 300), Image.Resampling.LANCZOS)
    if img.mode != 'RGB':
        img = img.convert('RGB')
        
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = emotion_preprocess(img_array)

    predictions = _validated_probabilities(
        model, img_array, len(class_names), 'emotion'
    )
    
    # Format results
    result = {class_names[i]: float(predictions[i]) for i in range(len(class_names))}
    predicted_class = class_names[np.argmax(predictions)]
    confidence = float(np.max(predictions))

    return predicted_class, confidence, result

def predict_breed(model, img_pil):
    """Predict dog breed from a PIL image using Custom MobileNetV2"""
    img = img_pil.resize((224, 224), Image.Resampling.LANCZOS)
    if img.mode != 'RGB':
        img = img.convert('RGB')
        
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = mobilenet_preprocess(img_array)
    
    predictions = _validated_probabilities(
        model, img_array, len(BREED_NAMES), 'breed'
    )
    
    # Format results
    best_idx = np.argmax(predictions)
    predicted_breed_raw = BREED_NAMES[best_idx]
    predicted_breed = format_breed_name(predicted_breed_raw)
    confidence = float(predictions[best_idx])
    top_indices = np.argsort(predictions)[-3:][::-1]
    top_predictions = [
        {
            'breed': format_breed_name(BREED_NAMES[index]),
            'confidence': float(predictions[index])
        }
        for index in top_indices
    ]
    
    return predicted_breed, confidence, top_predictions
