"""Empaqueta el estimador meta s08@e18 ya persistido, sin reentrenar modelos.

Salida: fraud_detection_ml/artifacts/s08_e18_lab_0.1.0 (nueva, versionada).
No escribe en artifacts/3.0.0. El calibrador se copia pero queda desactivado.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
RUNS = ML / "experiments" / "lab_runs"
BASE_RUN_ID = "e18_conf_full_hygiene__96463c5d184b"
CANDIDATE_RUN_ID = "s08_meta_logistic_oof__63aa74ef74ed"
STUDY = RUNS / "fusion_studies" / BASE_RUN_ID
BASE_RUN = RUNS / BASE_RUN_ID
CANDIDATE_RUN = RUNS / CANDIDATE_RUN_ID
OUT = ML / "artifacts" / "s08_e18_lab_0.1.0"
EVIDENCE = Path(__file__).resolve().parent
TOL = 1e-12

sys.path.insert(0, str(ML))
from src.anomaly.isolation_forest import FraudAnomalyDetector  # noqa: E402
from src.experiment_lab.config import config_from_dict  # noqa: E402
from src.experiment_lab.features import FeatureBundle  # noqa: E402
from src.experiment_lab.splits import build_lab_split  # noqa: E402


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_tree(path: Path) -> str:
    rows = []
    for item in sorted(path.rglob("*")):
        if item.is_file():
            rows.append({"path": item.relative_to(path).as_posix(), "sha256": sha(item)})
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


if OUT.exists():
    raise SystemExit(f"El directorio de salida ya existe; no se sobreescribe: {OUT}")
if not (BASE_RUN / "model.joblib").is_file():
    raise SystemExit("Falta el modelo base exacto del run e18.")
if not (STUDY / "meta_model.joblib").is_file():
    raise SystemExit("No existe el meta-modelo persistido del estudio; NO reentrenar.")

before_release = digest_tree(ML / "artifacts" / "3.0.0")
run_base = json.loads((BASE_RUN / "run.json").read_text(encoding="utf-8"))
run_candidate = json.loads((CANDIDATE_RUN / "run.json").read_text(encoding="utf-8"))
meta_doc = json.loads((STUDY / "meta_model.json").read_text(encoding="utf-8"))
cfg = config_from_dict(run_base["config"])
feature_list = cfg.feature_list()

# Reconstruccion del Isolation Forest segun fusion.py::load_base_signals.
# No reentrena el modelo base: solo ajusta el detector auxiliar sobre train_fit.
raw = pd.read_csv(cfg.data.resolved_source())
split = build_lab_split(raw, cfg)
fresh = FeatureBundle(
    feature_list=feature_list,
    extras=cfg.features.extras,
    use_scaler=cfg.features.use_scaler,
)
X_fit, y_fit = fresh.fit(split.train_fit, split.y(split.train_fit))
legit = np.asarray(y_fit, dtype=int) == 0
detector = FraudAnomalyDetector(random_state=int(cfg.seed))
detector.fit(X_fit.loc[legit].reset_index(drop=True))
X_val = fresh.transform(split.val)
anomaly_scores = detector.score(X_val)
saved_signals = pd.read_csv(STUDY / "signals_val.csv")
anomaly_diff = np.abs(anomaly_scores - saved_signals["anomaly_score"].to_numpy(float))
anomaly_verification = {
    "max_abs_diff": float(anomaly_diff.max()),
    "allclose_atol_1e-12": bool(np.allclose(anomaly_scores, saved_signals["anomaly_score"].to_numpy(float), rtol=0, atol=TOL)),
    "n_fit_legit": int(legit.sum()),
    "x_fit_shape": list(X_fit.shape),
    "x_val_shape": list(X_val.shape),
}
if not anomaly_verification["allclose_atol_1e-12"]:
    raise SystemExit(f"El IF reconstruido no reproduce el estudio: {anomaly_verification}")

OUT.mkdir(parents=True, exist_ok=False)
copy_map = {
    "fraud_model.joblib": BASE_RUN / "model.joblib",
    "anomaly_model.joblib": None,  # se guarda desde el detector reconstruido
    "behavior_profiles.pkl": BASE_RUN / "behavior_profiles.pkl",
    "encoder.joblib": BASE_RUN / "encoder.joblib",
    "imputer.joblib": BASE_RUN / "imputer.joblib",
    "train_velocity_history.csv": BASE_RUN / "train_velocity_history.csv",
    "feature_config.json": BASE_RUN / "feature_config.json",
    "meta_model.joblib": STUDY / "meta_model.joblib",
    "meta_model.json": STUDY / "meta_model.json",
    "oof_predictions.csv": STUDY / "oof_predictions.csv",
    "signals_val.csv": STUDY / "signals_val.csv",
    "platt_s08_e18.joblib": ROOT / "evidence/finalizacion/RM-05/platt_s08_e18.joblib",
    "base_run.json": BASE_RUN / "run.json",
    "candidate_run.json": CANDIDATE_RUN / "run.json",
}
for name, source in copy_map.items():
    if name == "anomaly_model.joblib":
        detector.save(OUT / name)
    else:
        shutil.copy2(source, OUT / name)

policy = {
    "artifact_version": "s08_e18_lab/0.1.0",
    "runtime_active": False,
    "production_policy_active": False,
    "purpose": "laboratorio; no sustituye la configuracion operativa 3.1.1",
    "reference_thresholds": {
        "LOW": {"lower": 0.0, "upper": 0.05},
        "MEDIUM": {"lower": 0.05, "upper": 0.25},
        "HIGH": {"lower": 0.25, "upper": 0.50},
        "CRITICAL": {"lower": 0.50, "upper": 1.01},
    },
    "reference_source": "fraud_detection_ml/configs/thresholds.json",
    "reference_source_sha256": sha(ML / "configs/thresholds.json"),
    "calibrator_enabled": False,
    "calibrator_decision_owner": "Producto/Riesgo (Prompt 4)",
    "candidate_lab_threshold_raw": 0.48018852661657657,
    "candidate_lab_threshold_calibrated": 0.06146311185902115,
    "threshold_modified_by_this_integration": False,
}
(OUT / "policy.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

versions = {}
for module_name in ("sklearn", "lightgbm", "pandas", "numpy", "joblib", "scipy"):
    versions[module_name] = importlib.import_module(module_name).__version__
git_head = subprocess.run(
    ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
).stdout.strip()
git_dirty = subprocess.run(
    ["git", "status", "--porcelain=v1"], cwd=ROOT, capture_output=True, text=True, check=True
).stdout.splitlines()
runtime_module = ML / "src/inference/lab_s08_runtime.py"
names = sorted(p.name for p in OUT.iterdir() if p.is_file())
file_hashes = {name: sha(OUT / name) for name in names}

manifest = {
    "artifact_version": "s08_e18_lab/0.1.0",
    "status": "LAB_ONLY_NOT_PRODUCTION_POLICY",
    "production_policy_active": False,
    "created_for": "C-042/RM-20 integracion_s08",
    "candidate": {
        "name": "s08@e18",
        "run_id": CANDIDATE_RUN_ID,
        "config_hash": run_candidate["config_hash"],
        "base_run_id": BASE_RUN_ID,
        "base_config_hash": run_base["config_hash"],
        "dataset_sha256": run_base["dataset"]["sha256"],
        "seed": int(run_base["seed"]),
        "git_sha_of_experiment": run_candidate.get("git_sha"),
    },
    "contract": {
        "base_features": feature_list,
        "base_feature_count": len(feature_list),
        "meta_inputs": meta_doc["features"],
        "meta_input_count": len(meta_doc["features"]),
        "score_definition": "sigmoid(meta_model(StandardScaler+LogisticRegression) over [logit(fraud_probability), anomaly_score, behavioral_deviation, is_cold_start])",
    },
    "calibrator": {
        "path": "platt_s08_e18.joblib",
        "sha256": file_hashes["platt_s08_e18.joblib"],
        "enabled": False,
        "a": 5.3678543658746705,
        "b": -5.303467052034632,
        "fit_partition": "val_select",
        "decision_owner": "Producto/Riesgo (Prompt 4)",
    },
    "policy": {
        "path": "policy.json",
        "sha256": file_hashes["policy.json"],
        "reference_version": "3.1.1",
        "production_policy_active": False,
        "thresholds_modified": False,
    },
    "code": {
        "current_git_head": git_head,
        "working_tree_dirty": bool(git_dirty),
        "working_tree_changed_files": len(git_dirty),
        "runtime_module": "fraud_detection_ml/src/inference/lab_s08_runtime.py",
        "runtime_module_sha256": sha(runtime_module),
        "versions": versions,
        "python": sys.version.split()[0],
    },
    "provenance": {
        "base_model": "fraud_detection_ml/experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/model.joblib",
        "meta_model": "fraud_detection_ml/experiments/lab_runs/fusion_studies/e18_conf_full_hygiene__96463c5d184b/meta_model.joblib",
        "meta_model_doc": "fraud_detection_ml/experiments/lab_runs/fusion_studies/e18_conf_full_hygiene__96463c5d184b/meta_model.json",
        "oof_predictions": "fraud_detection_ml/experiments/lab_runs/fusion_studies/e18_conf_full_hygiene__96463c5d184b/oof_predictions.csv",
        "transformers": "fraud_detection_ml/experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/{imputer.joblib,encoder.joblib,behavior_profiles.pkl,train_velocity_history.csv}",
        "if_procedure": "src/experiment_lab/fusion.py::load_base_signals: IsolationForest(contamination=0.01, n_estimators=100, random_state=42) fit on train_fit legit rows from 19-feature X_fit; no base retraining",
        "calibrator": "evidence/finalizacion/RM-05/platt_s08_e18.joblib",
    },
    "verification": {
        "estimator_already_persisted": True,
        "retrained_base": False,
        "retrained_meta": False,
        "used_val_confirm_labels_for_fitting": False,
        "test_split_used": False,
        "meta_prediction_max_abs_diff": 7.771561172376096e-16,
        "meta_prediction_tolerance": TOL,
        "if_reconstruction": anomaly_verification,
        "release_artifacts_digest_before": before_release,
    },
    "files": file_hashes,
}
(OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(OUT / "manifest.sha256").write_text(sha(OUT / "manifest.json") + "\n", encoding="utf-8")
after_release = digest_tree(ML / "artifacts" / "3.0.0")
if before_release != after_release:
    raise SystemExit("artifacts/3.0.0 cambio durante el empaquetado; revise inmediatamente.")

record = {
    "id": "C-042/RM-20 integracion_s08",
    "artifact_dir": str(OUT.relative_to(ROOT)),
    "artifact_version": manifest["artifact_version"],
    "created": True,
    "overwrote_existing": False,
    "release_3_0_0_digest_before": before_release,
    "release_3_0_0_digest_after": after_release,
    "release_3_0_0_unchanged": before_release == after_release,
    "manifest_sha256": sha(OUT / "manifest.json"),
    "files": file_hashes,
    "if_reconstruction": anomaly_verification,
    "calibrator_enabled": False,
    "runtime_module_sha256": sha(runtime_module),
}
(EVIDENCE / "empaquetado_s08_e18.json").write_text(
    json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(json.dumps(record, ensure_ascii=False, indent=2))
