"""Unit tests: feature bundle ordering, train-only fitting and leak freedom."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab.features import FeatureBundle
from src.experiment_lab.splits import build_lab_split
from tests.lab_utils import make_config, make_synthetic_csv


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("features")
    csv = make_synthetic_csv(tmp / "data.csv", n_rows=500, seed=9)
    cfg = make_config(
        csv,
        name="feature-test",
        features={
            "feature_set": "production",
            "exclude": ["tx_count_5min", "is_weekend"],
            "extras": ["behavioral_deviation", "is_cold_start", "device_seen_in_train"],
            "use_scaler": True,
        },
    )
    frame = pd.read_csv(csv)
    split = build_lab_split(frame, cfg)
    bundle = FeatureBundle(
        feature_list=cfg.feature_list(),
        extras=cfg.features.extras,
        use_scaler=cfg.features.use_scaler,
    )
    X_fit, y_fit = bundle.fit(split.train_fit, split.y(split.train_fit))
    return tmp, csv, cfg, split, bundle, X_fit, y_fit


def test_feature_columns_match_config_and_are_finite(fitted) -> None:
    _, _, cfg, split, bundle, X_fit, y_fit = fitted
    X_val = bundle.transform(split.val)

    assert list(X_fit.columns) == cfg.feature_list()
    assert list(X_val.columns) == cfg.feature_list()
    assert len(X_fit) == len(split.train_fit)
    assert len(X_val) == len(split.val)
    assert np.isfinite(X_fit.to_numpy(dtype=float)).all()
    assert np.isfinite(X_val.to_numpy(dtype=float)).all()
    assert set(np.unique(y_fit)) == {0, 1}


def test_transformers_fitted_only_on_train(fitted) -> None:
    _, _, cfg, split, bundle, _, _ = fitted

    # Imputer medians come from train_fit, not from validation.
    assert bundle.imputer._global_amount_median == pytest.approx(  # noqa: SLF001
        float(split.train_fit["amount"].median())
    )
    # Encoder knows only training devices.
    train_devices = set(split.train_fit["device_id"].astype(str))
    val_only_devices = set(split.val["device_id"].astype(str)) - train_devices
    encoded_devices = set(bundle.encoder._target_encoder._encodings["device_id"])  # noqa: SLF001
    assert encoded_devices == train_devices
    assert val_only_devices.isdisjoint(encoded_devices)


def test_unseen_device_uses_global_mean_and_flag(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted
    val = split.val.copy()
    val["device_id"] = "UNSEEN_DEVICE_XYZ"

    X = bundle.transform(val)
    global_mean = bundle.encoder._target_encoder._global_means["device_id"]  # noqa: SLF001
    assert np.allclose(X["device_target_enc"].to_numpy(), global_mean)
    assert (X["device_seen_in_train"] == 0).all()


def test_val_rows_are_independent_no_cross_row_leakage(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted
    full = bundle.transform(split.val)
    head = bundle.transform(split.val.iloc[:8].reset_index(drop=True))
    pd.testing.assert_frame_equal(full.iloc[:8].reset_index(drop=True), head)


def test_labels_do_not_influence_transform(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted
    val = split.val.copy()
    flipped = val.copy()
    flipped["is_fraud"] = 1 - flipped["is_fraud"]

    pd.testing.assert_frame_equal(bundle.transform(val), bundle.transform(flipped))


def test_transform_does_not_mutate_input(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted
    original = split.val.copy(deep=True)
    _ = bundle.transform(split.val)
    pd.testing.assert_frame_equal(split.val, original)


def test_bundle_roundtrip_is_reproducible(fitted) -> None:
    tmp, _, _, split, bundle, _, _ = fitted
    run_dir = tmp / "bundle"
    bundle.save(run_dir)
    loaded = FeatureBundle.load(run_dir)

    pd.testing.assert_frame_equal(bundle.transform(split.val), loaded.transform(split.val))
    assert (run_dir / "imputer.joblib").exists()
    assert (run_dir / "encoder.joblib").exists()
    assert (run_dir / "behavior_profiles.pkl").exists()
    assert (run_dir / "scaler.joblib").exists()
    assert (run_dir / "train_velocity_history.csv").exists()
    assert (run_dir / "feature_config.json").exists()


def test_aux_signals_are_aligned_with_the_partition(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted

    aux = bundle.aux_signals(split.val)

    assert list(aux.columns) == [
        "transaction_id",
        "behavioral_deviation",
        "is_cold_start",
    ]
    assert len(aux) == len(split.val)
    assert aux["transaction_id"].tolist() == split.val["transaction_id"].astype(str).tolist()
    assert np.isfinite(aux["behavioral_deviation"].to_numpy()).all()
    assert set(aux["is_cold_start"].unique()) <= {0, 1}


def test_aux_signals_are_deterministic_and_non_mutating(fitted) -> None:
    _, _, _, split, bundle, _, _ = fitted
    original = split.val.copy(deep=True)

    first = bundle.aux_signals(split.val)
    second = bundle.aux_signals(split.val)

    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(split.val, original)


def test_aux_signals_require_a_fitted_bundle() -> None:
    bundle = FeatureBundle(feature_list=["amount_log"])
    with pytest.raises(Exception):
        bundle.aux_signals(pd.DataFrame({"timestamp": pd.to_datetime(["2025-01-01"]), "transaction_id": ["T1"]}))


def test_train_extras_are_past_only() -> None:
    bundle = FeatureBundle(
        feature_list=["amount_log"],
        extras=["is_cold_start", "device_seen_in_train", "behavioral_deviation"],
    )
    X = pd.DataFrame(
        {
            "user_id": ["A"] * 6 + ["B"] * 4,
            "device_id": ["D1", "D1", "D2", "D1", "D1", "D1", "D9", "D9", "D9", "D9"],
            "is_fraud": [0] * 10,
            "behavioral_deviation": [0.1] * 10,
        }
    )
    extras = bundle._compute_train_extras(X)  # noqa: SLF001

    # First transaction of each user: no history.
    assert extras.loc[0, "is_cold_start"] == 1
    assert extras.loc[0, "device_seen_in_train"] == 0
    assert extras.loc[6, "is_cold_start"] == 1
    assert extras.loc[6, "device_seen_in_train"] == 0

    # Sixth transaction of A: 5 prior legit rows -> not cold, D1 already seen.
    assert extras.loc[5, "is_cold_start"] == 0
    assert extras.loc[5, "device_seen_in_train"] == 1
    assert extras["behavioral_deviation"].tolist() == [0.1] * 10


def test_transform_extras_use_frozen_profiler() -> None:
    bundle = FeatureBundle(
        feature_list=["amount_log"],
        extras=["is_cold_start", "device_seen_in_train", "behavioral_deviation"],
    )
    bundle.profiler = SimpleNamespace(_profiles={"A": SimpleNamespace(tx_count=5)})
    bundle._train_device_set = {"D1"}  # noqa: SLF001

    X = pd.DataFrame(
        {
            "user_id": ["A", "C"],
            "device_id": ["D1", "D9"],
            "behavioral_deviation": [0.3, 0.4],
        }
    )
    extras = bundle._compute_transform_extras(X)  # noqa: SLF001

    assert extras["is_cold_start"].tolist() == [0, 1]
    assert extras["device_seen_in_train"].tolist() == [1, 0]
    assert extras["behavioral_deviation"].tolist() == [0.3, 0.4]
