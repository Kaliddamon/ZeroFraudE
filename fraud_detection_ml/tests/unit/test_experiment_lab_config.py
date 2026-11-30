"""Unit tests: experiment configuration, hashing and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.experiment_lab.config import (
    ConfigError,
    config_from_dict,
    load_config,
    resolve_feature_list,
)
from src.experiment_lab.features import PRODUCTION_ENCODER_SMOOTHING
from src.features.feature_pipeline import MODEL_FEATURES
from tests.lab_utils import make_config, make_config_dict, make_synthetic_csv


@pytest.fixture()
def csv_path(tmp_path: Path) -> Path:
    return make_synthetic_csv(tmp_path / "data.csv", n_rows=300)


def test_config_hash_ignores_key_order(csv_path: Path) -> None:
    first = make_config_dict(csv_path, name="hash-test")
    reordered = {k: first[k] for k in reversed(list(first))}
    reordered["data"] = {k: first["data"][k] for k in reversed(list(first["data"]))}

    a = config_from_dict(first)
    b = config_from_dict(reordered)

    assert a.config_hash() == b.config_hash()
    assert a.run_id() == b.run_id()


def test_run_id_contains_slug_and_hash_prefix(csv_path: Path) -> None:
    cfg = make_config(csv_path, name="My Experiment 01")
    run_id = cfg.run_id()
    assert run_id.startswith("my_experiment_01__")
    assert len(run_id.rsplit("__", 1)[1]) == 12


def test_unknown_top_level_key_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["unexpected"] = 1
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_unknown_hyperparameter_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    # feature_fraction is an XGBoost name; the production wrapper uses
    # colsample_bytree. Config validation must reject it.
    raw["model"]["params"]["feature_fraction"] = 0.8
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_duplicate_extras_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["features"]["extras"] = ["is_cold_start", "is_cold_start"]
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_extras_and_exclude_conflict(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["features"]["extras"] = ["is_cold_start"]
    raw["features"]["exclude"] = ["is_cold_start"]
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_feature_resolution_order(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["features"]["exclude"] = ["tx_count_5min", "is_weekend"]
    raw["features"]["extras"] = ["is_cold_start", "behavioral_deviation"]
    cfg = config_from_dict(raw)

    resolved = cfg.feature_list()
    expected = [f for f in MODEL_FEATURES if f not in {"tx_count_5min", "is_weekend"}]
    assert resolved == expected + ["is_cold_start", "behavioral_deviation"]


def test_unknown_feature_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["features"]["exclude"] = ["not_a_real_feature"]
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_invalid_es_mode_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["split"]["es_mode"] = "random"
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_invalid_selection_metric_rejected(csv_path: Path) -> None:
    raw = make_config_dict(csv_path)
    raw["evaluation"]["selection_metric"] = "accuracy"
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_missing_dataset_rejected(tmp_path: Path) -> None:
    raw = make_config_dict(tmp_path / "missing.csv")
    with pytest.raises(ConfigError):
        config_from_dict(raw)


def test_load_config_yaml_roundtrip(csv_path: Path, tmp_path: Path) -> None:
    raw = make_config_dict(csv_path, name="yaml-test")
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    cfg = load_config(path)
    assert cfg.name == "yaml-test"
    assert cfg.config_hash() == config_from_dict(raw).config_hash()
    assert cfg.allow_test is False


def test_allow_test_defaults_to_false(csv_path: Path) -> None:
    cfg = make_config(csv_path)
    assert cfg.allow_test is False


def test_encoder_smoothing_matches_production() -> None:
    # train.py uses FraudEncoderTransformer(smoothing=10.0); the lab must too.
    assert PRODUCTION_ENCODER_SMOOTHING == 10.0
