import numpy as np
import tensorflow as tf
# pyrefly: ignore [missing-import]
from tensorflow.keras.preprocessing import image
# pyrefly: ignore [missing-import]
from tensorflow.keras.applications.efficientnet import preprocess_input as emotion_preprocess
# pyrefly: ignore [missing-import]
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input as mobilenet_preprocess

from ultralytics import YOLO

from PIL import Image
from src.breeds import BREED_NAMES, format_breed_name

yolo_model = None

def load_yolo_model():
    global yolo_model
    if yolo_model is None:
        print("Loading YOLOv8 Dog Detector...")
        yolo_model = YOLO('yolov8n.pt')
    return yolo_model

def detect_and_crop_dogs(img_pil):
    """
    Uses YOLOv8 to detect dogs (class 16 in COCO dataset).
    Returns a list of dicts: {'crop': PIL_Image, 'box': [x1, y1, x2, y2]}
    """
    model = load_yolo_model()
    results = model(img_pil, verbose=False)
    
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
                    'box': [x1_p, y1_p, x2_p, y2_p]
                })
                
    return dogs

def load_doggo_model(model_path):
    """Load the trained emotion model"""
    model = tf.keras.models.load_model(model_path)
    return model
    
def load_breed_model(model_path):
    """Load the trained breed model"""
    model = tf.keras.models.load_model(model_path)
    return model

def predict_emotion(model, img_pil, class_names=['angry', 'sad', 'happy', 'relaxed']):
    """Predict emotion from a PIL image using EfficientNet"""
    img = img_pil.resize((300, 300))
    if img.mode != 'RGB':
        img = img.convert('RGB')
        
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = emotion_preprocess(img_array)

    # Predict
    predictions = model.predict(img_array, verbose=0)[0]
    
    # Format results
    result = {class_names[i]: float(predictions[i]) for i in range(len(class_names))}
    predicted_class = class_names[np.argmax(predictions)]
    confidence = float(np.max(predictions))

    return predicted_class, confidence, result

def predict_breed(model, img_pil):
    """Predict dog breed from a PIL image using Custom MobileNetV2"""
    img = img_pil.resize((224, 224))
    if img.mode != 'RGB':
        img = img.convert('RGB')
        
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = mobilenet_preprocess(img_array)
    
    # Predict
    predictions = model.predict(img_array, verbose=0)[0]
    
    # Format results
    best_idx = np.argmax(predictions)
    predicted_breed_raw = BREED_NAMES[best_idx]
    predicted_breed = format_breed_name(predicted_breed_raw)
    confidence = float(predictions[best_idx])
    
    return predicted_breed, confidence
