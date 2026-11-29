"""Preflight de C-042: verifica que el runtime aislado carga exactamente s08@e18.

Este script NO envia solicitudes de benchmark. Escribe preflight_s08.json antes
de que exista cualquier corrida de carga. Si passed=false, el benchmark no debe
ejecutarse.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
EVIDENCE = Path(__file__).resolve().parent
ARTIFACTS = ML / "artifacts" / "s08_e18_lab_0.1.0"
RUNTIME_MODULE = ML / "src/inference/lab_s08_runtime.py"
FIXTURES = ROOT / "evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json"
EXPECTED_BASE_FEATURES = (
    "amount_log", "hour_sin", "hour_cos", "day_of_week", "is_weekend", "is_night",
    "user_avg_amount_30d", "user_std_amount_30d", "amount_z_score", "amount_ratio_to_avg",
    "is_new_device", "is_new_country", "is_new_merchant", "user_tx_count_30d",
    "days_since_last_tx", "tx_count_24h", "unique_merchants_24h",
    "unique_countries_24h", "is_cold_start",
)
EXPECTED_META_INPUTS = (
    "logit(fraud_probability)", "anomaly_score", "behavioral_deviation", "is_cold_start",
)

sys.path.insert(0, str(ML))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


checks: list[dict] = []


def check(name: str, ok: bool, detail: str) -> None:
    checks.append({"check": name, "ok": bool(ok), "detail": detail})


start = datetime.now(timezone.utc).isoformat()
manifest_path = ARTIFACTS / "manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

# 1) Manifiesto y su autosello.
manifest_sidecar = (ARTIFACTS / "manifest.sha256").read_text(encoding="utf-8").strip()
check(
    "manifest.sha256",
    manifest_sidecar == sha(manifest_path),
    f"declarado={manifest_sidecar} real={sha(manifest_path)}",
)
check(
    "artifact_version",
    manifest.get("artifact_version") == "s08_e18_lab/0.1.0",
    f"valor={manifest.get('artifact_version')}",
)
check(
    "identidad_candidato",
    manifest.get("candidate", {}).get("run_id") == "s08_meta_logistic_oof__63aa74ef74ed"
    and manifest.get("candidate", {}).get("config_hash")
    == "bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066",
    "run_id y config_hash del manifiesto",
)

# 2) Hashes de todos los artefactos declarados.
hash_mismatches = []
for name, expected in sorted((manifest.get("files") or {}).items()):
    actual = sha(ARTIFACTS / name)
    if actual != expected:
        hash_mismatches.append({"file": name, "expected": expected, "actual": actual})
check(
    "hashes_de_artefactos",
    not hash_mismatches,
    f"{len(manifest.get('files') or {})} archivos verificados; discrepancias={hash_mismatches}",
)

# 3) Hash del código y versiones declaradas.
code_hash = sha(RUNTIME_MODULE)
declared_code_hash = manifest.get("code", {}).get("runtime_module_sha256")
check(
    "hash_del_codigo",
    code_hash == declared_code_hash,
    f"declarado={declared_code_hash} real={code_hash}",
)
versions = {
    "python": sys.version.split()[0],
    **{m: importlib.import_module(m).__version__ for m in ("sklearn", "lightgbm", "pandas", "numpy", "joblib", "scipy")},
}
declared_versions = {**manifest.get("code", {}).get("versions", {}), "python": manifest.get("code", {}).get("python")}
version_mismatches = {k: {"declarado": v, "real": versions.get(k)} for k, v in declared_versions.items() if versions.get(k) != v}
check(
    "imagen_entorno_versiones",
    not version_mismatches,
    f"versiones reales={versions}; discrepancias={version_mismatches}",
)

# 4) Política y calibrador inactivos en el manifiesto.
check(
    "politica_inactiva",
    manifest.get("production_policy_active") is False
    and (manifest.get("policy") or {}).get("production_policy_active") is False,
    "production_policy_active=false en raiz y en policy",
)
check(
    "calibrador_desactivado",
    (manifest.get("calibrator") or {}).get("enabled") is False,
    f"enabled={(manifest.get('calibrator') or {}).get('enabled')}",
)

# 5) Carga real del runtime.
load_error = None
runtime = None
try:
    from src.inference.lab_s08_runtime import LabS08Runtime

    runtime = LabS08Runtime.load(ARTIFACTS)
except Exception as exc:  # noqa: BLE001
    load_error = f"{type(exc).__name__}: {exc}"
check("carga_runtime", runtime is not None and runtime.ready, f"error={load_error}")

components = {}
if runtime is not None:
    try:
        from src.anomaly.isolation_forest import FraudAnomalyDetector
        from src.models.lgbm_model import LightGBMFraudModel

        base = runtime._fraud_model
        ifb = runtime._anomaly_detector
        meta = runtime._meta_model
        components = {
            "base_type": type(base).__name__,
            "base_is_lightgbm": isinstance(base, LightGBMFraudModel),
            "base_feature_names": list(getattr(base, "feature_names", []) or []),
            "if_type": type(ifb).__name__,
            "if_is_detector": isinstance(ifb, FraudAnomalyDetector),
            "meta_type": type(meta).__name__,
            "meta_steps": [name for name, _ in getattr(meta, "steps", [])],
            "meta_n_features_in": int(getattr(meta, "n_features_in_", -1)),
        }
    except Exception as exc:  # noqa: BLE001
        components = {"error": f"{type(exc).__name__}: {exc}"}
    check(
        "componentes_cargados",
        components.get("base_is_lightgbm") is True
        and components.get("if_is_detector") is True
        and components.get("meta_type") == "Pipeline"
        and components.get("meta_n_features_in") == 4,
        json.dumps(components, ensure_ascii=False),
    )
    check(
        "orden_de_features_del_modelo_base",
        tuple(components.get("base_feature_names") or []) == EXPECTED_BASE_FEATURES,
        f"n={len(components.get('base_feature_names') or [])}",
    )

contract = manifest.get("contract") or {}
check(
    "orden_de_features_del_contrato",
    tuple(contract.get("base_features") or []) == EXPECTED_BASE_FEATURES
    and contract.get("base_feature_count") == 19,
    "19 features en orden declarado",
)
check(
    "orden_de_entradas_meta",
    tuple(contract.get("meta_inputs") or []) == EXPECTED_META_INPUTS,
    "4 entradas en orden declarado",
)

# 6) Una solicitud tecnica sin etiquetas.
probe = None
probe_error = None
if runtime is not None and FIXTURES.is_file():
    fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
    tx = fixtures[0]
    label_like = sorted(set(tx) - {"transaction_id", "user_id", "amount", "timestamp", "country", "device_id", "merchant_id"})
    check("fixture_sin_etiquetas", not label_like, f"campos inesperados={label_like}")
    try:
        out = runtime.predict(tx)
        X = runtime.build_base_features(tx)
        probe = {
            "transaction_id": tx["transaction_id"],
            "base_feature_count": out["base_features_count"],
            "base_feature_order_ok": tuple(out["base_feature_order"]) == EXPECTED_BASE_FEATURES,
            "meta_input_order_ok": tuple(out["meta_input_order"]) == EXPECTED_META_INPUTS,
            "matrix_shape": list(X.shape),
            "meta_score": out["meta_score"],
            "calibrator_enabled": out["calibrator_enabled"],
            "production_policy_active": out["production_policy_active"],
        }
    except Exception as exc:  # noqa: BLE001
        probe_error = f"{type(exc).__name__}: {exc}"
    check("solicitud_tecnica_unica", probe is not None and probe["base_feature_order_ok"], f"error={probe_error}")

passed = all(c["ok"] for c in checks) and len(checks) > 0
result = {
    "id": "C-042/RM-20 preflight medicion_s08",
    "started_utc": start,
    "finished_utc": datetime.now(timezone.utc).isoformat(),
    "passed": passed,
    "benchmark_authorized": passed,
    "artifact_dir": str(ARTIFACTS.relative_to(ROOT)),
    "manifest_sha256": sha(manifest_path),
    "runtime_module_sha256": code_hash,
    "preflight_script_sha256": sha(Path(__file__)),
    "fixtures_sha256": sha(FIXTURES) if FIXTURES.is_file() else None,
    "git_head": git("rev-parse", "HEAD"),
    "environment": versions,
    "platform": platform.platform(),
    "checks": checks,
    "probe_request": probe,
    "probe_error": probe_error,
    "benchmark_requests_sent": 0,
    "note": "Sin benchmark, sin etiquetas, sin SLO. Si passed=false no se envian solicitudes de carga.",
}
out_path = EVIDENCE / "preflight_s08.json"
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"passed": passed, "checks_failed": [c for c in checks if not c["ok"]], "output": str(out_path.relative_to(ROOT))}, ensure_ascii=False, indent=2))
sys.exit(0 if passed else 2)
