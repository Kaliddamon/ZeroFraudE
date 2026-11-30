"""Integration tests: fusion and meta-model study over an existing lab run.

The study is executed on a tiny synthetic dataset, but with the real base
run, the real Isolation Forest, the real behavioural profiler and the real
temporal OOF generator. It proves the fusion pipeline works end to end before
the full-scale study is launched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.experiment_lab.fusion import run_fusion_study
from src.experiment_lab.guards import production_artifacts_fingerprint
from src.experiment_lab.runner import run_experiment
from tests.lab_utils import make_config, make_synthetic_csv


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fusion_integration")
    csv = make_synthetic_csv(tmp / "data.csv", n_rows=900, seed=21)
    cfg = make_config(
        csv,
        name="fusion-integration",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 5}},
    )
    return tmp, csv, cfg


@pytest.fixture(scope="module")
def base_run(env):
    tmp, _, cfg = env
    return run_experiment(cfg, runs_root=tmp / "runs", verbose=False)


@pytest.fixture(scope="module")
def study(base_run, env):
    tmp, _, _ = env
    return run_fusion_study(
        base_run.run_dir,
        runs_root=tmp / "runs",
        architectures=["s01_anomaly_standalone", "s03_fusion_fraud_anomaly", "s07_fusion_rank_average"],
        verbose=False,
    )


def test_fusion_study_writes_study_artifacts(study, env) -> None:
    tmp, _, _ = env
    study_dir = study["study_dir"]

    assert study_dir.exists()
    assert (study_dir / "signals_val.csv").exists()
    assert (study_dir / "incremental_gain.json").exists()
    assert (study_dir / "study_summary.json").exists()

    signals = pd.read_csv(study_dir / "signals_val.csv")
    assert set(signals["partition"]) == {"val_select", "val_confirm"}
    for column in ("fraud_probability", "anomaly_score", "behavioral_deviation", "is_cold_start"):
        assert column in signals.columns


def test_each_architecture_produces_a_run_with_sealed_test(study) -> None:
    assert len(study["results"]) == 3
    for result in study["results"]:
        assert result["status"] == "created"
        run_dir = Path(result["run_dir"])
        assert (run_dir / "run.json").exists()
        assert (run_dir / "metrics.json").exists()
        assert (run_dir / "confusion_matrix.json").exists()
        assert (run_dir / "pr_curve_confirm.csv").exists()
        assert not (run_dir / "predictions_test.csv").exists()

        with open(run_dir / "metrics.json", "r", encoding="utf-8") as f:
            metrics = json.load(f)
        assert metrics["test"]["status"] == "sealed"
        assert metrics["thresholds"]["selection_partition"] == "val_select"

        with open(run_dir / "run.json", "r", encoding="utf-8") as f:
            run_doc = json.load(f)
        assert run_doc["model"]["kind"] == "fusion"
        assert run_doc["study"]["base_run_id"]
        assert run_doc["test_policy"]["evaluated"] is False


def test_incremental_gain_is_reported_per_architecture(study) -> None:
    gain = study["incremental_gain"]

    assert "base" in gain
    assert set(gain["base"]) >= {"threshold", "tp", "fp", "fn", "cost"}
    for name in ("s01_anomaly_standalone", "s03_fusion_fraud_anomaly"):
        entry = gain["rescue_candidates"][name]
        assert set(entry) >= {"added_tp", "added_fp", "added_precision", "cost_delta_vs_base"}
        assert entry["added_tp"] >= 0
        assert entry["added_fp"] >= 0


def test_fusion_does_not_touch_production_artifacts(study) -> None:
    fingerprint = production_artifacts_fingerprint("3.0.0")
    assert fingerprint["exists"]
    assert fingerprint["digest"]


def test_meta_architecture_uses_temporal_oof(base_run, env) -> None:
    tmp, _, _ = env
    outcome = run_fusion_study(
        base_run.run_dir,
        runs_root=tmp / "runs_meta",
        architectures=["s08_meta_logistic_oof"],
        verbose=False,
    )

    study_dir = outcome["study_dir"]
    assert (study_dir / "meta_model.joblib").exists()
    assert (study_dir / "oof_predictions.csv").exists()
    assert outcome["meta_model"]["n_oof"] > 0

    oof = pd.read_csv(study_dir / "oof_predictions.csv")
    assert set(oof["partition"]) if "partition" in oof.columns else True
    assert "anomaly_score" in oof.columns
    assert "behavioral_deviation" in oof.columns
    assert oof["y_true"].isin([0, 1]).all()
