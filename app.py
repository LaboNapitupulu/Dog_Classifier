import io
import logging
import os
import warnings
from pathlib import Path
from threading import RLock

from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from src.breeds import BREED_NAMES, format_breed_name
from src.inference import (
    MAX_DETECTED_DOGS,
    YOLO_MODEL_PATH,
    detect_and_crop_dogs,
    load_breed_model,
    load_doggo_model,
    load_yolo_model,
    predict_breed,
    predict_emotion,
)

PROJECT_ROOT = Path(__file__).resolve().parent
EMOTION_MODEL_PATH = PROJECT_ROOT / 'models' / 'best_dog_emotion_model.h5'
BREED_MODEL_PATH = PROJECT_ROOT / 'models' / 'best_dog_breed_model.h5'

MAX_UPLOAD_BYTES = 16 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
ALLOWED_MIME_TYPES = {'image/png', 'image/jpeg', 'image/webp'}
ALLOWED_IMAGE_FORMATS = {'PNG', 'JPEG', 'WEBP'}
BREED_CONFIDENCE_THRESHOLD = 0.35
EMOTION_CONFIDENCE_THRESHOLD = 0.45

logger = logging.getLogger(__name__)
model_lock = RLock()
emotion_model = None
breed_model = None
model_load_error = None


class ModelUnavailableError(RuntimeError):
    """Raised when local model artifacts are absent or cannot be loaded."""


def create_app(test_config=None):
    flask_app = Flask(__name__)
    flask_app.config.from_mapping(
        MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
        MAX_IMAGE_PIXELS=MAX_IMAGE_PIXELS,
        MAX_DETECTED_DOGS=MAX_DETECTED_DOGS,
    )
    if test_config:
        flask_app.config.update(test_config)

    @flask_app.errorhandler(RequestEntityTooLarge)
    def handle_large_upload(_error):
        return jsonify({
            'error': 'Image is too large. Maximum file size is 16 MB.'
        }), 413

    @flask_app.route('/')
    def index():
        formatted_breeds = [format_breed_name(breed) for breed in BREED_NAMES]
        return render_template('index.html', breeds=formatted_breeds)

    @flask_app.route('/health')
    def health():
        status = model_status()
        return jsonify(status), 200 if status['ready'] else 503

    @flask_app.route('/predict', methods=['POST'])
    def predict():
        try:
            e_model, b_model = get_models()
        except ModelUnavailableError as error:
            logger.warning("Prediction unavailable: %s", error)
            return jsonify({
                'error': str(error),
                'code': 'models_unavailable'
            }), 503
        except Exception:
            logger.exception("Unexpected model loading failure")
            return jsonify({
                'error': 'The local AI models could not be loaded.',
                'code': 'model_load_failed'
            }), 500

        file = request.files.get('file')
        if file is None:
            return jsonify({'error': 'No file uploaded.'}), 400
        if not file.filename:
            return jsonify({'error': 'No file selected.'}), 400

        extension = Path(file.filename).suffix.lower().lstrip('.')
        if extension not in ALLOWED_EXTENSIONS:
            return jsonify({
                'error': 'Unsupported file extension. Use JPG, PNG, or WEBP.'
            }), 400
        if file.mimetype not in ALLOWED_MIME_TYPES:
            return jsonify({
                'error': 'Uploaded content is not a supported image type.'
            }), 400

        try:
            img_pil = load_uploaded_image(
                file,
                max_pixels=flask_app.config['MAX_IMAGE_PIXELS']
            )
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ) as error:
            logger.info("Rejected image upload: %s", error)
            return jsonify({'error': str(error)}), 400

        try:
            dogs = detect_and_crop_dogs(
                img_pil,
                max_dogs=flask_app.config['MAX_DETECTED_DOGS']
            )
            if not dogs:
                return jsonify({
                    'error': (
                        "No dog detected. Use a clear photo that shows the "
                        "dog's face or body."
                    ),
                    'is_dog': False,
                    'confidence': 0.0
                }), 400

            results = []
            for index, dog in enumerate(dogs):
                crop_pil = dog['crop']
                breed, breed_confidence, top_breeds = predict_breed(
                    b_model, crop_pil
                )
                emotion, emotion_confidence, probabilities = predict_emotion(
                    e_model, crop_pil
                )

                results.append({
                    'id': index + 1,
                    'box': dog['box'],
                    'detection_confidence': dog['detection_confidence'],
                    'emotion': emotion,
                    'emotion_confidence': emotion_confidence,
                    'emotion_uncertain': (
                        emotion_confidence < EMOTION_CONFIDENCE_THRESHOLD
                    ),
                    'breed': breed,
                    'breed_confidence': breed_confidence,
                    'breed_uncertain': (
                        breed_confidence < BREED_CONFIDENCE_THRESHOLD
                    ),
                    'top_breeds': top_breeds,
                    'probabilities': probabilities
                })

            return jsonify({
                'is_dog': True,
                'results': results,
                'original_width': img_pil.width,
                'original_height': img_pil.height
            })
        except Exception:
            logger.exception("Prediction failed")
            return jsonify({
                'error': 'Prediction failed. Check the local server log for details.',
                'code': 'prediction_failed'
            }), 500

    return flask_app


def model_status():
    missing = [
        display_model_path(path)
        for path in (EMOTION_MODEL_PATH, BREED_MODEL_PATH, YOLO_MODEL_PATH)
        if not path.is_file()
    ]
    ready = not missing and model_load_error is None
    return {
        'status': 'ready' if ready else 'not_ready',
        'ready': ready,
        'models_loaded': emotion_model is not None and breed_model is not None,
        'missing_models': missing,
        'load_error': model_load_error is not None
    }


def display_model_path(path):
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def get_models():
    global emotion_model, breed_model, model_load_error

    status = model_status()
    if status['missing_models']:
        missing = ', '.join(status['missing_models'])
        raise ModelUnavailableError(
            f"Missing local model files: {missing}. See models/README.md."
        )
    if model_load_error is not None:
        raise ModelUnavailableError(
            'Local model validation previously failed. Check the server log '
            'and restart the application after replacing the artifact.'
        )

    with model_lock:
        try:
            if emotion_model is None:
                logger.info("Loading emotion model")
                emotion_model = load_doggo_model(str(EMOTION_MODEL_PATH))
            if breed_model is None:
                logger.info("Loading breed model")
                breed_model = load_breed_model(str(BREED_MODEL_PATH))
            load_yolo_model()
            model_load_error = None
        except Exception as error:
            emotion_model = None
            breed_model = None
            model_load_error = 'Local model artifact failed validation.'
            raise ModelUnavailableError(
                "A local model artifact is incompatible or unreadable."
            ) from error

    return emotion_model, breed_model


def load_uploaded_image(file, max_pixels=MAX_IMAGE_PIXELS):
    img_bytes = file.stream.read(MAX_UPLOAD_BYTES + 1)
    if not img_bytes:
        raise ValueError('The uploaded image is empty.')
    if len(img_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError('Image is too large. Maximum file size is 16 MB.')

    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(img_bytes)) as candidate:
            if candidate.format not in ALLOWED_IMAGE_FORMATS:
                raise ValueError('The file content is not JPG, PNG, or WEBP.')
            width, height = candidate.size
            if width <= 0 or height <= 0 or width * height > max_pixels:
                raise ValueError(
                    f'Image dimensions are too large. Maximum is '
                    f'{max_pixels:,} total pixels.'
                )
            candidate.verify()

        with Image.open(io.BytesIO(img_bytes)) as candidate:
            candidate.load()
            normalized = ImageOps.exif_transpose(candidate)
            if normalized.mode != 'RGB':
                normalized = normalized.convert('RGB')
            return normalized.copy()


app = create_app()


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s'
    )
    try:
        get_models()
    except ModelUnavailableError as error:
        logger.warning("%s", error)

    debug_enabled = os.getenv('DOG_CLASSIFIER_DEBUG', '').lower() in {
        '1', 'true', 'yes'
    }
    app.run(
        host='127.0.0.1',
        port=int(os.getenv('PORT', '5000')),
        debug=debug_enabled,
        use_reloader=False
    )
