import io
import json
import logging
import os
import time
import uuid
import warnings
from collections import defaultdict, deque
from pathlib import Path
from threading import RLock

from flask import Flask, g, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from src.breeds import BREED_NAMES, format_breed_name
from src.inference import (
    MAX_DETECTED_DOGS,
    YOLO_MODEL_PATH,
    detect_and_crop_dogs,
    full_image_candidate,
    load_breed_model,
    load_doggo_model,
    load_yolo_model,
    predict_breeds,
    predict_emotions,
    warmup_models,
    yolo_is_loaded,
)

PROJECT_ROOT = Path(__file__).resolve().parent
EMOTION_MODEL_PATH = PROJECT_ROOT / "models" / "best_dog_emotion_model.h5"
BREED_MODEL_PATH = PROJECT_ROOT / "models" / "best_dog_breed_model.h5"
MODEL_METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"
MODEL_METADATA = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))

MAX_UPLOAD_BYTES = 16 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP"}
BREED_CONFIDENCE_THRESHOLD = MODEL_METADATA["breed"]["confidence_threshold"]
BREED_MARGIN_THRESHOLD = MODEL_METADATA["breed"]["margin_threshold"]
EMOTION_CONFIDENCE_THRESHOLD = MODEL_METADATA["expression"]["confidence_threshold"]
FULL_IMAGE_FALLBACK_CONFIDENCE = MODEL_METADATA["breed"]["full_image_fallback_confidence"]
FULL_IMAGE_FALLBACK_MARGIN = MODEL_METADATA["breed"]["full_image_fallback_margin"]

logger = logging.getLogger(__name__)
model_lock = RLock()
warmup_lock = RLock()
emotion_model = None
breed_model = None
model_load_error = None
models_warmed = False


def env_bool(name, default=False):
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


class ModelUnavailableError(RuntimeError):
    """Raised when local model artifacts are absent or cannot be loaded."""


class SlidingWindowRateLimiter:
    """Small in-process guard; production proxies should add a shared limiter."""

    def __init__(self):
        self._events = defaultdict(deque)
        self._lock = RLock()

    def allow(self, key, limit, window_seconds):
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] < cutoff:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(window_seconds - (now - events[0])))
                return False, retry_after
            events.append(now)
            return True, 0


rate_limiter = SlidingWindowRateLimiter()


def create_app(test_config=None):
    flask_app = Flask(__name__)
    flask_app.config.from_mapping(
        MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
        MAX_IMAGE_PIXELS=MAX_IMAGE_PIXELS,
        MAX_DETECTED_DOGS=MAX_DETECTED_DOGS,
        BREED_CONFIDENCE_THRESHOLD=BREED_CONFIDENCE_THRESHOLD,
        BREED_MARGIN_THRESHOLD=BREED_MARGIN_THRESHOLD,
        EMOTION_CONFIDENCE_THRESHOLD=EMOTION_CONFIDENCE_THRESHOLD,
        FULL_IMAGE_FALLBACK_CONFIDENCE=FULL_IMAGE_FALLBACK_CONFIDENCE,
        FULL_IMAGE_FALLBACK_MARGIN=FULL_IMAGE_FALLBACK_MARGIN,
        ENABLE_FULL_IMAGE_FALLBACK=env_bool("DOG_CLASSIFIER_FULL_IMAGE_FALLBACK", True),
        RATE_LIMIT_ENABLED=env_bool("DOG_CLASSIFIER_RATE_LIMIT", True),
        RATE_LIMIT_REQUESTS=int(os.getenv("DOG_CLASSIFIER_RATE_LIMIT_REQUESTS", "120")),
        RATE_LIMIT_WINDOW_SECONDS=int(os.getenv("DOG_CLASSIFIER_RATE_LIMIT_WINDOW", "60")),
        WARMUP_ON_READINESS=env_bool("DOG_CLASSIFIER_WARMUP", True),
    )
    if test_config:
        flask_app.config.update(test_config)
    if flask_app.config.get("TESTING"):
        flask_app.config["RATE_LIMIT_ENABLED"] = False
        flask_app.config["WARMUP_ON_READINESS"] = False

    @flask_app.before_request
    def begin_request():
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        g.request_started = time.perf_counter()

    @flask_app.after_request
    def secure_response(response):
        response.headers["X-Request-ID"] = g.get("request_id", "")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; "
            "media-src 'self' blob:; connect-src 'self'; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        )
        if request.path.startswith(("/predict", "/health")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @flask_app.errorhandler(RequestEntityTooLarge)
    def handle_large_upload(_error):
        return api_error(
            "Image is too large. Maximum file size is 16 MB.",
            "file_too_large",
            413,
        )

    @flask_app.route("/")
    def index():
        formatted_breeds = [format_breed_name(breed) for breed in BREED_NAMES]
        return render_template("index.html", breeds=formatted_breeds)

    @flask_app.route("/health/live")
    def health_live():
        return jsonify({"status": "alive", "ready": True})

    def readiness_response():
        try:
            e_model, b_model = get_models()
            if flask_app.config["WARMUP_ON_READINESS"]:
                ensure_models_warmed(e_model, b_model)
        except ModelUnavailableError as error:
            status = model_status()
            status["error"] = str(error)
            return jsonify(status), 503
        return jsonify(model_status()), 200

    flask_app.add_url_rule("/health", "health", readiness_response)
    flask_app.add_url_rule("/health/ready", "health_ready", readiness_response)

    @flask_app.route("/predict", methods=["POST"])
    def predict():
        if flask_app.config["RATE_LIMIT_ENABLED"]:
            allowed, retry_after = rate_limiter.allow(
                request.remote_addr or "unknown",
                flask_app.config["RATE_LIMIT_REQUESTS"],
                flask_app.config["RATE_LIMIT_WINDOW_SECONDS"],
            )
            if not allowed:
                response, status = api_error(
                    "Too many inference requests. Please wait and try again.",
                    "rate_limited",
                    429,
                )
                response.headers["Retry-After"] = str(retry_after)
                return response, status

        file = request.files.get("file")
        if file is None:
            return api_error("No file uploaded.", "missing_file", 400)
        if not file.filename:
            return api_error("No file selected.", "empty_filename", 400)

        extension = Path(file.filename).suffix.lower().lstrip(".")
        if extension not in ALLOWED_EXTENSIONS:
            return api_error(
                "Unsupported file extension. Use JPG, PNG, or WEBP.",
                "unsupported_extension",
                400,
            )

        try:
            img_pil = load_uploaded_image(file, max_pixels=flask_app.config["MAX_IMAGE_PIXELS"])
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ) as error:
            logger.info("Rejected image upload: %s", error)
            return api_error(str(error), "invalid_image", 400)

        # Expensive model initialization happens only after the request is valid.
        try:
            e_model, b_model = get_models()
        except ModelUnavailableError as error:
            logger.warning("Prediction unavailable: %s", error)
            return api_error(str(error), "models_unavailable", 503)
        except Exception:
            logger.exception("Unexpected model loading failure")
            return api_error(
                "The local AI models could not be loaded.",
                "model_load_failed",
                500,
            )

        started = time.perf_counter()
        try:
            detector_started = time.perf_counter()
            dogs = detect_and_crop_dogs(img_pil, max_dogs=flask_app.config["MAX_DETECTED_DOGS"])
            detector_ms = elapsed_ms(detector_started)

            fallback_used = False
            crops = [dog["crop"] for dog in dogs]
            breed_started = time.perf_counter()
            breed_predictions = predict_breeds(b_model, crops) if crops else []

            if not dogs and flask_app.config["ENABLE_FULL_IMAGE_FALLBACK"]:
                candidate = full_image_candidate(img_pil)
                candidate_prediction = predict_breeds(b_model, [candidate["crop"]])[0]
                confidence = candidate_prediction[1]
                margin = candidate_prediction[3]
                if (
                    confidence >= flask_app.config["FULL_IMAGE_FALLBACK_CONFIDENCE"]
                    and margin >= flask_app.config["FULL_IMAGE_FALLBACK_MARGIN"]
                ):
                    dogs = [candidate]
                    crops = [candidate["crop"]]
                    breed_predictions = [candidate_prediction]
                    fallback_used = True

            breed_ms = elapsed_ms(breed_started)
            if not dogs:
                return (
                    jsonify(
                        {
                            "error": (
                                "No dog could be located with enough confidence. "
                                "Try a photo with more space around the dog."
                            ),
                            "code": "no_dog_detected",
                            "is_dog": False,
                            "results": [],
                            "suggestions": [
                                "Show the dog's face and body clearly.",
                                "Use brighter, even lighting.",
                                "Leave some space around the dog.",
                            ],
                        }
                    ),
                    422,
                )

            emotion_started = time.perf_counter()
            emotion_predictions = predict_emotions(e_model, crops)
            emotion_ms = elapsed_ms(emotion_started)

            results = []
            for index, (dog, breed_result, emotion_result) in enumerate(
                zip(dogs, breed_predictions, emotion_predictions, strict=False)
            ):
                breed, breed_confidence, top_breeds, breed_margin = breed_result
                emotion, emotion_confidence, probabilities = emotion_result
                results.append(
                    {
                        "id": index + 1,
                        "box": dog["box"],
                        "detection_confidence": dog["detection_confidence"],
                        "detection_source": dog["detection_source"],
                        "detection_uncertain": dog["detection_uncertain"],
                        "emotion": emotion,
                        "emotion_confidence": emotion_confidence,
                        "emotion_uncertain": emotion_confidence
                        < flask_app.config["EMOTION_CONFIDENCE_THRESHOLD"],
                        "breed": breed,
                        "breed_confidence": breed_confidence,
                        "breed_margin": breed_margin,
                        "breed_uncertain": (
                            breed_confidence < flask_app.config["BREED_CONFIDENCE_THRESHOLD"]
                            or breed_margin < flask_app.config["BREED_MARGIN_THRESHOLD"]
                        ),
                        "top_breeds": top_breeds,
                        "probabilities": probabilities,
                    }
                )

            timings = {
                "detector": detector_ms,
                "breed": breed_ms,
                "expression": emotion_ms,
                "total": elapsed_ms(started),
            }
            logger.info(
                "Prediction request_id=%s dogs=%d fallback=%s timings_ms=%s",
                g.request_id,
                len(results),
                fallback_used,
                timings,
            )
            return jsonify(
                {
                    "api_version": 2,
                    "is_dog": True,
                    "fallback_used": fallback_used,
                    "calibration_status": MODEL_METADATA["calibration_status"],
                    "results": results,
                    "original_width": img_pil.width,
                    "original_height": img_pil.height,
                    "timings_ms": timings,
                }
            )
        except Exception:
            logger.exception("Prediction failed request_id=%s", g.request_id)
            return api_error(
                "Prediction failed. Check the local server log for details.",
                "prediction_failed",
                500,
            )

    return flask_app


def api_error(message, code, status):
    return jsonify({"error": message, "code": code}), status


def elapsed_ms(started):
    return round((time.perf_counter() - started) * 1000, 1)


def model_status():
    missing = [
        display_model_path(path)
        for path in (EMOTION_MODEL_PATH, BREED_MODEL_PATH, YOLO_MODEL_PATH)
        if not path.is_file()
    ]
    loaded = emotion_model is not None and breed_model is not None and yolo_is_loaded()
    ready = not missing and model_load_error is None and loaded
    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "models_loaded": loaded,
        "models_warmed": models_warmed,
        "missing_models": missing,
        "load_error": model_load_error,
    }


def display_model_path(path):
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def get_models():
    global emotion_model, breed_model, model_load_error

    missing = model_status()["missing_models"]
    if missing:
        raise ModelUnavailableError(
            f"Missing local model files: {', '.join(missing)}. See models/README.md."
        )
    if model_load_error is not None:
        raise ModelUnavailableError(
            "Local model validation previously failed. Check the server log "
            "and restart the application after replacing the artifact."
        )

    with model_lock:
        try:
            if emotion_model is None:
                logger.info("Loading expression model")
                emotion_model = load_doggo_model(str(EMOTION_MODEL_PATH))
            if breed_model is None:
                logger.info("Loading breed model")
                breed_model = load_breed_model(str(BREED_MODEL_PATH))
            load_yolo_model()
            model_load_error = None
        except Exception as error:
            emotion_model = None
            breed_model = None
            model_load_error = "Local model artifact failed validation."
            raise ModelUnavailableError(
                "A local model artifact is incompatible or unreadable."
            ) from error

    return emotion_model, breed_model


def ensure_models_warmed(e_model, b_model):
    global models_warmed
    if models_warmed:
        return
    with warmup_lock:
        if not models_warmed:
            logger.info("Warming inference models")
            warmup_models(e_model, b_model)
            models_warmed = True


def load_uploaded_image(file, max_pixels=MAX_IMAGE_PIXELS):
    img_bytes = file.stream.read(MAX_UPLOAD_BYTES + 1)
    if not img_bytes:
        raise ValueError("The uploaded image is empty.")
    if len(img_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Image is too large. Maximum file size is 16 MB.")

    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(img_bytes)) as candidate:
            if candidate.format not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("The file content is not JPG, PNG, or WEBP.")
            width, height = candidate.size
            if width <= 0 or height <= 0 or width * height > max_pixels:
                raise ValueError(
                    f"Image dimensions are too large. Maximum is {max_pixels:,} total pixels."
                )
            candidate.verify()

        with Image.open(io.BytesIO(img_bytes)) as candidate:
            candidate.load()
            normalized = ImageOps.exif_transpose(candidate)
            if normalized.mode != "RGB":
                normalized = normalized.convert("RGB")
            return normalized.copy()


app = create_app()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        loaded_emotion, loaded_breed = get_models()
        if app.config["WARMUP_ON_READINESS"]:
            ensure_models_warmed(loaded_emotion, loaded_breed)
    except ModelUnavailableError as error:
        logger.warning("%s", error)

    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=env_bool("DOG_CLASSIFIER_DEBUG", False),
        use_reloader=False,
    )
