from flask import Flask, render_template, request, jsonify
import os
import io
from PIL import Image, ImageOps

from src.inference import load_doggo_model, load_breed_model, load_yolo_model, detect_and_crop_dogs, predict_emotion, predict_breed
from src.breeds import BREED_NAMES, format_breed_name

app = Flask(__name__)

# Basic Config
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

EMOTION_MODEL_PATH = os.path.join('models', 'best_dog_emotion_model.h5')
BREED_MODEL_PATH = os.path.join('models', 'best_dog_breed_model.h5')

emotion_model = None
breed_model = None

def get_models():
    global emotion_model, breed_model
    if emotion_model is None:
        if os.path.exists(EMOTION_MODEL_PATH):
            print("Loading Emotion Model...")
            emotion_model = load_doggo_model(EMOTION_MODEL_PATH)
        else:
            print(f"Warning: Emotion model not found at {EMOTION_MODEL_PATH}")
            
    if breed_model is None:
        if os.path.exists(BREED_MODEL_PATH):
            print("Loading Breed Model...")
            breed_model = load_breed_model(BREED_MODEL_PATH)
        else:
            print(f"Warning: Breed model not found at {BREED_MODEL_PATH}")
            
    # Also ensure yolo is loaded
    load_yolo_model()
            
    return emotion_model, breed_model

# Pre-load models before handling any requests
with app.app_context():
    get_models()

@app.route('/')
def index():
    formatted_breeds = [format_breed_name(b) for b in BREED_NAMES]
    return render_template('index.html', breeds=formatted_breeds)

@app.route('/predict', methods=['POST'])
def predict():
    try:
        e_model, b_model = get_models()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'File extension not supported! Use JPG, PNG, or WEBP.'}), 400

    if file:
        try:
            # Load image directly into memory and correct EXIF orientation
            img_bytes = file.read()
            img_pil = Image.open(io.BytesIO(img_bytes))
            img_pil = ImageOps.exif_transpose(img_pil)

            # 1. Gatekeeper & Detector: YOLOv8
            dogs = detect_and_crop_dogs(img_pil)
            if not dogs:
                return jsonify({
                    'error': "No dog detected in this photo. Ensure the dog's face or body is clearly visible.", 
                    'is_dog': False,
                    'confidence': 0.0
                }), 400

            # Process each detected dog
            results = []
            for idx, dog in enumerate(dogs):
                crop_pil = dog['crop']
                box = dog['box']

                # 2. Main AI: Predict Breed
                pred_breed, breed_conf = predict_breed(b_model, crop_pil)

                # 3. Main AI: Predict Emotion
                pred_emotion, emotion_conf, all_preds = predict_emotion(e_model, crop_pil)
                
                results.append({
                    'id': idx + 1,
                    'box': box,
                    'emotion': pred_emotion,
                    'emotion_confidence': emotion_conf,
                    'breed': pred_breed,
                    'breed_confidence': breed_conf,
                    'probabilities': all_preds
                })
            
            return jsonify({
                'is_dog': True,
                'results': results,
                'original_width': img_pil.width,
                'original_height': img_pil.height
            })
        except Exception as e:
            return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False)
