"""Contexto temporal aislado para analisis por lote (demo secuencial).

Este modulo mantiene en memoria dos historiales por usuario, efimeros y
desacoplados del ``BehavioralProfiler`` compartido del servicio:

- ``velocity``: toda inferencia exitosa se registra despues de puntuar.
- ``perfil de comportamiento``: solo se actualiza tras decision LOW/MEDIUM sin
  ``anomaly_alert``, siguiendo la politica existente de anti-envenenamiento.

No consulta etiquetas (``is_fraud`` u otras) en ningun punto. Las ventanas y
formulas son las ya implementadas en ``UserProfile``, ``BehavioralProfiler`` y
``compute_velocity_for_inference``.
"""

from __future__ import annotations

from datetime import timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from src.behavioral.profile import UserProfile
from src.behavioral.deviation import compute_behavioral_features
from src.behavioral.profiler import BehavioralProfiler
from src.features.temporal_features import compute_velocity_for_inference


class BatchFeatureContext:
    """Estado temporal por lote. Nuevo por peticion; nunca comparte ni persiste."""

    def __init__(
        self,
        *,
        global_profile: Optional[UserProfile] = None,
        cold_start_min_tx: Optional[int] = None,
    ) -> None:
        self._global_profile = global_profile
        self._cold_start_min_tx = (
            cold_start_min_tx
            if cold_start_min_tx is not None
            else BehavioralProfiler.COLD_START_MIN_TX
        )
        # Historial de comportamiento anti-envenenado (solo LOW/MEDIUM sin alerta).
        self._behavioral_profiles: Dict[str, UserProfile] = {}
        # Historial de velocity (toda inferencia exitosa).
        self._velocity_events: Dict[str, List[Dict[str, Any]]] = {}
        self._discarded = False

    # ------------------------------------------------------------------ utils

    @staticmethod
    def _to_timestamp(value: Any) -> pd.Timestamp:
        if isinstance(value, pd.Timestamp):
            ts = value
        elif isinstance(value, str):
            ts = pd.to_datetime(value, utc=True)
        else:
            ts = pd.Timestamp(value)
        if getattr(ts, "tzinfo", None) is None:
            ts = ts.tz_localize(timezone.utc)
        else:
            ts = ts.tz_convert(timezone.utc)
        return ts

    @staticmethod
    def _extract_transaction(transaction: Any) -> Dict[str, Any]:
        if isinstance(transaction, dict):
            data = transaction
        elif hasattr(transaction, "model_dump"):
            data = transaction.model_dump()
        else:
            data = {}
            for name in (
                "user_id",
                "amount",
                "timestamp",
                "country",
                "device_id",
                "merchant_id",
                "transaction_id",
            ):
                if hasattr(transaction, name):
                    data[name] = getattr(transaction, name)
        return data

    def _resolve_fields(
        self,
        transaction: Any = None,
        user_id: Any = None,
        amount: Any = None,
        timestamp: Any = None,
        country: Any = None,
        device_id: Any = None,
        merchant_id: Any = None,
    ) -> Dict[str, Any]:
        # Si el primer posicional no es un user_id textual, se interpreta como
        # transaccion completa (dict/objeto) y se ignoran campos de etiqueta.
        if (
            transaction is None
            and not isinstance(user_id, str)
            and amount is None
            and timestamp is None
            and country is None
            and device_id is None
            and merchant_id is None
            and user_id is not None
        ):
            transaction = user_id
            user_id = None

        if transaction is not None:
            data = self._extract_transaction(transaction)
            user_id = data.get("user_id", user_id)
            amount = data.get("amount", amount)
            timestamp = data.get("timestamp", timestamp)
            country = data.get("country", country)
            device_id = data.get("device_id", device_id)
            merchant_id = data.get("merchant_id", merchant_id)

        return {
            "user_id": user_id,
            "amount": amount,
            "timestamp": timestamp,
            "country": country,
            "device_id": device_id,
            "merchant_id": merchant_id,
        }

    # ----------------------------------------------------------- behavioral

    def get_behavioral_features(
        self,
        user_id: Any = None,
        amount: Any = None,
        timestamp: Any = None,
        country: Any = None,
        device_id: Any = None,
        merchant_id: Any = None,
        *,
        transaction: Any = None,
        cold_start_min_tx: Optional[int] = None,
        **_: Any,
    ) -> Dict[str, Any]:
        """Construye las features de comportamiento usando solo historial previo."""
        fields = self._resolve_fields(
            transaction=transaction,
            user_id=user_id,
            amount=amount,
            timestamp=timestamp,
            country=country,
            device_id=device_id,
            merchant_id=merchant_id,
        )
        user_id = fields["user_id"]
        amount = float(fields["amount"])
        ts = self._to_timestamp(fields["timestamp"])
        country = str(fields["country"])
        device_id = str(fields["device_id"])
        merchant_id = str(fields["merchant_id"])

        threshold = (
            cold_start_min_tx
            if cold_start_min_tx is not None
            else self._cold_start_min_tx
        )

        profile = self._behavioral_profiles.get(str(user_id))
        is_cold = profile is None or profile.tx_count < threshold
        if is_cold:
            profile = self._global_profile
            if profile is None:
                profile = UserProfile(user_id="__fallback__")

        features = compute_behavioral_features(
            profile=profile,
            amount=amount,
            timestamp=ts,
            country=country,
            device_id=device_id,
            merchant_id=merchant_id,
            cold_start_min_tx=threshold,
        )
        # Conserva el comportamiento de cold start del repositorio: en cold start
        # no se afirma novedad ni desviacion medible.
        if is_cold:
            features["is_new_device"] = 0.0
            features["is_new_country"] = 0.0
            features["is_new_merchant"] = 0.0
            features["behavioral_deviation"] = 0.0
        features["is_cold_start"] = bool(is_cold)
        return features

    def update_profile(
        self,
        user_id: Any = None,
        amount: Any = None,
        timestamp: Any = None,
        country: Any = None,
        device_id: Any = None,
        merchant_id: Any = None,
        risk_level: Any = None,
        *,
        transaction: Any = None,
        anomaly_alert: bool = False,
        **kwargs: Any,
    ) -> None:
        """Aplica la decision posterior al perfil de comportamiento (solo LOW/MEDIUM)."""
        if risk_level is None:
            risk_level = kwargs.get("risk_level")
        if "anomaly_alert" in kwargs:
            anomaly_alert = bool(kwargs.get("anomaly_alert", anomaly_alert))

        fields = self._resolve_fields(
            transaction=transaction,
            user_id=user_id,
            amount=amount,
            timestamp=timestamp,
            country=country,
            device_id=device_id,
            merchant_id=merchant_id,
        )
        # risk_level/anomaly_alert pueden venir dentro de la transaccion; si no,
        # se respetan los argumentos explicitos.
        if risk_level is None and isinstance(transaction, dict):
            risk_level = transaction.get("risk_level")
            anomaly_alert = bool(transaction.get("anomaly_alert", anomaly_alert))
        elif risk_level is None and transaction is not None and hasattr(transaction, "risk_level"):
            risk_level = getattr(transaction, "risk_level", None)
            anomaly_alert = bool(getattr(transaction, "anomaly_alert", anomaly_alert))

        if risk_level not in ("LOW", "MEDIUM"):
            return
        if bool(anomaly_alert):
            return

        user_id = str(fields["user_id"])
        amount = float(fields["amount"])
        ts = self._to_timestamp(fields["timestamp"])
        country = str(fields["country"])
        device_id = str(fields["device_id"])
        merchant_id = str(fields["merchant_id"])

        if user_id not in self._behavioral_profiles:
            self._behavioral_profiles[user_id] = UserProfile(user_id=user_id)
        self._behavioral_profiles[user_id].update(
            amount=amount,
            timestamp=ts,
            country=country,
            device_id=device_id,
            merchant_id=merchant_id,
        )

    def apply_decision(self, *args: Any, **kwargs: Any) -> None:
        """Alias semantico para aplicar la decision posterior."""
        self.update_profile(*args, **kwargs)

    def apply_behavioral_update(self, *args: Any, **kwargs: Any) -> None:
        self.update_profile(*args, **kwargs)

    # -------------------------------------------------------------- velocity

    def get_velocity_features(
        self,
        user_id: Any = None,
        current_timestamp: Any = None,
        current_amount: float = 0.0,
        current_merchant: Any = None,
        current_country: Any = None,
        *,
        transaction: Any = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Construye features de velocity usando solo eventos anteriores."""
        # Compatibilidad con firma de transaccion completa.
        if (
            transaction is None
            and not isinstance(user_id, str)
            and current_timestamp is None
            and current_amount in (0, 0.0)
            and current_merchant is None
            and current_country is None
            and user_id is not None
        ):
            transaction = user_id
            user_id = None

        if transaction is not None:
            fields = self._resolve_fields(transaction=transaction)
            user_id = fields["user_id"]
            current_timestamp = fields["timestamp"]
            current_amount = fields["amount"]
            current_merchant = fields["merchant_id"]
            current_country = fields["country"]

        if current_timestamp is None:
            current_timestamp = kwargs.get("timestamp")
        if current_merchant is None:
            current_merchant = kwargs.get("merchant_id")
        if current_country is None:
            current_country = kwargs.get("country")
        if current_amount is None:
            current_amount = kwargs.get("amount", 0.0)

        user_id = str(user_id)
        ts = self._to_timestamp(current_timestamp)
        events = self._velocity_events.get(user_id, [])
        if not events:
            history = pd.DataFrame(
                columns=["timestamp", "amount", "merchant_id", "country"]
            )
        else:
            history = pd.DataFrame(events)

        return compute_velocity_for_inference(
            user_history=history,
            current_timestamp=ts,
            current_amount=float(current_amount),
            current_merchant=str(current_merchant),
            current_country=None if current_country is None else str(current_country),
        )

    def add_velocity_event(
        self,
        user_id: Any = None,
        amount: Any = None,
        timestamp: Any = None,
        country: Any = None,
        merchant_id: Any = None,
        *,
        transaction: Any = None,
        **kwargs: Any,
    ) -> None:
        """Registra una inferencia exitosa en el historial de velocity."""
        fields = self._resolve_fields(
            transaction=transaction,
            user_id=user_id,
            amount=amount,
            timestamp=timestamp,
            country=country,
            device_id=kwargs.get("device_id"),
            merchant_id=merchant_id,
        )
        if fields["merchant_id"] is None:
            fields["merchant_id"] = kwargs.get("merchant_id")
        if fields["country"] is None:
            fields["country"] = kwargs.get("country")

        user_id = str(fields["user_id"])
        ts = self._to_timestamp(fields["timestamp"])
        self._velocity_events.setdefault(user_id, []).append(
            {
                "timestamp": ts,
                "amount": float(fields["amount"]),
                "merchant_id": str(fields["merchant_id"]),
                "country": str(fields["country"]),
            }
        )

    def record_velocity(self, *args: Any, **kwargs: Any) -> None:
        self.add_velocity_event(*args, **kwargs)

    def register_velocity_event(self, *args: Any, **kwargs: Any) -> None:
        self.add_velocity_event(*args, **kwargs)

    # ------------------------------------------------------------- cold start

    def is_cold_start(self, user_id: Any = None, *, transaction: Any = None, **_: Any) -> bool:
        if transaction is not None:
            fields = self._resolve_fields(transaction=transaction)
            user_id = fields["user_id"]
        if user_id is None:
            return True
        profile = self._behavioral_profiles.get(str(user_id))
        if profile is None:
            return True
        return profile.tx_count < self._cold_start_min_tx

    def cold_start(self, *args: Any, **kwargs: Any) -> bool:
        return self.is_cold_start(*args, **kwargs)

    # --------------------------------------------------------------- discard

    def discard(self) -> None:
        self._behavioral_profiles.clear()
        self._velocity_events.clear()
        self._global_profile = None
        self._discarded = True

    def close(self) -> None:
        self.discard()

    def reset(self) -> None:
        self.discard()

    def clear(self) -> None:
        self.discard()

    # ------------------------------------------------------- ordering helper

    @staticmethod
    def sort_events(events: Any) -> List[Any]:
        """Orden estable por (timestamp, transaction_id); no cambia entradas."""
        def key(item: Any) -> Any:
            if isinstance(item, dict):
                ts = item.get("timestamp")
                tid = item.get("transaction_id", "")
            else:
                ts = getattr(item, "timestamp", None)
                tid = getattr(item, "transaction_id", "")
            return (BatchFeatureContext._to_timestamp(ts), str(tid))

        return sorted(list(events), key=key)

    # -------------------------------------------------------- context manager

    def __enter__(self) -> "BatchFeatureContext":
        return self

    def __exit__(self, *exc: Any) -> bool:
        self.discard()
        return False

    # -------------------------------------------------------------- aliases

    # Behavioral aliases
    build_behavioral_features = get_behavioral_features
    previous_behavioral_features = get_behavioral_features
    behavioral_features = get_behavioral_features
    compute_behavioral_features = get_behavioral_features

    # Velocity aliases
    build_velocity_features = get_velocity_features
    velocity_features = get_velocity_features
    compute_velocity = get_velocity_features
    compute_velocity_features = get_velocity_features

    # Update aliases
    update_behavioral_profile = update_profile
    apply_post_decision = update_profile

    # Cold-start aliases
    is_cold = is_cold_start

    @property
    def discarded(self) -> bool:
        return self._discarded
