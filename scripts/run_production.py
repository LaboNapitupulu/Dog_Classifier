"""Run the application using a production WSGI server."""

import logging
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from waitress import serve

from app import ModelUnavailableError, app, ensure_models_warmed, get_models


def main():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    try:
        emotion_model, breed_model = get_models()
        if app.config["WARMUP_ON_READINESS"]:
            ensure_models_warmed(emotion_model, breed_model)
    except ModelUnavailableError as error:
        logger.warning("Starting without ready models: %s", error)

    serve(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        threads=int(os.getenv("WEB_THREADS", "4")),
        channel_timeout=int(os.getenv("WEB_CHANNEL_TIMEOUT", "120")),
    )


if __name__ == "__main__":
    main()
