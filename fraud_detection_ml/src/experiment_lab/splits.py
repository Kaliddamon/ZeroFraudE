"""
src/experiment_lab/splits.py
============================
Temporal partitioning for lab experiments.

The production splitter (``temporal_train_val_test_split``) is reused as the
single source of truth for the train/validation/test cutoffs. On top of it the
lab builds the partitions required by the experimental design:

    train ──┬─ train_fit   (model + transformers)
            └─ train_tail  (early stopping only, last es_fraction)

    val   ──┬─ val_select  (hyperparameters, calibration, thresholds)
            └─ val_confirm (single confirmation pass)

    test  ── sealed: only aggregate metadata is materialised here.

The test frame itself is never returned by this module, so ordinary
experiments cannot accidentally compute features or predictions on it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from src.evaluation.temporal_split import temporal_train_val_test_split
from src.experiment_lab.config import ExperimentConfig
from src.experiment_lab.errors import LabError


@dataclass
class LabSplit:
    """Materialised temporal partitions (test stays sealed)."""

    train: pd.DataFrame
    train_fit: pd.DataFrame
    train_tail: pd.DataFrame
    val: pd.DataFrame
    val_select: pd.DataFrame
    val_confirm: pd.DataFrame
    target_col: str
    timestamp_col: str
    metadata: Dict[str, object] = field(default_factory=dict)

    def y(self, partition: pd.DataFrame) -> pd.Series:
        return partition[self.target_col].reset_index(drop=True)

    @property
    def early_stopping_data(self) -> Optional[Tuple[pd.DataFrame, pd.Series]]:
        """Frame used for LightGBM early stopping, if any."""
        if self.train_tail is not None and len(self.train_tail) > 0:
            return self.train_tail, self.y(self.train_tail)
        return None


def _rebuild(part: pd.DataFrame, y: pd.Series, target_col: str) -> pd.DataFrame:
    out = part.copy().reset_index(drop=True)
    out[target_col] = y.reset_index(drop=True).to_numpy()
    return out


def _fraud_rate(df: pd.DataFrame, target_col: str) -> float:
    return float(df[target_col].mean()) if len(df) else 0.0


def _time_range(df: pd.DataFrame, ts_col: str) -> Dict[str, Optional[str]]:
    if len(df) == 0:
        return {"start": None, "end": None}
    return {
        "start": pd.Timestamp(df[ts_col].min()).isoformat(),
        "end": pd.Timestamp(df[ts_col].max()).isoformat(),
    }


def _ids_digest(ids: pd.Series) -> str:
    payload = "\n".join(sorted(ids.astype(str).tolist())).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_lab_split(df: pd.DataFrame, cfg: ExperimentConfig) -> LabSplit:
    """Build lab partitions from a raw transaction frame.

    ``df`` must contain ``transaction_id``, the configured target and timestamp
    columns, plus the raw feature columns used by the production pipeline.
    """
    target_col = cfg.data.target_col
    ts_col = cfg.data.timestamp_col

    required = {"transaction_id", target_col, ts_col, "user_id", "amount",
                "country", "device_id", "merchant_id"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise LabError(f"Faltan columnas obligatorias en el dataset: {missing}")

    work = df.copy()
    work[ts_col] = pd.to_datetime(work[ts_col], utc=True)
    work = work.drop_duplicates(subset=["transaction_id"])
    work = work[work["amount"] > 0]
    # Stable chronological order: the only admissible ordering for this lab.
    work = work.sort_values(ts_col, kind="mergesort").reset_index(drop=True)

    if cfg.data.max_rows is not None:
        work = work.head(int(cfg.data.max_rows)).reset_index(drop=True)

    if len(work) < 50:
        raise LabError(f"Dataset demasiado pequeno para experimentar: {len(work)} filas.")

    feature_cols = [c for c in work.columns if c != target_col]
    split = temporal_train_val_test_split(
        work,
        target_col=target_col,
        train_end_date=cfg.data.train_end_date,
        val_end_date=cfg.data.val_end_date,
        timestamp_col=ts_col,
        feature_cols=feature_cols,
    )

    # Rebuild frames so that transaction_id (and every raw column) is retained.
    train = _rebuild(split.X_train, split.y_train, target_col)
    val = _rebuild(split.X_val, split.y_val, target_col)
    test = _rebuild(split.X_test, split.y_test, target_col)

    if len(train) < 30 or len(val) < 4:
        raise LabError(
            f"Particiones insuficientes (train={len(train)}, val={len(val)}). "
            "Revisa los cortes temporales o data.max_rows."
        )

    # ── Early stopping split (chronological tail of train) ───────────────────
    if cfg.split.es_mode == "train_tail" and cfg.split.es_fraction > 0:
        n_tail = int(round(len(train) * cfg.split.es_fraction))
        n_tail = max(1, min(n_tail, len(train) - 2))
        train_fit = train.iloc[:-n_tail].reset_index(drop=True)
        train_tail = train.iloc[-n_tail:].reset_index(drop=True)
    else:
        train_fit = train.reset_index(drop=True)
        train_tail = train.iloc[0:0].reset_index(drop=True)

    # ── Validation split (selection vs confirmation) ─────────────────────────
    n_select = int(round(len(val) * cfg.split.val_select_fraction))
    n_select = max(1, min(n_select, len(val) - 1))
    val_select = val.iloc[:n_select].reset_index(drop=True)
    val_confirm = val.iloc[n_select:].reset_index(drop=True)

    metadata: Dict[str, object] = {
        "n_rows_used": int(len(work)),
        "cutoff_source": {
            "train_end_date": cfg.data.train_end_date,
            "val_end_date": cfg.data.val_end_date,
            "default_quantiles": cfg.data.train_end_date is None and cfg.data.val_end_date is None,
        },
        "partitions": {
            "train": {
                "n": int(len(train)),
                "fraud_rate": _fraud_rate(train, target_col),
                **_time_range(train, ts_col),
            },
            "train_fit": {
                "n": int(len(train_fit)),
                "fraud_rate": _fraud_rate(train_fit, target_col),
                **_time_range(train_fit, ts_col),
            },
            "train_tail": {
                "n": int(len(train_tail)),
                "fraud_rate": _fraud_rate(train_tail, target_col),
                **_time_range(train_tail, ts_col),
            },
            "val": {
                "n": int(len(val)),
                "fraud_rate": _fraud_rate(val, target_col),
                **_time_range(val, ts_col),
            },
            "val_select": {
                "n": int(len(val_select)),
                "fraud_rate": _fraud_rate(val_select, target_col),
                **_time_range(val_select, ts_col),
            },
            "val_confirm": {
                "n": int(len(val_confirm)),
                "fraud_rate": _fraud_rate(val_confirm, target_col),
                **_time_range(val_confirm, ts_col),
            },
        },
        "test": {
            "status": "sealed",
            "n": int(len(test)),
            "n_fraud": int(test[target_col].sum()),
            "fraud_rate": _fraud_rate(test, target_col),
            **_time_range(test, ts_col),
            "transaction_ids_sha256": _ids_digest(test["transaction_id"]),
        },
    }

    lab_split = LabSplit(
        train=train,
        train_fit=train_fit,
        train_tail=train_tail,
        val=val,
        val_select=val_select,
        val_confirm=val_confirm,
        target_col=target_col,
        timestamp_col=ts_col,
        metadata=metadata,
    )
    assert_temporal_integrity(lab_split)
    return lab_split


def assert_temporal_integrity(split: LabSplit) -> None:
    """Hard assertions against temporal leakage between partitions."""
    ts = split.timestamp_col

    def _non_decreasing(df: pd.DataFrame, name: str) -> None:
        if len(df) > 1 and not df[ts].is_monotonic_increasing:
            raise LabError(f"La particion '{name}' no esta ordenada cronologicamente.")

    for name, part in (
        ("train", split.train),
        ("train_fit", split.train_fit),
        ("train_tail", split.train_tail),
        ("val", split.val),
        ("val_select", split.val_select),
        ("val_confirm", split.val_confirm),
    ):
        _non_decreasing(part, name)

    def _before(left: pd.DataFrame, right: pd.DataFrame, lname: str, rname: str) -> None:
        if len(left) and len(right):
            if left[ts].max() > right[ts].min():
                raise LabError(
                    f"Leakage temporal: {lname} termina en {left[ts].max()} "
                    f"pero {rname} empieza en {right[ts].min()}."
                )

    _before(split.train_fit, split.train_tail, "train_fit", "train_tail")
    _before(split.train, split.val, "train", "val")
    _before(split.val_select, split.val_confirm, "val_select", "val_confirm")

    train_ids = set(split.train["transaction_id"].astype(str))
    val_ids = set(split.val["transaction_id"].astype(str))
    if train_ids & val_ids:
        raise LabError("Leakage: hay transaction_id compartidos entre train y val.")

    expected = int(split.metadata["n_rows_used"])
    observed = len(split.train) + len(split.val) + int(split.metadata["test"]["n"])
    if observed != expected:
        raise LabError(
            f"Las particiones no cubren el dataset: {observed} filas vs {expected}."
        )


def materialise_test(df: pd.DataFrame, cfg: ExperimentConfig, split: LabSplit) -> pd.DataFrame:
    """Rebuild the sealed test frame on demand (authorised runs only).

    The cutoffs come from the production splitter, so this function does not
    duplicate temporal logic. ``split`` is used only to verify that the
    reconstructed test size matches the sealed metadata.
    """
    target_col = cfg.data.target_col
    ts_col = cfg.data.timestamp_col

    work = df.copy()
    work[ts_col] = pd.to_datetime(work[ts_col], utc=True)
    work = work.drop_duplicates(subset=["transaction_id"])
    work = work[work["amount"] > 0]
    work = work.sort_values(ts_col, kind="mergesort").reset_index(drop=True)
    if cfg.data.max_rows is not None:
        work = work.head(int(cfg.data.max_rows)).reset_index(drop=True)

    production_split = temporal_train_val_test_split(
        work,
        target_col=target_col,
        train_end_date=cfg.data.train_end_date,
        val_end_date=cfg.data.val_end_date,
        timestamp_col=ts_col,
        feature_cols=[c for c in work.columns if c != target_col],
    )
    test = production_split.X_test.copy().reset_index(drop=True)
    test[target_col] = production_split.y_test.to_numpy()

    expected = int(split.metadata["test"]["n"])
    if len(test) != expected:
        raise LabError(
            f"Reconstruccion del test inconsistente: {len(test)} vs {expected}."
        )
    return test
