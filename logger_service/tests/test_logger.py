import json
from unittest.mock import MagicMock

import app as logger


def test_health():
    response = logger.app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "service": "logger"}


def test_log_missing_fields():
    response = logger.app.test_client().post("/log", json={})
    assert response.status_code == 400
    assert response.get_json() == {"error": "input_data and prediction required"}


def test_log_returns_inserted_id(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (191,)
    monkeypatch.setattr(logger, "get_db", lambda: connection)

    payload = {
        "input_data": {"features": [1.0] * 27},
        "prediction": {"class": 0, "probability": 0.83},
        "model_version": "v1.0",
    }
    response = logger.app.test_client().post("/log", json=payload)

    assert response.status_code == 201
    assert response.get_json() == {"status": "logged", "id": 191}
    statement, params = cursor.execute.call_args.args
    assert statement.startswith("INSERT INTO predictions")
    assert statement.endswith("RETURNING id")
    assert json.loads(params[0]) == payload["input_data"]
    assert json.loads(params[1]) == payload["prediction"]
    assert params[2] == payload["model_version"]
    connection.close.assert_called_once()
