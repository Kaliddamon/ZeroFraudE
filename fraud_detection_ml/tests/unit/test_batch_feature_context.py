"""
tests/unit/test_batch_feature_context.py
=======================================
Tests unitarios para el contexto temporal aislado de analisis por lote.
"""

import pandas as pd
import pytest
from datetime import datetime, timedelta, timezone

from src.behavioral.profile import UserProfile
from src.behavioral.profiler import BehavioralProfiler
from src.inference.batch_feature_context import BatchFeatureContext


T0 = datetime(2023, 1, 1, 10, 0, tzinfo=timezone.utc)


def _ctx(global_profile=None):
    return BatchFeatureContext(global_profile=global_profile)


def test_first_event_user_cold_start():
    ctx = _ctx()
    features = ctx.get_behavioral_features(
        user_id="U1", amount=100.0, timestamp=T0,
        country="US", device_id="D1", merchant_id="M1",
    )
    assert features["is_cold_start"] is True
    assert features["behavioral_deviation"] == 0.0
    assert ctx.is_cold_start("U1") is True


def test_transition_to_non_cold_start_at_threshold():
    ctx = _ctx()
    # 5 actualizaciones aceptadas (LOW sin alerta) deben sacar de cold start.
    for i in range(5):
        ctx.update_profile(
            user_id="U1", amount=50.0,
            timestamp=T0 + timedelta(days=i),
            country="US", device_id="D1", merchant_id="M1",
            risk_level="LOW",
        )
    assert ctx.is_cold_start("U1") is False
    features = ctx.get_behavioral_features(
        user_id="U1", amount=50.0,
        timestamp=T0 + timedelta(days=5),
        country="US", device_id="D1", merchant_id="M1",
    )
    assert features["is_cold_start"] is False


def test_current_transaction_excluded_from_its_features():
    ctx = _ctx()
    ctx.add_velocity_event(
        user_id="U1", amount=10.0, timestamp=T0,
        country="US", merchant_id="M1",
    )
    # Mismo timestamp: debe excluirse (limite estricto timestamp < actual).
    vel = ctx.get_velocity_features(
        user_id="U1", current_timestamp=T0,
        current_amount=20.0, current_merchant="M2", current_country="US",
    )
    assert vel["tx_count_5min"] == 0
    assert vel["tx_count_24h"] == 0


def test_velocity_24h_window_and_lower_bound():
    ctx = _ctx()
    # Dentro de 24h pero fuera de 1h para amount_sum.
    ctx.add_velocity_event(
        user_id="U1", amount=7.0,
        timestamp=T0 - timedelta(hours=2),
        country="US", merchant_id="M1",
    )
    # Fuera de 24h (debe excluirse).
    ctx.add_velocity_event(
        user_id="U1", amount=99.0,
        timestamp=T0 - timedelta(hours=25),
        country="US", merchant_id="M1",
    )
    vel = ctx.get_velocity_features(
        user_id="U1", current_timestamp=T0,
        current_amount=1.0, current_merchant="Mx", current_country="US",
    )
    assert vel["tx_count_24h"] == 1
    assert vel["tx_count_1h"] == 0
    assert vel["amount_sum_1h"] == 0.0
    assert vel["unique_merchants_24h"] == 1


def test_equal_timestamps_do_not_influence_each_other():
    ctx = _ctx()
    t = T0
    # Registrar dos eventos simultaneos no debe hacer que uno vea al otro.
    ctx.add_velocity_event(user_id="U1", amount=1.0, timestamp=t, country="US", merchant_id="M1")
    ctx.add_velocity_event(user_id="U1", amount=2.0, timestamp=t, country="US", merchant_id="M2")
    for amt in (1.0, 2.0):
        vel = ctx.get_velocity_features(
            user_id="U1", current_timestamp=t,
            current_amount=amt, current_merchant="Mx", current_country="US",
        )
        assert vel["tx_count_24h"] == 0


def test_velocity_updates_for_all_risk_levels():
    ctx = _ctx()
    for level in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        ctx.add_velocity_event(
            user_id="U1", amount=10.0,
            timestamp=T0, country="US", merchant_id="M1",
        )
    # 4 eventos registrados; al consultar con timestamp posterior deben verse.
    later = T0 + timedelta(minutes=1)
    vel = ctx.get_velocity_features(
        user_id="U1", current_timestamp=later,
        current_amount=1.0, current_merchant="Mx", current_country="US",
    )
    assert vel["tx_count_5min"] == 4


def test_behavioral_profile_updates_only_low_medium_without_alert():
    ctx = _ctx()
    base_ts = T0
    for level, alert in (("HIGH", False), ("CRITICAL", False), ("LOW", True), ("MEDIUM", True)):
        ctx.update_profile(
            user_id="U1", amount=10.0, timestamp=base_ts,
            country="US", device_id="D1", merchant_id="M1",
            risk_level=level, anomaly_alert=alert,
        )
        base_ts = base_ts + timedelta(days=1)
    # Ninguna de las anteriores debe haber actualizado el perfil.
    assert ctx.is_cold_start("U1") is True

    # LOW sin alerta actualiza.
    ctx.update_profile(
        user_id="U1", amount=10.0, timestamp=base_ts,
        country="US", device_id="D1", merchant_id="M1",
        risk_level="LOW", anomaly_alert=False,
    )
    # Un solo update no saca de cold start (umbral 5).
    assert ctx._behavioral_profiles["U1"].tx_count == 1

    # MEDIUM sin alerta tambien actualiza.
    ctx.update_profile(
        user_id="U1", amount=10.0, timestamp=base_ts + timedelta(days=1),
        country="US", device_id="D1", merchant_id="M1",
        risk_level="MEDIUM", anomaly_alert=False,
    )
    assert ctx._behavioral_profiles["U1"].tx_count == 2


def test_context_isolation():
    ctx_a = _ctx()
    ctx_b = _ctx()
    ctx_a.add_velocity_event(
        user_id="U1", amount=5.0, timestamp=T0, country="US", merchant_id="M1",
    )
    ctx_a.update_profile(
        user_id="U1", amount=5.0, timestamp=T0, country="US",
        device_id="D1", merchant_id="M1", risk_level="LOW",
    )
    # ctx_b no debe ver eventos de ctx_a.
    later = T0 + timedelta(minutes=1)
    vel_b = ctx_b.get_velocity_features(
        user_id="U1", current_timestamp=later,
        current_amount=1.0, current_merchant="Mx", current_country="US",
    )
    assert vel_b["tx_count_5min"] == 0
    assert ctx_b.is_cold_start("U1") is True


def test_labels_do_not_affect_features():
    ctx = _ctx()
    tx = {
        "user_id": "U1",
        "amount": 100.0,
        "timestamp": T0,
        "country": "US",
        "device_id": "D1",
        "merchant_id": "M1",
        "is_fraud": 1,
        "scenario": "fraud",
        "fraud_event_id": "evt-1",
    }
    features = ctx.get_behavioral_features(transaction=tx)
    # El contexto ignora etiquetas; el resultado es el de un primer evento.
    assert features["is_cold_start"] is True
    assert features["behavioral_deviation"] == 0.0

    ctx.add_velocity_event(transaction=tx)
    later = T0 + timedelta(minutes=1)
    vel = ctx.get_velocity_features(transaction={
        "user_id": "U1", "amount": 1.0, "timestamp": later,
        "country": "US", "device_id": "D1", "merchant_id": "Mx",
        "is_fraud": 0,
    })
    assert vel["tx_count_5min"] == 1


def test_global_profile_cold_start_preserved():
    gp = UserProfile(user_id="__global__")
    # Simula perfil global con entidades conocidas y tx_count alto.
    for i in range(10):
        gp.update(
            amount=50.0,
            timestamp=T0 + timedelta(days=i),
            country="US", device_id="D_GLOBAL", merchant_id="M_GLOBAL",
        )
    ctx = _ctx(global_profile=gp)
    features = ctx.get_behavioral_features(
        user_id="U_NEW", amount=50.0, timestamp=T0 + timedelta(days=20),
        country="US", device_id="D_GLOBAL", merchant_id="M_GLOBAL",
    )
    # Sigue siendo cold start para usuario sin historial externo.
    assert features["is_cold_start"] is True
    assert features["behavioral_deviation"] == 0.0
    assert features["is_new_device"] == 0.0


def test_discard_clears_state():
    ctx = _ctx()
    ctx.add_velocity_event(
        user_id="U1", amount=5.0, timestamp=T0, country="US", merchant_id="M1",
    )
    ctx.update_profile(
        user_id="U1", amount=5.0, timestamp=T0, country="US",
        device_id="D1", merchant_id="M1", risk_level="LOW",
    )
    ctx.discard()
    assert ctx._velocity_events == {}
    assert ctx._behavioral_profiles == {}
    assert ctx.discarded is True


def test_sort_events_stable():
    events = [
        {"transaction_id": "b", "timestamp": T0},
        {"transaction_id": "a", "timestamp": T0},
        {"transaction_id": "c", "timestamp": T0 + timedelta(minutes=1)},
    ]
    ordered = BatchFeatureContext.sort_events(events)
    assert [e["transaction_id"] for e in ordered] == ["a", "b", "c"]


def test_context_manager_discards():
    with _ctx() as ctx:
        ctx.add_velocity_event(
            user_id="U1", amount=1.0, timestamp=T0, country="US", merchant_id="M1",
        )
    assert ctx._velocity_events == {}
