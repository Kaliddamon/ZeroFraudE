"""Integration tests: end-to-end lab runs, guards and reproducibility.

These tests use a small synthetic dataset and a tiny LightGBM model, but they
exercise the real runner, real feature pipeline, real artifacts and real
registry. They are the proof that the lab is wired correctly before any
full-scale experiment is launched.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src.experiment_lab.ablation import run_ablation
from src.experiment_lab.errors import GuardError, TestSplitAccessError
from src.experiment_lab.features import FeatureBundle
from src.experiment_lab.guards import (
    fingerprint_tree,
    production_artifacts_fingerprint,
)
from src.experiment_lab import metrics as lab_metrics
from src.experiment_lab.oof import generate_oof_predictions
from src.experiment_lab.runner import run_experiment
from src.experiment_lab.splits import build_lab_split, materialise_test
from src.models.lgbm_model import LightGBMFraudModel
from tests.lab_utils import make_config, make_config_dict, make_synthetic_csv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIGS_DIR = PROJECT_ROOT / "configs"


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("lab_integration")
    csv = make_synthetic_csv(tmp / "data.csv", n_rows=900, seed=13)
    cfg = make_config(csv, name="integration-baseline")
    return tmp, csv, cfg


@pytest.fixture(scope="module")
def prod_before(env):
    return production_artifacts_fingerprint("3.0.0")


@pytest.fixture(scope="module")
def configs_before(env):
    return fingerprint_tree(CONFIGS_DIR)


@pytest.fixture(scope="module")
def baseline_run(env, prod_before):
    tmp, _, cfg = env
    return run_experiment(cfg, runs_root=tmp / "runs", verbose=False)


@pytest.fixture(scope="module")
def replica_run(env, prod_before):
    tmp, _, cfg = env
    return run_experiment(cfg, runs_root=tmp / "runs_replica", verbose=False)


@pytest.fixture(scope="module")
def variant_run(env, prod_before):
    tmp, _, _ = env
    csv = tmp / "data.csv"
    variant = make_config(
        csv,
        name="integration-variant",
        model={"params": {"learning_rate": 0.15}},
    )
    return run_experiment(variant, runs_root=tmp / "runs", verbose=False)


def test_run_creates_expected_artifacts(baseline_run) -> None:
    run_dir = baseline_run.run_dir
    expected = [
        "run.json", "config.yaml", "metrics.json", "threshold_analysis.csv",
        "operating_points.json", "pr_curve.csv", "pr_curve.png",
        "cost_curve.csv", "cost_curve.png", "threshold_diagnostics.png",
        "predictions_val.csv", "feature_importances.csv", "model.joblib",
        "imputer.joblib", "encoder.joblib", "behavior_profiles.pkl",
        "feature_config.json", "train_velocity_history.csv", "index_entry.json",
    ]
    for name in expected:
        assert (run_dir / name).exists(), f"missing artifact: {name}"

    # Sealed by default: no test predictions and no scaler artifact.
    assert not (run_dir / "predictions_test.csv").exists()
    assert not (run_dir / "scaler.joblib").exists()


def test_run_manifest_records_reproducibility(baseline_run, env) -> None:
    _, csv, cfg = env
    with open(baseline_run.run_dir / "run.json", "r", encoding="utf-8") as f:
        run = json.load(f)

    assert run["run_id"] == cfg.run_id()
    assert run["config_hash"] == cfg.config_hash()
    assert run["seed"] == 42
    assert run["dataset"]["sha256"]
    assert run["dataset"]["source"].endswith("data.csv")
    assert run["model"]["kind"] == "lightgbm"
    assert run["features"]["n_features"] == len(cfg.feature_list())
    assert run["partitions"]["test"]["status"] == "sealed"
    assert run["test_policy"]["evaluated"] is False
    assert run["guard"]["production_artifacts_unchanged"] is True


def test_metrics_are_standardised_and_selection_is_on_val_select(baseline_run, env) -> None:
    _, _, cfg = env
    with open(baseline_run.run_dir / "metrics.json", "r", encoding="utf-8") as f:
        metrics = json.load(f)

    selected = metrics["thresholds"]["selected"]
    assert metrics["thresholds"]["selection_partition"] == "val_select"
    assert metrics["test"]["status"] == "sealed"

    required = {
        "pr_auc", "roc_auc", "precision", "recall", "f1",
        "false_positive_rate", "brier_score", "total_cost",
        "true_positives", "false_positives", "true_negatives", "false_negatives",
        "precision_at_10", "recall_at_10",
    }
    for partition in ("val_select", "val_confirm", "val_full"):
        at_selected = metrics[partition]["at_selected"]
        assert required.issubset(at_selected)
        assert at_selected["threshold_used"] == pytest.approx(selected)
        assert 0.0 <= at_selected["brier_score"] <= 1.0

    # Recompute the threshold from val_select predictions only.
    preds = pd.read_csv(baseline_run.run_dir / "predictions_val.csv")
    select = preds[preds["partition"] == "val_select"]
    table = lab_metrics.threshold_table(
        select["y_true"], select["score"],
        cfg.evaluation.cost_fp, cfg.evaluation.cost_fn,
    )
    recomputed = lab_metrics.select_threshold(table, cfg.evaluation.selection_metric)
    assert recomputed == pytest.approx(selected)


def test_predictions_are_separated_from_test(baseline_run, env) -> None:
    _, csv, cfg = env
    preds = pd.read_csv(baseline_run.run_dir / "predictions_val.csv")
    assert set(preds["partition"]) == {"val_select", "val_confirm"}
    assert "test" not in set(preds["partition"])

    raw = pd.read_csv(csv)
    split = build_lab_split(raw, cfg)
    test_ids = set(materialise_test(raw, cfg, split)["transaction_id"])
    val_ids = set(split.val["transaction_id"])

    assert set(preds["transaction_id"]) == val_ids
    assert set(preds["transaction_id"]).isdisjoint(test_ids)


def test_persisted_model_and_transformers_reproduce_scores(baseline_run, env) -> None:
    _, csv, cfg = env
    raw = pd.read_csv(csv)
    split = build_lab_split(raw, cfg)

    model = LightGBMFraudModel.load(baseline_run.run_dir / "model.joblib")
    bundle = FeatureBundle.load(baseline_run.run_dir)
    X_val = bundle.transform(split.val)
    scores = model.predict_proba(X_val)

    preds = pd.read_csv(baseline_run.run_dir / "predictions_val.csv")
    np.testing.assert_allclose(np.asarray(scores), preds["score"].to_numpy(), rtol=0, atol=1e-12)
    assert (preds["transaction_id"].to_numpy() == split.val["transaction_id"].astype(str).to_numpy()).all()


def test_ordinary_run_cannot_access_test(env, tmp_path: Path) -> None:
    _, csv, _ = env
    guard_root = tmp_path / "guard_runs"

    cfg_flag_only = make_config(csv, name="guard-config-only", allow_test=True)
    with pytest.raises(TestSplitAccessError):
        run_experiment(cfg_flag_only, runs_root=guard_root, allow_test=False, verbose=False)

    cfg_runner_only = make_config(csv, name="guard-runner-only")
    with pytest.raises(TestSplitAccessError):
        run_experiment(cfg_runner_only, runs_root=guard_root, allow_test=True, verbose=False)

    assert not guard_root.exists()


def test_authorised_run_verifies_test_without_reselecting(env, tmp_path: Path, monkeypatch) -> None:
    _, csv, _ = env
    monkeypatch.setenv("ZFE_LAB_ALLOW_TEST", "1")
    cfg = make_config(csv, name="integration-authorised", allow_test=True)

    result = run_experiment(cfg, runs_root=tmp_path / "auth_runs", allow_test=True, verbose=False)

    assert result.test_evaluated is True
    assert result.metrics["test"]["status"] == "verified"
    assert result.metrics["test"]["metrics_at_selected"]["threshold_used"] == pytest.approx(
        result.metrics["thresholds"]["selected"]
    )
    assert (result.run_dir / "predictions_test.csv").exists()

    test_preds = pd.read_csv(result.run_dir / "predictions_test.csv")
    val_preds = pd.read_csv(result.run_dir / "predictions_val.csv")
    assert set(test_preds["transaction_id"]).isdisjoint(set(val_preds["transaction_id"]))
    assert len(test_preds) == result.metrics["test"]["n"]


def test_two_runs_are_reproducible(baseline_run, replica_run) -> None:
    a = pd.read_csv(baseline_run.run_dir / "predictions_val.csv")
    b = pd.read_csv(replica_run.run_dir / "predictions_val.csv")

    assert baseline_run.metrics["thresholds"]["selected"] == pytest.approx(
        replica_run.metrics["thresholds"]["selected"]
    )
    assert np.array_equal(a["score"].to_numpy(), b["score"].to_numpy())
    assert (a["transaction_id"].to_numpy() == b["transaction_id"].to_numpy()).all()

    confirm_a = baseline_run.metrics["val_confirm"]["at_selected"]
    confirm_b = replica_run.metrics["val_confirm"]["at_selected"]
    assert confirm_a["true_positives"] == confirm_b["true_positives"]
    assert confirm_a["false_positives"] == confirm_b["false_positives"]
    assert confirm_a["total_cost"] == pytest.approx(confirm_b["total_cost"])


def test_experiments_are_isolated(baseline_run, variant_run) -> None:
    assert baseline_run.run_dir != variant_run.run_dir
    assert baseline_run.run_dir.name != variant_run.run_dir.name
    assert (baseline_run.run_dir / "run.json").exists()
    assert (variant_run.run_dir / "run.json").exists()

    root = baseline_run.run_dir.parent
    from src.experiment_lab.registry import compare_runs

    frame = compare_runs(runs_root=root)
    assert baseline_run.run_id in set(frame["run_id"])
    assert variant_run.run_id in set(frame["run_id"])


def test_production_artifacts_and_configs_are_untouched(prod_before, configs_before,
                                                       baseline_run, replica_run,
                                                       variant_run) -> None:
    prod_after = production_artifacts_fingerprint("3.0.0")
    configs_after = fingerprint_tree(CONFIGS_DIR)

    assert prod_after["digest"] == prod_before["digest"]
    assert configs_after["digest"] == configs_before["digest"]
    for run in (baseline_run, replica_run, variant_run):
        assert run.metrics["test"]["status"] == "sealed"
        with open(run.run_dir / "run.json", "r", encoding="utf-8") as f:
            run_doc = json.load(f)
        assert run_doc["guard"]["production_artifacts_digest_before"] == prod_before["digest"]
        assert run_doc["guard"]["production_artifacts_digest_after"] == prod_before["digest"]


def test_ablation_runs_use_identical_conditions(env, tmp_path: Path) -> None:
    _, csv, _ = env
    base = make_config_dict(
        csv,
        name="ablation-integration",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 5}},
    )
    base_path = tmp_path / "base.yaml"
    base_path.write_text(yaml.safe_dump(base, sort_keys=False), encoding="utf-8")
    spec = {
        "base_config": "base.yaml",
        "ablations": [
            {
                "name": "drop_velocity_5min",
                "patch": {"features": {"exclude": ["tx_count_5min"]}},
            },
            {
                "name": "add_cold_start",
                "patch": {"features": {"extras": ["is_cold_start"]}},
            },
        ],
    }
    spec_path = tmp_path / "ablations.yaml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")

    root = tmp_path / "ablation_runs"
    frame, results = run_ablation(spec_path, runs_root=root, verbose=False)

    assert len(results) == 2
    assert len(frame) == 2
    assert (root / "ablation_summary__ablations.csv").exists()
    assert set(frame["dataset_sha256"]) == {frame["dataset_sha256"].iloc[0]}

    for result in results:
        assert result.metrics["test"]["status"] == "sealed"
        assert result.run_dir.exists()


def test_oof_predictions_never_touch_val_or_test(env, tmp_path: Path) -> None:
    _, csv, cfg = env
    cfg_fast = make_config(
        csv,
        name="integration-oof",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 5}},
    )
    raw = pd.read_csv(csv)
    oof = generate_oof_predictions(raw, cfg_fast, n_folds=3)

    split = build_lab_split(raw, cfg_fast)
    train_ids = set(split.train["transaction_id"])
    val_ids = set(split.val["transaction_id"])
    test_ids = set(materialise_test(raw, cfg_fast, split)["transaction_id"])

    assert set(oof["transaction_id"]).issubset(train_ids)
    assert set(oof["transaction_id"]).isdisjoint(val_ids)
    assert set(oof["transaction_id"]).isdisjoint(test_ids)
    assert oof["fold"].nunique() == 2
    assert oof["oof_score"].between(0, 1).all()
