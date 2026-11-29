"""Verificacion tecnica de inferencia de s08@e18 en ruta aislada de laboratorio.

No usa etiquetas en la inferencia, no evalua el test sellado y no modifica
umbrales. El servicio productivo se ejecuta sobre una copia temporal de
artifacts/3.0.0 para que su persistencia de perfiles no altere el release.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
OUT = ML / "artifacts" / "s08_e18_lab_0.1.0"
EVIDENCE = Path(__file__).resolve().parent
RELEASE = ML / "artifacts" / "3.0.0"
RUN_ID = "s08_meta_logistic_oof__63aa74ef74ed"
TOL = 1e-12
SHIFT_CRITERION = (
    "shift_grave si |delta_p50|>0.20 o |delta_p95|>0.20 o "
    "|fraccion_bin0_serving - fraccion_bin0_estudio|>0.30. "
    "Nota: la distribucion RM-05 no almacena p90; se usa p95 como cuantil de cola."
)
FIELDS = ("transaction_id", "user_id", "amount", "timestamp", "country", "device_id", "merchant_id")

sys.path.insert(0, str(ML))
from src.inference.lab_s08_runtime import BASE_FEATURES, LabS08Runtime  # noqa: E402
from src.inference.service import FraudDetectionService  # noqa: E402
from src.validation.schemas import TransactionInput  # noqa: E402


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest_tree(path: Path) -> str:
    rows = []
    for item in sorted(path.rglob("*")):
        if item.is_file():
            rows.append({"path": item.relative_to(path).as_posix(), "sha256": sha(item)})
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def summary(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=float)
    quantiles = {str(q): float(np.quantile(x, q)) for q in (0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 1)}
    return {
        "n": int(len(x)),
        "min": float(x.min()),
        "max": float(x.max()),
        "mean": float(x.mean()),
        "std": float(x.std()),
        "quantiles": quantiles,
        "equal_width_10_bin_counts": [int(v) for v in np.histogram(x, bins=np.linspace(0, 1, 11))[0]],
    }


runtime = LabS08Runtime.load(OUT)
release_digest_before = digest_tree(RELEASE)

# Fixtures sin etiquetas: 240 filas de val_select; se leen solo columnas de entrada.
saved = pd.read_csv(ML / "experiments/lab_runs" / RUN_ID / "predictions_val.csv")
selected_ids = saved.loc[saved["partition"] == "val_select", "transaction_id"].head(240).astype(str).tolist()
expected_by_id = dict(zip(
    saved.loc[saved["partition"] == "val_select", "transaction_id"].astype(str),
    saved.loc[saved["partition"] == "val_select", "score"].astype(float),
))
raw = pd.read_csv(ML / "data/raw/synthetic_transactions.csv", usecols=list(FIELDS))
raw["transaction_id"] = raw["transaction_id"].astype(str)
fixtures = []
for tx_id in selected_ids:
    row = raw.loc[raw["transaction_id"] == tx_id].iloc[0]
    strings = ("transaction_id", "user_id", "country", "device_id", "merchant_id", "timestamp")
    item = {field: str(row[field]) if field in strings else float(row[field]) for field in FIELDS}
    fixtures.append(item)
fixture_path = EVIDENCE / "fixtures_s08_sin_etiquetas.json"
fixture_path.write_text(json.dumps(fixtures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# A) Paridad de la ruta aislada sobre las mismas entradas sin etiquetas.
parity_scores = np.array([runtime.predict(item)["meta_score"] for item in fixtures], dtype=float)
parity_expected = np.array([expected_by_id[item["transaction_id"]] for item in fixtures], dtype=float)
parity_diff = np.abs(parity_scores - parity_expected)

# B) Serving real del release 3.0.0 sobre copia temporal; su salida se puntúa con el meta.
temp_root = Path(tempfile.mkdtemp(prefix="s08_release_copy_", dir=r"C:\Users\CRIST\AppData\Local\Temp\opencode"))
release_copy = temp_root / "3.0.0"
shutil.copytree(RELEASE, release_copy)
service = FraudDetectionService.load(version="3.0.0", artifacts_dir=str(release_copy))
servicing = []
serving_scores = []
service_signals = []
for item in fixtures:
    out = service.predict(TransactionInput(**item))
    scored = runtime.score_meta_signals(
        out.fraud_probability, out.anomaly_score, out.behavioral_deviation, int(out.is_cold_start)
    )
    serving_scores.append(scored["meta_score"])
    service_signals.append({
        "transaction_id": item["transaction_id"],
        "fraud_probability": out.fraud_probability,
        "anomaly_score": out.anomaly_score,
        "behavioral_deviation": out.behavioral_deviation,
        "is_cold_start": int(out.is_cold_start),
        "meta_score": scored["meta_score"],
    })
serving_scores = np.asarray(serving_scores, dtype=float)

# C) Distribucion registrada en el estudio (RM-05) y comparacion sin etiquetas.
study = json.loads((ROOT / "evidence/finalizacion/RM-05/distribucion_scores.json").read_text(encoding="utf-8"))
study_raw = study["score_distributions"]["val_select"]["raw"]
serving_summary = summary(serving_scores)
quantile_keys = sorted(
    set(serving_summary["quantiles"]) & set(study_raw["quantiles"]), key=float
)
delta = {
    key: float(serving_summary["quantiles"][key] - study_raw["quantiles"][key])
    for key in quantile_keys
}
frac_serving_bin0 = serving_summary["equal_width_10_bin_counts"][0] / len(serving_scores)
frac_study_bin0 = study_raw["equal_width_10_bin_counts"][0] / study_raw["n"]
delta["bin0_fraction"] = float(frac_serving_bin0 - frac_study_bin0)
tail_key = "0.95" if "0.95" in delta else quantile_keys[-1]
severe_shift = bool(
    abs(delta["0.5"]) > 0.20 or abs(delta[tail_key]) > 0.20 or abs(delta["bin0_fraction"]) > 0.30
)

# D) Estado de perfiles velocity en el release servido.
profiles = joblib.load(RELEASE / "behavior_profiles.pkl")["profiles"]
profile_state = {
    "n_profiles": int(len(profiles)),
    "with_velocity_timestamps": int(sum(1 for p in profiles.values() if p.get("velocity_timestamps"))),
    "with_recent_timestamps_only": int(sum(1 for p in profiles.values() if not p.get("velocity_timestamps") and p.get("recent_timestamps"))),
}
release_digest_after = digest_tree(RELEASE)

service_features = json.loads((RELEASE / "feature_config.json").read_text(encoding="utf-8"))
feature_discrepancy = {
    "service_feature_count": len(service_features),
    "candidate_feature_count": len(BASE_FEATURES),
    "service_only": [c for c in service_features if c not in BASE_FEATURES],
    "candidate_only_missing_in_service_vector": [c for c in BASE_FEATURES if c not in service_features],
    "service_uses_is_cold_start_in_vector": "is_cold_start" in service_features,
    "velocity_profile_state": profile_state,
    "note": "El servicio usa velocity_* si existe y cae a recent_* como fallback; el vector de 25 no contiene is_cold_start.",
}

result = {
    "id": "C-042/RM-20 integracion_s08 verificacion tecnica",
    "artifact_version": runtime.manifest["artifact_version"],
    "manifest_sha256": sha(OUT / "manifest.json"),
    "runtime_module": "fraud_detection_ml/src/inference/lab_s08_runtime.py",
    "labels_used_for_fitting": False,
    "val_confirm_labels_used_for_adjustment": False,
    "test_split_used": False,
    "thresholds_modified": False,
    "calibrator_enabled": False,
    "production_policy_active": False,
    "loaded_components": {
        "base": True,
        "base_sha256": runtime.manifest["files"]["fraud_model.joblib"],
        "if": True,
        "if_sha256": runtime.manifest["files"]["anomaly_model.joblib"],
        "meta": True,
        "meta_sha256": runtime.manifest["files"]["meta_model.joblib"],
        "calibrator_sha256": runtime.manifest["files"]["platt_s08_e18.joblib"],
    },
    "fixtures": {
        "path": str(fixture_path.relative_to(ROOT)),
        "sha256": sha(fixture_path),
        "n": len(fixtures),
        "source_partition": "val_select",
        "contains_labels": False,
    },
    "parity_path": {
        "n": int(len(parity_scores)),
        "max_abs_diff_vs_run": float(parity_diff.max()),
        "allclose_atol_1e-12": bool(np.allclose(parity_scores, parity_expected, rtol=0, atol=TOL)),
    },
    "serving_path": {
        "artifacts_source": "artifacts/3.0.0 copiado a directorio temporal; original no modificado",
        "service_output_rounding": "fraud_probability y anomaly_score redondeados a 4 decimales por PredictionOutput",
        "summary": serving_summary,
        "individual_scores": service_signals,
    },
    "study_reference": {
        "source": "evidence/finalizacion/RM-05/distribucion_scores.json",
        "partition": "val_select",
        "score_type": "raw s08@e18",
        "summary": study_raw,
    },
    "shift": {
        "criterion": SHIFT_CRITERION,
        "deltas": delta,
        "severe": severe_shift,
        "promotion_impediment": "SHIFT_OOF_SERVING_GRAVE" if severe_shift else None,
        "latency_measurement_blocked": False,
    },
    "feature_discrepancy": feature_discrepancy,
    "release_3_0_0_digest_before": release_digest_before,
    "release_3_0_0_digest_after": release_digest_after,
    "release_3_0_0_unchanged": release_digest_before == release_digest_after,
}
out_path = EVIDENCE / "verificacion_inferencia_s08.json"
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "loaded": result["loaded_components"],
    "fixtures": result["fixtures"]["n"],
    "parity": result["parity_path"],
    "serving_summary": serving_summary,
    "shift": result["shift"],
    "feature_discrepancy": feature_discrepancy,
    "release_unchanged": result["release_3_0_0_unchanged"],
    "output": str(out_path.relative_to(ROOT)),
}, ensure_ascii=False, indent=2))
