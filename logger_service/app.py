import json
import os
from contextlib import closing

import psycopg2
from flask import Flask, Response, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

app = Flask(__name__)

LOG_REQUESTS_TOTAL = Counter(
    "logger_requests_total", "Total log requests", ["status"]
)
DB_WRITE_ERRORS = Counter("logger_db_errors_total", "DB write errors")


def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "172.23.44.101"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "ml_predictions"),
        user=os.getenv("DB_USER", "ml_app"),
        password=os.getenv("DB_PASSWORD"),
        sslmode=os.getenv("DB_SSLMODE", "require"),
        connect_timeout=3,
    )


@app.get("/health")
def health():
    return jsonify(status="ok", service="logger")


@app.post("/log")
def log():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        LOG_REQUESTS_TOTAL.labels(status="bad_request").inc()
        return jsonify(error="JSON object required"), 400

    input_data = data.get("input_data")
    prediction = data.get("prediction")
    model_version = data.get("model_version", "v1.0")
    if not input_data or not prediction:
        LOG_REQUESTS_TOTAL.labels(status="bad_request").inc()
        return jsonify(error="input_data and prediction required"), 400
    if not isinstance(model_version, str) or not model_version.strip():
        LOG_REQUESTS_TOTAL.labels(status="bad_request").inc()
        return jsonify(error="model_version must be a non-empty string"), 400

    try:
        input_json = json.dumps(input_data, allow_nan=False)
        prediction_json = json.dumps(prediction, allow_nan=False)
    except ValueError:
        LOG_REQUESTS_TOTAL.labels(status="bad_request").inc()
        return jsonify(error="input_data and prediction must be valid JSON"), 400

    try:
        with closing(get_db()) as connection:
            with connection, connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO predictions (input_data, prediction, model_version) "
                    "VALUES (%s, %s, %s) RETURNING id",
                    (input_json, prediction_json, model_version),
                )
                new_id = cursor.fetchone()[0]
    except psycopg2.Error as error:
        DB_WRITE_ERRORS.inc()
        LOG_REQUESTS_TOTAL.labels(status="error").inc()
        app.logger.error("PostgreSQL write failed (%s)", error.pgcode or type(error).__name__)
        return jsonify(error="db_error"), 500

    LOG_REQUESTS_TOTAL.labels(status="success").inc()
    return jsonify(status="logged", id=new_id), 201


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
