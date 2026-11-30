"""Ruta aislada de laboratorio para servir el candidato ``s08@e18``.

Este modulo NO sustituye a ``FraudDetectionService`` y NO se registra en
``app.py``. Solo puede cargarse explicitamente con un directorio de artefactos
versionado. La politica productiva y el calibrador Platt permanecen inactivos.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

import joblib
import numpy as np
import pandas as pd

from src.anomaly.isolation_forest import FraudAnomalyDetector
from src.experiment_lab.features import FeatureBundle
from src.models.lgbm_model import LightGBMFraudModel

LAB_ARTIFACT_VERSION = "s08_e18_lab/0.1.0"
BASE_FEATURES = (
    "amount_log",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "is_weekend",
    "is_night",
    "user_avg_amount_30d",
    "user_std_amount_30d",
    "amount_z_score",
    "amount_ratio_to_avg",
    "is_new_device",
    "is_new_country",
    "is_new_merchant",
    "user_tx_count_30d",
    "days_since_last_tx",
    "tx_count_24h",
    "unique_merchants_24h",
    "unique_countries_24h",
    "is_cold_start",
)
META_INPUTS = (
    "logit(fraud_probability)",
    "anomaly_score",
    "behavioral_deviation",
    "is_cold_start",
)
REQUIRED_FILES = (
    "manifest.json",
    "feature_config.json",
    "fraud_model.joblib",
    "anomaly_model.joblib",
    "behavior_profiles.pkl",
    "encoder.joblib",
    "imputer.joblib",
    "train_velocity_history.csv",
    "meta_model.joblib",
    "meta_model.json",
    "platt_s08_e18.joblib",
    "policy.json",
)


class LabS08ContractError(RuntimeError):
    """Contrato de artefactos o de entradas incumplido."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class LabS08Runtime:
    """Carga y puntúa ``s08@e18`` sin activar politica productiva."""

    def __init__(self) -> None:
        self._bundle: Optional[FeatureBundle] = None
        self._fraud_model: Optional[LightGBMFraudModel] = None
        self._anomaly_detector: Optional[FraudAnomalyDetector] = None
        self._meta_model: Any = None
        self._manifest: Dict[str, Any] = {}
        self._policy: Dict[str, Any] = {}
        self._artifacts_dir: Optional[Path] = None
        self._ready = False

    @classmethod
    def load(
        cls,
        artifacts_dir: str | Path,
        expected_artifact_version: str = LAB_ARTIFACT_VERSION,
    ) -> "LabS08Runtime":
        base = Path(artifacts_dir).resolve()
        if not base.is_dir():
            raise LabS08ContractError(f"Directorio de artefactos ausente: {base}")

        missing = [name for name in REQUIRED_FILES if not (base / name).is_file()]
        if missing:
            raise LabS08ContractError(f"Artefactos ausentes: {missing}")

        runtime = cls()
        runtime._artifacts_dir = base
        manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("artifact_version") != expected_artifact_version:
            raise LabS08ContractError(
                "Version de artefactos inesperada: "
                f"{manifest.get('artifact_version')!r} != {expected_artifact_version!r}"
            )
        if manifest.get("production_policy_active") is not False:
            raise LabS08ContractError("La politica productiva no esta desactivada en el manifiesto.")
        calibrator = manifest.get("calibrator") or {}
        if calibrator.get("enabled") is not False:
            raise LabS08ContractError("El calibrador Platt debe permanecer desactivado.")

        file_hashes = manifest.get("files") or {}
        for name in REQUIRED_FILES:
            if name == "manifest.json":
                continue
            expected = file_hashes.get(name)
            if not expected:
                raise LabS08ContractError(f"Hash ausente en manifiesto: {name}")
            actual = _sha256(base / name)
            if actual != expected:
                raise LabS08ContractError(
                    f"Hash de artefacto distinto para {name}: {actual} != {expected}"
                )

        feature_config = json.loads((base / "feature_config.json").read_text(encoding="utf-8"))
        declared_features = list(manifest.get("contract", {}).get("base_features") or [])
        if len(declared_features) != 19 or tuple(declared_features) != BASE_FEATURES:
            raise LabS08ContractError("Contrato de 19 features base invalido o desordenado.")
        if list(feature_config.get("feature_list") or []) != declared_features:
            raise LabS08ContractError("feature_config.json no coincide con el contrato de 19 features.")

        meta_inputs = list(manifest.get("contract", {}).get("meta_inputs") or [])
        if tuple(meta_inputs) != META_INPUTS:
            raise LabS08ContractError("Orden de entradas del meta-modelo invalido.")
        meta_doc = json.loads((base / "meta_model.json").read_text(encoding="utf-8"))
        if list(meta_doc.get("features") or []) != list(META_INPUTS):
            raise LabS08ContractError("meta_model.json no coincide con el orden de entradas.")
        runtime._policy = json.loads((base / "policy.json").read_text(encoding="utf-8"))
        if runtime._policy.get("runtime_active") is not False:
            raise LabS08ContractError("policy.json no declara la ruta como inactiva en produccion.")

        runtime._manifest = manifest
        runtime._bundle = FeatureBundle.load(base)
        runtime._fraud_model = LightGBMFraudModel.load(base / "fraud_model.joblib")
        runtime._anomaly_detector = FraudAnomalyDetector.load(base / "anomaly_model.joblib")
        runtime._meta_model = joblib.load(base / "meta_model.joblib")
        if getattr(runtime._meta_model, "n_features_in_", None) != len(META_INPUTS):
            raise LabS08ContractError("El meta-modelo no espera 4 entradas ordenadas.")
        runtime._ready = True
        return runtime

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def manifest(self) -> Dict[str, Any]:
        return self._manifest

    def _raw_frame(self, transaction: Any) -> pd.DataFrame:
        data = transaction.model_dump() if hasattr(transaction, "model_dump") else dict(transaction)
        required = ("transaction_id", "user_id", "amount", "timestamp", "country", "device_id", "merchant_id")
        absent = [name for name in required if name not in data]
        if absent:
            raise LabS08ContractError(f"Campos de transaccion ausentes: {absent}")
        return pd.DataFrame([{
            "transaction_id": str(data["transaction_id"]),
            "user_id": str(data["user_id"]),
            "amount": float(data["amount"]),
            "timestamp": pd.to_datetime(data["timestamp"], utc=True),
            "country": str(data["country"]),
            "device_id": str(data["device_id"]),
            "merchant_id": str(data["merchant_id"]),
        }])

    def build_base_features(self, transaction: Any) -> pd.DataFrame:
        """Matriz de 19 features con los transformadores congelados del run."""
        if not self._ready:
            raise LabS08ContractError("Runtime no listo; llame a load() primero.")
        raw = self._raw_frame(transaction)
        X = self._bundle.transform(raw)
        if X.shape[1] != 19 or tuple(X.columns) != BASE_FEATURES:
            raise LabS08ContractError(
                f"Contrato de features roto: {X.shape[1]} columnas, orden={list(X.columns)}"
            )
        return X

    def auxiliary_signals(self, transaction: Any) -> Tuple[float, int]:
        """Desviacion y cold-start congelados, sin usar etiquetas."""
        aux = self._bundle.aux_signals(self._raw_frame(transaction))
        return float(aux["behavioral_deviation"].iloc[0]), int(aux["is_cold_start"].iloc[0])

    @staticmethod
    def meta_matrix(
        fraud_probability: float,
        anomaly_score: float,
        behavioral_deviation: float,
        is_cold_start: int,
    ) -> np.ndarray:
        p = float(np.clip(fraud_probability, 1e-6, 1 - 1e-6))
        logit = float(np.log(p / (1.0 - p)))
        return np.array(
            [[logit, float(anomaly_score), float(behavioral_deviation), float(is_cold_start)]],
            dtype=float,
        )

    def score_meta_signals(
        self,
        fraud_probability: float,
        anomaly_score: float,
        behavioral_deviation: float,
        is_cold_start: int,
    ) -> Dict[str, Any]:
        """Aplica el meta-modelo a señales ya calculadas (diagnostico de serving)."""
        meta_X = self.meta_matrix(
            fraud_probability, anomaly_score, behavioral_deviation, is_cold_start
        )
        if meta_X.shape[1] != len(META_INPUTS):
            raise LabS08ContractError("Matriz del meta-modelo no tiene 4 entradas.")
        return {
            "meta_input_order": list(META_INPUTS),
            "meta_score": float(self._meta_model.predict_proba(meta_X)[0, 1]),
            "calibrator_enabled": False,
            "production_policy_active": False,
        }

    def predict(self, transaction: Any) -> Dict[str, Any]:
        """Puntuacion tecnica; no aplica calibrador ni cambia umbrales."""
        if not self._ready:
            raise LabS08ContractError("Runtime no listo; llame a load() primero.")
        X = self.build_base_features(transaction)
        fraud_probability = float(self._fraud_model.predict_proba(X)[0])
        anomaly_score = float(self._anomaly_detector.score_single(X))
        behavioral_deviation, is_cold_start = self.auxiliary_signals(transaction)
        meta_X = self.meta_matrix(
            fraud_probability, anomaly_score, behavioral_deviation, is_cold_start
        )
        if meta_X.shape[1] != len(META_INPUTS):
            raise LabS08ContractError("Matriz del meta-modelo no tiene 4 entradas.")
        score = float(self._meta_model.predict_proba(meta_X)[0, 1])

        thresholds = self._policy.get("reference_thresholds") or {}
        band = "UNKNOWN"
        for name in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            lower = thresholds.get(name, {}).get("lower") if isinstance(thresholds.get(name), dict) else None
            upper = thresholds.get(name, {}).get("upper") if isinstance(thresholds.get(name), dict) else None
            if lower is None or upper is None:
                continue
            if lower <= score < upper:
                band = name
                break
        return {
            "transaction_id": str(
                (transaction.model_dump() if hasattr(transaction, "model_dump") else dict(transaction))["transaction_id"]
            ),
            "model_version": LAB_ARTIFACT_VERSION,
            "base_features_count": int(X.shape[1]),
            "base_feature_order": list(X.columns),
            "fraud_probability": fraud_probability,
            "anomaly_score": anomaly_score,
            "behavioral_deviation": behavioral_deviation,
            "is_cold_start": is_cold_start,
            "meta_input_order": list(META_INPUTS),
            "meta_score": score,
            "reference_band_not_active": band,
            "calibrator_enabled": False,
            "production_policy_active": False,
        }
