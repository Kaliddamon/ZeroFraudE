"""Verificaciones acotadas del contrato de paridad s08@e18.

No usa el conjunto de test sellado ni val_confirm. Los únicos datos de
transacción son los fixtures sin etiquetas de RM-20.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ML_ROOT = ROOT / "fraud_detection_ml"
if str(ML_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_ROOT))

SPEC = importlib.util.spec_from_file_location(
    "verificar_paridad_s08",
    ROOT / "evidence" / "produccion" / "paridad" / "verificar_paridad.py",
)
assert SPEC is not None and SPEC.loader is not None
paridad = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(paridad)

from src.features.feature_pipeline import MODEL_FEATURES  # noqa: E402
from src.inference.lab_s08_runtime import BASE_FEATURES, META_INPUTS  # noqa: E402
from src.validation.schemas import PredictionOutput, TransactionInput  # noqa: E402


@pytest.fixture(scope="module")
def lab():
    return paridad.LabS08Runtime.load(paridad.LAB_DIR)


def test_hashes_congelados_no_cambiaron():
    assert paridad.verify_frozen_hashes() == []


def test_contrato_laboratorio_orden_y_cantidad(lab):
    manifest = lab.manifest
    contract = manifest["contract"]
    assert tuple(contract["base_features"]) == BASE_FEATURES
    assert contract["base_feature_count"] == 19
    assert tuple(contract["meta_inputs"]) == META_INPUTS
    assert contract["meta_input_count"] == 4
    assert manifest["artifact_version"] == paridad.LAB_ARTIFACT_VERSION
    assert manifest["production_policy_active"] is False
    assert manifest["calibrator"]["enabled"] is False


def test_ruta_productiva_no_registra_laboratorio():
    app_source = paridad.APP_SOURCE.read_text(encoding="utf-8")
    service_source = (ML_ROOT / "src" / "inference" / "service.py").read_text(encoding="utf-8")
    assert "LabS08Runtime" not in app_source
    assert "FraudDetectionService.load" in app_source
    assert "meta_model.joblib" not in service_source
    assert len(MODEL_FEATURES) == 25
    assert "is_cold_start" not in MODEL_FEATURES


def test_fixtures_sin_etiquetas():
    transactions, info = paridad.load_fixtures(None)
    assert info["total"] == 240
    assert info["seleccionados"] == 240
    assert all(isinstance(tx, TransactionInput) for tx in transactions)


def test_velocity_timestamps_iguales_y_exclusion_actual():
    control = paridad.velocity_control()
    assert control["inference"] == control["expected"]
    assert control["batch_current"] == control["expected"]


def test_ausentes_y_cold_start(tmp_path):
    lab = paridad.LabS08Runtime.load(paridad.LAB_DIR)
    tx = TransactionInput(
        transaction_id="PARIDAD-COLD-001",
        user_id="U_PARIDAD_AUSENTE",
        amount=32.08,
        timestamp="2023-04-16T07:51:32+00:00",
        country="BR",
        device_id="D_PARIDAD_AUSENTE",
        merchant_id="M_PARIDAD_AUSENTE",
    )
    deviation, cold = lab.auxiliary_signals(tx)
    assert int(cold) == 1
    assert float(deviation) == 0.0

    prod_copy = tmp_path / "3.0.0"
    paridad.copy_production_artifacts(prod_copy)
    service = paridad.FraudDetectionService.load(
        version="3.0.0", artifacts_dir=str(prod_copy)
    )
    result = service.predict(tx)
    assert result.is_cold_start is True
    assert result.behavioral_deviation == 0.0
    service.save_profiles()


def test_serializacion_http_no_expone_senales_internas():
    output_fields = set(PredictionOutput.model_fields)
    assert output_fields == {
        "transaction_id",
        "fraud_probability",
        "anomaly_score",
        "behavioral_deviation",
        "risk_score",
        "risk_level",
        "explanations",
        "model_version",
        "is_cold_start",
        "anomaly_alert",
    }
    assert "meta_score" not in output_fields
    assert "base_feature_order" not in output_fields
