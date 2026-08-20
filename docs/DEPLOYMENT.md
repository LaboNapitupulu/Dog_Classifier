# Deployment guide

## Model artifacts

Model weights are not included in Git or the Docker build context. Retrieve them from a trusted, access-controlled artifact store, verify SHA-256 with `scripts/validate_model_metadata.py --verify-artifacts`, and mount them read-only.

Do not allow the runtime web process to overwrite weights.

## Process model

The application uses TensorFlow classifiers and a PyTorch/Ultralytics detector in one process. This simplifies the portfolio demo but creates a large memory footprint. Begin with one application process and several HTTP threads. Model execution is serialized to protect shared runtime state; multi-dog crops are batched to reduce lock time.

Scale only after measuring RAM, CPU/GPU contention, cold start, and p95 latency. Each additional process loads another copy of every model.

## Readiness and warm-up

- `/health/live` proves only that the process can answer HTTP.
- `/health/ready` loads, validates, and optionally warms models.
- Keep new instances out of rotation until readiness returns HTTP 200.
- Allocate at least 90 seconds for initial container start on CPU-only machines.

## Reverse proxy

Use a reverse proxy or managed ingress to provide TLS, a request body limit no larger than the application limit, shared rate limiting, connection timeouts, and access logs. Do not trust client-supplied forwarding headers unless the proxy boundary is explicitly configured.

## Observability

The server logs a request ID, dog count, fallback use, and detector/breed/expression/total latency. It returns `X-Request-ID` and includes timings in successful API responses. Do not log uploaded images, multipart bodies, EXIF metadata, or prediction payloads tied to personal identities.

Track at minimum:

- Request rate, status code, and rate-limit count.
- Model-ready state and startup duration.
- Cold/warm latency and fallback frequency.
- Detector miss/uncertain rates from consented evaluation data.
- Worker memory and CPU/GPU utilization.

## Runtime conversion

Converting all models to ONNX Runtime or TFLite may reduce framework and memory overhead. Treat conversion as a model release: compare end-to-end accuracy, calibration, detector recall, and latency before switching. Quantization should not be deployed solely because the artifact is smaller.
