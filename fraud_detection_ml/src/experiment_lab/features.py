"""
src/experiment_lab/features.py
==============================
Self-contained, reproducible feature bundle for lab experiments.

The bundle mirrors the production order exactly:

    transaction features -> velocity -> behavioral profiler -> drop timestamp
    -> imputer -> encoder -> (optional) scaler -> select model features

Every transformer is fitted **only** on the fitting partition (``train_fit``).
Validation rows are transformed with frozen components, and velocity for
validation uses training rows as history (the same helpers used by
``train.py``). Behaviour is therefore identical to the production pipeline
while remaining leak-free.

Experimental extras (``behavioral_deviation``, ``is_cold_start``,
``device_seen_in_train``) are appended after the scaler so their semantics are
not altered. They are lab-only features: they are never written to
``artifacts/3.0.0``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
import threading

from src.behavioral.profiler import BehavioralProfiler
from src.inference.velocity_index import VELOCITY_COLUMNS, VelocityIndex
from src.experiment_lab.errors import LabError, NotFittedError
from src.features.temporal_features import add_velocity_features_batch
from src.features.transaction_features import add_transaction_features
from src.preprocessing.encoder import FraudEncoderTransformer
from src.preprocessing.imputer import FraudImputerTransformer
from src.preprocessing.scaler import FraudScalerTransformer
from train import _compute_behavioral_for_val_test, _compute_velocity_with_history

# Production train.py instantiates the encoder with smoothing=10.0.
PRODUCTION_ENCODER_SMOOTHING = 10.0
PRODUCTION_WINDOW_DAYS = 30
HISTORY_COLUMNS = ["user_id", "timestamp", "amount", "merchant_id", "country"]
TIMESTAMP_COL = "timestamp"
_VELOCITY_INDEX_LOCK = threading.Lock()


def _restore_order(df: pd.DataFrame, transaction_ids: Sequence[str]) -> pd.DataFrame:
    """Reindex a frame to the given transaction_id order.

    Production helpers may sort internally. Restoring by transaction_id keeps
    features, labels and predictions aligned even when timestamps tie.
    """
    if len(df) != len(transaction_ids):
        raise LabError(
            f"Perdida de filas en el pipeline de features: {len(df)} vs {len(transaction_ids)}."
        )
    if "transaction_id" not in df.columns:
        raise LabError("El frame de features no contiene transaction_id.")
    if df["transaction_id"].astype(str).tolist() == list(transaction_ids):
        return df.reset_index(drop=True)
    out = df.set_index(df["transaction_id"].astype(str)).loc[list(transaction_ids)]
    return out.reset_index(drop=True)


class FeatureBundle:
    """Fit/transform bundle that reproduces the production feature pipeline."""

    def __init__(
        self,
        feature_list: Sequence[str],
        extras: Sequence[str] = (),
        use_scaler: bool = False,
        smoothing: float = PRODUCTION_ENCODER_SMOOTHING,
        window_days: int = PRODUCTION_WINDOW_DAYS,
    ) -> None:
        self.feature_list = list(feature_list)
        self.extras = list(extras)
        self.use_scaler = bool(use_scaler)
        self.smoothing = float(smoothing)
        self.window_days = int(window_days)

        self.imputer: Optional[FraudImputerTransformer] = None
        self.encoder: Optional[FraudEncoderTransformer] = None
        self.scaler: Optional[FraudScalerTransformer] = None
        self.profiler: Optional[BehavioralProfiler] = None

        self._train_history: Optional[pd.DataFrame] = None
        self._velocity_index: Optional[VelocityIndex] = None
        self._train_ids: List[str] = []
        self._train_device_set: set[str] = set()
        self._fitted = False
        self.fit_metadata: Dict[str, Any] = {}

    # ── Fit ──────────────────────────────────────────────────────────────────
    def fit(self, df: pd.DataFrame, y) -> Tuple[pd.DataFrame, np.ndarray]:
        """Fit on a chronological training frame and return ``(X, y_sorted)``."""
        if TIMESTAMP_COL not in df.columns:
            raise LabError("El DataFrame de entrenamiento no contiene 'timestamp'.")

        work = df.copy()
        work[TIMESTAMP_COL] = pd.to_datetime(work[TIMESTAMP_COL], utc=True)
        order = np.argsort(work[TIMESTAMP_COL].to_numpy(), kind="stable")
        work = work.iloc[order].reset_index(drop=True)
        y_sorted = np.asarray(y, dtype=int).ravel()[order]

        ids = work["transaction_id"].astype(str).tolist()
        self._train_ids = ids
        self._train_history = work[HISTORY_COLUMNS].copy().reset_index(drop=True)

        X = add_transaction_features(work)
        X = _restore_order(X, ids)
        X = add_velocity_features_batch(X)
        X = _restore_order(X, ids)

        self.profiler = BehavioralProfiler()
        X = self.profiler.fit_transform(X, window_days=self.window_days)
        X = _restore_order(X, ids)

        extras = self._compute_train_extras(X)
        X = X.drop(columns=[TIMESTAMP_COL])

        self.imputer = FraudImputerTransformer()
        X = self.imputer.fit_transform(X)

        self.encoder = FraudEncoderTransformer(smoothing=self.smoothing)
        X = self.encoder.fit_transform(X, pd.Series(y_sorted))
        self._train_device_set = set(
            self.encoder._target_encoder._encodings.get("device_id", {}).keys()  # noqa: SLF001
        )

        if self.use_scaler:
            self.scaler = FraudScalerTransformer()
            X = self.scaler.fit_transform(X)

        X = self._attach_extras(X, extras)
        X = self._select(X)

        self._fitted = True
        self.fit_metadata = {
            "n_train": int(len(work)),
            "train_start": pd.Timestamp(work[TIMESTAMP_COL].min()).isoformat(),
            "train_end": pd.Timestamp(work[TIMESTAMP_COL].max()).isoformat(),
            "feature_list": list(self.feature_list),
            "extras": list(self.extras),
            "use_scaler": self.use_scaler,
            "encoder_smoothing": self.smoothing,
            "window_days": self.window_days,
        }
        return X, y_sorted

    def _velocity_features(self, X: pd.DataFrame) -> pd.DataFrame:
        """Velocity con el historial preparado una sola vez por bundle."""
        if self._velocity_index is None:
            with _VELOCITY_INDEX_LOCK:
                if self._velocity_index is None:
                    self._velocity_index = VelocityIndex(self._train_history)
        vel = self._velocity_index.compute(X)
        out = X.copy()
        for col in VELOCITY_COLUMNS:
            out[col] = vel[col].to_numpy()
        return out

    # ── Transform ────────────────────────────────────────────────────────────
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform a partition with frozen components (never refits)."""
        if not self._fitted:
            raise NotFittedError("FeatureBundle.transform llamado antes de fit().")
        if TIMESTAMP_COL not in df.columns:
            raise LabError("El DataFrame a transformar no contiene 'timestamp'.")

        work = df.copy()
        work[TIMESTAMP_COL] = pd.to_datetime(work[TIMESTAMP_COL], utc=True)
        ids = work["transaction_id"].astype(str).tolist()

        X = add_transaction_features(work)
        X = _restore_order(X, ids)
        X = self._velocity_features(X)
        X = _restore_order(X, ids)
        X = _compute_behavioral_for_val_test(self.profiler, X)
        X = _restore_order(X, ids)

        extras = self._compute_transform_extras(X)
        X = X.drop(columns=[TIMESTAMP_COL])
        X = self.imputer.transform(X)
        X = self.encoder.transform(X)
        if self.use_scaler:
            X = self.scaler.transform(X)

        X = self._attach_extras(X, extras)
        X = self._select(X)
        if len(X) != len(work):
            raise LabError("El transform de features cambio el numero de filas.")
        return X

    # ── Extras ───────────────────────────────────────────────────────────────
    def _compute_train_extras(self, X: pd.DataFrame) -> pd.DataFrame:
        """Leak-free extras for the fitting partition (past-only semantics)."""
        n = len(X)
        out = pd.DataFrame(index=range(n))

        if "behavioral_deviation" in self.extras:
            out["behavioral_deviation"] = X["behavioral_deviation"].to_numpy(dtype=float)

        if "is_cold_start" in self.extras:
            values = np.zeros(n, dtype=int)
            prior_legit: Dict[str, int] = {}
            is_fraud = X["is_fraud"].to_numpy(dtype=int) if "is_fraud" in X.columns else np.zeros(n, dtype=int)
            for i, uid in enumerate(X["user_id"].astype(str).tolist()):
                count = prior_legit.get(uid, 0)
                values[i] = 1 if count < BehavioralProfiler.COLD_START_MIN_TX else 0
                if is_fraud[i] == 0:
                    prior_legit[uid] = count + 1
            out["is_cold_start"] = values

        if "device_seen_in_train" in self.extras:
            values = np.zeros(n, dtype=int)
            seen: set[str] = set()
            for i, device in enumerate(X["device_id"].astype(str).tolist()):
                values[i] = 1 if device in seen else 0
                seen.add(device)
            out["device_seen_in_train"] = values

        return out

    def _compute_transform_extras(self, X: pd.DataFrame) -> pd.DataFrame:
        """Extras for unseen partitions using the frozen training state."""
        n = len(X)
        out = pd.DataFrame(index=range(n))

        if "behavioral_deviation" in self.extras:
            out["behavioral_deviation"] = X["behavioral_deviation"].to_numpy(dtype=float)

        if "is_cold_start" in self.extras:
            out["is_cold_start"] = self._cold_start_flags(X["user_id"].astype(str).tolist())

        if "device_seen_in_train" in self.extras:
            values = np.zeros(n, dtype=int)
            for i, device in enumerate(X["device_id"].astype(str).tolist()):
                values[i] = 1 if device in self._train_device_set else 0
            out["device_seen_in_train"] = values

        return out

    def _attach_extras(self, X: pd.DataFrame, extras: pd.DataFrame) -> pd.DataFrame:
        X = X.reset_index(drop=True)
        for col in self.extras:
            if col not in extras.columns:
                raise LabError(f"Feature extra no construida: {col}")
            X[col] = extras[col].to_numpy()
        return X

    # ── Auxiliary risk signals ───────────────────────────────────────────────
    def _cold_start_flags(self, user_ids: Sequence[str]) -> np.ndarray:
        """Cold-start flag for unseen rows using the frozen profiler."""
        values = np.zeros(len(user_ids), dtype=int)
        for i, uid in enumerate(user_ids):
            profile = self.profiler._profiles.get(uid)  # noqa: SLF001
            if profile is None or profile.tx_count < BehavioralProfiler.COLD_START_MIN_TX:
                values[i] = 1
        return values

    def aux_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Behavioural deviation and cold-start flag for a partition.

        These are the two non-supervised risk signals used by the fusion study.
        They are computed with the **frozen** transformers/history (no refit),
        so evaluating them on validation cannot leak validation information.

        Returns a frame aligned with ``df`` (same row order) containing
        ``transaction_id``, ``behavioral_deviation`` and ``is_cold_start``.
        """
        if not self._fitted:
            raise NotFittedError("FeatureBundle.aux_signals llamado antes de fit().")
        if TIMESTAMP_COL not in df.columns:
            raise LabError("El DataFrame no contiene 'timestamp'.")

        work = df.copy()
        work[TIMESTAMP_COL] = pd.to_datetime(work[TIMESTAMP_COL], utc=True)
        ids = work["transaction_id"].astype(str).tolist()

        X = add_transaction_features(work)
        X = _restore_order(X, ids)
        X = self._velocity_features(X)
        X = _restore_order(X, ids)
        X = _compute_behavioral_for_val_test(self.profiler, X)
        X = _restore_order(X, ids)

        n = len(X)
        out = pd.DataFrame({"transaction_id": ids})
        if "behavioral_deviation" in X.columns:
            out["behavioral_deviation"] = X["behavioral_deviation"].to_numpy(dtype=float)
        else:
            out["behavioral_deviation"] = np.zeros(n, dtype=float)
        out["is_cold_start"] = self._cold_start_flags(X["user_id"].astype(str).tolist())
        return out

    # ── Selection / persistence ──────────────────────────────────────────────
    def _select(self, X: pd.DataFrame) -> pd.DataFrame:
        missing = [c for c in self.feature_list if c not in X.columns]
        if missing:
            raise LabError(f"Features no disponibles tras el pipeline: {missing}")
        return X[self.feature_list].reset_index(drop=True)

    def save(self, run_dir: str | Path) -> None:
        if not self._fitted:
            raise NotFittedError("No se puede guardar un FeatureBundle sin fit().")
        run_dir = Path(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)

        joblib.dump(self.imputer, run_dir / "imputer.joblib", compress=3)
        joblib.dump(self.encoder, run_dir / "encoder.joblib", compress=3)
        self.profiler.save(run_dir / "behavior_profiles.pkl")
        if self.scaler is not None:
            joblib.dump(self.scaler, run_dir / "scaler.joblib", compress=3)
        self._train_history.to_csv(run_dir / "train_velocity_history.csv", index=False)

        config = {
            **self.fit_metadata,
            "feature_list": list(self.feature_list),
            "extras": list(self.extras),
            "use_scaler": self.use_scaler,
            "encoder_smoothing": self.smoothing,
            "window_days": self.window_days,
            "train_devices": len(self._train_device_set),
            "history_file": "train_velocity_history.csv",
            "history_columns": HISTORY_COLUMNS,
            "transformers": {
                "imputer": "imputer.joblib",
                "encoder": "encoder.joblib",
                "profiler": "behavior_profiles.pkl",
                "scaler": "scaler.joblib" if self.scaler is not None else None,
            },
        }
        with open(run_dir / "feature_config.json", "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, default=str)

    @classmethod
    def load(cls, run_dir: str | Path) -> "FeatureBundle":
        """Load a saved bundle (transformers + feature metadata + history)."""
        run_dir = Path(run_dir)
        with open(run_dir / "feature_config.json", "r", encoding="utf-8") as f:
            meta = json.load(f)

        bundle = cls(
            feature_list=meta["feature_list"],
            extras=meta.get("extras", []),
            use_scaler=bool(meta.get("use_scaler", False)),
            smoothing=float(meta.get("encoder_smoothing", PRODUCTION_ENCODER_SMOOTHING)),
            window_days=int(meta.get("window_days", PRODUCTION_WINDOW_DAYS)),
        )
        bundle.imputer = joblib.load(run_dir / "imputer.joblib")
        bundle.encoder = joblib.load(run_dir / "encoder.joblib")
        bundle.profiler = BehavioralProfiler.load(run_dir / "behavior_profiles.pkl")
        if bundle.use_scaler:
            bundle.scaler = joblib.load(run_dir / "scaler.joblib")
        bundle._train_history = pd.read_csv(  # noqa: SLF001
            run_dir / meta.get("history_file", "train_velocity_history.csv")
        )
        bundle._train_history[TIMESTAMP_COL] = pd.to_datetime(  # noqa: SLF001
            bundle._train_history[TIMESTAMP_COL], utc=True
        )
        bundle._train_device_set = set(  # noqa: SLF001
            bundle.encoder._target_encoder._encodings.get("device_id", {}).keys()  # noqa: SLF001
        )
        bundle._train_ids = []  # noqa: SLF001
        bundle._fitted = True  # noqa: SLF001
        bundle.fit_metadata = meta  # noqa: SLF001
        return bundle
