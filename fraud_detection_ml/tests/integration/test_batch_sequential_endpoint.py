import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("ML_AUTH_MODE", "none")
os.environ.setdefault("ZF_ALLOW_INSECURE_LOCAL", "1")

import src.inference.app as app_module  # noqa: E402

TX = {
    "transaction_id": "tx-1",
    "user_id": "U1",
    "amount": 100.0,
    "timestamp": "2023-10-27T14:32:00Z",
    "country": "CO",
    "device_id": "D1",
    "merchant_id": "M1",
}


@pytest.fixture
def client():
    with TestClient(app_module.app, raise_server_exceptions=False) as c:
        yield c


def test_valid_batch(client):
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [TX],
    })
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "COMPLETED"
    assert body["meta_score_role"] == "informational_only"
    assert body["results"][0]["input_index"] == 0
    assert body["results"][0]["status"] == "SCORED"


def test_empty_list_rejected(client):
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [],
    })
    assert r.status_code == 422


def test_unknown_field_rejected(client):
    bad = dict(TX, is_fraud=True)
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [bad],
    })
    assert r.status_code == 422


def test_duplicate_ids_rejected(client):
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [TX, dict(TX)],
    })
    assert r.status_code == 422


def test_timestamp_without_tz_rejected(client):
    bad = dict(TX, timestamp="2023-10-27T14:32:00")
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [bad],
    })
    assert r.status_code == 422


def test_model_not_loaded(client, monkeypatch):
    monkeypatch.setattr(app_module, "_batch_scorer", None)
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [TX],
    })
    assert r.status_code == 503


def test_correlation_original_order(client):
    tx2 = dict(TX, transaction_id="tx-2", timestamp="2023-10-27T14:30:00Z")
    r = client.post("/predict/batch-sequential", json={
        "dataset_instance": "small/seed0",
        "transactions": [TX, tx2],
    })
    assert r.status_code == 200
    res = r.json()["results"]
    # results in original input order
    assert [x["transaction_id"] for x in res] == ["tx-1", "tx-2"]
    # sequence_index reflects temporal order
    seq = {x["transaction_id"]: x["sequence_index"] for x in res}
    assert seq["tx-2"] == 0
    assert seq["tx-1"] == 1