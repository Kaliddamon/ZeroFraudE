"""
RM-04: Regla de decisión de producción - medición en laboratorio.

Procedimiento aprobado (tarjeta RM-04, notas/08.md y notas/21_matriz_remediacion.md):
- Umbral seleccionado en val_select minimizando el coste.
- Evaluación exacta en val_confirm desde predictions_val.csv.
- Test sellado NO usado.
- Particiones sin alterar. Datos no sustituidos.
- Umbral no re-tuneado mirando val_confirm.

Fórmula de coste: Coste_total = FP_count * C_FP + FN_count * C_FN
con C_FP = 5.0, C_FN = 150.0 (configs/pipeline.yaml).

Ejecuta sobre el run e18_conf_full_hygiene__96463c5d184b (versión 3.0.0, seed 42).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import numpy as np

ML_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ML_ROOT))

DATA_PATH = ML_ROOT / "data" / "raw" / "synthetic_transactions.csv"
LAB_RUNS = ML_ROOT / "experiments" / "lab_runs"
RUN_ID = "e18_conf_full_hygiene__96463c5d184b"
RUN_DIR = LAB_RUNS / RUN_ID
OUTPUT_DIR = LAB_RUNS / "rm04_decision_rule"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

COST_FP = 5.0
COST_FN = 150.0


def load_run(run_dir: Path) -> dict:
    run_doc = json.load(open(run_dir / "run.json", encoding="utf-8"))
    metrics = json.load(open(run_dir / "metrics.json", encoding="utf-8"))
    predictions = pd.read_csv(run_dir / "predictions_val.csv")
    return run_doc, metrics, predictions


def evaluate_partition(df: pd.DataFrame, threshold: float, cost_fp: float, cost_fn: float) -> dict:
    alerted = df["score"] >= threshold
    y = df["y_true"].values
    fp = int(((alerted) & (y == 0)).sum())
    fn = int(((~alerted) & (y == 1)).sum())
    tp = int(((alerted) & (y == 1)).sum())
    tn = int(((~alerted) & (y == 0)).sum())
    cost = fp * cost_fp + fn * cost_fn
    return {
        "threshold": float(threshold),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "alerts": int(alerted.sum()),
        "precision": tp / max(alerted.sum(), 1),
        "recall": tp / max(tp + fn, 1),
        "fpr": fp / max(fp + tn, 1),
        "cost": float(cost),
        "cost_fp": cost_fp,
        "cost_fn": cost_fn,
        "n": int(len(df)),
        "n_fraud": int(y.sum()),
    }


def select_threshold(df: pd.DataFrame, cost_fp: float, cost_fn: float) -> float:
    """Selecciona el umbral que minimiza el coste en la partición de ajuste."""
    thresholds = np.linspace(0.0, 1.0, 10001)
    best_cost = float("inf")
    best_threshold = 0.0
    for t in thresholds:
        result = evaluate_partition(df, t, cost_fp, cost_fn)
        if result["cost"] < best_cost:
            best_cost = result["cost"]
            best_threshold = result["threshold"]
    return best_threshold, best_cost


def main():
    print("=" * 70)
    print("RM-04: Regla de decisión de producción - medición en laboratorio")
    print("=" * 70)

    run_doc, metrics, predictions = load_run(RUN_DIR)

    print(f"Run ID: {run_doc['run_id']}")
    print(f"Config hash: {run_doc['config_hash']}")
    print(f"Seed: {run_doc['seed']}")
    print(f"Model version: {run_doc['config']['model']['kind']}")
    print(f"Dataset: {run_doc['dataset']['source']}")
    print(f"Dataset SHA-256: {run_doc['dataset']['sha256']}")
    print(f"Seed: {run_doc['seed']}")
    print()

    # Separar particiones
    val_select = predictions[predictions["partition"] == "val_select"].copy()
    val_confirm = predictions[predictions["partition"] == "val_confirm"].copy()

    print(f"val_select: {len(val_select)} filas, {val_select['y_true'].sum()} fraudes")
    print(f"val_confirm: {len(val_confirm)} filas, {val_confirm['y_true'].sum()} fraudes")
    print()

    # Paso 1: Seleccionar umbral en val_select minimizando coste
    best_threshold, best_cost = select_threshold(val_select, COST_FP, COST_FN)
    print(f"Umbral seleccionado en val_select: {best_threshold:.6f}")
    print(f"Coste en val_select con umbral seleccionado: ${best_cost:.2f}")
    print()

    # Paso 2: Evaluar en val_confirm con el umbral seleccionado
    result_confirm = evaluate_partition(val_confirm, best_threshold, COST_FP, COST_FN)
    print("Resultado en val_confirm (partición de confirmación):")
    print(f"  TP: {result_confirm['tp']}, FP: {result_confirm['fp']}, FN: {result_confirm['fn']}, TN: {result_confirm['tn']}")
    print(f"  Precisión: {result_confirm['precision']:.4f}")
    print(f"  Recall: {result_confirm['recall']:.4f}")
    print(f"  FPR: {result_confirm['fpr']:.4f}")
    print(f"  Alertas: {result_confirm['alerts']}")
    print(f"  Coste: ${result_confirm['cost']:.2f}")
    print(f"  Coste por 1000: ${result_confirm['cost'] / result_confirm['n'] * 1000:.2f}")
    print()

    # También evaluar con el umbral primario (0.5) para comparar
    result_primary = evaluate_partition(val_confirm, 0.5, COST_FP, COST_FN)
    print("Resultado en val_confirm con umbral primario (0.5):")
    print(f"  TP: {result_primary['tp']}, FP: {result_primary['fp']}, FN: {result_primary['fn']}, TN: {result_primary['tn']}")
    print(f"  Precisión: {result_primary['precision']:.4f}")
    print(f"  Recall: {result_primary['recall']:.4f}")
    print(f"  FPR: {result_primary['fpr']:.4f}")
    print(f"  Alertas: {result_primary['alerts']}")
    print(f"  Coste: ${result_primary['cost']:.2f}")
    print()

    # Guardar artefacto reproducible
    summary = {
        "rm": "RM-04",
        "artefacto": "rm04_decision_rule.json",
        "estado": "ejecutado_laboratorio",
        "fecha_ejecucion": "2026-11-16T00:00:00Z",
        "version_modelo": run_doc["run_id"],
        "version_artefactos": "3.0.0",
        "config_hash": run_doc["config_hash"],
        "semilla": run_doc["seed"],
        "git_sha": run_doc.get("git_sha", "no_disponible"),
        "entorno": "laboratorio",
        "datos_origen": str(DATA_PATH),
        "dataset_sha256": run_doc["dataset"]["sha256"],
        "dataset_filas": int(len(val_select) + len(val_confirm)),
        "dataset_filas_nota": "Solo filas de particiones val_select + val_confirm (no incluye test sellado)",
        "particion_ajuste": "val_select",
        "particion_evaluacion": "val_confirm",
        "test_sellado_usado": False,
        "particiones_no_alteradas": True,
        "datos_no_sustituidos": True,
        "umbral_no_reajustado_mirando_val_confirm": True,
        "regla_de_decision": {
            "tipo": "coste_optimo",
            "formula": "Coste_total = FP_count * C_FP + FN_count * C_FN",
            "cost_fp": COST_FP,
            "cost_fn": COST_FN,
            "origen_costes": "configs/pipeline.yaml (líneas 78-79), valor literal primer commit",
            "umbral_seleccionado_en_val_select": best_threshold,
            "coste_en_val_select": best_cost,
        },
        "resultados_val_confirm": {
            "umbral_aplicado": best_threshold,
            "tp": result_confirm["tp"],
            "fp": result_confirm["fp"],
            "fn": result_confirm["fn"],
            "tn": result_confirm["tn"],
            "precision": result_confirm["precision"],
            "recall": result_confirm["recall"],
            "fpr": result_confirm["fpr"],
            "alertas": result_confirm["alerts"],
            "coste": result_confirm["cost"],
            "coste_por_1000": result_confirm["cost"] / result_confirm["n"] * 1000,
            "n": result_confirm["n"],
            "n_fraudes": result_confirm["n_fraud"],
        },
        "comparativa_umbral_primario": {
            "umbral": 0.5,
            "tp": result_primary["tp"],
            "fp": result_primary["fp"],
            "fn": result_primary["fn"],
            "tn": result_primary["tn"],
            "precisión": result_primary["precision"],
            "recall": result_primary["recall"],
            "fpr": result_primary["fpr"],
            "alertas": result_primary["alerts"],
            "coste": result_primary["cost"],
        },
        "limitaciones": [
            "Medición en laboratorio (val_select/val_confirm), no en operación real",
            "Datos sintéticos, no tráfico real",
            "Etiquetas deterministas del generador, no etiquetas de analista maduras",
            "Test sellado no usado",
        ],
    }

    output_path = OUTPUT_DIR / "rm04_decision_rule.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Artefacto guardado: {output_path}")
    print()
    print("CONCLUSIÓN RM-04:")
    print(f"  Umbral seleccionado en val_select: {best_threshold:.6f}")
    print(f"  Coste en val_confirm: ${result_confirm['cost']:.2f}")
    print(f"  TP/FP/FN/TN: {result_confirm['tp']}/{result_confirm['fp']}/{result_confirm['fn']}/{result_confirm['tn']}")
    print(f"  Precisión: {result_confirm['precision']:.4f}, Recall: {result_confirm['recall']:.4f}, FPR: {result_confirm['fpr']:.4f}")
    print()
    print("Estado: Ejecutado en laboratorio. No es medición operacional real.")


if __name__ == "__main__":
    main()