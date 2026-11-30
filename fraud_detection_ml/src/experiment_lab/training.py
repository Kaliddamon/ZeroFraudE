"""
src/experiment_lab/training.py
==============================
Thin wrapper around the approved production models.

No training logic is duplicated: the wrapper only maps the experiment config to
the production constructor, injects the experiment seed and decides which frame
is used for early stopping (never the selection partition).

Supported kinds (both already ship with the pipeline, no new dependencies):

    lightgbm : LightGBMFraudModel  (early stopping on train_tail)
    logistic : LogisticFraudModel  (no early stopping; es_mode must be 'none')
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from src.experiment_lab.config import ExperimentConfig
from src.experiment_lab.errors import LabError
from src.models.base_model import BaseFraudModel
from src.models.lgbm_model import LightGBMFraudModel
from src.models.logistic_model import LogisticFraudModel


@dataclass
class TrainResult:
    model: BaseFraudModel
    params: Dict[str, Any]
    n_train: int
    n_early_stopping: int
    best_iteration: Optional[int]
    class_balance: Dict[str, Any] = field(default_factory=dict)


def build_model(cfg: ExperimentConfig) -> BaseFraudModel:
    """Instantiate the production model with experiment params + seed."""
    params = dict(cfg.model.params)
    params.setdefault("random_state", cfg.seed)
    if cfg.model.kind == "logistic":
        return LogisticFraudModel(**params)
    return LightGBMFraudModel(**params)


def train_model(
    cfg: ExperimentConfig,
    X_train: pd.DataFrame,
    y_train,
    X_es: Optional[pd.DataFrame] = None,
    y_es: Optional[pd.Series] = None,
) -> TrainResult:
    """Train the configured model under the experiment seed/ES policy."""
    y_arr = np.asarray(y_train, dtype=int).ravel()
    if y_arr.sum() == 0:
        raise LabError("El conjunto de entrenamiento no contiene fraudes.")

    if cfg.model.kind == "logistic" and cfg.split.es_mode != "none":
        raise LabError(
            "model.kind='logistic' no usa early stopping: configura split.es_mode='none'."
        )

    model = build_model(cfg)

    if cfg.split.es_mode == "none" or cfg.model.kind == "logistic":
        X_es, y_es = None, None
    elif X_es is None or len(X_es) == 0:
        raise LabError(
            "es_mode requiere un conjunto de early stopping, pero no se proporciono ninguno."
        )

    model.fit(X_train, pd.Series(y_arr), X_es, y_es)

    n_neg = int((y_arr == 0).sum())
    n_pos = int(y_arr.sum())
    resolved_params = {
        key: value for key, value in model.__dict__.items() if not key.startswith("_")
    }
    if cfg.model.kind == "lightgbm":
        class_balance: Dict[str, Any] = {
            "n_negative": n_neg,
            "n_positive": n_pos,
            "scale_pos_weight_effective": _effective_spw(model, n_neg, n_pos),
        }
    else:
        class_balance = {
            "n_negative": n_neg,
            "n_positive": n_pos,
            "class_weight": getattr(model, "class_weight", None),
            "imbalance_strategy": "class_weight",
        }

    return TrainResult(
        model=model,
        params=resolved_params,
        n_train=int(len(X_train)),
        n_early_stopping=int(0 if X_es is None else len(X_es)),
        best_iteration=getattr(model, "best_iteration", None),
        class_balance=class_balance,
    )


def _effective_spw(model: LightGBMFraudModel, n_neg: int, n_pos: int) -> float:
    """Resolve the effective scale_pos_weight the same way the model does."""
    if model.scale_pos_weight is not None:
        return float(model.scale_pos_weight)
    if model.scale_pos_weight_mode == "sqrt":
        return float(np.sqrt(n_neg / max(n_pos, 1)))
    if model.scale_pos_weight_mode == "auto":
        return float(n_neg / max(n_pos, 1))
    return 1.0
