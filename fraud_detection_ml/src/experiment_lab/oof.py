"""
src/experiment_lab/oof.py
=========================
Temporal out-of-fold predictions for calibration and meta-models.

Strategy: **expanding-window contiguous time blocks**. Fold ``k`` trains on
blocks ``0..k-1`` and predicts block ``k``. No row is ever predicted by a model
that saw it, and training timestamps are strictly earlier than prediction
timestamps (block boundaries are chosen on unique timestamps, so ties cannot
span a fold).

This module also provides small, dependency-free calibration helpers (Platt
scaling and isotonic regression) that consume OOF predictions. A meta-model for
risk fusion should be fitted with the same rule: fit on OOF predictions from
early time, confirm on later time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from src.experiment_lab.config import ExperimentConfig
from src.experiment_lab.errors import LabError
from src.experiment_lab.features import FeatureBundle
from src.experiment_lab.training import train_model


@dataclass
class OOFold:
    fold: int
    block: int
    train_idx: np.ndarray
    predict_idx: np.ndarray


def temporal_blocks(timestamps, n_blocks: int) -> np.ndarray:
    """Assign contiguous time blocks aligned with ``timestamps``.

    ``timestamps`` must already be sorted ascending. Boundaries are placed on
    unique timestamp values, so every row of block ``b`` is strictly later than
    every row of block ``b-1``.
    """
    ts = pd.Series(pd.to_datetime(timestamps, utc=True))
    if not ts.is_monotonic_increasing:
        raise LabError("temporal_blocks requiere timestamps ordenados ascendentemente.")
    if n_blocks < 2:
        raise LabError("Se necesitan al menos 2 bloques temporales.")

    values = ts.to_numpy()
    unique = np.unique(values)
    if len(unique) < n_blocks:
        raise LabError(
            f"No hay suficientes timestamps distintos ({len(unique)}) para {n_blocks} bloques."
        )

    positions = np.floor(np.linspace(0, len(unique), n_blocks + 1)[1:-1]).astype(int)
    cuts = unique[positions]
    return np.searchsorted(cuts, values, side="left").astype(int)


def temporal_folds(timestamps, n_blocks: int, min_train_blocks: int = 1) -> List[OOFold]:
    """Expanding-window folds over contiguous time blocks.

    Returns ``n_blocks - min_train_blocks`` folds. Each fold's ``train_idx``
    contains only earlier blocks; ``predict_idx`` is exactly one later block.
    """
    blocks = temporal_blocks(timestamps, n_blocks)
    folds: List[OOFold] = []
    for block in range(min_train_blocks, n_blocks):
        train_idx = np.flatnonzero(blocks < block)
        predict_idx = np.flatnonzero(blocks == block)
        if len(train_idx) == 0 or len(predict_idx) == 0:
            continue
        folds.append(
            OOFold(
                fold=len(folds) + 1,
                block=int(block),
                train_idx=train_idx,
                predict_idx=predict_idx,
            )
        )
    if not folds:
        raise LabError("No se pudo construir ningun fold temporal out-of-fold.")
    return folds


def assert_fold_integrity(df: pd.DataFrame, folds: Sequence[OOFold],
                          timestamp_col: str = "timestamp") -> None:
    """Guarantee that each fold trains strictly before it predicts."""
    ts = pd.to_datetime(df[timestamp_col], utc=True)
    for fold in folds:
        train_ts = ts.iloc[fold.train_idx]
        pred_ts = ts.iloc[fold.predict_idx]
        if train_ts.max() >= pred_ts.min():
            raise LabError(
                f"Fold {fold.fold}: leakage temporal "
                f"({train_ts.max()} >= {pred_ts.min()})."
            )
        if np.intersect1d(fold.train_idx, fold.predict_idx).size:
            raise LabError(f"Fold {fold.fold}: indices de train y prediccion se solapan.")


def generate_oof_predictions(
    df: pd.DataFrame,
    cfg: ExperimentConfig,
    n_folds: int = 5,
    min_train_blocks: int = 1,
    include_signals: bool = False,
) -> pd.DataFrame:
    """Train one model per temporal fold and collect leak-free predictions.

    The OOF pass is restricted to the **training partition** produced by the
    production splitter; validation and test rows are never included in any
    fold. Note: this is intentionally expensive (every fold rebuilds the
    feature pipeline on its own training prefix). It is an opt-in utility for
    calibration/meta-models, never part of an ordinary run.

    With ``include_signals=True`` every fold also returns the two auxiliary
    risk signals used by the fusion study (``anomaly_score`` fitted only on
    that fold's legitimate training rows, and ``behavioral_deviation`` from
    the fold's frozen profiler), so a temporal meta-model can be fitted on
    out-of-fold inputs only.
    """
    if cfg.split.es_mode == "val":
        raise LabError(
            "es_mode='val' no es compatible con OOF: usaria validation para "
            "early stopping y contaminaria la calibracion."
        )

    from src.anomaly.isolation_forest import FraudAnomalyDetector
    from src.experiment_lab.splits import build_lab_split

    split = build_lab_split(df, cfg)
    ts_col = cfg.data.timestamp_col
    target = cfg.data.target_col
    work = split.train.copy()
    work[ts_col] = pd.to_datetime(work[ts_col], utc=True)
    work = work.sort_values(ts_col, kind="mergesort").reset_index(drop=True)

    if len(work) and "test" in split.metadata:
        # Structural check: no test row can reach the OOF pass.
        if len(work) != int(split.metadata["partitions"]["train"]["n"]):
            raise LabError("El frame OOF no coincide con la particion de train.")

    folds = temporal_folds(work[ts_col], n_blocks=n_folds, min_train_blocks=min_train_blocks)
    assert_fold_integrity(work, folds, timestamp_col=ts_col)

    records: List[pd.DataFrame] = []
    for fold in folds:
        fold_train = work.iloc[fold.train_idx].reset_index(drop=True)
        fold_pred = work.iloc[fold.predict_idx].reset_index(drop=True)

        if cfg.split.es_mode == "train_tail" and cfg.split.es_fraction > 0:
            n_tail = int(round(len(fold_train) * cfg.split.es_fraction))
            n_tail = max(1, min(n_tail, len(fold_train) - 2))
            fit_df = fold_train.iloc[:-n_tail].reset_index(drop=True)
            es_df = fold_train.iloc[-n_tail:].reset_index(drop=True)
        else:
            fit_df = fold_train
            es_df = None

        bundle = FeatureBundle(
            feature_list=cfg.feature_list(),
            extras=cfg.features.extras,
            use_scaler=cfg.features.use_scaler,
        )
        X_fit, y_fit = bundle.fit(fit_df, fit_df[target])
        X_es = bundle.transform(es_df) if es_df is not None and len(es_df) else None
        y_es = es_df[target].reset_index(drop=True) if es_df is not None and len(es_df) else None

        X_pred = bundle.transform(fold_pred)
        result = train_model(cfg, X_fit, y_fit, X_es, y_es)
        scores = result.model.predict_proba(X_pred)

        record = pd.DataFrame(
            {
                "transaction_id": fold_pred["transaction_id"].astype(str).to_numpy(),
                "timestamp": fold_pred[ts_col].to_numpy(),
                "y_true": fold_pred[target].astype(int).to_numpy(),
                "oof_score": np.asarray(scores, dtype=float),
                "fold": fold.fold,
                "block": fold.block,
            }
        )

        if include_signals:
            legit_mask = np.asarray(y_fit, dtype=int) == 0
            detector = FraudAnomalyDetector(random_state=int(cfg.seed))
            detector.fit(X_fit.loc[legit_mask].reset_index(drop=True))
            record["anomaly_score"] = detector.score(X_pred)
            aux = bundle.aux_signals(fold_pred)
            record["behavioral_deviation"] = aux["behavioral_deviation"].to_numpy(dtype=float)
            record["is_cold_start"] = aux["is_cold_start"].to_numpy(dtype=int)

        records.append(record)

    oof = pd.concat(records, ignore_index=True).sort_values(
        ["timestamp", "transaction_id"], kind="mergesort"
    ).reset_index(drop=True)
    return oof


def split_oof_by_time(oof: pd.DataFrame, fraction: float = 0.6) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Chronological split of OOF predictions (fit / confirm)."""
    if not (0.0 < fraction < 1.0):
        raise LabError("fraction debe estar en (0, 1).")
    if "timestamp" not in oof.columns:
        raise LabError("El frame OOF debe contener 'timestamp'.")
    ordered = oof.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    n_fit = int(round(len(ordered) * fraction))
    n_fit = max(1, min(n_fit, len(ordered) - 1))
    return ordered.iloc[:n_fit].reset_index(drop=True), ordered.iloc[n_fit:].reset_index(drop=True)


def assemble_meta_features(**signals: Optional[Sequence[float]]) -> pd.DataFrame:
    """Stack aligned risk signals into a meta-model feature frame."""
    columns: Dict[str, np.ndarray] = {}
    length: Optional[int] = None
    for name, values in signals.items():
        if values is None:
            continue
        arr = np.asarray(values, dtype=float).ravel()
        if length is None:
            length = len(arr)
        elif len(arr) != length:
            raise LabError(
                f"Longitudes incompatibles en meta-features: {name}={len(arr)} vs {length}."
            )
        columns[name] = arr
    if not columns:
        raise LabError("No se proporciono ninguna senal para el meta-modelo.")
    return pd.DataFrame(columns)


# ── Calibration helpers (consume OOF predictions) ────────────────────────────
def _logit(scores: np.ndarray) -> np.ndarray:
    clipped = np.clip(np.asarray(scores, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(clipped / (1.0 - clipped)).reshape(-1, 1)


def fit_platt(scores, y_true) -> LogisticRegression:
    """Platt/sigmoid calibration fitted on out-of-fold scores."""
    model = LogisticRegression(solver="lbfgs")
    model.fit(_logit(scores), np.asarray(y_true, dtype=int).ravel())
    return model


def apply_platt(model: LogisticRegression, scores) -> np.ndarray:
    return model.predict_proba(_logit(scores))[:, 1]


def fit_isotonic(scores, y_true) -> IsotonicRegression:
    model = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    model.fit(np.asarray(scores, dtype=float), np.asarray(y_true, dtype=float).ravel())
    return model


def apply_isotonic(model: IsotonicRegression, scores) -> np.ndarray:
    return model.predict(np.asarray(scores, dtype=float))
