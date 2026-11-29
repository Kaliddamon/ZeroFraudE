"""RM-01: comparación controlada e18 (antes) vs e18 post-paridad (después).

Solo lectura de los dos runs generados con el mismo config hash, dataset,
semilla y particiones. No lee el test sellado y no reentrena aquí.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

RM_DIR = Path(__file__).resolve().parent
RUN_ID = "e18_conf_full_hygiene__96463c5d184b"
RUNS = {
    "antes": RM_DIR / "lab_runs_antes" / RUN_ID,
    "despues": RM_DIR / "lab_runs_despues" / RUN_ID,
}
METRICAS = [
    "pr_auc",
    "precision",
    "recall",
    "false_positive_rate",
    "true_positives",
    "false_positives",
    "false_negatives",
    "true_negatives",
    "total_cost",
    "brier_score",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(run: Path, name: str):
    return json.loads((run / name).read_text(encoding="utf-8"))


def metric_block(document: dict, partition: str) -> dict:
    at = document[partition]["at_selected"]
    return {metric: at[metric] for metric in METRICAS}


def deltas(before: dict, after: dict) -> dict:
    out = {}
    for metric in METRICAS:
        delta = after[metric] - before[metric]
        out[metric] = {
            "antes": before[metric],
            "despues": after[metric],
            "delta": round(float(delta), 10),
        }
    return out


def main() -> None:
    docs = {side: load(path, "metrics.json") for side, path in RUNS.items()}
    runs = {side: load(path, "run.json") for side, path in RUNS.items()}
    features = {side: load(path, "feature_config.json") for side, path in RUNS.items()}
    importancias = {
        side: pd.read_csv(path / "feature_importances.csv") for side, path in RUNS.items()
    }

    assert all((path / "predictions_test.csv").exists() is False for path in RUNS.values())
    assert docs["antes"]["test"] == {"status": "sealed"}
    assert docs["despues"]["test"] == {"status": "sealed"}
    assert runs["antes"]["config_hash"] == runs["despues"]["config_hash"]
    assert runs["antes"]["dataset"]["sha256"] == runs["despues"]["dataset"]["sha256"]
    assert runs["antes"]["seed"] == runs["despues"]["seed"] == 42
    assert runs["antes"]["partitions"] == runs["despues"]["partitions"]
    assert runs["antes"]["features"]["feature_list"] == runs["despues"]["features"]["feature_list"]
    assert docs["antes"]["thresholds"]["selection_partition"] == "val_select"
    assert docs["despues"]["thresholds"]["selection_partition"] == "val_select"
    assert docs["antes"]["thresholds"]["confirmation_partition"] == "val_confirm"
    assert docs["despues"]["thresholds"]["confirmation_partition"] == "val_confirm"

    filas = []
    antes_imp = importancias["antes"].set_index("feature")["importance"]
    despues_imp = importancias["despues"].set_index("feature")["importance"]
    importancias_identicas = True
    for feature in runs["antes"]["features"]["feature_list"]:
        a = float(antes_imp.get(feature, 0.0))
        b = float(despues_imp.get(feature, 0.0))
        if abs(a - b) >= 1e-9:
            importancias_identicas = False
        filas.append({"feature": feature, "antes": a, "despues": b, "delta": b - a})
    pd.DataFrame(filas).to_csv(RM_DIR / "comparacion_features.csv", index=False)

    parity = load(RM_DIR, "paridad_velocity.json")
    resultado = {
        "rm": "RM-01",
        "artefacto": "comparacion_controlada.json",
        "diseno": {
            "pregunta": "Efecto de igualar la semántica de velocity entre entrenamiento, validación y serving",
            "condiciones_iguales": {
                "dataset": runs["antes"]["dataset"]["source"],
                "dataset_sha256": runs["antes"]["dataset"]["sha256"],
                "config_hash": runs["antes"]["config_hash"],
                "config_sha256_file": sha256(RM_DIR / "config_e18.yaml"),
                "semilla": 42,
                "particiones": runs["antes"]["partitions"],
                "feature_list": runs["antes"]["features"]["feature_list"],
                "n_features": runs["antes"]["features"]["n_features"],
                "modelo": runs["antes"]["model"]["kind"],
                "es_mode": runs["antes"]["early_stopping"]["mode"],
            },
            "unico_cambio": "semántica de velocity: límite superior estricto y historial de serving separado del perfil anti-envenenado",
            "hashes_codigo": parity["hashes_codigo"],
            "umbral": {
                "seleccion_solo_en": "val_select",
                "confirmacion_unica_en": "val_confirm",
                "antes": docs["antes"]["thresholds"]["selected"],
                "despues": docs["despues"]["thresholds"]["selected"],
            },
            "coste": {
                "cost_fp": 5.0,
                "cost_fn": 150.0,
                "supuesto_no_validado": True,
                "declaracion": "FP=$5 y FN=$150 se conservan como supuesto del experimento, no como coste medido.",
            },
            "test": {"status": "sealed", "evaluated": False, "predictions_test_file": False},
        },
        "resultados_val_select_ajuste": deltas(
            metric_block(docs["antes"], "val_select"),
            metric_block(docs["despues"], "val_select"),
        ),
        "resultados_val_confirm_confirmacion_unica": deltas(
            metric_block(docs["antes"], "val_confirm"),
            metric_block(docs["despues"], "val_confirm"),
        ),
        "matrices_confusion": {
            "antes": load(RUNS["antes"], "confusion_matrix.json"),
            "despues": load(RUNS["despues"], "confusion_matrix.json"),
        },
        "comparacion_features": {
            "feature_list_identica": True,
            "importancias_identicas": importancias_identicas,
            "detalle": "comparacion_features.csv",
            "cambio_values_velocity_train_fit": parity["cambio_batch_antes_vs_despues_train_fit"],
            "paridad": parity["paridad_batch_despues_vs_serving_velocity"],
        },
        "hashes_artefactos": {
            side: {
                name: sha256(path / name)
                for name in ["metrics.json", "model.joblib", "predictions_val.csv", "config.yaml"]
            }
            for side, path in RUNS.items()
        },
    }
    (RM_DIR / "comparacion_controlada.json").write_text(
        json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    confirm = resultado["resultados_val_confirm_confirmacion_unica"]
    print(
        json.dumps(
            {
                "val_confirm_pr_auc": confirm["pr_auc"],
                "val_confirm_total_cost": confirm["total_cost"],
                "salida": str(RM_DIR / "comparacion_controlada.json"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
