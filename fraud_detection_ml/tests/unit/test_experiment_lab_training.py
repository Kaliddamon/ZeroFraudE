"""Unit tests: model dispatch between LightGBM and logistic regression."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab.errors import LabError
from src.experiment_lab.training import build_model, train_model
from src.models.lgbm_model import LightGBMFraudModel
from src.models.logistic_model import LogisticFraudModel
from tests.lab_utils import make_config, make_synthetic_csv


def _numeric_frame(n_rows: int = 200, seed: int = 3) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    y = (rng.random(n_rows) < 0.2).astype(int)
    X = pd.DataFrame(
        {
            "amount_log": rng.normal(size=n_rows),
            "hour_sin": rng.normal(size=n_rows),
            "amount_ratio_to_avg": np.where(y == 1, rng.normal(2.0, 0.5, n_rows), rng.normal(0.0, 0.5, n_rows)),
        }
    )
    return X, y


def test_build_model_dispatch(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)

    lgbm_cfg = make_config(csv)
    assert isinstance(build_model(lgbm_cfg), LightGBMFraudModel)

    logistic_cfg = make_config(
        csv,
        replace={
            "model": {
                "kind": "logistic",
                "params": {"class_weight": "balanced", "max_iter": 200, "solver": "lbfgs"},
            }
        },
        split={"es_mode": "none", "es_fraction": 0.0},
    )
    assert isinstance(build_model(logistic_cfg), LogisticFraudModel)


def test_logistic_training_requires_es_mode_none(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)
    cfg = make_config(
        csv,
        replace={
            "model": {
                "kind": "logistic",
                "params": {"class_weight": "balanced", "max_iter": 200, "solver": "lbfgs"},
            }
        },
        split={"es_mode": "train_tail", "es_fraction": 0.15},
    )
    X, y = _numeric_frame()

    with pytest.raises(LabError):
        train_model(cfg, X, y, X, y)


def test_logistic_training_runs_without_early_stopping(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)
    cfg = make_config(
        csv,
        replace={
            "model": {
                "kind": "logistic",
                "params": {"class_weight": "balanced", "max_iter": 300, "solver": "lbfgs"},
            }
        },
        split={"es_mode": "none", "es_fraction": 0.0},
    )
    X, y = _numeric_frame()

    result = train_model(cfg, X, y)

    assert isinstance(result.model, LogisticFraudModel)
    assert result.n_early_stopping == 0
    assert result.best_iteration is None
    assert result.class_balance["imbalance_strategy"] == "class_weight"
    assert result.class_balance["n_positive"] == int(y.sum())

    scores = result.model.predict_proba(X)
    assert len(scores) == len(y)
    assert ((scores >= 0.0) & (scores <= 1.0)).all()


def test_lightgbm_training_reports_effective_scale_pos_weight(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=120)
    cfg = make_config(csv)
    X, y = _numeric_frame()

    result = train_model(cfg, X, y, X, y)

    assert isinstance(result.model, LightGBMFraudModel)
    expected = float(np.sqrt(result.class_balance["n_negative"] / result.class_balance["n_positive"]))
    assert result.class_balance["scale_pos_weight_effective"] == pytest.approx(expected)
    assert result.n_early_stopping == len(y)
