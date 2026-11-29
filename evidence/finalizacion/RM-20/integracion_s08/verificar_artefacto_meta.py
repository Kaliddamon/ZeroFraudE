"""Verificacion sin reentrenamiento del meta-modelo s08@e18 ya persistido.

No lee etiquetas para ajustar nada: solo señales guardadas y predicciones del run.
No evalua el test sellado. Tolerancia declarada: 1e-12 (absoluta).
"""
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
RUNS = ML / "experiments" / "lab_runs"
RUN_ID = "s08_meta_logistic_oof__63aa74ef74ed"
BASE_RUN_ID = "e18_conf_full_hygiene__96463c5d184b"
STUDY = RUNS / "fusion_studies" / BASE_RUN_ID
TOL = 1e-12

sys.path.insert(0, str(ML))
from src.experiment_lab.config import config_from_dict  # noqa: E402

sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
run_path = RUNS / RUN_ID / "run.json"
run = json.loads(run_path.read_text(encoding="utf-8"))
meta_path = STUDY / "meta_model.joblib"
meta_doc_path = STUDY / "meta_model.json"
oof_path = STUDY / "oof_predictions.csv"
signals_path = STUDY / "signals_val.csv"
pred_path = RUNS / RUN_ID / "predictions_val.csv"
measurement_path = ROOT / "evidence" / "finalizacion" / "medicion_C041_platt_s08_e18.json"
cal_path = ROOT / "evidence" / "finalizacion" / "RM-05" / "platt_s08_e18.joblib"

candidate_payload = {
    "base": BASE_RUN_ID,
    "arch": "s08_meta_logistic_oof",
    "params": {"meta_model": "logistic"},
}
candidate_hash_spaced = hashlib.sha256(
    json.dumps(candidate_payload, sort_keys=True).encode()
).hexdigest()
candidate_hash_compact = hashlib.sha256(
    json.dumps(candidate_payload, sort_keys=True, separators=(",", ":")).encode()
).hexdigest()
base_cfg_hash = config_from_dict(run["config"]).config_hash()

pipe = joblib.load(meta_path)
meta_doc = json.loads(meta_doc_path.read_text(encoding="utf-8"))
signals = pd.read_csv(signals_path)
pred = pd.read_csv(pred_path)
p = np.clip(signals["fraud_probability"].to_numpy(float), 1e-6, 1 - 1e-6)
X = np.column_stack(
    [
        np.log(p / (1.0 - p)),
        signals["anomaly_score"].to_numpy(float),
        signals["behavioral_deviation"].to_numpy(float),
        signals["is_cold_start"].to_numpy(float),
    ]
)
scores = pipe.predict_proba(X)[:, 1]
expected = pred["score"].to_numpy(float)
diff = np.abs(scores - expected)
measurement = json.loads(measurement_path.read_text(encoding="utf-8"))
platt = measurement["candidato_canonico"]["platt"]

result = {
    "id": "C-042/RM-20 integracion_s08",
    "candidate_run_id": RUN_ID,
    "base_run_id": BASE_RUN_ID,
    "verification_only": True,
    "retrained": False,
    "test_used": False,
    "labels_used_for_fitting": False,
    "tolerance_absolute": TOL,
    "identity": {
        "run_id_matches": run["run_id"] == RUN_ID,
        "declared_config_hash": run["config_hash"],
        "recomputed_candidate_config_hash": candidate_hash_spaced,
        "candidate_config_hash_matches": candidate_hash_spaced == run["config_hash"],
        "run_suffix_matches_compact_hash": RUN_ID.endswith(candidate_hash_compact[:12]),
        "base_config_hash_from_embedded_config": base_cfg_hash,
        "base_config_hash_matches": base_cfg_hash == "96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c",
        "dataset_sha256": run["dataset"]["sha256"],
        "dataset_sha256_matches": sha(ML / "data" / "raw" / "synthetic_transactions.csv") == run["dataset"]["sha256"],
        "seed": run["seed"],
        "environment": run["environment"],
    },
    "estimator": {
        "path": str(meta_path.relative_to(ROOT)),
        "sha256": sha(meta_path),
        "type": type(pipe).__name__,
        "steps": [name for name, _ in pipe.steps],
        "n_features_in": int(pipe.n_features_in_),
        "input_order": meta_doc["features"],
        "input_order_matches_run": meta_doc["features"] == run["study"]["meta_model"]["features"],
        "documented_n_oof": meta_doc["n_oof"],
        "fit_strategy": meta_doc["fit_strategy"],
        "refit_on_all_oof": meta_doc["refit_on_all_oof"],
        "documented_metrics_match_run": meta_doc["oof_confirm_metrics_at_primary"] == run["study"]["meta_model"]["oof_confirm_metrics_at_primary"],
    },
    "oof": {
        "path": str(oof_path.relative_to(ROOT)),
        "sha256": sha(oof_path),
        "rows": int(len(pd.read_csv(oof_path))),
        "columns": list(pd.read_csv(oof_path, nrows=0).columns),
    },
    "score_reproduction": {
        "prediction_file": str(pred_path.relative_to(ROOT)),
        "prediction_sha256": sha(pred_path),
        "signals_file": str(signals_path.relative_to(ROOT)),
        "signals_sha256": sha(signals_path),
        "rows": int(len(scores)),
        "transaction_ids_aligned": bool(np.array_equal(signals["transaction_id"].to_numpy(), pred["transaction_id"].to_numpy())),
        "max_abs_diff": float(diff.max()),
        "n_diff_above_tolerance": int((diff > TOL).sum()),
        "allclose": bool(np.allclose(scores, expected, rtol=0, atol=TOL)),
        "val_select_max_abs_diff": float(diff[signals["partition"].to_numpy() == "val_select"].max()),
        "val_confirm_max_abs_diff": float(diff[signals["partition"].to_numpy() == "val_confirm"].max()),
    },
    "calibrator_not_applied": {
        "path": str(cal_path.relative_to(ROOT)),
        "sha256": sha(cal_path),
        "a": platt["a"],
        "b": platt["b"],
        "fit_partition": platt["fit_partition"],
        "runtime_enabled": False,
    },
    "hashes": {
        "run_json": sha(run_path),
        "meta_model_json": sha(meta_doc_path),
    },
}
out = Path(__file__).with_name("verificacion_artefacto_meta.json")
out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
