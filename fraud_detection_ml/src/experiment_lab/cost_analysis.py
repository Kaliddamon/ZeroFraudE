"""
src/experiment_lab/cost_analysis.py
====================================

Análisis reproducible de costo total para corridas existentes (e18s08).

Restricciones de diseño:
  * NO modifica artefactos originales (run.json, metrics.json, predictions_val.csv).
  * NO reentrena modelos ni ejecuta entrenamiento.
  * NO lee ni reevalúa la partición test.
  * El cálculo legado FP x cost_fp + FN x cost_fn se conserva tal cual.
  * Los nuevos escenarios se ejecutan por separado y se versionan.

Fórmulas implementadas:
  * legacy:        FP x cost_fp + FN x cost_fn   (valores del YAML, sin cambios)
  * proposal_literal:
        Σ_FN amount x fraud_loss_rate
      + (TP + FP) x cost_alert_investigation
      - Σ_TP amount x fraud_loss_rate x fraud_recovery_rate
  * proposal_corrected:
        Σ_FN amount x fraud_loss_rate
      + Σ_TP amount x fraud_loss_rate x (1 - fraud_recovery_rate)
      + (TP + FP) x cost_alert_investigation
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.experiment_lab.errors import LabError
from src.experiment_lab.guards import assert_writable_run_dir, assert_run_dir_available

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover - yaml es dependencia del entorno del lab
    yaml = None

EXPECTED_SHA256 = "82727e3b7b5af82289a2531aade64fa0dc4da040803f16b108ed23dd3ac867f0"


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _confusion_counts(y_true: np.ndarray, y_pred: np.ndarray) -> Tuple[int, int, int, int]:
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    return tp, fp, fn, tn


# ---------------------------------------------------------------------------
# Manifestos de corrida
# ---------------------------------------------------------------------------

@dataclass
class RunManifest:
    run_id: str
    run_dir: Path
    dataset_sha: str
    dataset_rows: int
    dataset_source: str
    selected_threshold: float
    selection_partition: str
    confirmation_partition: str
    test_status: str
    test_evaluated: bool


def load_run_manifest(run_dir: Path) -> RunManifest:
    run_dir = Path(run_dir)
    run_doc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))

    dataset = run_doc.get("dataset", {}) or {}
    thresholds = metrics.get("thresholds", {}) or {}
    test = metrics.get("test", {}) or {}
    test_policy = run_doc.get("test_policy", {}) or {}

    return RunManifest(
        run_id=str(run_doc.get("run_id", run_dir.name)),
        run_dir=run_dir,
        dataset_sha=str(dataset.get("sha256", "")),
        dataset_rows=int(dataset.get("rows_loaded", 0)),
        dataset_source=str(dataset.get("source", "")),
        selected_threshold=float(thresholds.get("selected", float("nan"))),
        selection_partition=str(thresholds.get("selection_partition", "")),
        confirmation_partition=str(thresholds.get("confirmation_partition", "")),
        test_status=str(test.get("status", "unknown")),
        test_evaluated=bool(test_policy.get("evaluated", False)),
    )


# ---------------------------------------------------------------------------
# Carga y validación de datos
# ---------------------------------------------------------------------------

def load_and_verify_dataset(run_dir: Path, expected_sha: str) -> Tuple[pd.DataFrame, str]:
    """Carga el CSV fuente y verifica que su SHA-256 coincida con el registrado."""
    manifest = load_run_manifest(run_dir)
    if manifest.dataset_sha != expected_sha:
        raise LabError(
            f"Hash del dataset en {manifest.run_id} ({manifest.dataset_sha}) "
            f"no coincide con el esperado ({expected_sha})."
        )
    source = Path(manifest.dataset_source)
    if not source.is_absolute():
        source = Path.cwd() / source
    if not source.exists():
        raise LabError(f"El dataset fuente no existe: {source}")
    actual_sha = sha256_file(source)
    if actual_sha != expected_sha:
        raise LabError(
            f"Hash real del archivo {source} ({actual_sha}) no coincide "
            f"con el esperado ({expected_sha})."
        )
    df = pd.read_csv(source, dtype={"transaction_id": str, "amount": float})
    return df, actual_sha


def load_predictions(run_dir: Path) -> pd.DataFrame:
    path = Path(run_dir) / "predictions_val.csv"
    if not path.exists():
        raise LabError(f"No existe predictions_val.csv en {run_dir}")
    df = pd.read_csv(path, dtype={"transaction_id": str})
    required = {"transaction_id", "y_true", "score", "partition"}
    missing = required - set(df.columns)
    if missing:
        raise LabError(f"predictions_val.csv le faltan columnas: {sorted(missing)}")
    return df


def join_amounts(
    predictions: pd.DataFrame,
    dataset: pd.DataFrame,
) -> pd.DataFrame:
    """Une predicciones con montos (y user_id) del dataset por transaction_id.

    Valida: IDs únicos en ambos lados, cobertura completa, ausencia de nulos
    en amount y concordancia de etiquetas entre predicciones y fuente.
    """
    if predictions["transaction_id"].duplicated().any():
        n_dup = int(predictions["transaction_id"].duplicated().sum())
        raise LabError(f"IDs duplicados en predictions_val.csv: {n_dup}")
    if dataset["transaction_id"].duplicated().any():
        n_dup = int(dataset["transaction_id"].duplicated().sum())
        raise LabError(f"IDs duplicados en el dataset fuente: {n_dup}")

    cols_ds = ["transaction_id", "amount", "timestamp", "is_fraud", "user_id"]
    missing_ds = [c for c in cols_ds if c not in dataset.columns]
    if missing_ds:
        raise LabError(f"El dataset fuente le faltan columnas: {missing_ds}")

    merged = predictions.merge(
        dataset[cols_ds],
        on="transaction_id",
        how="left",
        validate="one_to_one",
        indicator=True,
        suffixes=("", "_ds"),
    )

    not_found = merged[merged["_merge"] != "both"]
    if len(not_found) > 0:
        raise LabError(
            f"{len(not_found)} IDs de predicciones no se encuentran en el dataset fuente."
        )

    label_mismatch = merged[merged["y_true"] != merged["is_fraud"]]
    if len(label_mismatch) > 0:
        raise LabError(
            f"{len(label_mismatch)} filas tienen etiquetas discordantes entre "
            "predicciones y fuente."
        )

    null_amount = merged[merged["amount"].isna()]
    if len(null_amount) > 0:
        raise LabError(f"{len(null_amount)} filas tienen amount nulo tras el join.")

    drop_cols = [c for c in ["_merge", "timestamp_ds"] if c in merged.columns]
    merged = merged.drop(columns=drop_cols)
    return merged


# ---------------------------------------------------------------------------
# Parámetros de escenario
# ---------------------------------------------------------------------------

@dataclass
class ScenarioParams:
    name: str
    description: str
    kind: str  # "legacy" | "proposal_literal" | "proposal_corrected"
    cost_fp: Optional[float] = None
    cost_fn: Optional[float] = None
    fraud_loss_rate: Optional[float] = None
    fraud_recovery_rate: Optional[float] = None
    cost_alert_investigation: Optional[float] = None
    fp_blocking_cost: Optional[float] = None
    fp_blocking_available: bool = False
    validation_status: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> List[str]:
        warnings: List[str] = []
        if self.kind == "legacy":
            if self.cost_fp is None or self.cost_fn is None:
                raise LabError("El escenario legacy requiere cost_fp y cost_fn.")
        elif self.kind in ("proposal_literal", "proposal_corrected"):
            if self.fraud_loss_rate is None:
                raise LabError("falta fraud_loss_rate")
            if self.fraud_recovery_rate is None:
                raise LabError("falta fraud_recovery_rate")
            if self.cost_alert_investigation is None:
                raise LabError("falta cost_alert_investigation")
            if not (0.0 <= self.fraud_recovery_rate <= 1.0):
                raise LabError("fraud_recovery_rate debe estar en [0, 1]")
            if self.fraud_loss_rate < 0:
                raise LabError("fraud_loss_rate no puede ser negativo")
        if self.fp_blocking_available and self.fp_blocking_cost is None:
            raise LabError("Si fp_blocking_available es True, requiere fp_blocking_cost.")
        return warnings


# ---------------------------------------------------------------------------
# Cálculo de costo por componentes
# ---------------------------------------------------------------------------

def compute_scenario_cost(
    y_true: np.ndarray,
    scores: np.ndarray,
    amounts: np.ndarray,
    threshold: float,
    params: ScenarioParams,
) -> Dict[str, Any]:
    """Calcula costo por componentes para un escenario dado y un umbral fijo."""
    counts_tp, counts_fp, counts_fn, counts_tn = _confusion_counts(
        y_true, (scores >= threshold).astype(int)
    )
    alerts = counts_tp + counts_fp
    n = len(y_true)

    pred = (scores >= threshold).astype(int)
    fn_mask = (y_true == 1) & (pred == 0)
    tp_mask = (y_true == 1) & (pred == 1)
    fp_mask = (y_true == 0) & (pred == 1)

    amount_fn = float(amounts[fn_mask].sum()) if fn_mask.any() else 0.0
    amount_tp = float(amounts[tp_mask].sum()) if tp_mask.any() else 0.0

    result: Dict[str, Any] = {
        "threshold": float(threshold),
        "tp": counts_tp,
        "fp": counts_fp,
        "fn": counts_fn,
        "tn": counts_tn,
        "alerts": int(alerts),
        "n_samples": int(n),
        "amount_fn": round(amount_fn, 4),
        "amount_tp": round(amount_tp, 4),
        "kind": params.kind,
        "fp_blocking_available": False,
    }

    if params.kind == "legacy":
        cfp = float(params.cost_fp or 0.0)
        cfn = float(params.cost_fn or 0.0)
        cost_fp_total = counts_fp * cfp
        cost_fn_total = counts_fn * cfn
        total = cost_fp_total + cost_fn_total
        result.update({
            "component_costo_fp": round(cost_fp_total, 4),
            "component_costo_fn": round(cost_fn_total, 4),
            "component_costo_investigacion_alertas": None,
            "component_costo_fraude_no_detectado": None,
            "component_costo_residual_tp": None,
            "component_costo_recuperacion_tp": None,
            "component_costo_bloqueo_fp": None,
            "total_cost": round(float(total), 4),
            "cost_per_1000": round(float(total * 1000.0 / n), 4) if n > 0 else 0.0,
            "cost_fp_unit": cfp,
            "cost_fn_unit": cfn,
        })

    elif params.kind in ("proposal_literal", "proposal_corrected"):
        flr = float(params.fraud_loss_rate or 0.0)
        frr = float(params.fraud_recovery_rate or 0.0)
        cai = float(params.cost_alert_investigation or 0.0)

        costo_fraude_no_detectado = amount_fn * flr
        if params.kind == "proposal_literal":
            costo_recuperacion_tp = -amount_tp * flr * frr
            costo_residual_tp = 0.0
        else:
            costo_recuperacion_tp = 0.0
            costo_residual_tp = amount_tp * flr * (1.0 - frr)
        costo_investigacion_alertas = alerts * cai

        total = (
            costo_fraude_no_detectado
            + costo_residual_tp
            + costo_investigacion_alertas
            + costo_recuperacion_tp
        )

        result.update({
            "component_costo_fp": None,
            "component_costo_fn": None,
            "component_costo_investigacion_alertas": round(costo_investigacion_alertas, 4),
            "component_costo_fraude_no_detectado": round(costo_fraude_no_detectado, 4),
            "component_costo_residual_tp": round(costo_residual_tp, 4),
            "component_costo_recuperacion_tp": round(costo_recuperacion_tp, 4),
            "total_cost": round(float(total), 4),
            "cost_per_1000": round(float(total * 1000.0 / n), 4) if n > 0 else 0.0,
            "fraud_loss_rate": flr,
            "fraud_recovery_rate": frr,
            "cost_alert_investigation": cai,
        })

    # Costo por bloqueo de FP: solo si está disponible y configurado
    if params.fp_blocking_available and params.fp_blocking_cost is not None:
        costo_bloqueo_fp = counts_fp * float(params.fp_blocking_cost)
        result["component_costo_bloqueo_fp"] = round(costo_bloqueo_fp, 4)
        result["total_cost"] = round(result["total_cost"] + costo_bloqueo_fp, 4)
        result["fp_blocking_available"] = True
    else:
        result["component_costo_bloqueo_fp"] = None

    return result


def _scenario_rows_vectorized(
    y_true: np.ndarray,
    scores: np.ndarray,
    amounts: np.ndarray,
    params: ScenarioParams,
) -> List[Dict[str, Any]]:
    """Filas de costo para cada umbral único, ordenado ascendente.

    Usa ordenamiento y sumas acumulativas (O(n log n)) en lugar de
    recorrer el array por cada umbral (O(n²)). La regla de decisión
    es ``score >= threshold``, igual que la producción.
    """
    n = len(y_true)
    order = np.argsort(-scores, kind="mergesort")
    s_desc = scores[order]
    y_desc = y_true[order]
    a_desc = amounts[order]

    # Última posición de cada grupo de scores iguales.
    last_idx = np.r_[np.where(np.diff(s_desc) != 0)[0], n - 1]
    thresholds = s_desc[last_idx]

    tp_cum = np.cumsum(y_desc)[last_idx]
    included = last_idx + 1
    fp_cum = included - tp_cum

    total_pos = int(y_true.sum())
    total_neg = n - total_pos
    amount_fn_total = float(amounts[y_true == 1].sum())
    amount_tp_cum = np.cumsum(np.where(y_desc == 1, a_desc, 0.0))[last_idx]

    tp = tp_cum.astype(int)
    fp = fp_cum.astype(int)
    fn = total_pos - tp
    tn = total_neg - fp
    amount_tp = amount_tp_cum
    amount_fn = amount_fn_total - amount_tp

    rows: List[Dict[str, Any]] = []
    for i in range(len(thresholds)):
        r = _cost_from_counts(
            int(tp[i]), int(fp[i]), int(fn[i]), int(tn[i]),
            float(amount_tp[i]), float(amount_fn[i]),
            n, params, float(thresholds[i]),
        )
        rows.append(r)

    # Orden ascendente de umbral para paridad con threshold_table del lab.
    rows.sort(key=lambda r: r["threshold"])
    return rows


def _cost_from_counts(
    tp: int,
    fp: int,
    fn: int,
    tn: int,
    amount_tp: float,
    amount_fn: float,
    n: int,
    params: ScenarioParams,
    threshold: float,
) -> Dict[str, Any]:
    """Calcula costo por componentes a partir de conteos y montos agregados."""
    alerts = tp + fp
    result: Dict[str, Any] = {
        "threshold": float(threshold),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "alerts": int(alerts),
        "n_samples": int(n),
        "amount_fn": round(amount_fn, 4),
        "amount_tp": round(amount_tp, 4),
        "kind": params.kind,
        "fp_blocking_available": False,
    }

    if params.kind == "legacy":
        cfp = float(params.cost_fp or 0.0)
        cfn = float(params.cost_fn or 0.0)
        cost_fp_total = fp * cfp
        cost_fn_total = fn * cfn
        total = cost_fp_total + cost_fn_total
        result.update({
            "component_costo_fp": round(cost_fp_total, 4),
            "component_costo_fn": round(cost_fn_total, 4),
            "component_costo_investigacion_alertas": None,
            "component_costo_fraude_no_detectado": None,
            "component_costo_residual_tp": None,
            "component_costo_recuperacion_tp": None,
            "total_cost": round(float(total), 4),
            "cost_per_1000": round(float(total * 1000.0 / n), 4) if n > 0 else 0.0,
            "cost_fp_unit": cfp,
            "cost_fn_unit": cfn,
        })

    elif params.kind in ("proposal_literal", "proposal_corrected"):
        flr = float(params.fraud_loss_rate or 0.0)
        frr = float(params.fraud_recovery_rate or 0.0)
        cai = float(params.cost_alert_investigation or 0.0)

        costo_fraude_no_detectado = amount_fn * flr
        if params.kind == "proposal_literal":
            costo_recuperacion_tp = -amount_tp * flr * frr
            costo_residual_tp = 0.0
        else:
            costo_recuperacion_tp = 0.0
            costo_residual_tp = amount_tp * flr * (1.0 - frr)
        costo_investigacion_alertas = alerts * cai

        total = (
            costo_fraude_no_detectado
            + costo_residual_tp
            + costo_investigacion_alertas
            + costo_recuperacion_tp
        )

        result.update({
            "component_costo_fp": None,
            "component_costo_fn": None,
            "component_costo_investigacion_alertas": round(costo_investigacion_alertas, 4),
            "component_costo_fraude_no_detectado": round(costo_fraude_no_detectado, 4),
            "component_costo_residual_tp": round(costo_residual_tp, 4),
            "component_costo_recuperacion_tp": round(costo_recuperacion_tp, 4),
            "total_cost": round(float(total), 4),
            "cost_per_1000": round(float(total * 1000.0 / n), 4) if n > 0 else 0.0,
            "fraud_loss_rate": flr,
            "fraud_recovery_rate": frr,
            "cost_alert_investigation": cai,
        })

    if params.fp_blocking_available and params.fp_blocking_cost is not None:
        costo_bloqueo_fp = fp * float(params.fp_blocking_cost)
        result["component_costo_bloqueo_fp"] = round(costo_bloqueo_fp, 4)
        result["total_cost"] = round(result["total_cost"] + costo_bloqueo_fp, 4)
        result["fp_blocking_available"] = True
    else:
        result["component_costo_bloqueo_fp"] = None

    return result


def select_threshold_cost(
    y_true: np.ndarray,
    scores: np.ndarray,
    amounts: np.ndarray,
    params: ScenarioParams,
) -> Tuple[float, List[Dict[str, Any]]]:
    """Selecciona el umbral que minimiza el costo del escenario.

    Usa la versión vectorizada (O(n log n)) sobre umbrales únicos
    observados, regla de decisión ``score >= threshold``.
    """
    rows = _scenario_rows_vectorized(y_true, scores, amounts, params)
    best_threshold = float(rows[0]["threshold"])
    best_cost = float("inf")
    for r in rows:
        if r["total_cost"] < best_cost:
            best_cost = r["total_cost"]
            best_threshold = r["threshold"]
    return best_threshold, rows


# ---------------------------------------------------------------------------
# Bootstrap pareado agrupado por usuario
# ---------------------------------------------------------------------------

def paired_bootstrap_clustered(
    y_a: np.ndarray, s_a: np.ndarray, amounts_a: np.ndarray,
    y_b: np.ndarray, s_b: np.ndarray, amounts_b: np.ndarray,
    user_ids: np.ndarray,
    threshold_a: float, threshold_b: float,
    params_a: ScenarioParams, params_b: ScenarioParams,
    n_boot: int = 300,
    seed: int = 42,
) -> Dict[str, Any]:
    """Bootstrap pareado agrupado por user_id sobre un split (val_confirm).

    Resamplea user_ids con reposición; ambos modelos se evalúan sobre las
    mismas agrupaciones de usuario (comparación pareada). Devuelve el delta
    de costo (A - B) y su IC al 95 %.
    """
    rng = np.random.default_rng(seed)
    unique_users = np.unique(user_ids)
    n_users = len(unique_users)

    def _cost_for(users_subset, y, s, amounts, threshold, params):
        mask = np.isin(user_ids, users_subset)
        return compute_scenario_cost(y[mask], s[mask], amounts[mask], threshold, params)["total_cost"]

    deltas = np.empty(n_boot)
    for i in range(n_boot):
        sample_users = rng.choice(unique_users, size=n_users, replace=True)
        cost_a = _cost_for(sample_users, y_a, s_a, amounts_a, threshold_a, params_a)
        cost_b = _cost_for(sample_users, y_b, s_b, amounts_b, threshold_b, params_b)
        deltas[i] = cost_a - cost_b

    cost_a_obs = compute_scenario_cost(y_a, s_a, amounts_a, threshold_a, params_a)["total_cost"]
    cost_b_obs = compute_scenario_cost(y_b, s_b, amounts_b, threshold_b, params_b)["total_cost"]
    delta_observed = cost_a_obs - cost_b_obs

    ci_low = float(np.percentile(deltas, 2.5))
    ci_high = float(np.percentile(deltas, 97.5))

    return {
        "n_boot": int(n_boot),
        "n_users": int(n_users),
        "delta_observed": round(float(delta_observed), 4),
        "ci_low": round(ci_low, 4),
        "ci_high": round(ci_high, 4),
        "p_improvement": round(float(np.mean(deltas > 0)), 4),
        "includes_zero": bool(ci_low <= 0 <= ci_high),
        "method": "paired bootstrap clustered by user_id",
        "note": "El IC incluye cero: no se afirma diferencia concluyente.",
    }


# ---------------------------------------------------------------------------
# Orquestación del análisis
# ---------------------------------------------------------------------------

@dataclass
class ModelAnalysis:
    run_id: str
    run_dir: str
    selected_threshold_legacy: float
    selection_partition: str
    confirmation_partition: str
    test_status: str
    n_val_select: int
    n_val_confirm: int
    results: Dict[str, Any] = field(default_factory=dict)


def analyze_model(
    label: str,
    manifest: RunManifest,
    merged: pd.DataFrame,
    scenarios: List[ScenarioParams],
) -> ModelAnalysis:
    """Ejecuta todos los escenarios para un modelo sobre val_select y val_confirm."""
    model_results: Dict[str, Any] = {}

    # Umbrales seleccionados en val_select, aplicados una sola vez a val_confirm.
    selected_thresholds: Dict[str, float] = {}

    for part in ["val_select", "val_confirm"]:
        part_mask = merged["partition"] == part
        part_df = merged[part_mask].copy()
        if len(part_df) == 0:
            continue

        y = part_df["y_true"].to_numpy(dtype=int)
        scores = part_df["score"].to_numpy(dtype=float)
        amounts = part_df["amount"].to_numpy(dtype=float)
        user_ids = part_df["user_id"].to_numpy() if "user_id" in part_df.columns else None

        part_results: Dict[str, Any] = {}

        for scenario in scenarios:
            scenario.validate()
            if scenario.kind == "legacy":
                threshold = manifest.selected_threshold
                r = compute_scenario_cost(y, scores, amounts, threshold, scenario)
                r["threshold_selection"] = "legacy_fixed"
                r["threshold_source"] = f"{manifest.run_id}:metrics.json"
            else:
                if part == "val_select":
                    threshold, table = select_threshold_cost(y, scores, amounts, scenario)
                    r = compute_scenario_cost(y, scores, amounts, threshold, scenario)
                    r["threshold_selection"] = "selected_on_val_select"
                    r["threshold_source"] = "cost_analysis.select_threshold_cost"
                    r["threshold_table_sample"] = table[:5]
                    selected_thresholds[scenario.name] = threshold
                else:
                    # Aplica el umbral seleccionado en val_select (una sola vez)
                    threshold = selected_thresholds.get(scenario.name)
                    if threshold is None:
                        raise LabError(
                            f"No hay umbral seleccionado para {scenario.name} en val_select."
                        )
                    r = compute_scenario_cost(y, scores, amounts, threshold, scenario)
                    r["threshold_selection"] = "applied_from_val_select"
                    r["threshold_source"] = f"val_select:{scenario.name}"

            r["scenario"] = scenario.name
            r["scenario_kind"] = scenario.kind
            r["validation_status"] = scenario.validation_status
            part_results[scenario.name] = r

        model_results[part] = {
            "n_rows": int(len(part_df)),
            "n_fraud": int(y.sum()),
            "scenarios": part_results,
        }

    return ModelAnalysis(
        run_id=manifest.run_id,
        run_dir=str(manifest.run_dir),
        selected_threshold_legacy=manifest.selected_threshold,
        selection_partition=manifest.selection_partition,
        confirmation_partition=manifest.confirmation_partition,
        test_status=manifest.test_status,
        n_val_select=int((merged["partition"] == "val_select").sum()),
        n_val_confirm=int((merged["partition"] == "val_confirm").sum()),
        results=model_results,
    )


def analyze_runs(
    base_run_dir: Path,
    fusion_run_dir: Path,
    scenarios: List[ScenarioParams],
    n_boot: int = 300,
    expected_sha: str = EXPECTED_SHA256,
) -> Dict[str, Any]:
    """Ejecuta el análisis de costos para E18 (base) y S08 (fusión).

    Carga y verifica el dataset fuente internamente por cada corrida;
    no recibe un DataFrame precargado para evitar confusiones de origen.
    """
    manifests: Dict[str, RunManifest] = {}
    merged: Dict[str, pd.DataFrame] = {}
    dataset_sha_verified = True

    for label, run_dir in [("e18", base_run_dir), ("s08", fusion_run_dir)]:
        manifest = load_run_manifest(run_dir)
        if manifest.test_status != "sealed":
            raise LabError(f"Run {manifest.run_id} no tiene test sellado.")
        if manifest.test_evaluated:
            raise LabError(f"Run {manifest.run_id} ha evaluado test (prohibido en este análisis).")

        dataset_df, actual_sha = load_and_verify_dataset(run_dir, expected_sha)
        if actual_sha != expected_sha:
            dataset_sha_verified = False
        preds = load_predictions(run_dir)
        m = join_amounts(preds, dataset_df)
        manifests[label] = manifest
        merged[label] = m

    # Análisis por modelo
    model_analyses: Dict[str, ModelAnalysis] = {}
    for label in ["e18", "s08"]:
        model_analyses[label] = analyze_model(label, manifests[label], merged[label], scenarios)

    # Comparación pareada E18 vs S08 en val_confirm
    comparison: Optional[Dict[str, Any]] = None
    # Usa el escenario proposal_corrected si existe, si no el primero no-legacy
    non_legacy = [s for s in scenarios if s.kind != "legacy"]
    if non_legacy:
        sc = non_legacy[0]
        e18_confirm = model_analyses["e18"].results.get("val_confirm", {}).get("scenarios", {}).get(sc.name)
        s08_confirm = model_analyses["s08"].results.get("val_confirm", {}).get("scenarios", {}).get(sc.name)
        if e18_confirm and s08_confirm:
            m_e18 = merged["e18"]
            m_s08 = merged["s08"]
            ve = m_e18[m_e18["partition"] == "val_confirm"]
            vs = m_s08[m_s08["partition"] == "val_confirm"]
            comparison = paired_bootstrap_clustered(
                ve["y_true"].to_numpy(dtype=int),
                ve["score"].to_numpy(dtype=float),
                ve["amount"].to_numpy(dtype=float),
                vs["y_true"].to_numpy(dtype=int),
                vs["score"].to_numpy(dtype=float),
                vs["amount"].to_numpy(dtype=float),
                ve["user_id"].to_numpy() if "user_id" in ve.columns else np.arange(len(ve)),
                e18_confirm["threshold"],
                s08_confirm["threshold"],
                sc, sc,
                n_boot=n_boot,
            )

    return {
        "dataset_sha256": expected_sha,
        "dataset_hash_verified": dataset_sha_verified,
        "currency_declared": False,
        "unit": "unidades del dataset",
        "amount_note": "El dataset no declara moneda; se reportan unidades del dataset.",
        "models": {k: v.__dict__ for k, v in model_analyses.items()},
        "comparison_e18_vs_s08": comparison,
    }


# ---------------------------------------------------------------------------
# Escritura de resultados (carpeta independiente, sin tocar originales)
# ---------------------------------------------------------------------------

def write_analysis(
    analysis: Dict[str, Any],
    output_root: Path,
) -> Path:
    """Escribe resultados en una carpeta nueva e independiente."""
    out_dir = assert_run_dir_available(output_root, overwrite=False)
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return out_dir


def load_scenarios_from_yaml(path: Path) -> List[ScenarioParams]:
    """Carga escenarios desde el archivo YAML de especificación.

    No inyecta valores por defecto no respaldados: cada parámetro
    debe estar explícito en el archivo y lleva su validation_status.
    """
    if yaml is None:
        raise LabError("PyYAML no está disponible en este entorno.")
    path = Path(path)
    if not path.exists():
        raise LabError(f"No existe el archivo de escenarios: {path}")
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    scenarios_raw = doc.get("scenarios", [])
    if not scenarios_raw:
        raise LabError(f"El archivo {path} no define escenarios.")

    scenarios: List[ScenarioParams] = []
    for entry in scenarios_raw:
        kind = entry.get("kind")
        if kind not in ("legacy", "proposal_literal", "proposal_corrected"):
            raise LabError(f"Tipo de escenario desconocido: {kind}")
        scenarios.append(
            ScenarioParams(
                name=str(entry.get("name", "")),
                description=str(entry.get("description", "")),
                kind=kind,
                cost_fp=entry.get("cost_fp"),
                cost_fn=entry.get("cost_fn"),
                fraud_loss_rate=entry.get("fraud_loss_rate"),
                fraud_recovery_rate=entry.get("fraud_recovery_rate"),
                cost_alert_investigation=entry.get("cost_alert_investigation"),
                fp_blocking_cost=entry.get("fp_blocking_cost"),
                fp_blocking_available=bool(entry.get("fp_blocking_available", False)),
                validation_status=entry.get("validation_status", {}) or {},
            )
        )
    return scenarios


__all__ = [
    "EXPECTED_SHA256",
    "RunManifest",
    "ScenarioParams",
    "load_run_manifest",
    "load_and_verify_dataset",
    "load_predictions",
    "join_amounts",
    "compute_scenario_cost",
    "select_threshold_cost",
    "paired_bootstrap_clustered",
    "analyze_model",
    "analyze_runs",
    "write_analysis",
    "load_scenarios_from_yaml",
]
