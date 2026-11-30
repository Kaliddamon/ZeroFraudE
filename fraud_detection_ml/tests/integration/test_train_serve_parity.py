"""
tests/integration/test_train_serve_parity.py
=============================================
Tests de paridad entre features de entrenamiento (batch) e inferencia (serve).

Verifica que el mismo historial produce el mismo vector de 25 features
en ambas rutas, sin información futura.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
sys_path_inserted = False
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import ARTIFACTS_DIR
from src.features.feature_pipeline import MODEL_FEATURES
from src.features.feature_pipeline import build_feature_vector_inference
from src.features.transaction_features import add_transaction_features
from src.features.temporal_features import add_velocity_features_batch, compute_velocity_for_inference
from src.behavioral.profiler import BehavioralProfiler
from src.behavioral.deviation import compute_behavioral_features
from src.inference.service import FraudDetectionService
from src.validation.schemas import TransactionInput


@pytest.fixture(scope="module")
def artifacts_version():
    return "3.0.0"


def _build_mini_history():
    """Construye un historial sintético determinista de 10 transacciones."""
    rows = []
    base = datetime(2023, 6, 1, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(10):
        rows.append({
            "user_id": "U_TEST",
            "amount": 100.0 + i * 10,
            "timestamp": base + timedelta(hours=i),
            "country": "US",
            "device_id": "DEV-001" if i < 5 else "DEV-002",
            "merchant_id": "MERCH-001",
            "is_fraud": 0,
        })
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


class TestVelocityParity:
    def test_velocity_features_match(self):
        """Velocity features deben coincidir entre batch e inferencia."""
        df = _build_mini_history()
        # Batch
        df_batch = add_velocity_features_batch(df.copy())
        # Inference: usar historial de las primeras 9 para predecir la 10a
        history = df.iloc[:9].copy()
        current = df.iloc[9]
        ts = pd.to_datetime(current["timestamp"], utc=True)
        user_history = pd.DataFrame({
            "timestamp": pd.to_datetime(history["timestamp"], utc=True),
            "amount": history["amount"].tolist(),
            "merchant_id": history["merchant_id"].tolist(),
            "country": history["country"].tolist(),
        })
        vel_inf = compute_velocity_for_inference(
            user_history=user_history,
            current_timestamp=ts,
            current_amount=current["amount"],
            current_merchant=current["merchant_id"],
            current_country=current["country"],
        )
        # Comparar con batch para la última fila
        last_batch = df_batch.iloc[9]
        assert vel_inf["tx_count_5min"] == int(last_batch["tx_count_5min"])
        assert vel_inf["tx_count_1h"] == int(last_batch["tx_count_1h"])
        assert vel_inf["tx_count_24h"] == int(last_batch["tx_count_24h"])


class TestBehavioralParity:
    def test_behavioral_features_match(self):
        """Behavioral features deben coincidir entre batch e inferencia."""
        df = _build_mini_history()
        profiler = BehavioralProfiler()
        df_batch = profiler.fit_transform(df.copy(), window_days=30)
        # Inference: usar perfil construido con las primeras 9 transacciones
        profiler2 = BehavioralProfiler()
        _ = profiler2.fit_transform(df.iloc[:9].copy(), window_days=30)
        last = df.iloc[9]
        ts = pd.to_datetime(last["timestamp"], utc=True)
        features = profiler2.get_behavioral_features(
            user_id=last["user_id"],
            amount=last["amount"],
            timestamp=ts,
            country=last["country"],
            device_id=last["device_id"],
            merchant_id=last["merchant_id"],
        )
        # Comparar features clave
        for col in ["user_avg_amount_30d", "user_std_amount_30d", "amount_z_score",
                    "amount_ratio_to_avg", "is_new_device", "is_new_country",
                    "is_new_merchant", "user_tx_count_30d"]:
            batch_val = df_batch.iloc[9][col]
            inf_val = features[col]
            assert abs(float(batch_val) - float(inf_val)) < 1e-4, \
                f"Mismatch in {col}: batch={batch_val}, inference={inf_val}"


class TestDeterminism:
    def test_same_input_same_output(self, artifacts_version):
        """Dos instancias del servicio producen el mismo resultado."""
        svc1 = FraudDetectionService.load(version=artifacts_version)
        svc2 = FraudDetectionService.load(version=artifacts_version)
        tx = TransactionInput(
            transaction_id="det-001",
            user_id="U02797",
            amount=15.00,
            timestamp="2023-12-27T14:00:00Z",
            country="GB",
            device_id="D06611",
            merchant_id="M0129",
        )
        r1 = svc1.predict(tx)
        r2 = svc2.predict(tx)
        assert r1.fraud_probability == r2.fraud_probability
        assert r1.risk_level == r2.risk_level
        assert r1.anomaly_score == r2.anomaly_score


class TestColdStart:
    def test_cold_start_no_nan(self, artifacts_version):
        """Primera transacción de usuario nuevo no produce NaN/Inf."""
        svc = FraudDetectionService.load(version=artifacts_version)
        tx = TransactionInput(
            transaction_id="cold-001",
            user_id="NEVER_SEEN_USER_XYZ",
            amount=500.00,
            timestamp="2023-12-27T14:00:00Z",
            country="US",
            device_id="DEV-NEW",
            merchant_id="MERCH-NEW",
        )
        result = svc.predict(tx)
        assert result.is_cold_start is True
        import math
        assert not math.isnan(result.fraud_probability)
        assert not math.isinf(result.fraud_probability)
        assert result.risk_level in ("LOW", "MEDIUM", "HIGH", "CRITICAL")