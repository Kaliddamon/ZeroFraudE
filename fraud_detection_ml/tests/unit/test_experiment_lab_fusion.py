"""Unit tests: fusion combiners, meta-features and incremental-gain analysis.

These tests exercise the pure parts of ``src.experiment_lab.fusion``; loading a
real base run and fitting the OOF meta-model are covered by integration runs,
not here.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab import fusion
from src.experiment_lab.errors import LabError
from tests.lab_utils import make_config, make_synthetic_csv


def test_weighted_two_is_convex_combination() -> None:
    primary = np.array([0.0, 0.5, 1.0])
    extra = np.array([1.0, 0.5, 0.0])

    assert np.allclose(fusion.weighted_two(primary, extra, 0.0), primary)
    assert np.allclose(fusion.weighted_two(primary, extra, 1.0), extra)
    assert np.allclose(fusion.weighted_two(primary, extra, 0.25), [0.25, 0.5, 0.75])


def test_weighted_three_rejects_overweighting() -> None:
    with pytest.raises(LabError):
        fusion.weighted_three([0.1], [0.1], [0.1], 0.60, 0.60)


def test_weighted_three_keeps_primary_weight_positive() -> None:
    primary = np.array([1.0, 0.0])
    anomaly = np.array([0.0, 1.0])
    behavioral = np.array([0.0, 0.0])

    fused = fusion.weighted_three(primary, anomaly, behavioral, 0.20, 0.10)
    assert np.allclose(fused, [0.70, 0.20])


def test_cold_aware_only_affects_cold_rows() -> None:
    primary = np.array([1.0, 0.0, 0.5])
    anomaly = np.array([0.0, 1.0, 1.0])
    cold = np.array([0, 1, 0])

    fused = fusion.cold_aware(primary, anomaly, cold, w_anomaly_cold=0.30)

    assert fused[0] == pytest.approx(1.0)          # warm row unchanged
    assert fused[1] == pytest.approx(0.30)         # 0.7*0 + 0.3*1
    assert fused[2] == pytest.approx(0.5)          # warm row unchanged


def test_ecdf_transform_returns_rank_fraction() -> None:
    ref = np.array([1.0, 2.0, 3.0])
    values = np.array([0.0, 1.0, 2.0, 4.0])

    assert np.allclose(fusion.ecdf_transform(ref, values), [0.0, 1 / 3, 2 / 3, 1.0])


def test_rank_average_averages_ranks() -> None:
    select = {"a": np.array([0.0, 1.0, 2.0]), "b": np.array([0.0, 1.0, 2.0])}
    values = {"a": np.array([0.0, 2.0]), "b": np.array([2.0, 0.0])}

    fused = fusion.rank_average(select, values)

    # a -> [1/3, 1.0]; b -> [1.0, 1/3]
    assert np.allclose(fused, [2 / 3, 2 / 3])


def test_rank_average_requires_signals() -> None:
    with pytest.raises(LabError):
        fusion.rank_average({}, {})


def test_meta_features_shape_and_logit_clipping() -> None:
    frame = pd.DataFrame(
        {
            "fraud_probability": [0.0, 0.5, 1.0],
            "anomaly_score": [0.1, 0.2, 0.3],
            "behavioral_deviation": [0.0, 0.5, 1.0],
            "is_cold_start": [0, 1, 0],
        }
    )

    X = fusion.meta_features(frame)

    assert X.shape == (3, 4)
    assert np.isfinite(X).all()  # p=0/1 clipped, no +/-inf
    assert X[1, 0] == pytest.approx(0.0)
    assert X[:, 1].tolist() == [0.1, 0.2, 0.3]
    assert X[:, 3].tolist() == [0.0, 1.0, 0.0]


def test_architecture_registry_is_unique_and_complete() -> None:
    ids = [arch["id"] for arch in fusion.ARCHITECTURES]
    assert len(ids) == len(set(ids)) == 8
    assert all(identifier.startswith("s0") for identifier in ids)
    assert fusion.architecture("s01_anomaly_standalone")["kind"] == "single"


def test_architecture_unknown_raises() -> None:
    with pytest.raises(LabError):
        fusion.architecture("s99_does_not_exist")


# ── Incremental gain ────────────────────────────────────────────────────────
def _base_signals(tmp_path: Path) -> fusion.BaseSignals:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=200)
    cfg = make_config(csv)

    table = pd.DataFrame(
        {
            "transaction_id": [f"T{i}" for i in range(8)],
            "timestamp": pd.date_range("2025-01-01", periods=8, tz="UTC"),
            "y_true": [0, 1, 0, 1, 0, 1, 0, 1],
            "partition": ["val_select"] * 4 + ["val_confirm"] * 4,
            "fraud_probability": [0.05, 0.90, 0.50, 0.80, 0.05, 0.70, 0.10, 0.20],
            "anomaly_score": [0.1, 0.2, 0.3, 0.4, 0.1, 0.2, 0.3, 0.9],
            "behavioral_deviation": [0.0, 0.1, 0.2, 0.3, 0.0, 0.1, 0.2, 0.8],
            "is_cold_start": [0, 0, 0, 0, 0, 0, 0, 1],
        }
    )
    return fusion.BaseSignals(
        run_dir=tmp_path,
        run_doc={"run_id": "fake__000000000000"},
        cfg=cfg,
        split_meta={},
        table=table,
        anomaly_model=None,  # type: ignore[arg-type]
        oof=None,
    )


def test_incremental_gain_flags_extra_fraud(tmp_path) -> None:
    base = _base_signals(tmp_path)

    # val_select selects threshold 0.80 (TP=2, FP=0, cost=0). The base model
    # then misses both confirm frauds; a fused score lifting them above 0.80
    # adds two TP with no FP.
    fused = base.table["fraud_probability"].to_numpy(float).copy()
    fused[base.table["partition"].to_numpy() == "val_confirm"] = [0.05, 0.95, 0.10, 0.90]

    report = fusion.incremental_gain(base, {"fused": fused})

    assert report["base"]["threshold"] == pytest.approx(0.80)
    assert report["base"]["tp"] == 0
    assert report["base"]["fn"] == 2
    assert report["base"]["cost"] == pytest.approx(300.0)
    rescued = report["rescue_candidates"]["fused"]
    assert rescued["added_tp"] == 2
    assert rescued["added_fp"] == 0
    assert rescued["added_precision"] == pytest.approx(1.0)
    assert rescued["cost_delta_vs_base"] == pytest.approx(-300.0)


def test_incremental_gain_penalises_extra_false_positives(tmp_path) -> None:
    base = _base_signals(tmp_path)

    fused = base.table["fraud_probability"].to_numpy(float).copy()
    fused[base.table["partition"].to_numpy() == "val_confirm"] = [0.95, 0.05, 0.95, 0.05]

    report = fusion.incremental_gain(base, {"fused": fused})
    rescued = report["rescue_candidates"]["fused"]

    assert rescued["added_tp"] == 0
    assert rescued["added_fp"] == 2
    assert rescued["cost_delta_vs_base"] == pytest.approx(10.0)
