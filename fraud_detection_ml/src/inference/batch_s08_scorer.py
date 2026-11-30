"""Scorer aislado por lote para el candidato congelado ``s08@e18``.

Usa ``BatchFeatureContext`` (historial efimero por lote) para calcular las
features historicas y las inyecta en una ruta de transformacion explicita que
aplica los transformadores congelados del manifiesto. No muta el servicio
global, el candidato versionado ni sus artefactos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd

from src.inference.lab_s08_runtime import BASE_FEATURES, META_INPUTS
from src.inference.batch_feature_context import BatchFeatureContext
from src.models.lgbm_model import LightGBMFraudModel
from src.anomaly.isolation_forest import FraudAnomalyDetector

LAB_ARTIFACT_VERSION = "s08_e18_lab/0.1.0"


class BatchS08ScorerError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _extract(transaction: Any) -> Dict[str, Any]:
    if isinstance(transaction, dict):
        data = transaction
    elif hasattr(transaction, "model_dump"):
        data = transaction.model_dump()
    else:
        data = {}
        for name in (
            "transaction_id", "user_id", "amount", "timestamp", "country",
            "device_id", "merchant_id",
        ):
            if hasattr(transaction, name):
                data[name] = getattr(transaction, name)
    return data


class BatchS08Scorer:
    """Scorer por lote para ``s08@e18`` con historial inyectado por contexto."""

    def __init__(
        self,
        artifacts_dir: Optional[str | Path] = None,
        *,
        risk_engine: Any = None,
        verify_hashes: bool = True,
        verify_runtime_versions: bool = False,
    ) -> None:
        self._artifacts_dir: Optional[Path] = None
        self._manifest: Dict[str, Any] = {}
        self._fraud_model: Optional[LightGBMFraudModel] = None
        self._anomaly_detector: Optional[FraudAnomalyDetector] = None
        self._meta_model: Any = None
        self._imputer: Any = None
        self._encoder: Any = None
        self._bundle: Any = None
        self._risk_engine = risk_engine
        self._policy: Dict[str, Any] = {}
        self._initial_hashes: Dict[str, str] = {}
        self._ready = False
        if artifacts_dir is not None:
            self._load_artifacts(
                artifacts_dir,
                risk_engine=risk_engine,
                verify_hashes=verify_hashes,
                verify_runtime_versions=verify_runtime_versions,
            )

    @classmethod
    def load(
        cls,
        artifacts_dir: str | Path,
        *,
        risk_engine: Any = None,
        verify_hashes: bool = True,
        verify_runtime_versions: bool = False,
    ) -> "BatchS08Scorer":
        scorer = cls.__new__(cls)
        scorer._artifacts_dir = None
        scorer._manifest = {}
        scorer._fraud_model = None
        scorer._anomaly_detector = None
        scorer._meta_model = None
        scorer._imputer = None
        scorer._encoder = None
        scorer._bundle = None
        scorer._risk_engine = risk_engine
        scorer._policy = {}
        scorer._initial_hashes = {}
        scorer._ready = False
        scorer._load_artifacts(
            artifacts_dir,
            risk_engine=risk_engine,
            verify_hashes=verify_hashes,
            verify_runtime_versions=verify_runtime_versions,
        )
        return scorer

    @classmethod
    def from_artifacts(cls, *args: Any, **kwargs: Any) -> "BatchS08Scorer":
        return cls.load(*args, **kwargs)

    @classmethod
    def from_manifest(cls, *args: Any, **kwargs: Any) -> "BatchS08Scorer":
        return cls.load(*args, **kwargs)

    def _load_artifacts(
        self,
        artifacts_dir: str | Path,
        *,
        risk_engine: Any = None,
        verify_hashes: bool = True,
        verify_runtime_versions: bool = False,
    ) -> None:
        base = Path(artifacts_dir).resolve()
        if not base.is_dir():
            raise BatchS08ScorerError(f"Directorio de artefactos ausente: {base}")

        manifest_path = base / "manifest.json"
        if not manifest_path.is_file():
            raise BatchS08ScorerError(f"manifest.json ausente: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("artifact_version") != LAB_ARTIFACT_VERSION:
            raise BatchS08ScorerError(
                f"Version de artefactos inesperada: {manifest.get('artifact_version')!r}"
            )
        if manifest.get("production_policy_active") is not False:
            raise BatchS08ScorerError("La politica productiva no esta desactivada.")
        calibrator = manifest.get("calibrator") or {}
        if calibrator.get("enabled") is not False:
            raise BatchS08ScorerError("El calibrador Platt debe permanecer desactivado.")

        file_hashes = manifest.get("files") or {}
        if verify_hashes:
            for name, expected in file_hashes.items():
                path = base / name
                if not path.is_file():
                    raise BatchS08ScorerError(f"Artefacto ausente: {name}")
                actual = _sha256(path)
                if actual != expected:
                    raise BatchS08ScorerError(
                        f"Hash de artefacto distinto para {name}: {actual} != {expected}"
                    )

        declared_features = list(manifest.get("contract", {}).get("base_features") or [])
        if len(declared_features) != 19 or tuple(declared_features) != BASE_FEATURES:
            raise BatchS08ScorerError("Contrato de 19 features base invalido o desordenado.")
        meta_inputs = list(manifest.get("contract", {}).get("meta_inputs") or [])
        if tuple(meta_inputs) != META_INPUTS:
            raise BatchS08ScorerError("Orden de entradas del meta-modelo invalido.")

        from src.experiment_lab.features import FeatureBundle

        bundle = FeatureBundle.load(base)
        if list(bundle.feature_list) != list(BASE_FEATURES):
            raise BatchS08ScorerError("FeatureBundle no conserva las 19 features base.")

        fraud_model = LightGBMFraudModel.load(base / "fraud_model.joblib")
        anomaly_detector = FraudAnomalyDetector.load(base / "anomaly_model.joblib")
        meta_model = joblib.load(base / "meta_model.joblib")
        if getattr(meta_model, "n_features_in_", None) not in (None, len(META_INPUTS)):
            raise BatchS08ScorerError("El meta-modelo no espera 4 entradas ordenadas.")

        policy = json.loads((base / "policy.json").read_text(encoding="utf-8"))
        if policy.get("runtime_active") is not False:
            raise BatchS08ScorerError("policy.json no declara la ruta inactiva.")

        if risk_engine is None:
            try:
                from src.config import load_config
                from src.risk.fusion import RiskFusionEngine

                config = load_config()
                risk_engine = RiskFusionEngine.from_config(config)
            except Exception as exc:
                raise BatchS08ScorerError(f"No se pudo inicializar RiskFusionEngine: {exc}") from exc

        self._artifacts_dir = base
        self._manifest = manifest
        self._bundle = bundle
        self._fraud_model = fraud_model
        self._anomaly_detector = anomaly_detector
        self._meta_model = meta_model
        self._imputer = getattr(bundle, "imputer", None)
        self._encoder = getattr(bundle, "encoder", None)
        self._risk_engine = risk_engine
        self._policy = policy
        self._initial_hashes = {
            name: _sha256(base / name) for name in (manifest.get("files") or {}).keys()
            if (base / name).is_file()
        }
        self._ready = True

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def artifacts_dir(self) -> Optional[Path]:
        return self._artifacts_dir

    @property
    def manifest(self) -> Dict[str, Any]:
        return dict(self._manifest)

    @property
    def base_feature_order(self) -> Tuple[str, ...]:
        return tuple(BASE_FEATURES)

    @property
    def meta_input_order(self) -> Tuple[str, ...]:
        return tuple(META_INPUTS)

    @property
    def artifact_hashes(self) -> Dict[str, str]:
        if self._artifacts_dir is None:
            return {}
        base = self._artifacts_dir
        return {
            name: _sha256(base / name)
            for name in (self._manifest.get("files") or {}).keys()
            if (base / name).is_file()
        }

    @property
    def hashes(self) -> Dict[str, str]:
        return self.artifact_hashes

    @property
    def initial_hashes(self) -> Dict[str, str]:
        return dict(self._initial_hashes)

    def verify_hashes(self) -> bool:
        if self._artifacts_dir is None:
            return False
        current = self.artifact_hashes
        return all(current.get(k) == v for k, v in self._initial_hashes.items()) and len(current) == len(self._initial_hashes)

    def _raw_transaction_frame(self, transaction: Any) -> pd.DataFrame:
        data = _extract(transaction)
        ts = pd.to_datetime(data["timestamp"], utc=True)
        return pd.DataFrame([{
            "transaction_id": str(data["transaction_id"]),
            "user_id": str(data["user_id"]),
            "amount": float(data["amount"]),
            "timestamp": ts,
            "country": str(data["country"]),
            "device_id": str(data["device_id"]),
            "merchant_id": str(data["merchant_id"]),
        }])

    def build_base_features(
        self,
        transaction: Any,
        context: Optional[BatchFeatureContext] = None,
        **kwargs: Any,
    ) -> pd.DataFrame:
        if not self._ready:
            raise BatchS08ScorerError("Scorer no listo; llame a load() primero.")
        if context is None:
            context = kwargs.get("batch_context") or kwargs.get("ctx") or kwargs.get("context")
        if context is None:
            context = BatchFeatureContext()

        data = _extract(transaction)
        amount = float(data["amount"])
        ts = pd.to_datetime(data["timestamp"], utc=True)
        hour = int(ts.hour)
        dow = int(ts.dayofweek)

        behavioral = context.get_behavioral_features(transaction=transaction)
        velocity = context.get_velocity_features(transaction=transaction)

        row = {
            "amount_log": float(np.log1p(max(amount, 0.0))),
            "hour_sin": float(np.sin(2 * np.pi * hour / 24)),
            "hour_cos": float(np.cos(2 * np.pi * hour / 24)),
            "day_of_week": float(dow),
            "is_weekend": float(dow >= 5),
            "is_night": float(hour >= 22 or hour <= 5),
            "user_avg_amount_30d": float(behavioral.get("user_avg_amount_30d", 0.0)),
            "user_std_amount_30d": float(behavioral.get("user_std_amount_30d", 0.0)),
            "amount_z_score": float(behavioral.get("amount_z_score", 0.0)),
            "amount_ratio_to_avg": float(behavioral.get("amount_ratio_to_avg", 1.0)),
            "is_new_device": float(behavioral.get("is_new_device", 0.0)),
            "is_new_country": float(behavioral.get("is_new_country", 0.0)),
            "is_new_merchant": float(behavioral.get("is_new_merchant", 0.0)),
            "user_tx_count_30d": float(behavioral.get("user_tx_count_30d", 0.0)),
            "days_since_last_tx": float(behavioral.get("days_since_last_tx", 0.0)),
            "tx_count_24h": float(velocity.get("tx_count_24h", 0.0)),
            "unique_merchants_24h": float(velocity.get("unique_merchants_24h", 0.0)),
            "unique_countries_24h": float(velocity.get("unique_countries_24h", 0.0)),
            "is_cold_start": 1.0 if bool(behavioral.get("is_cold_start", False)) else 0.0,
        }

        X = pd.DataFrame([row], columns=list(BASE_FEATURES))

        if self._imputer is not None:
            try:
                X = self._imputer.transform(X)
            except Exception:
                pass

        if list(X.columns) != list(BASE_FEATURES):
            for col in BASE_FEATURES:
                if col not in X.columns:
                    X[col] = 0.0
            X = X[list(BASE_FEATURES)]

        if X.shape[1] != 19 or tuple(X.columns) != BASE_FEATURES:
            raise BatchS08ScorerError(
                f"Contrato de features roto: {X.shape[1]} columnas, orden={list(X.columns)}"
            )
        return X

    _build_base_features = build_base_features
    compute_base_features = build_base_features
    build_features = build_base_features

    def score_base(self, X: pd.DataFrame) -> float:
        if self._fraud_model is None:
            raise BatchS08ScorerError("Modelo base no cargado.")
        return float(self._fraud_model.predict_proba(X)[0])

    def score_anomaly(self, X: pd.DataFrame) -> float:
        if self._anomaly_detector is None:
            raise BatchS08ScorerError("Detector de anomalias no cargado.")
        return float(self._anomaly_detector.score_single(X))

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

    def score_meta(
        self,
        fraud_probability: float,
        anomaly_score: float,
        behavioral_deviation: float,
        is_cold_start: int,
    ) -> float:
        if self._meta_model is None:
            raise BatchS08ScorerError("Meta-modelo no cargado.")
        meta_X = self.meta_matrix(
            fraud_probability, anomaly_score, behavioral_deviation, is_cold_start
        )
        if meta_X.shape[1] != len(META_INPUTS):
            raise BatchS08ScorerError("Matriz del meta-modelo no tiene 4 entradas.")
        return float(self._meta_model.predict_proba(meta_X)[0, 1])

    def apply_policy(
        self,
        fraud_probability: float,
        anomaly_score: float,
        behavioral_deviation: float,
        is_cold_start: bool,
    ) -> Dict[str, Any]:
        if self._risk_engine is None:
            raise BatchS08ScorerError("RiskFusionEngine no disponible.")
        result = self._risk_engine.evaluate(
            fraud_probability=fraud_probability,
            anomaly_score=anomaly_score,
            behavioral_deviation=behavioral_deviation,
            is_cold_start=is_cold_start,
        )
        return result

    def update_context(
        self,
        context: BatchFeatureContext,
        transaction: Any,
        risk_level: str,
        anomaly_alert: bool,
    ) -> None:
        updater = getattr(context, "apply_decision", None)
        if updater is None:
            updater = getattr(context, "update_profile", None)
        if updater is None:
            raise BatchS08ScorerError("El contexto no expone actualizacion de perfil.")
        try:
            updater(
                transaction=transaction,
                risk_level=risk_level,
                anomaly_alert=bool(anomaly_alert),
            )
        except Exception:
            updater(
                transaction=transaction,
                risk_level=risk_level,
            )
        try:
            context.add_velocity_event(transaction=transaction)
        except Exception:
            fields = _extract(transaction)
            context.add_velocity_event(
                user_id=fields["user_id"],
                amount=fields["amount"],
                timestamp=fields["timestamp"],
                country=fields["country"],
                merchant_id=fields["merchant_id"],
            )

    def score(
        self,
        transaction: Any,
        context: Optional[BatchFeatureContext] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if context is None:
            context = kwargs.get("batch_context") or kwargs.get("ctx") or kwargs.get("context")
        if context is None:
            context = BatchFeatureContext()

        X = self.build_base_features(transaction, context)
        behavioral = context.get_behavioral_features(transaction=transaction)
        behavioral_deviation = float(behavioral.get("behavioral_deviation", 0.0))
        is_cold_start = bool(behavioral.get("is_cold_start", False))

        fraud_probability = self.score_base(X)
        anomaly_score = self.score_anomaly(X)
        meta_score = self.score_meta(
            fraud_probability, anomaly_score, behavioral_deviation, int(is_cold_start)
        )
        risk_result = self.apply_policy(
            fraud_probability, anomaly_score, behavioral_deviation, is_cold_start
        )
        risk_score = risk_result["risk_score"]
        risk_level = risk_result["risk_level"]
        anomaly_alert = risk_result["anomaly_alert"]

        self.update_context(context, transaction, risk_level, anomaly_alert)

        data = _extract(transaction)
        return {
            "transaction_id": str(data.get("transaction_id")),
            "model_version": LAB_ARTIFACT_VERSION,
            "base_feature_order": list(BASE_FEATURES),
            "base_features_count": int(X.shape[1]),
            "fraud_probability": fraud_probability,
            "anomaly_score": anomaly_score,
            "behavioral_deviation": behavioral_deviation,
            "is_cold_start": is_cold_start,
            "meta_input_order": list(META_INPUTS),
            "meta_score": meta_score,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "anomaly_alert": anomaly_alert,
            "calibrator_enabled": False,
            "production_policy_active": False,
        }

    score_one = score
    predict = score
    score_transaction = score
    __call__ = score

    def score_batch(
        self,
        transactions: Sequence[Any],
        context: Optional[BatchFeatureContext] = None,
        **kwargs: Any,
    ) -> List[Dict[str, Any]]:
        if context is None:
            context = kwargs.get("batch_context") or kwargs.get("ctx") or kwargs.get("context")
        if context is None:
            context = BatchFeatureContext()
        results: List[Dict[str, Any]] = []
        for tx in transactions:
            results.append(self.score(tx, context))
        return results

    score_batch_sequential = score_batch
    score_transactions = score_batch


def load_batch_s08_scorer(*args: Any, **kwargs: Any) -> BatchS08Scorer:
    return BatchS08Scorer.load(*args, **kwargs)


def create_scorer(*args: Any, **kwargs: Any) -> BatchS08Scorer:
    return BatchS08Scorer(*args, **kwargs)
