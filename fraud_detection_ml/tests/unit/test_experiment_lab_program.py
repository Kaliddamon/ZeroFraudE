"""Unit tests: curated experiment matrix and model-kind validation."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab import program
from src.experiment_lab.config import ConfigError
from src.experiment_lab.errors import LabError
from tests.lab_utils import make_config, make_synthetic_csv


EXPECTED_GROUPS = {
    "reference": 1,
    "lgbm_optimized": 3,
    "imbalance": 2,
    "models": 1,
    "features": 5,
    "ablations": 3,
    "confirmation": 3,
}


def test_matrix_has_expected_experiments_and_unique_ids() -> None:
    ids = [spec.experiment_id for spec in program.EXPERIMENTS]
    assert len(ids) == 18
    assert len(ids) == len(set(ids))

    counts: dict[str, int] = {}
    for spec in program.EXPERIMENTS:
        counts[spec.group] = counts.get(spec.group, 0) + 1
    assert counts == EXPECTED_GROUPS


def test_every_experiment_answers_one_question_and_changes_something() -> None:
    for spec in program.EXPERIMENTS:
        assert spec.question.strip(), spec.experiment_id
        # e01 is the untouched mirror; every other experiment must change a
        # design dimension (patch or replacement).
        if spec.experiment_id != "e01_lgbm_production_reference":
            assert spec.patch or spec.replace, spec.experiment_id


def test_phases_cover_the_whole_matrix() -> None:
    all_ids = {spec.experiment_id for spec in program.select_specs("all")}
    assert len(all_ids) == 18
    for phase in (
        "reference",
        "lgbm_optimized",
        "imbalance",
        "models",
        "features",
        "ablations",
        "confirmation",
    ):
        subset = {spec.experiment_id for spec in program.select_specs(phase)}
        assert subset and subset <= all_ids


def test_unknown_phase_and_experiment_raise() -> None:
    with pytest.raises(LabError):
        program.select_specs("nope")
    with pytest.raises(LabError):
        program.select_spec("e99_unknown")


def test_reference_config_mirrors_baseline_model() -> None:
    cfg = program.build_spec_config(program.select_spec("e01_lgbm_production_reference"))

    assert cfg.name == "e01_lgbm_production_reference"
    assert cfg.model.kind == "lightgbm"
    assert cfg.split.es_mode == "train_tail"
    assert len(cfg.feature_list()) == 25
    assert cfg.features.extras == []


def test_logistic_experiment_switches_kind_and_disables_early_stopping() -> None:
    cfg = program.build_spec_config(program.select_spec("e07_logistic_baseline"))

    assert cfg.model.kind == "logistic"
    assert cfg.split.es_mode == "none"
    assert cfg.features.use_scaler is True
    assert "n_estimators" not in cfg.model.params


def test_feature_experiments_declare_their_extras() -> None:
    e08 = program.build_spec_config(program.select_spec("e08_feat_behavioral_deviation"))
    e10 = program.build_spec_config(program.select_spec("e10_feat_behavioral_cold"))
    e12 = program.build_spec_config(program.select_spec("e12_feat_hygiene_plus_signals"))

    assert e08.features.extras == ["behavioral_deviation"]
    assert e10.features.extras == ["behavioral_deviation", "is_cold_start"]
    assert e12.features.extras == ["behavioral_deviation", "is_cold_start"]
    assert set(program.DEAD_AT_SERVE_VELOCITY) <= set(e12.features.exclude)


def test_ablation_experiments_remove_exactly_one_family() -> None:
    e13 = program.build_spec_config(program.select_spec("e13_abl_drop_dead_velocity"))
    e14 = program.build_spec_config(program.select_spec("e14_abl_drop_redundant_24h"))
    e15 = program.build_spec_config(program.select_spec("e15_abl_drop_target_encoding"))

    assert e13.features.exclude == program.DEAD_AT_SERVE_VELOCITY
    assert e14.features.exclude == program.REDUNDANT_24H
    assert e15.features.exclude == program.TARGET_ENCODINGS
    assert not e13.features.extras


def test_build_spec_config_does_not_mutate_the_base_dict() -> None:
    import copy

    from src.experiment_lab.config import load_config

    base = load_config(program.base_config_path()).to_dict()
    snapshot = copy.deepcopy(base)

    program.build_spec_config(
        program.select_spec("e12_feat_hygiene_plus_signals"), base_raw=base
    )

    assert base == snapshot


def test_write_matrix_roundtrip(tmp_path) -> None:
    path = program.write_matrix(tmp_path / "matrix.json")
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert len(payload["experiments"]) == 18
    assert payload["experiments"][0]["experiment_id"] == "e01_lgbm_production_reference"


def test_logistic_kind_rejects_lightgbm_hyperparameters(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)

    with pytest.raises(ConfigError):
        make_config(csv, model={"kind": "logistic"})


def test_logistic_kind_accepts_its_own_parameters(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)
    cfg = make_config(
        csv,
        replace={
            "model": {
                "kind": "logistic",
                "params": {"class_weight": "balanced", "max_iter": 500, "solver": "lbfgs"},
            }
        },
        split={"es_mode": "none", "es_fraction": 0.0},
    )

    assert cfg.model.kind == "logistic"
    assert cfg.model.params["solver"] == "lbfgs"


# ── Statistical support ─────────────────────────────────────────────────────
def test_pr_auc_significance_detects_a_better_model() -> None:
    rng = np.random.default_rng(0)
    y = (rng.random(400) < 0.25).astype(int)
    s_a = np.clip(rng.random(400), 0, 1)
    s_b = np.clip(y * 0.6 + rng.random(400) * 0.4, 0, 1)

    result = program.pr_auc_significance(y, s_a, s_b, n_boot=60, seed=1)

    assert result["delta_pr_auc"] > 0
    assert result["ci_low"] > 0
    assert result["p_improvement"] == pytest.approx(1.0)


def test_pr_auc_significance_is_zero_for_identical_models() -> None:
    rng = np.random.default_rng(3)
    y = (rng.random(200) < 0.2).astype(int)
    scores = rng.random(200)

    result = program.pr_auc_significance(y, scores, scores, n_boot=40, seed=2)

    assert result["delta_pr_auc"] == pytest.approx(0.0)
    assert result["ci_low"] == pytest.approx(0.0)
    assert result["ci_high"] == pytest.approx(0.0)


def test_operating_range_table_reads_the_confirmation_curve(tmp_path) -> None:
    import json

    run_dir = tmp_path / "runs" / "e01_test__abcd1234"
    run_dir.mkdir(parents=True)
    (run_dir / "run.json").write_text(json.dumps({"name": "e01_test"}), encoding="utf-8")
    pd.DataFrame(
        {
            "threshold": [0.1, 0.2, 0.3],
            "tp": [10, 8, 4],
            "fp": [50, 10, 2],
            "fn": [0, 2, 6],
            "tn": [140, 180, 188],
            "precision": [0.1667, 0.4444, 0.6667],
            "recall": [1.0, 0.8, 0.4],
            "fpr": [0.2632, 0.0526, 0.0105],
            "alerts": [60, 18, 6],
            "cost": [250.0, 350.0, 910.0],
        }
    ).to_csv(run_dir / "threshold_analysis_confirm.csv", index=False)

    frame = program.operating_range_table(runs_root=tmp_path / "runs", recall_targets=[0.80])

    assert len(frame) == 1
    row = frame.iloc[0]
    assert row["name"] == "e01_test"
    assert row["feasible"]
    assert row["precision"] == pytest.approx(0.4444)
    assert row["recall"] == pytest.approx(0.8)
