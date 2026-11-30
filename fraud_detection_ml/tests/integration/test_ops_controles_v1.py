"""Controles mínimos v1 para una operación supervisada.

Datadog-style evidence is not used here: these are deterministic local checks
over the real FastAPI application. They do not send traffic, do not activate
the candidate by default and do not change thresholds or risk actions.
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.inference.app as app_module  # noqa: E402

TOKEN = "local-test-token-with-32-chars-min"
TX = {
    "transaction_id": "tx-ops-control-v1-001",
    "user_id": "U02797",
    "amount": 0.50,
    "timestamp": "2023-12-27T14:32:00Z",
    "country": "GB",
    "device_id": "D06611",
    "merchant_id": "M0129",
}
CONTROL_ENV_KEYS = (
    "MODEL_VARIANT", "MODEL_VERSION", "MODEL_ARTIFACTS_DIR", "ML_AUTH_MODE",
    "ML_SERVICE_TOKEN", "ZF_ALLOW_INSECURE_LOCAL", "ML_ALLOWED_ORIGINS",
    "ML_MAX_BODY_BYTES", "ML_INFERENCE_TIMEOUT_MS", "ML_MAX_CONCURRENCY",
    "ML_ADMISSION_WAIT_MS",
)


@pytest.fixture
def client(monkeypatch):
    """Crea un TestClient con un entorno operativo aislado por prueba."""
    for key in CONTROL_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ML_AUTH_MODE", "none")
    monkeypatch.setenv("ZF_ALLOW_INSECURE_LOCAL", "1")
    with TestClient(app_module.app, raise_server_exceptions=False) as test_client:
        yield test_client


def _secure(monkeypatch):
    monkeypatch.setenv("ML_AUTH_MODE", "token")
    monkeypatch.setenv("ML_SERVICE_TOKEN", TOKEN)
    monkeypatch.delenv("ZF_ALLOW_INSECURE_LOCAL", raising=False)
    return {"X-ML-Service-Token": TOKEN}


def _counts(metrics: dict) -> dict:
    return metrics["requests"]


def test_default_variant_is_current_and_health_exposes_artifacts(client):
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "healthy"
    assert body["model_variant"] == "current"
    assert body["artifacts"]["status"] in {"loaded_unverified", "verified"}
    assert body["controls"]["auth_mode"] == "none"
    assert body["controls"]["max_body_bytes"] == 65536
    assert body["kill_switch"]["target_variant"] == "current"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["model_variant"] == "current"
    assert ready.json()["checks"]["artifacts_available"] is True

    predicted = client.post("/predict", json=TX)
    assert predicted.status_code == 200
    assert predicted.headers["X-Model-Variant"] == "current"
    assert predicted.headers["X-Model-Version"] == "3.0.0"
    assert predicted.json()["transaction_id"] == TX["transaction_id"]

    metrics = client.get("/metrics").json()
    assert metrics["requests"]["identity_ok"] is True
    assert metrics["score_distribution"]["status"] == "MEASURED"
    assert metrics["feature_coverage"]["status"] == "MEASURED"
    assert metrics["labels"]["label_fields_collected"] == []
    assert "X-Request-ID" in predicted.headers


def test_token_mode_protects_predict_and_metrics_but_not_health(monkeypatch, client):
    headers = _secure(monkeypatch)
    with TestClient(app_module.app, raise_server_exceptions=False) as secured:
        assert secured.get("/health").status_code == 200
        assert secured.get("/ready").status_code == 200
        assert secured.post("/predict", json=TX).status_code == 401
        assert secured.get("/metrics").status_code == 401

        ok = secured.post("/predict", json=TX, headers=headers)
        assert ok.status_code == 200
        assert secured.get("/metrics", headers=headers).status_code == 200

        bad = secured.post("/predict", json=TX, headers={"X-ML-Service-Token": "wrong"})
        assert bad.status_code == 401
        assert bad.json()["transaction_id"] is None


def test_body_limit_and_validation_are_counted_without_pii(client):
    large = client.post("/predict", content=b"x" * 70000,
                        headers={"Content-Type": "application/json"})
    assert large.status_code == 413

    invalid = dict(TX)
    invalid.pop("user_id")
    missing = client.post("/predict", json=invalid)
    assert missing.status_code == 422
    assert "user_id" in missing.json()["fields"]

    metrics = client.get("/metrics").json()
    assert metrics["rejected_requests"]["body_too_large"] >= 1
    assert metrics["missing_features"]["by_field"].get("user_id", 0) >= 1


def test_timeout_returns_504_and_is_not_counted_as_success(monkeypatch, client):
    monkeypatch.setenv("ML_INFERENCE_TIMEOUT_MS", "40")
    with TestClient(app_module.app, raise_server_exceptions=False) as restarted:
        def slow(*args, **kwargs):
            time.sleep(0.25)
            raise AssertionError("slow path must be cancelled before returning")

        monkeypatch.setattr(app_module._service, "predict_with_details", slow)
        before = _counts(restarted.get("/metrics").json())
        response = restarted.post("/predict", json=TX)
        after = _counts(restarted.get("/metrics").json())

    assert response.status_code == 504
    assert response.json()["error"] == "INFERENCE_TIMEOUT"
    assert after["timeouts"] - before["timeouts"] == 1
    assert after["successful"] == before["successful"]
    assert after["identity_ok"] is True


def test_request_logs_exclude_transaction_identifiers(client, caplog):
    sensitive = dict(TX)
    sensitive["transaction_id"] = "tx-pii-check-999"
    sensitive["user_id"] = "U-PII-999"
    sensitive["amount"] = 987.65

    with caplog.at_level(logging.INFO):
        response = client.post("/predict", json=sensitive)

    assert response.status_code == 200
    rendered = "\n".join(record.getMessage() for record in caplog.records)
    assert "tx-pii-check-999" not in rendered
    assert "U-PII-999" not in rendered
    assert "987.65" not in rendered
    assert '"request_id"' in rendered
    assert '"status": "OK"' in rendered


def test_kill_switch_reverts_candidate_to_current(monkeypatch, client):
    headers = _secure(monkeypatch)
    monkeypatch.setenv("MODEL_VARIANT", "s08@e18")

    with TestClient(app_module.app, raise_server_exceptions=False) as restarted:
        health = restarted.get("/health").json()
        assert health["model_variant"] == "s08@e18"

        candidate = restarted.post("/predict", json=TX, headers=headers)
        assert candidate.status_code == 200
        assert candidate.headers["X-Model-Variant"] == "s08@e18"

        rollback = restarted.post("/admin/kill-switch", headers=headers)
        assert rollback.status_code == 200
        body = rollback.json()
        assert body["status"] == "reverted_to_current"
        assert body["previous"]["variant"] == "s08@e18"
        assert body["current"]["variant"] == "current"

        current = restarted.post("/predict", json=TX, headers=headers)
        assert current.status_code == 200
        assert current.headers["X-Model-Variant"] == "current"
        assert restarted.get("/health").json()["model_variant"] == "current"

        metrics = restarted.get("/metrics", headers=headers).json()
        assert metrics["variant_distribution"].get("s08@e18", 0) >= 1
        assert metrics["variant_distribution"].get("current", 0) >= 1


def test_unknown_variant_fails_closed_without_fallback(monkeypatch, client):
    headers = _secure(monkeypatch)
    monkeypatch.setenv("MODEL_VARIANT", "not-a-supported-variant")

    with TestClient(app_module.app, raise_server_exceptions=False) as restarted:
        health = restarted.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "degraded"
        assert health.json()["load_error"] is not None

        assert restarted.get("/ready").status_code == 503
        blocked = restarted.post("/predict", json=TX, headers=headers)
        assert blocked.status_code == 503
        assert blocked.json()["error"] == "MODEL_NOT_LOADED"
        assert blocked.json()["transaction_id"] is None
        assert "current" not in restarted.get("/health").json()["model_variant"]


def test_cors_never_uses_wildcard(monkeypatch, client):
    _secure(monkeypatch)
    response = client.options(
        "/predict",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"},
    )
    assert response.headers.get("access-control-allow-origin") != "*"
