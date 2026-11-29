"""Verificación acotada de paridad entre la ruta aislada s08@e18 y la ruta real.

No entrena, no recalibra, no abre el conjunto de test sellado y no usa
val_confirm. Solo consulta los fixtures sin etiquetas permitidos y artefactos
ya persistidos. La ruta productiva se carga desde una copia temporal de
artifacts/3.0.0 para no modificar perfiles versionados.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
ML_ROOT = ROOT / "fraud_detection_ml"
if str(ML_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_ROOT))

import pandas as pd  # noqa: E402

from src.anomaly.isolation_forest import FraudAnomalyDetector  # noqa: E402
from src.features.feature_pipeline import MODEL_FEATURES  # noqa: E402
from src.features.temporal_features import (  # noqa: E402
    add_velocity_features_batch,
    compute_velocity_for_inference,
)
from src.inference.lab_s08_runtime import BASE_FEATURES, LAB_ARTIFACT_VERSION, LabS08Runtime, META_INPUTS  # noqa: E402
from src.inference.service import FraudDetectionService  # noqa: E402
from src.models.lgbm_model import LightGBMFraudModel  # noqa: E402
from src.validation.schemas import PredictionOutput, TransactionInput  # noqa: E402

LAB_DIR = ML_ROOT / "artifacts" / "s08_e18_lab_0.1.0"
PROD_DIR = ML_ROOT / "artifacts" / "3.0.0"
FIXTURES = ROOT / "evidence" / "finalizacion" / "RM-20" / "integracion_s08" / "fixtures_s08_sin_etiquetas.json"
APP_SOURCE = ML_ROOT / "src" / "inference" / "app.py"
DEFAULT_OUT = ROOT / "evidence" / "produccion" / "paridad" / "resultados_paridad.json"

TOL_DIRECT = 1e-12
TOL_HTTP = 5e-5
TX_FIELDS = {
    "transaction_id", "user_id", "amount", "timestamp", "country", "device_id", "merchant_id"
}

FROZEN_HASHES = {
    "src/inference/lab_s08_runtime.py": "8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c",
    "src/inference/service.py": "a7cd7f60318ae1c009b0a80e8ed98d9a83a1502986c57fb0cae466fbf2411305",
    "src/inference/app.py": "6ade9e97dcf6eb3349f51b3320ee53f228c8d4917e2e9b5e5854fabddea784be",
    "src/features/feature_pipeline.py": "3c5d00136719bbf0ed7aa7fd995e9470aa335f2f902eca97743eafa03b46917a",
    "src/features/temporal_features.py": "0a97243773fd1a727a7e0f10d786f0a688d33c38aa504fb1dd77c3933349cac4",
    "src/behavioral/profiler.py": "2f15265312d4527f6f2072333c40898d59158fd3937288698e9bb145ff9736b0",
    "src/behavioral/profile.py": "e6e1381749cb5648e8d9809b947cde1431b0b820e7dd12eab5cc545c39f3eccb",
    "src/behavioral/deviation.py": "ee95cac75a4c730afe0c4c1ff0be4db346c1b2d5be78dfdc061c0ba37cbc9604",
    "src/risk/fusion.py": "2479f841f80f14b91061a0721e2bb0138afb3cc34cdce6371853020c59db3089",
    "src/validation/schemas.py": "5c228064b84b2fc14599852935c73f20ab6559312e89e6ea96a270499b20d3b1",
    "configs/thresholds.json": "cf27a9bad7edce573c7ef186812fca52b3caff329ddf3ce00be9f2e076945af7",
    "configs/risk_fusion.yaml": "b4890383f747718b6f7144c2d2a39eccd17e9b3a7702d2365f9c9e7a1b9460a9",
    "artifacts/s08_e18_lab_0.1.0/manifest.json": "27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8",
    "artifacts/s08_e18_lab_0.1.0/feature_config.json": "f885e03e5e24d0c2fe04b0590c770c11ac118b48292aabe6b2b98f87db6c1ac7",
    "artifacts/s08_e18_lab_0.1.0/behavior_profiles.pkl": "1ab558e35f9a71472204759241d2c82961558cc2cc93c322ed9a6cb3135c0c14",
    "artifacts/3.0.0/behavior_profiles.pkl": "6cacf472a966e78bf2e3c9a135a2534b36eedcdbd4f0fd8d5cdbc85102b82380",
    "evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json": "afa104373d8338927fb8b6776f7764c4d12717666507bd8ca5d6b961e1522036",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_frozen_hashes() -> list[dict[str, str]]:
    mismatches = []
    for rel, expected in FROZEN_HASHES.items():
        path = ROOT / rel if rel.startswith("evidence/") else ML_ROOT / rel
        actual = sha256_file(path) if path.is_file() else "AUSENTE"
        if actual != expected:
            mismatches.append({"archivo": rel, "esperado": expected, "observado": actual})
    return mismatches


def load_fixtures(limit: int | None) -> tuple[list[TransactionInput], dict[str, Any]]:
    raw = json.loads(FIXTURES.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("El archivo de fixtures no contiene una lista.")
    for i, row in enumerate(raw):
        if set(row) != TX_FIELDS:
            raise ValueError(f"Fixture {i} contiene campos inesperados: {sorted(set(row) ^ TX_FIELDS)}")
    selected = raw if limit is None else raw[:limit]
    transactions = [TransactionInput(**row) for row in selected]
    return transactions, {"total": len(raw), "seleccionados": len(transactions)}


def copy_production_artifacts(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(PROD_DIR.iterdir()):
        if path.is_file():
            shutil.copy2(path, destination / path.name)


def profiles_digest(profiler: Any) -> str:
    payload: dict[str, Any] = {}
    for user_id, profile in sorted(profiler._profiles.items()):
        item = profile.to_dict()
        for key in ("known_countries", "known_devices", "known_merchants"):
            item[key] = sorted(item[key])
        payload[str(user_id)] = item
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def profile_stats(profiler: Any) -> dict[str, int]:
    profiles = list(profiler._profiles.values())
    return {
        "users": len(profiles),
        "users_with_velocity_timestamps": sum(1 for p in profiles if getattr(p, "velocity_timestamps", None)),
        "users_with_recent_timestamps": sum(1 for p in profiles if getattr(p, "recent_timestamps", None)),
        "velocity_events": sum(len(getattr(p, "velocity_timestamps", []) or []) for p in profiles),
        "recent_events": sum(len(getattr(p, "recent_timestamps", []) or []) for p in profiles),
    }


def band_for_score(score: float, policy: dict[str, Any]) -> str:
    thresholds = policy.get("reference_thresholds") or {}
    for name in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        limits = thresholds.get(name)
        if not isinstance(limits, dict):
            continue
        lower, upper = limits.get("lower"), limits.get("upper")
        if lower is not None and upper is not None and lower <= score < upper:
            return name
    return "UNKNOWN"


def velocity_control() -> dict[str, Any]:
    """Ventanas con timestamps iguales y exclusión explícita de la fila actual."""
    t = pd.Timestamp("2023-05-01T12:00:00+00:00")
    history = pd.DataFrame([
        {"timestamp": t - timedelta(minutes=2), "amount": 20.0, "merchant_id": "M_A", "country": "BR"},
        {"timestamp": t - timedelta(minutes=1), "amount": 50.0, "merchant_id": "M_B", "country": "BR"},
        {"timestamp": t, "amount": 999.0, "merchant_id": "M_NOW", "country": "FR"},
    ])
    inference = compute_velocity_for_inference(
        user_history=history,
        current_timestamp=t,
        current_amount=10.0,
        current_merchant="M_NOW",
        current_country="FR",
    )
    batch = add_transaction_features_for_control(t)
    return {
        "expected": {
            "tx_count_5min": 2,
            "tx_count_1h": 2,
            "tx_count_24h": 2,
            "amount_sum_1h": 70.0,
            "unique_merchants_24h": 2,
            "unique_countries_24h": 1,
        },
        "inference": inference,
        "batch_current": batch,
    }


def add_transaction_features_for_control(t: pd.Timestamp) -> dict[str, Any]:
    frame = pd.DataFrame([
        {"timestamp": t - timedelta(minutes=2), "user_id": "U", "amount": 20.0, "merchant_id": "M_A", "country": "BR"},
        {"timestamp": t - timedelta(minutes=1), "user_id": "U", "amount": 50.0, "merchant_id": "M_B", "country": "BR"},
        {"timestamp": t, "user_id": "U", "amount": 10.0, "merchant_id": "M_NOW", "country": "FR"},
        {"timestamp": t, "user_id": "U", "amount": 10.0, "merchant_id": "M_NOW", "country": "FR"},
    ])
    result = add_velocity_features_batch(frame)
    row = result.iloc[2]
    return {
        "tx_count_5min": int(row["tx_count_5min"]),
        "tx_count_1h": int(row["tx_count_1h"]),
        "tx_count_24h": int(row["tx_count_24h"]),
        "amount_sum_1h": float(row["amount_sum_1h"]),
        "unique_merchants_24h": int(row["unique_merchants_24h"]),
        "unique_countries_24h": int(row["unique_countries_24h"]),
    }


def child_report(artifacts_dir: Path) -> dict[str, Any]:
    lab = LabS08Runtime.load(LAB_DIR)
    service = FraudDetectionService.load(version="3.0.0", artifacts_dir=str(artifacts_dir))
    profile_path = artifacts_dir / "behavior_profiles.pkl"
    return {
        "lab_ready": lab.ready,
        "lab_manifest_version": lab.manifest.get("artifact_version"),
        "lab_base_features": list(lab.build_base_features(TransactionInput(**{
            "transaction_id": "CHILD-LOAD-001",
            "user_id": "U01014",
            "amount": 32.08,
            "timestamp": "2023-04-16T07:51:32+00:00",
            "country": "BR",
            "device_id": "D06234",
            "merchant_id": "M0473",
        })).columns),
        "lab_meta_inputs": list(META_INPUTS),
        "product_ready": service.is_ready,
        "product_model_version": service.model_version,
        "product_model_features": list(service._fraud_model.feature_names or []),
        "product_profile_file_sha256": sha256_file(profile_path),
        "product_profiles_digest": profiles_digest(service._behavioral_profiler),
        "product_profile_stats": profile_stats(service._behavioral_profiler),
    }


def run_child(artifacts_dir: Path) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(prefix="paridad_child_", suffix=".json", delete=False) as handle:
        report_path = Path(handle.name)
    try:
        completed = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--mode",
                "child",
                "--artifacts-dir",
                str(artifacts_dir),
                "--report-file",
                str(report_path),
            ],
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            raise RuntimeError(f"Proceso hijo falló: {completed.stderr[-2000:]}")
        return json.loads(report_path.read_text(encoding="utf-8"))
    finally:
        report_path.unlink(missing_ok=True)


def compare_rows(
    lab: LabS08Runtime,
    service: FraudDetectionService,
    transactions: Iterable[TransactionInput],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, tx in enumerate(transactions):
        X = lab.build_base_features(tx)
        lab_fraud = float(lab._fraud_model.predict_proba(X)[0])
        lab_anomaly = float(lab._anomaly_detector.score_single(X))
        lab_deviation, lab_cold = lab.auxiliary_signals(tx)
        lab_meta = float(lab.score_meta_signals(lab_fraud, lab_anomaly, lab_deviation, lab_cold)["meta_score"])
        product = service.predict(tx)
        product_signals = (
            float(product.fraud_probability),
            float(product.anomaly_score),
            float(product.behavioral_deviation),
            int(product.is_cold_start),
        )
        product_meta = float(lab.score_meta_signals(*product_signals)["meta_score"])
        row = {
            "indice": index,
            "transaction_id": tx.transaction_id,
            "lab_fraud_probability": lab_fraud,
            "product_fraud_probability": float(product.fraud_probability),
            "abs_fraud_probability": abs(lab_fraud - float(product.fraud_probability)),
            "lab_anomaly_score": lab_anomaly,
            "product_anomaly_score": float(product.anomaly_score),
            "abs_anomaly_score": abs(lab_anomaly - float(product.anomaly_score)),
            "lab_behavioral_deviation": float(lab_deviation),
            "product_behavioral_deviation": float(product.behavioral_deviation),
            "abs_behavioral_deviation": abs(float(lab_deviation) - float(product.behavioral_deviation)),
            "lab_is_cold_start": int(lab_cold),
            "product_is_cold_start": int(product.is_cold_start),
            "lab_meta_score": lab_meta,
            "product_meta_score_from_serialized_signals": product_meta,
            "abs_meta_score": abs(lab_meta - product_meta),
            "lab_reference_band": band_for_score(lab_meta, lab._policy),
            "product_risk_level": product.risk_level,
            "product_risk_score": float(product.risk_score),
            "product_anomaly_alert": bool(product.anomaly_alert),
        }
        rows.append(row)

    fields = [
        "abs_fraud_probability", "abs_anomaly_score", "abs_behavioral_deviation", "abs_meta_score"
    ]
    summary = {
        field: {
            "max": max(float(row[field]) for row in rows) if rows else None,
            "n_above_tol": sum(float(row[field]) > TOL_HTTP for row in rows),
            "tolerance": TOL_HTTP,
        }
        for field in fields
    }
    summary["is_cold_start_mismatch"] = sum(
        row["lab_is_cold_start"] != row["product_is_cold_start"] for row in rows
    )
    summary["reference_band_mismatch"] = sum(
        row["lab_reference_band"] != row["product_risk_level"] for row in rows
    )
    return rows, summary


def parent_report(limit: int | None, out: Path) -> dict[str, Any]:
    frozen_before = verify_frozen_hashes()
    transactions, fixture_info = load_fixtures(limit)

    lab = LabS08Runtime.load(LAB_DIR)
    manifest = lab.manifest
    lab_contract = {
        "artifact_version": manifest.get("artifact_version"),
        "base_features": list(manifest.get("contract", {}).get("base_features") or []),
        "base_feature_count": manifest.get("contract", {}).get("base_feature_count"),
        "meta_inputs": list(manifest.get("contract", {}).get("meta_inputs") or []),
        "meta_input_count": manifest.get("contract", {}).get("meta_input_count"),
        "production_policy_active": manifest.get("production_policy_active"),
        "calibrator_enabled": (manifest.get("calibrator") or {}).get("enabled"),
    }

    with tempfile.TemporaryDirectory(prefix="paridad_s08_") as temp:
        prod_copy = Path(temp) / "3.0.0"
        copy_production_artifacts(prod_copy)
        profile_before = sha256_file(prod_copy / "behavior_profiles.pkl")
        service = FraudDetectionService.load(version="3.0.0", artifacts_dir=str(prod_copy))

        app_source = APP_SOURCE.read_text(encoding="utf-8")
        product_contract = {
            "model_version": service.model_version,
            "model_features": list(MODEL_FEATURES),
            "model_feature_count": len(MODEL_FEATURES),
            "fraud_model_feature_names": list(service._fraud_model.feature_names or []),
            "meta_model_loaded": getattr(service, "_meta_model", None) is not None,
            "app_registers_lab_runtime": "LabS08Runtime" in app_source,
            "app_loads_only_product_service": "FraudDetectionService.load" in app_source,
            "input_fields": list(TransactionInput.model_fields),
            "output_fields": list(PredictionOutput.model_fields),
        }

        rows, comparisons = compare_rows(lab, service, transactions)

        absent = transactions[0].model_copy(update={
            "transaction_id": "PARIDAD-AUSENTE-001",
            "user_id": "U_PARIDAD_AUSENTE",
            "device_id": "D_PARIDAD_AUSENTE",
            "merchant_id": "M_PARIDAD_AUSENTE",
        })
        lab_absent_deviation, lab_absent_cold = lab.auxiliary_signals(absent)
        product_absent = service.predict(absent)
        absent_case = {
            "lab_behavioral_deviation": float(lab_absent_deviation),
            "product_behavioral_deviation": float(product_absent.behavioral_deviation),
            "lab_is_cold_start": int(lab_absent_cold),
            "product_is_cold_start": int(product_absent.is_cold_start),
            "product_features_for_unknown_device_country_merchant": [
                float(product_absent.fraud_probability)
            ],
        }

        control = velocity_control()

        service.save_profiles()
        profile_after = sha256_file(prod_copy / "behavior_profiles.pkl")
        digest_after = profiles_digest(service._behavioral_profiler)
        child = run_child(prod_copy)

        frozen_after = verify_frozen_hashes()

    contract_differences = []
    if tuple(lab_contract["base_features"]) != tuple(BASE_FEATURES):
        contract_differences.append("base_features")
    if lab_contract["base_feature_count"] != 19:
        contract_differences.append("base_feature_count")
    if tuple(lab_contract["meta_inputs"]) != tuple(META_INPUTS):
        contract_differences.append("meta_inputs")
    if product_contract["model_feature_count"] != lab_contract["base_feature_count"]:
        contract_differences.append("serving_feature_count")
    if tuple(product_contract["model_features"]) != tuple(lab_contract["base_features"]):
        contract_differences.append("serving_feature_order")
    if not product_contract["app_registers_lab_runtime"]:
        contract_differences.append("app_route_not_registered")
    if product_contract["meta_model_loaded"]:
        contract_differences.append("unexpected_meta_model_in_service")
    if "meta_score" not in lab_contract and "meta_score" in product_contract["output_fields"]:
        contract_differences.append("output_schema_meta_score")

    restart_checks = {
        "profile_file_hash_before_predictions": profile_before,
        "profile_file_hash_after_save": profile_after,
        "profiles_digest_after_save": digest_after,
        "child_profile_file_hash": child["product_profile_file_sha256"],
        "child_profiles_digest": child["product_profiles_digest"],
        "profile_hash_roundtrip_ok": profile_after == child["product_profile_file_sha256"],
        "profile_values_roundtrip_ok": digest_after == child["product_profiles_digest"],
        "child_lab_features_ok": child["lab_base_features"] == list(BASE_FEATURES),
        "child_lab_meta_inputs_ok": child["lab_meta_inputs"] == list(META_INPUTS),
    }

    velocity_checks = {
        "inference_matches_expected": control["inference"] == control["expected"],
        "batch_current_row_matches_expected": control["batch_current"] == control["expected"],
        "control": control,
    }

    absent_checks = {
        "cold_start_exact": absent_case["lab_is_cold_start"] == absent_case["product_is_cold_start"],
        "deviation_within_tol": abs(
            absent_case["lab_behavioral_deviation"] - absent_case["product_behavioral_deviation"]
        ) <= TOL_HTTP,
        "detail": absent_case,
    }

    blocking = []
    if frozen_before:
        blocking.append("hash_congelado_modificado")
    if contract_differences:
        blocking.append("contrato_incompatible")
    for field, values in comparisons.items():
        if isinstance(values, dict) and values.get("n_above_tol"):
            blocking.append(f"salida_{field}")
        elif isinstance(values, int) and values:
            blocking.append(f"salida_{field}")
    if not velocity_checks["inference_matches_expected"] or not velocity_checks["batch_current_row_matches_expected"]:
        blocking.append("velocity_timestamps_iguales")
    if not absent_checks["cold_start_exact"] or not absent_checks["deviation_within_tol"]:
        blocking.append("ausentes_cold_start")
    if not restart_checks["profile_hash_roundtrip_ok"] or not restart_checks["profile_values_roundtrip_ok"]:
        blocking.append("carga_tras_reinicio")
    if not restart_checks["child_lab_features_ok"] or not restart_checks["child_lab_meta_inputs_ok"]:
        blocking.append("contrato_tras_reinicio")
    if frozen_after:
        blocking.append("hash_congelado_modificado_al_final")

    result = {
        "resultado": "BLOQUEADO" if blocking else "PARIDAD VERIFICADA",
        "motivos_bloqueo": sorted(set(blocking)),
        "tolerancias": {"directa": TOL_DIRECT, "serializada": TOL_HTTP},
        "fixtures": fixture_info,
        "hashes_congelados_antes": frozen_before,
        "hashes_congelados_despues": frozen_after,
        "contrato_laboratorio": lab_contract,
        "contrato_productivo": product_contract,
        "diferencias_contrato": contract_differences,
        "comparaciones_por_fixture": comparisons,
        "verificacion_velocity": velocity_checks,
        "verificacion_ausentes_cold_start": absent_checks,
        "verificacion_reinicio": restart_checks,
        "filas": rows,
        "child_report": child,
        "comando": "python evidence/produccion/paridad/verificar_paridad.py",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return {
        "resultado": result["resultado"],
        "motivos_bloqueo": result["motivos_bloqueo"],
        "diferencias_contrato": contract_differences,
        "comparaciones": comparisons,
        "salida": str(out),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["parent", "child"], default="parent")
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument("--report-file", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    if args.mode == "child":
        if args.artifacts_dir is None or args.report_file is None:
            raise SystemExit("--artifacts-dir y --report-file son obligatorios en modo child")
        report = child_report(args.artifacts_dir.resolve())
        args.report_file.write_text(
            json.dumps(report, ensure_ascii=False, default=str), encoding="utf-8"
        )
        return

    print(json.dumps(parent_report(args.limit, args.out), indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
