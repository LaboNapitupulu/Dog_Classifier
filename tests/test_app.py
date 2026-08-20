import io
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

# Keep API tests fast and independent from TensorFlow/Ultralytics imports.
fake_inference = types.ModuleType("src.inference")
fake_inference.MAX_DETECTED_DOGS = 5
fake_inference.YOLO_MODEL_PATH = Path(__file__).parents[1] / "yolov8n.pt"
fake_inference.detect_and_crop_dogs = lambda *_args, **_kwargs: []
fake_inference.full_image_candidate = lambda image: {
    "crop": image,
    "box": [0, 0, image.width, image.height],
    "detection_confidence": None,
    "detection_source": "full_image_fallback",
    "detection_uncertain": True,
}
fake_inference.load_breed_model = lambda *_args, **_kwargs: object()
fake_inference.load_doggo_model = lambda *_args, **_kwargs: object()
fake_inference.load_yolo_model = lambda: object()
fake_inference.predict_breeds = lambda _model, images: [
    ("Beagle", 0.9, [], 0.7) for _image in images
]
fake_inference.predict_emotions = lambda _model, images: [
    (
        "happy",
        0.8,
        {"angry": 0.05, "sad": 0.05, "happy": 0.8, "relaxed": 0.1},
    )
    for _image in images
]
fake_inference.warmup_models = lambda *_args: None
fake_inference.yolo_is_loaded = lambda: True
sys.modules["src.inference"] = fake_inference

import app as app_module


def image_upload(width=32, height=32, image_format="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color=(120, 90, 60)).save(buffer, format=image_format)
    buffer.seek(0)
    return buffer


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self.app = app_module.create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_health_reports_missing_models(self):
        missing = Path("definitely-missing-model.h5")
        with (
            patch.object(app_module, "EMOTION_MODEL_PATH", missing),
            patch.object(app_module, "BREED_MODEL_PATH", missing),
            patch.object(app_module, "YOLO_MODEL_PATH", missing),
        ):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.get_json()["ready"])

    def test_liveness_does_not_load_models(self):
        with patch.object(app_module, "get_models") as get_models:
            response = self.client.get("/health/live")

        self.assertEqual(response.status_code, 200)
        get_models.assert_not_called()

    def test_predict_contract_contains_per_dog_results_and_uncertainty(self):
        dog_crop = Image.new("RGB", (24, 24), color=(120, 90, 60))
        detection = [
            {
                "crop": dog_crop,
                "box": [1, 2, 20, 22],
                "detection_confidence": 0.88,
                "detection_source": "yolo_primary",
                "detection_uncertain": False,
            }
        ]
        top_breeds = [
            {"breed": "Beagle", "confidence": 0.34},
            {"breed": "Harrier", "confidence": 0.21},
            {"breed": "Foxhound", "confidence": 0.15},
        ]

        with (
            patch.object(app_module, "get_models", return_value=(object(), object())),
            patch.object(app_module, "detect_and_crop_dogs", return_value=detection),
            patch.object(
                app_module, "predict_breeds", return_value=[("Beagle", 0.34, top_breeds, 0.05)]
            ),
            patch.object(
                app_module,
                "predict_emotions",
                return_value=[
                    (
                        "happy",
                        0.44,
                        {"angry": 0.1, "sad": 0.1, "happy": 0.44, "relaxed": 0.36},
                    )
                ],
            ),
        ):
            response = self.client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png")},
                content_type="multipart/form-data",
            )

        payload = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["is_dog"])
        self.assertEqual(payload["results"][0]["breed"], "Beagle")
        self.assertTrue(payload["results"][0]["breed_uncertain"])
        self.assertTrue(payload["results"][0]["emotion_uncertain"])
        self.assertEqual(len(payload["results"][0]["top_breeds"]), 3)
        self.assertEqual(payload["api_version"], 2)
        self.assertIn("timings_ms", payload)

    def test_rejects_invalid_image_content(self):
        with patch.object(app_module, "get_models", return_value=(object(), object())):
            response = self.client.post(
                "/predict",
                data={"file": (io.BytesIO(b"not an image"), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 400)

    def test_valid_content_is_authoritative_over_mime_header(self):
        with patch.object(app_module, "get_models", return_value=(object(), object())):
            response = self.client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png", "text/plain")},
                content_type="multipart/form-data",
            )

        self.assertNotEqual(response.status_code, 400)

    def test_rejects_excessive_pixel_dimensions(self):
        app = app_module.create_app({"TESTING": True, "MAX_IMAGE_PIXELS": 100})
        client = app.test_client()
        with patch.object(app_module, "get_models", return_value=(object(), object())):
            response = client.post(
                "/predict",
                data={"file": (image_upload(11, 10), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("dimensions", response.get_json()["error"])

    def test_missing_models_return_service_unavailable(self):
        with (
            patch.object(
                app_module,
                "get_models",
                side_effect=app_module.ModelUnavailableError("Missing local models."),
            ),
            patch.object(app_module.logger, "warning"),
        ):
            response = self.client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "models_unavailable")

    def test_invalid_image_does_not_initialize_models(self):
        with patch.object(app_module, "get_models") as get_models:
            response = self.client.post(
                "/predict",
                data={"file": (io.BytesIO(b"not an image"), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 400)
        get_models.assert_not_called()

    def test_full_image_fallback_is_explicitly_uncertain(self):
        top_breeds = [
            {"breed": "Beagle", "confidence": 0.91},
            {"breed": "Harrier", "confidence": 0.05},
            {"breed": "Foxhound", "confidence": 0.02},
        ]
        with (
            patch.object(app_module, "get_models", return_value=(object(), object())),
            patch.object(app_module, "detect_and_crop_dogs", return_value=[]),
            patch.object(
                app_module, "predict_breeds", return_value=[("Beagle", 0.91, top_breeds, 0.86)]
            ),
            patch.object(
                app_module,
                "predict_emotions",
                return_value=[
                    (
                        "relaxed",
                        0.8,
                        {"angry": 0.05, "sad": 0.05, "happy": 0.1, "relaxed": 0.8},
                    )
                ],
            ),
        ):
            response = self.client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png")},
                content_type="multipart/form-data",
            )

        payload = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["fallback_used"])
        self.assertTrue(payload["results"][0]["detection_uncertain"])
        self.assertEqual(payload["results"][0]["detection_source"], "full_image_fallback")

    def test_no_dog_returns_actionable_unprocessable_response(self):
        app = app_module.create_app(
            {
                "TESTING": True,
                "ENABLE_FULL_IMAGE_FALLBACK": False,
            }
        )
        client = app.test_client()
        with (
            patch.object(app_module, "get_models", return_value=(object(), object())),
            patch.object(app_module, "detect_and_crop_dogs", return_value=[]),
        ):
            response = client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.get_json()["code"], "no_dog_detected")
        self.assertTrue(response.get_json()["suggestions"])

    def test_inference_errors_do_not_leak_internal_details(self):
        detection = [
            {
                "crop": Image.new("RGB", (24, 24)),
                "box": [1, 2, 20, 22],
                "detection_confidence": 0.88,
                "detection_source": "yolo_primary",
                "detection_uncertain": False,
            }
        ]
        with (
            patch.object(app_module, "get_models", return_value=(object(), object())),
            patch.object(app_module, "detect_and_crop_dogs", return_value=detection),
            patch.object(
                app_module,
                "predict_breeds",
                side_effect=ValueError("private tensor detail"),
            ),
            patch.object(app_module.logger, "exception"),
        ):
            response = self.client.post(
                "/predict",
                data={"file": (image_upload(), "dog.png")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private tensor detail", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
