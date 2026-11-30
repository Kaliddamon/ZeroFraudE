"""Unit tests: temporal out-of-fold folds (no in-sample predictions)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab.errors import LabError
from src.experiment_lab.oof import (
    assemble_meta_features,
    assert_fold_integrity,
    split_oof_by_time,
    temporal_blocks,
    temporal_folds,
)


def _timestamps(n: int, start: str = "2025-01-01") -> pd.Series:
    return pd.Series(pd.date_range(start, periods=n, freq="h", tz="UTC"))


def test_blocks_are_contiguous_and_time_ordered() -> None:
    ts = _timestamps(100)
    blocks = temporal_blocks(ts, n_blocks=5)

    assert set(np.unique(blocks)) == set(range(5))
    # Every timestamp in block b is strictly later than every one in block b-1.
    for block in range(1, 5):
        assert ts[blocks == block].min() > ts[blocks == block - 1].max()


def test_tied_timestamps_do_not_span_a_fold() -> None:
    # 40 rows with each timestamp repeated twice.
    base = pd.date_range("2025-01-01", periods=20, freq="h", tz="UTC")
    ts = pd.Series(np.repeat(base.to_numpy(), 2))
    blocks = temporal_blocks(ts, n_blocks=4)

    for block in range(1, 4):
        assert ts[blocks == block].min() > ts[blocks == block - 1].max()


def test_expanding_folds_have_no_in_sample_predictions() -> None:
    ts = _timestamps(120)
    folds = temporal_folds(ts, n_blocks=6)

    assert len(folds) == 5
    previous_train_size = 0
    for fold in folds:
        assert len(fold.train_idx) > previous_train_size  # expanding window
        previous_train_size = len(fold.train_idx)
        assert np.intersect1d(fold.train_idx, fold.predict_idx).size == 0
        assert ts.iloc[fold.train_idx].max() < ts.iloc[fold.predict_idx].min()

    # Every row after the first block is predicted exactly once.
    predicted = np.concatenate([f.predict_idx for f in folds])
    assert len(predicted) == len(np.unique(predicted))
    assert set(predicted) == set(np.flatnonzero(temporal_blocks(ts, 6) > 0))


def test_assert_fold_integrity_rejects_leaky_fold() -> None:
    ts = _timestamps(30)
    frame = pd.DataFrame({"timestamp": ts})
    folds = temporal_folds(ts, n_blocks=3)
    folds[0].predict_idx = folds[0].train_idx[:5]  # deliberate leak
    with pytest.raises(LabError):
        assert_fold_integrity(frame, folds)


def test_split_oof_by_time_is_chronological() -> None:
    oof = pd.DataFrame(
        {
            "transaction_id": [f"T{i}" for i in range(10)],
            "timestamp": _timestamps(10),
            "oof_score": np.linspace(0.1, 0.9, 10),
        }
    )
    fit, confirm = split_oof_by_time(oof, fraction=0.6)
    assert len(fit) == 6
    assert len(confirm) == 4
    assert fit["timestamp"].max() <= confirm["timestamp"].min()


def test_meta_features_align_by_position() -> None:
    frame = assemble_meta_features(
        fraud_probability=[0.1, 0.2],
        anomaly_score=[0.3, 0.4],
        behavioral_deviation=None,
    )
    assert list(frame.columns) == ["fraud_probability", "anomaly_score"]
    assert frame.shape == (2, 2)

    with pytest.raises(LabError):
        assemble_meta_features(a=[0.1], b=[0.1, 0.2])


def test_blocks_require_sorted_unique_timestamps() -> None:
    unsorted = pd.Series(
        pd.to_datetime(["2025-01-02", "2025-01-01"], utc=True)
    )
    with pytest.raises(LabError):
        temporal_blocks(unsorted, n_blocks=2)

    with pytest.raises(LabError):
        temporal_blocks(_timestamps(5), n_blocks=10)
