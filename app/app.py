import json
import os
import pickle
import time
import urllib.error
import urllib.request

from flask import Flask, Response, jsonify, request
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

app = Flask(__name__)

DEFAULT_MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "model", "model.pkl")
MODEL_PATH = os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH)
LOGGER_URL = os.getenv("LOGGER_URL", "http://logger-service:5001/log")
MODEL_VERSION = "v1.0"

with open(MODEL_PATH, "rb") as f:
    model = pickle.load(f)

PREDICTIONS_TOTAL = Counter(
    "ml_predictions_total",
    "Total number of predictions",
    ["model_version", "predicted_class"],
)
PREDICTION_LATENCY = Histogram(
    "ml_prediction_latency_seconds",
    "Prediction latency in seconds",
)
LOGGER_ERRORS_TOTAL = Counter(
    "ml_logger_errors_total",
    "Total number of logger-service request errors",
)
MODEL_INFO = Gauge(
    "ml_model_info",
    "Model info",
    ["version"],
)
MODEL_INFO.labels(version=MODEL_VERSION).set(1)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/predict", methods=["POST"])
def predict():
    start = time.time()

    data = request.get_json(force=True)
    raw_features = data.get("features", [])

    if not raw_features:
        return jsonify({"error": "No features provided"}), 400

    try:
        features = [float(value) for value in raw_features]
    except (TypeError, ValueError):
        return jsonify({"error": "Features must be numeric"}), 400

    if len(features) != model.n_features_in_:
        return jsonify({"error": f"Expected {model.n_features_in_} features"}), 400

    pred = model.predict([features])[0]
    proba = max(model.predict_proba([features])[0])
    result = {"class": int(pred), "probability": float(proba)}

    PREDICTION_LATENCY.observe(time.time() - start)
    PREDICTIONS_TOTAL.labels(model_version=MODEL_VERSION, predicted_class=str(pred)).inc()

    payload = {
        "input_data": {"features": features},
        "prediction": result,
        "model_version": MODEL_VERSION,
    }
    log_request = urllib.request.Request(
        LOGGER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(log_request, timeout=5) as response:
            if response.status != 201:
                LOGGER_ERRORS_TOTAL.inc()
                app.logger.warning("Unexpected logger-service status: %s", response.status)
    except (urllib.error.URLError, TimeoutError) as error:
        LOGGER_ERRORS_TOTAL.inc()
        app.logger.warning("Logger-service request failed: %s", error)

    return jsonify(result)


@app.route("/metrics", methods=["GET"])
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
