"""
src/inference/service.py
=========================
FraudDetectionService — núcleo del componente de inferencia.

Carga todos los artefactos al inicializarse y expone el método predict(),
que implementa el contrato lógico de entrada/salida definido en el TDD.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import joblib
import pandas as pd

from src.anomaly.isolation_forest import FraudAnomalyDetector
from src.behavioral.profiler import BehavioralProfiler
from src.config import ROOT, PipelineConfig, load_config
from src.features.feature_pipeline import MODEL_FEATURES, build_feature_vector_inference
from src.features.temporal_features import compute_velocity_for_inference
from src.features.transaction_features import add_transaction_features
from src.models.lgbm_model import LightGBMFraudModel
from src.preprocessing.imputer import FraudImputerTransformer
from src.preprocessing.encoder import FraudEncoderTransformer
from src.risk.fusion import RiskFusionEngine
from src.validation.schemas import ErrorOutput, PredictionOutput, TransactionInput

logger = logging.getLogger("fraud.ml.service")

# Seleccion explicita de variante. El valor por defecto conserva el release
# servido; el candidato solo se carga cuando se pide por nombre o por entorno.
CURRENT_VARIANT = "current"
CANDIDATE_VARIANT = "s08@e18"
SUPPORTED_VARIANTS = (CURRENT_VARIANT, CANDIDATE_VARIANT)


class FraudDetectionService:
    def __init__(self) -> None:
        self._fraud_model: Optional[LightGBMFraudModel] = None
        self._anomaly_detector: Optional[FraudAnomalyDetector] = None
        self._behavioral_profiler: Optional[BehavioralProfiler] = None
        self._risk_engine: Optional[RiskFusionEngine] = None
        self._explainer = None
        self._config: Optional[PipelineConfig] = None
        self._model_version: str = "unknown"
        self._is_ready: bool = False
        self._imputer: Optional[FraudImputerTransformer] = None
        self._encoder: Optional[FraudEncoderTransformer] = None
        self._scaler = None
        self._processed_tx_ids: set = set()
        self._prediction_count: int = 0
        self._save_interval: int = 100
        # Campos de la variante seleccionada. El candidato se carga de forma
        # explicita; nunca se usa como sustituto silencioso del release actual.
        self._active_variant: str = CURRENT_VARIANT
        self._candidate = None
        self._feature_contract: Dict[str, Any] = {}
        self._policy_info: Dict[str, Any] = {}
        self._artifact_state: Dict[str, Any] = {"status": "not_loaded", "files": {}}

    @classmethod
    def load(
        cls,
        version: Optional[str] = None,
        artifacts_dir: Optional[str] = None,
        variant: Optional[str] = None,
    ) -> "FraudDetectionService":
        """Carga el release actual o el candidato congelado, segun ``variant``.

        ``variant`` por defecto es ``current``. La seleccion explicita también
        puede hacerse con ``MODEL_VARIANT=s08@e18``. Un valor desconocido o un
        hash incorrecto produce una excepcion: no hay degradacion silenciosa a
        otro modelo.
        """
        svc = cls()
        svc._config = load_config()
        if version is None:
            version = os.getenv("MODEL_VERSION", svc._config.model_version if svc._config else "3.0.0")
        if variant is None:
            variant = os.getenv("MODEL_VARIANT", CURRENT_VARIANT)
        if variant not in SUPPORTED_VARIANTS:
            raise ValueError(
                f"Variante de modelo no soportada: {variant!r}. "
                f"Valores permitidos: {list(SUPPORTED_VARIANTS)}"
            )
        svc._active_variant = variant
        svc._policy_info = {
            "thresholds_version": json.loads(
                (ROOT / "configs" / "thresholds.json").read_text(encoding="utf-8")
            ).get("version"),
            "weights_source": "configs/risk_fusion.yaml",
        }
        if variant == CANDIDATE_VARIANT:
            return cls._load_candidate(svc, version, artifacts_dir)
        return cls._load_current(svc, version, artifacts_dir)

    @staticmethod
    def _file_digest(path: Path) -> str | None:
        """SHA-256 de un artefacto; ``None`` si el archivo no existe."""
        if not path.exists() or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @classmethod
    def _load_current(
        cls,
        svc: "FraudDetectionService",
        version: Optional[str],
        artifacts_dir: Optional[str],
    ) -> "FraudDetectionService":
        """Ruta de carga del release servido; contrato y politica sin cambios."""
        svc._active_variant = CURRENT_VARIANT
        svc._candidate = None
        svc._model_version = version

        base = Path(artifacts_dir) if artifacts_dir else ROOT / "artifacts" / version

        print(f"[Service] Loading artifacts from {base} ...")

        # Modelo supervisado
        fraud_model_path = base / "fraud_model.joblib"
        if not fraud_model_path.exists():
            raise FileNotFoundError(f"Fraud model not found: {fraud_model_path}")
        svc._fraud_model = LightGBMFraudModel.load(fraud_model_path)
        print(f"[Service] Fraud model loaded.")

        # Modelo de anomalías
        anomaly_path = base / "anomaly_model.joblib"
        if anomaly_path.exists():
            svc._anomaly_detector = FraudAnomalyDetector.load(anomaly_path)
            print(f"[Service] Anomaly model loaded.")
        else:
            print(f"[Service] WARNING: Anomaly model not found. Anomaly score will be 0.")

        # Perfiles de comportamiento
        profiles_path = base / "behavior_profiles.pkl"
        if profiles_path.exists():
            try:
                svc._behavioral_profiler = BehavioralProfiler.load(profiles_path)
                print(f"[Service] Behavioral profiles loaded ({svc._behavioral_profiler.user_count} users).")
            except Exception as e:
                print(f"[Service] WARNING: Failed to load profiles ({e}). Starting with empty profiles.")
                svc._behavioral_profiler = BehavioralProfiler()
        else:
            print(f"[Service] WARNING: Profiles not found. All users treated as cold start.")
            svc._behavioral_profiler = BehavioralProfiler()

        # Register shutdown hook for profile persistence (Option C)
        svc._profiles_path = profiles_path
        atexit.register(svc.save_profiles)

        # Imputer
        imputer_path = base / "imputer.joblib"
        if imputer_path.exists():
            svc._imputer = joblib.load(imputer_path)
            print(f"[Service] Imputer loaded.")
        else:
            print(f"[Service] WARNING: Imputer not found. Using identity.")
            svc._imputer = None

        # Encoder
        encoder_path = base / "encoder.joblib"
        if encoder_path.exists():
            svc._encoder = joblib.load(encoder_path)
            print(f"[Service] Encoder loaded.")
        else:
            print(f"[Service] WARNING: Encoder not found. Using identity.")
            svc._encoder = None

        # Scaler
        scaler_path = base / "scaler.joblib"
        if scaler_path.exists():
            svc._scaler = joblib.load(scaler_path)
            print(f"[Service] Scaler loaded.")
        else:
            print(f"[Service] WARNING: Scaler not found. Skipping scaling.")
            svc._scaler = None

        # Risk Fusion Engine
        svc._risk_engine = RiskFusionEngine.from_config(svc._config)
        print(f"[Service] Risk Fusion Engine initialized.")

        # Explainability
        if svc._fraud_model is not None and svc._fraud_model.feature_names:
            try:
                from src.explainability.shap_explainer import FraudExplainer
                svc._explainer = FraudExplainer(
                    model=svc._fraud_model,
                    feature_names=svc._fraud_model.feature_names or MODEL_FEATURES,
                )
                print(f"[Service] Explainer initialized.")
            except Exception as e:
                print(f"[Service] WARNING: Explainer init failed: {e}")

        svc._is_ready = True
        svc._feature_contract = {
            "variant": CURRENT_VARIANT,
            "artifact_version": version,
            "base_feature_count": len(MODEL_FEATURES),
            "base_feature_order": list(MODEL_FEATURES),
            "meta_input_count": 0,
            "meta_input_order": [],
            "policy_active": True,
            "calibrator_enabled": False,
        }
        tracked_files = (
            "fraud_model.joblib", "anomaly_model.joblib", "behavior_profiles.pkl",
            "imputer.joblib", "encoder.joblib", "scaler.joblib",
        )
        files = {
            name: {
                "present": (base / name).exists(),
                "sha256": cls._file_digest(base / name),
            }
            for name in tracked_files
        }
        svc._artifact_state = {
            "status": "loaded_unverified" if fraud_model_path.exists() else "missing",
            "artifact_version": version,
            "manifest_sha256": None,
            "files": files,
            "load_error": None,
        }
        print(f"[Service] Ready. Model version: {version}")
        return svc

    @classmethod
    def _load_candidate(
        cls,
        svc: "FraudDetectionService",
        version: Optional[str],
        artifacts_dir: Optional[str],
    ) -> "FraudDetectionService":
        """Carga el manifiesto congelado de ``s08@e18`` sin activar politica."""
        from src.inference.candidate_s08 import (
            CANDIDATE_VARIANT,
            DEFAULT_CANDIDATE_DIRNAME,
            VersionedS08Candidate,
        )

        permitted_versions = {CANDIDATE_VARIANT, DEFAULT_CANDIDATE_DIRNAME, "3.0.0"}
        if version is not None and version not in permitted_versions:
            raise ValueError(
                f"La version {version!r} no corresponde a la seleccion {CANDIDATE_VARIANT!r}. "
                f"Use {DEFAULT_CANDIDATE_DIRNAME!r}."
            )
        base = (
            Path(artifacts_dir).resolve()
            if artifacts_dir
            else ROOT / "artifacts" / DEFAULT_CANDIDATE_DIRNAME
        )
        candidate = VersionedS08Candidate.load(base)
        svc._candidate = candidate
        svc._active_variant = CANDIDATE_VARIANT
        svc._model_version = candidate.version
        manifest = dict(candidate.manifest)
        declared_files = manifest.get("files") or {}
        files = {
            name: {
                "present": (base / name).exists(),
                "sha256": cls._file_digest(base / name),
                "declared_sha256": expected,
                "matches": cls._file_digest(base / name) == expected,
            }
            for name, expected in declared_files.items()
        }
        all_match = all(item["matches"] for item in files.values()) if files else False
        svc._artifact_state = {
            "status": "verified" if all_match else "hash_mismatch",
            "artifact_version": candidate.version,
            "manifest_sha256": cls._file_digest(base / "manifest.json"),
            "files": files,
            "load_error": None,
        }
        svc._feature_contract = {
            "variant": CANDIDATE_VARIANT,
            "artifact_version": candidate.version,
            "base_feature_count": candidate.base_feature_count,
            "base_feature_order": list(candidate.base_feature_order),
            "meta_input_count": candidate.meta_input_count,
            "meta_input_order": list(candidate.meta_input_order),
            "policy_active": False,
            "calibrator_enabled": False,
        }
        # La politica operativa se conserva: mismos pesos, bandas y acciones.
        # El score del meta-modelo se expone como señal tecnica informativa.
        svc._risk_engine = RiskFusionEngine.from_config(svc._config)
        svc._is_ready = True
        print(f"[Service] Candidate {CANDIDATE_VARIANT} loaded from {base}.")
        print(f"[Service] Ready. Model version: {svc._model_version}")
        return svc

    def predict(self, transaction: TransactionInput) -> PredictionOutput:
        """Contrato publico: devuelve solo ``PredictionOutput``."""
        result, _ = self.predict_with_details(transaction)
        return result

    def predict_with_details(
        self, transaction: TransactionInput
    ) -> Tuple[PredictionOutput, Dict[str, Any]]:
        """Prediccion mas metadatos tecnicos para observabilidad HTTP."""
        if not self._is_ready:
            raise RuntimeError("Service not ready. Call FraudDetectionService.load() first.")
        if self._active_variant == CANDIDATE_VARIANT:
            return self._predict_candidate(transaction)
        return self._predict_current(transaction)

    def _predict_current(
        self, transaction: TransactionInput
    ) -> Tuple[PredictionOutput, Dict[str, Any]]:
        if not self._is_ready:
            raise RuntimeError("Service not ready. Call FraudDetectionService.load() first.")

        # Idempotency: if already processed, skip profile update
        is_replay = transaction.transaction_id in self._processed_tx_ids

        # Sin datos de la transaccion: request_id, duracion y estado se registran
        # en el middleware HTTP (``app.py``), que es el unico punto con el contexto.
        logger.info("prediction_started", extra={"is_replay": is_replay})

        ts = pd.to_datetime(transaction.timestamp, utc=True)

        # 1. Behavioral features
        behavioral_result = self._behavioral_profiler.get_behavioral_features(
            user_id=transaction.user_id,
            amount=transaction.amount,
            timestamp=ts,
            country=transaction.country,
            device_id=transaction.device_id,
            merchant_id=transaction.merchant_id,
        )
        is_cold_start: bool = behavioral_result.pop("is_cold_start", False)
        behavioral_deviation: float = behavioral_result.get("behavioral_deviation", 0.0)

        # 2. Velocity features
        # RM-01: velocity usa el historial completa de transacciones observadas,
        # separado del perfil agregado sujeto a anti-envenenamiento. El fallback
        # a `recent_*` solo aplica a perfiles persistidos antes de RM-01.
        profile = self._behavioral_profiler._profiles.get(transaction.user_id)
        user_history = None
        if profile and getattr(profile, "velocity_timestamps", None):
            user_history = pd.DataFrame({
                "timestamp": pd.to_datetime(profile.velocity_timestamps, utc=True),
                "amount": profile.velocity_amounts,
                "merchant_id": profile.velocity_merchants,
                "country": profile.velocity_countries,
            })
        elif profile and profile.recent_timestamps:
            user_history = pd.DataFrame({
                "timestamp": pd.to_datetime(profile.recent_timestamps, utc=True),
                "amount": profile.recent_amounts,
                "merchant_id": profile.recent_merchants,
                "country": profile.recent_countries,
            })

        velocity_features = compute_velocity_for_inference(
            user_history=user_history,
            current_timestamp=ts,
            current_amount=transaction.amount,
            current_merchant=transaction.merchant_id,
            current_country=transaction.country,
        )

        # 3. is_duplicate_candidate from history
        is_dup = 0.0
        if profile and profile.recent_timestamps and profile.recent_amounts:
            for i, (ts_str, amt, merch) in enumerate(zip(profile.recent_timestamps, profile.recent_amounts, profile.recent_merchants)):
                try:
                    prev_ts = pd.to_datetime(ts_str, utc=True)
                    if (prev_ts <= ts) and (ts - prev_ts).total_seconds() < 60 and \
                       abs(amt - transaction.amount) < 1e-6 and merch == transaction.merchant_id:
                        is_dup = 1.0
                        break
                except Exception:
                    continue

        # 4. Encoding features from imputer/encoder
        encoding_features = {
            "country_encoded": 0.0,
            "merchant_target_enc": 0.0,
            "device_target_enc": 0.0,
        }
        # Apply encoder if available (for known categories)
        if self._encoder is not None:
            try:
                raw_df = pd.DataFrame([{
                    "country": transaction.country,
                    "merchant_id": transaction.merchant_id,
                    "device_id": transaction.device_id,
                }])
                encoded = self._encoder.transform(raw_df)
                if "country_encoded" in encoded.columns:
                    encoding_features["country_encoded"] = float(encoded["country_encoded"].iloc[0])
                if "merchant_target_enc" in encoded.columns:
                    encoding_features["merchant_target_enc"] = float(encoded["merchant_target_enc"].iloc[0])
                if "device_target_enc" in encoded.columns:
                    encoding_features["device_target_enc"] = float(encoded["device_target_enc"].iloc[0])
            except Exception:
                pass  # fallback to 0 for unknown categories

        # 5. Assemble feature vector
        X = build_feature_vector_inference(
            transaction=transaction.model_dump(),
            behavioral_features=behavioral_result,
            velocity_features=velocity_features,
            encoding_features=encoding_features,
        )
        # Override is_duplicate_candidate
        if "is_duplicate_candidate" in X.columns:
            X["is_duplicate_candidate"] = is_dup

        # Apply imputer if available
        if self._imputer is not None:
            try:
                X = self._imputer.transform(X)
            except Exception:
                pass

        # Apply scaler if available
        if self._scaler is not None:
            try:
                X = self._scaler.transform(X)
            except Exception:
                pass

        # 6. Fraud probability
        fraud_probability = float(self._fraud_model.predict_proba(X)[0])

        # 7. Anomaly score
        if self._anomaly_detector is not None:
            target_encoded = {"country_encoded", "merchant_target_enc", "device_target_enc"}
            iforest_features = [c for c in (self._fraud_model.feature_names or MODEL_FEATURES)
                                if c not in target_encoded and c in X.columns]
            X_if = X[iforest_features].copy()
            X_if["behavioral_deviation"] = behavioral_deviation
            anomaly_score = float(self._anomaly_detector.score_single(X_if))
        else:
            anomaly_score = 0.0

        # 8. Risk fusion
        risk_result = self._risk_engine.evaluate(
            fraud_probability=fraud_probability,
            anomaly_score=anomaly_score,
            behavioral_deviation=behavioral_deviation,
            is_cold_start=is_cold_start,
        )
        risk_score = risk_result["risk_score"]
        risk_level = risk_result["risk_level"]
        anomaly_alert = risk_result["anomaly_alert"]

        # 9. Explainability
        explanations = []
        if self._explainer is not None:
            feature_values_for_templates = {
                "amount": transaction.amount,
                "amount_z_score": behavioral_result.get("amount_z_score", 0.0),
                "amount_ratio_to_avg": behavioral_result.get("amount_ratio_to_avg", 1.0),
                "user_avg_amount_30d": behavioral_result.get("user_avg_amount_30d", 0.0),
                "is_cold_start": is_cold_start,
                **velocity_features,
            }
            try:
                explanations = self._explainer.explain(
                    X_instance=X,
                    risk_level=risk_level,
                    feature_values=feature_values_for_templates,
                    top_k=3,
                )
            except Exception:
                explanations = ["Risk pattern detected"]

        if not explanations:
            explanations = self._generate_fallback_explanations(
                transaction, behavioral_result, velocity_features, risk_level, is_cold_start
            )

        # 10. Update profile (only if not replay and not high risk with anomaly alert)
        if not is_replay and risk_level in ("LOW", "MEDIUM") and not anomaly_alert:
            self._behavioral_profiler.update_profile(
                user_id=transaction.user_id,
                amount=transaction.amount,
                timestamp=ts,
                country=transaction.country,
                device_id=transaction.device_id,
                merchant_id=transaction.merchant_id,
                risk_level=risk_level,
            )

        # RM-01: toda transacción observada alimenta la ventana de velocity,
        # sin usar etiquetas y sin alterar el perfil anti-envenenado.
        if not is_replay:
            self._behavioral_profiler.update_velocity_history(
                user_id=transaction.user_id,
                amount=transaction.amount,
                timestamp=ts,
                country=transaction.country,
                merchant_id=transaction.merchant_id,
            )

        # 11. Mark as processed
        self._processed_tx_ids.add(transaction.transaction_id)

        # NOTE (RM-21): profile persistence (save_profiles) has been moved out of
        # the request thread. Persistence now happens only via atexit (registered
        # in load()) or external invocation. The prediction count is still tracked
        # for observability but no longer triggers synchronous disk I/O in predict().
        self._prediction_count += 1

        # Build output
        result = PredictionOutput(
            transaction_id=transaction.transaction_id,
            fraud_probability=round(fraud_probability, 4),
            anomaly_score=round(anomaly_score, 4),
            anomaly_alert=anomaly_alert,
            behavioral_deviation=round(behavioral_deviation, 4),
            risk_score=risk_score,
            risk_level=risk_level,
            explanations=explanations,
            model_version=self._model_version,
            is_cold_start=is_cold_start,
        )

        logger.info(
            "prediction_completed",
            extra={
                "risk_level": risk_level,
                "model_version": self._model_version,
                "is_cold_start": is_cold_start,
                "is_replay": is_replay,
            },
        )

        details: Dict[str, Any] = {
            "variant": CURRENT_VARIANT,
            "model_version": self._model_version,
            "feature_contract": dict(self._feature_contract),
            "policy_version": self._policy_info.get("thresholds_version"),
            "calibrator_enabled": False,
            "fraud_probability": fraud_probability,
            "anomaly_score": anomaly_score,
            "behavioral_deviation": behavioral_deviation,
            "is_cold_start": is_cold_start,
            "meta_score": None,
            "meta_input_order": [],
        }
        return result, details

    def _predict_candidate(
        self, transaction: TransactionInput
    ) -> Tuple[PredictionOutput, Dict[str, Any]]:
        """Flujo 19 features -> base -> IF -> meta -> respuesta HTTP.

        El score del meta-modelo es informativo: no entra en ``RiskFusionEngine``
        y no modifica bandas, umbrales ni acciones. No se actualizan perfiles
        ni se escribe en los artefactos del release actual.
        """
        if self._candidate is None:
            raise RuntimeError("Candidato s08@e18 no cargado; rechazando la peticion.")

        scored = self._candidate.score(transaction)
        fraud_probability = float(scored["fraud_probability"])
        anomaly_score = float(scored["anomaly_score"])
        behavioral_deviation = float(scored["behavioral_deviation"])
        is_cold_start = bool(scored["is_cold_start"])
        meta_score = float(scored["meta_score"])

        # Politica servida sin cambios: mismos pesos, bandas y umbrales.
        risk_result = self._risk_engine.evaluate(
            fraud_probability=fraud_probability,
            anomaly_score=anomaly_score,
            behavioral_deviation=behavioral_deviation,
            is_cold_start=is_cold_start,
        )
        risk_score = risk_result["risk_score"]
        risk_level = risk_result["risk_level"]
        anomaly_alert = risk_result["anomaly_alert"]

        explanations = [
            "Candidate s08@e18 score computed; served policy and actions unchanged."
        ]

        result = PredictionOutput(
            transaction_id=transaction.transaction_id,
            fraud_probability=round(fraud_probability, 4),
            anomaly_score=round(anomaly_score, 4),
            anomaly_alert=anomaly_alert,
            behavioral_deviation=round(behavioral_deviation, 4),
            risk_score=risk_score,
            risk_level=risk_level,
            explanations=explanations,
            model_version=self._model_version,
            is_cold_start=is_cold_start,
        )

        # Solo se registra el id para idempotencia; no se escriben perfiles.
        self._processed_tx_ids.add(transaction.transaction_id)
        self._prediction_count += 1

        # Observabilidad sin datos personales: ni user_id, ni amount, ni id.
        logger.info(
            "candidate_prediction_completed",
            extra={
                "variant": CANDIDATE_VARIANT,
                "artifact_version": self._model_version,
                "base_feature_count": len(scored["base_feature_order"]),
                "meta_input_count": len(scored["meta_input_order"]),
                "policy_active": True,
                "policy_version": self._policy_info.get("thresholds_version"),
                "calibrator_enabled": False,
                "risk_score": risk_score,
                "risk_level": risk_level,
                "is_cold_start": is_cold_start,
            },
        )

        details: Dict[str, Any] = {
            "variant": CANDIDATE_VARIANT,
            "model_version": self._model_version,
            "feature_contract": dict(self._feature_contract),
            "policy_version": self._policy_info.get("thresholds_version"),
            "calibrator_enabled": False,
            "fraud_probability": fraud_probability,
            "anomaly_score": anomaly_score,
            "behavioral_deviation": behavioral_deviation,
            "is_cold_start": is_cold_start,
            "base_feature_order": list(scored["base_feature_order"]),
            "meta_input_order": list(scored["meta_input_order"]),
            "meta_score": meta_score,
        }
        return result, details

    def _generate_fallback_explanations(self, transaction, behavioral, velocity, risk_level, is_cold_start=False):
        explanations = []
        if behavioral.get("is_new_device", 0) == 1 and not is_cold_start:
            explanations.append("First transaction from this device")
        if behavioral.get("is_new_country", 0) == 1 and not is_cold_start:
            explanations.append(f"Country {transaction.country} not in user's recent history")
        if (abs(behavioral.get("amount_z_score", 0)) > 2 and not is_cold_start
                and behavioral.get("amount_ratio_to_avg", 1.0) > 1.0):
            ratio = behavioral.get("amount_ratio_to_avg", 1.0)
            explanations.append(f"Amount {ratio:.1f}x above user average")
        if velocity.get("tx_count_5min", 0) >= 3:
            n = int(velocity["tx_count_5min"])
            explanations.append(f"{n} transactions in the last 5 minutes")
        if behavioral.get("is_new_merchant", 0) == 1 and not is_cold_start:
            explanations.append("Merchant not in user's recent history")
        if not explanations:
            if risk_level in ("HIGH", "CRITICAL"):
                explanations = ["Multiple risk indicators detected"]
            else:
                explanations = ["Transaction within acceptable risk parameters"]
        return explanations[:3]

    def save_profiles(self) -> None:
        """Persiste los perfiles de comportamiento a disco (Option C)."""
        if self._behavioral_profiler is None:
            return
        try:
            path = getattr(self, "_profiles_path", None)
            if path is None:
                return
            self._behavioral_profiler.save(path)
        except Exception as e:
            print(f"[Service] WARNING: Failed to save profiles: {e}")

    def rebuild_profiles_from_csv(self, csv_path: str) -> None:
        """Reconstruye perfiles desde un CSV de transacciones (fallback si pickle missing)."""
        try:
            df = pd.read_csv(csv_path)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            profiler = BehavioralProfiler()
            profiler.fit_transform(df, window_days=self._config.features.behavioral_window_days if self._config else 30)
            self._behavioral_profiler = profiler
            self.save_profiles()
            print(f"[Service] Profiles rebuilt from {csv_path} ({profiler.user_count} users).")
        except Exception as e:
            print(f"[Service] WARNING: Failed to rebuild profiles from CSV: {e}")

    def switch_to_current(self) -> "FraudDetectionService":
        """Reversión explícita al release servido, sin activar el candidato.

        Si la recarga falla, el objeto queda marcado como no listo: no se
        conserva el candidato como fallback silencioso.
        """
        try:
            version = (
                self._config.model_version
                if self._config is not None
                else "3.0.0"
            )
            type(self)._load_current(self, version=version, artifacts_dir=None)
        except Exception:
            self._is_ready = False
            self._artifact_state = {
                "status": "load_error",
                "artifact_version": self._model_version,
                "files": {},
                "load_error": "rollback_to_current_failed",
            }
            raise
        return self

    @property
    def is_ready(self) -> bool:
        return self._is_ready

    @property
    def model_version(self) -> str:
        return self._model_version

    @property
    def active_variant(self) -> str:
        return self._active_variant

    @property
    def feature_contract(self) -> Dict[str, Any]:
        return dict(self._feature_contract)

    @property
    def policy_info(self) -> Dict[str, Any]:
        return dict(self._policy_info)

    @property
    def artifact_state(self) -> Dict[str, Any]:
        return dict(self._artifact_state)
