"""Comparacion pareada lab-vs-serving sobre las MISMAS 240 fixtures sin etiquetas.

La ruta aislada (19 features congeladas) se puntua de nuevo aqui, que es rapido.
Las senales del servicio 3.0.0 se leen del JSON ya generado, para no repetir
la inferencia con SHAP. Asi se elimina el efecto de muestreo de la cola.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
EVIDENCE = Path(__file__).resolve().parent

import sys  # noqa: E402
sys.path.insert(0, str(ML))
from src.inference.lab_s08_runtime import LabS08Runtime  # noqa: E402

runtime = LabS08Runtime.load(ML / "artifacts/s08_e18_lab_0.1.0")
fixtures = json.loads((EVIDENCE / "fixtures_s08_sin_etiquetas.json").read_text(encoding="utf-8"))
verification = json.loads((EVIDENCE / "verificacion_inferencia_s08.json").read_text(encoding="utf-8"))
serving = {row["transaction_id"]: row for row in verification["serving_path"]["individual_scores"]}

rows = []
for item in fixtures:
    lab = runtime.predict(item)
    svc = serving.get(item["transaction_id"])
    if svc is None:
        continue
    rows.append({
        "transaction_id": item["transaction_id"],
        "lab_meta_score": lab["meta_score"],
        "serving_meta_score": svc["meta_score"],
        "fraud_probability_lab": lab["fraud_probability"],
        "fraud_probability_service": svc["fraud_probability"],
        "anomaly_score_lab": lab["anomaly_score"],
        "anomaly_score_service": svc["anomaly_score"],
        "behavioral_deviation_lab": lab["behavioral_deviation"],
        "behavioral_deviation_service": svc["behavioral_deviation"],
        "is_cold_start_lab": lab["is_cold_start"],
        "is_cold_start_service": svc["is_cold_start"],
    })

lab_scores = np.array([r["lab_meta_score"] for r in rows], dtype=float)
svc_scores = np.array([r["serving_meta_score"] for r in rows], dtype=float)
diff = svc_scores - lab_scores


def stats(values: np.ndarray) -> dict:
    return {
        "n": int(len(values)),
        "min": float(values.min()),
        "p50": float(np.quantile(values, 0.5)),
        "p90": float(np.quantile(values, 0.9)),
        "p95": float(np.quantile(values, 0.95)),
        "max": float(values.max()),
        "mean": float(values.mean()),
    }


signal_diffs = {
    name: {
        "n_differing": int(sum(1 for r in rows if r[f"{name}_lab"] != r[f"{name}_service"])),
        "max_abs_diff": float(max(abs(r[f"{name}_lab"] - r[f"{name}_service"]) for r in rows)),
    }
    for name in (
        "fraud_probability",
        "anomaly_score",
        "behavioral_deviation",
        "is_cold_start",
    )
}

result = {
    "id": "C-042/RM-20 analisis pareado s08@e18",
    "note": "Mismas 240 fixtures sin etiquetas; ruta aislada vs servicio 3.0.0 con meta aplicado a sus senales.",
    "paired_n": len(rows),
    "lab_meta_score_distribution": stats(lab_scores),
    "serving_meta_score_distribution": stats(svc_scores),
    "signed_delta_serving_minus_lab": stats(diff),
    "max_abs_delta": float(np.abs(diff).max()),
    "n_abs_delta_above_0_20": int((np.abs(diff) > 0.20).sum()),
    "n_abs_delta_above_0_50": int((np.abs(diff) > 0.50).sum()),
    "signal_differences": signal_diffs,
    "conclusion": (
        "La comparacion pareada aísla el efecto del contrato de serving; "
        "si el delta pareado es pequeno, el delta de cola contra RM-05 se debe a muestreo, "
        "no a un cambio de comportamiento del modelo."
    ),
    "rows": rows,
}
out = EVIDENCE / "analisis_pareado_s08.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "rows"}, ensure_ascii=False, indent=2))
