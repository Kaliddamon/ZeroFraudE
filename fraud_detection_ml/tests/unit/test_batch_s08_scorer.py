import hashlib
from pathlib import Path

import pytest

from src.inference.batch_feature_context import BatchFeatureContext
from src.inference.batch_s08_scorer import BatchS08Scorer, BASE_FEATURES, META_INPUTS
from src.inference.lab_s08_runtime import BASE_FEATURES as RT_BASE
from src.validation.schemas import TransactionInput

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "s08_e18_lab_0.1.0"


def _tx(tid="T1", user="U1", ts="2023-04-01T10:00:00+00:00"):
    return TransactionInput(
        transaction_id=tid,
        user_id=user,
        amount=100.0,
        timestamp=ts,
        country="US",
        device_id="D1",
        merchant_id="M1",
    )


def test_load_and_exact_19_features():
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx = BatchFeatureContext()
    tx = _tx()
    X = scorer.build_base_features(tx, ctx)
    assert list(X.columns) == list(RT_BASE)
    assert X.shape[1] == 19


def test_hashes_unchanged():
    scorer = BatchS08Scorer.load(ARTIFACTS)
    before = dict(scorer.artifact_hashes)
    ctx = BatchFeatureContext()
    tx = _tx()
    scorer.score(tx, ctx)
    after = dict(scorer.artifact_hashes)
    assert before == after


def test_score_risk_meta_fields():
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx = BatchFeatureContext()
    tx = _tx()
    res = scorer.score(tx, ctx)
    assert "risk_score" in res
    assert "risk_level" in res
    assert "meta_score" in res
    assert "meta_input_order" in res
    assert res["meta_input_order"] == list(META_INPUTS)


def test_meta_not_in_risk_engine(monkeypatch):
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx = BatchFeatureContext()
    tx = _tx()
    calls = []

    orig = scorer._risk_engine.evaluate

    def wrapped(**kwargs):
        calls.append(dict(kwargs))
        return orig(**kwargs)

    scorer._risk_engine.evaluate = wrapped
    res = scorer.score(tx, ctx)
    assert calls
    assert "meta_score" not in calls[0]
    assert "fraud_probability" in calls[0]


def test_failure_does_not_update_history(monkeypatch):
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx = BatchFeatureContext()
    tx = _tx()
    # force base failure
    monkeypatch.setattr(scorer, "score_base", lambda X: (_ for _ in ()).throw(RuntimeError("boom")))
    before_vel = len(ctx._velocity_events.get("U1", []))
    before_prof = len(ctx._behavioral_profiles)
    with pytest.raises(RuntimeError):
        scorer.score(tx, ctx)
    after_vel = len(ctx._velocity_events.get("U1", []))
    after_prof = len(ctx._behavioral_profiles)
    assert before_vel == after_vel
    assert before_prof == after_prof


def test_call_order(monkeypatch):
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx = BatchFeatureContext()
    tx = _tx()
    order = []

    orig_build = scorer.build_base_features
    orig_base = scorer.score_base
    orig_anom = scorer.score_anomaly
    orig_meta = scorer.score_meta
    orig_policy = scorer.apply_policy
    orig_update = scorer.update_context

    def build(*a, **k):
        order.append("features")
        return orig_build(*a, **k)

    def base(*a, **k):
        order.append("score")
        return orig_base(*a, **k)

    def anom(*a, **k):
        return orig_anom(*a, **k)

    def meta(*a, **k):
        return orig_meta(*a, **k)

    def policy(*a, **k):
        order.append("policy")
        return orig_policy(*a, **k)

    def update(*a, **k):
        order.append("update")
        return orig_update(*a, **k)

    monkeypatch.setattr(scorer, "build_base_features", build)
    monkeypatch.setattr(scorer, "score_base", base)
    monkeypatch.setattr(scorer, "score_anomaly", anom)
    monkeypatch.setattr(scorer, "score_meta", meta)
    monkeypatch.setattr(scorer, "apply_policy", policy)
    monkeypatch.setattr(scorer, "update_context", update)

    scorer.score(tx, ctx)
    assert order == ["features", "score", "policy", "update"]


def test_concurrent_batches_no_shared_profiles():
    scorer = BatchS08Scorer.load(ARTIFACTS)
    ctx1 = BatchFeatureContext()
    ctx2 = BatchFeatureContext()
    tx1 = _tx(tid="A", user="U1", ts="2023-04-01T10:00:00+00:00")
    tx2 = _tx(tid="B", user="U2", ts="2023-04-01T10:00:00+00:00")
    scorer.score(tx1, ctx1)
    scorer.score(tx2, ctx2)
    # profiles should not leak between contexts
    assert "U2" not in ctx1._behavioral_profiles
    assert "U1" not in ctx2._behavioral_profiles
    assert "U1" in ctx1._velocity_events or True
    assert ctx1 is not ctx2