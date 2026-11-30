"""
src/experiment_lab/program.py
=============================
Curated experiment matrix approved for the architecture study.

Nothing here is an arbitrary hyperparameter search: every entry answers one
explicit question and changes a single design dimension over the production
mirror (``experiments/lab_configs/baseline.yaml``). The matrix is versioned in
this module so a comparison can be reproduced exactly.

Groups
------
reference     : production mirror (LightGBM as shipped)
lgbm_optimized: three targeted capacity/regularisation hypotheses
imbalance     : scale_pos_weight strategies
features      : approved feature engineering (extras + hygiene)
ablations     : one-family-at-a-time feature removal
models        : approved alternative supervised model (logistic regression)

Run with::

    python -m src.experiment_lab program --phase all
    python -m src.experiment_lab program --phase reference --dry-run
"""

from __future__ import annotations

import copy
import json
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from src.experiment_lab.config import ExperimentConfig, config_from_dict, load_config
from src.experiment_lab.errors import LabError
from src.experiment_lab.guards import DEFAULT_RUNS_ROOT
from src.experiment_lab.registry import (
    compare_runs,
    environment_versions,
    git_sha,
    utc_now,
    write_json,
)
from src.experiment_lab.runner import RunResult, run_experiment

BASE_CONFIG = Path("experiments/lab_configs/baseline.yaml")

DEAD_AT_SERVE_VELOCITY = [
    "tx_count_5min",
    "tx_count_1h",
    "amount_sum_1h",
    "is_duplicate_candidate",
]
REDUNDANT_24H = [
    "unique_merchants_24h",
    "unique_countries_24h",
    "day_of_week",
    "is_weekend",
]
TARGET_ENCODINGS = ["country_encoded", "merchant_target_enc", "device_target_enc"]


@dataclass(frozen=True)
class ExperimentSpec:
    experiment_id: str
    group: str
    question: str
    patch: Dict[str, Any]
    replace: Dict[str, Any]
    tags: Sequence[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "group": self.group,
            "question": self.question,
            "patch": self.patch,
            "replace": self.replace,
            "tags": list(self.tags),
        }


EXPERIMENTS: List[ExperimentSpec] = [
    ExperimentSpec(
        experiment_id="e01_lgbm_production_reference",
        group="reference",
        question="Cual es el rendimiento de referencia del LightGBM productivo en val_confirm?",
        patch={},
        replace={},
        tags=["reference", "production-mirror"],
    ),
    ExperimentSpec(
        experiment_id="e02_lgbm_capacity",
        group="lgbm_optimized",
        question="Aumentar capacidad (48 hojas, profundidad 8) mejora PR-AUC sin disparar FP?",
        patch={
            "model": {
                "params": {
                    "num_leaves": 48,
                    "max_depth": 8,
                    "min_child_samples": 20,
                    "n_estimators": 800,
                }
            }
        },
        replace={},
        tags=["lightgbm", "capacity"],
    ),
    ExperimentSpec(
        experiment_id="e03_lgbm_regularized",
        group="lgbm_optimized",
        question="Un modelo mas regularizado (16 hojas, depth 5, lambda 5) mejora el rango operativo?",
        patch={
            "model": {
                "params": {
                    "num_leaves": 16,
                    "max_depth": 5,
                    "min_child_samples": 60,
                    "reg_lambda": 5.0,
                    "learning_rate": 0.03,
                    "n_estimators": 900,
                }
            }
        },
        replace={},
        tags=["lightgbm", "regularization"],
    ),
    ExperimentSpec(
        experiment_id="e04_lgbm_slow_learning",
        group="lgbm_optimized",
        question="Un boosting mas fino (lr 0.02, 1500 arboles) mejora discriminacion y calibracion?",
        patch={"model": {"params": {"learning_rate": 0.02, "n_estimators": 1500}}},
        replace={},
        tags=["lightgbm", "learning-rate"],
    ),
    ExperimentSpec(
        experiment_id="e05_lgbm_spw_none",
        group="imbalance",
        question="Entrenar sin reweighting (spw=1) mejora la calibracion y el coste tras el umbral?",
        patch={"model": {"params": {"scale_pos_weight": 1.0}}},
        replace={},
        tags=["lightgbm", "imbalance", "no-reweighting"],
    ),
    ExperimentSpec(
        experiment_id="e06_lgbm_spw_auto",
        group="imbalance",
        question="El reweighting completo (spw=neg/pos) supera al sqrt usado en produccion?",
        patch={"model": {"params": {"scale_pos_weight_mode": "auto"}}},
        replace={},
        tags=["lightgbm", "imbalance", "full-reweighting"],
    ),
    ExperimentSpec(
        experiment_id="e07_logistic_baseline",
        group="models",
        question="Hasta donde llega un modelo lineal con las mismas features (piso de rendimiento)?",
        patch={},
        replace={
            "model": {
                "kind": "logistic",
                "params": {
                    "class_weight": "balanced",
                    "max_iter": 2000,
                    "C": 1.0,
                    "solver": "lbfgs",
                },
            },
            "features": {
                "feature_set": "production",
                "include": None,
                "exclude": [],
                "extras": [],
                "use_scaler": True,
            },
            "split": {"val_select_fraction": 0.60, "es_fraction": 0.0, "es_mode": "none"},
        },
        tags=["model", "logistic", "floor"],
    ),
    ExperimentSpec(
        experiment_id="e08_feat_behavioral_deviation",
        group="features",
        question="La senal behavioral_deviation aporta sobre las 25 features actuales?",
        patch={"features": {"extras": ["behavioral_deviation"]}},
        replace={},
        tags=["features", "behavioral_deviation"],
    ),
    ExperimentSpec(
        experiment_id="e09_feat_cold_start",
        group="features",
        question="El flag de cold start aporta informacion que el modelo no captura ya?",
        patch={"features": {"extras": ["is_cold_start"]}},
        replace={},
        tags=["features", "cold-start"],
    ),
    ExperimentSpec(
        experiment_id="e10_feat_behavioral_cold",
        group="features",
        question="behavioral_deviation + cold start combinados superan a cada uno por separado?",
        patch={"features": {"extras": ["behavioral_deviation", "is_cold_start"]}},
        replace={},
        tags=["features", "behavioral_deviation", "cold-start"],
    ),
    ExperimentSpec(
        experiment_id="e11_feat_device_seen_diagnostic",
        group="features",
        question="Que cota superior aporta device_seen_in_train (artefacto D_NEW_ del generador)?",
        patch={"features": {"extras": ["device_seen_in_train"]}},
        replace={},
        tags=["features", "diagnostic", "generator-artifact"],
    ),
    ExperimentSpec(
        experiment_id="e12_feat_hygiene_plus_signals",
        group="features",
        question="Eliminar velocity muerta en serving + anadir senales reales: mejor arquitectura?",
        patch={
            "features": {
                "exclude": DEAD_AT_SERVE_VELOCITY,
                "extras": ["behavioral_deviation", "is_cold_start"],
            }
        },
        replace={},
        tags=["features", "hygiene", "candidate"],
    ),
    ExperimentSpec(
        experiment_id="e13_abl_drop_dead_velocity",
        group="ablations",
        question="Cuanto aportan las features de velocity que estan muertas en inferencia?",
        patch={"features": {"exclude": DEAD_AT_SERVE_VELOCITY}},
        replace={},
        tags=["ablation", "velocity"],
    ),
    ExperimentSpec(
        experiment_id="e14_abl_drop_redundant_24h",
        group="ablations",
        question="Las features 24h redundantes y el calendario aportan algo medible?",
        patch={"features": {"exclude": REDUNDANT_24H}},
        replace={},
        tags=["ablation", "redundancy"],
    ),
    ExperimentSpec(
        experiment_id="e15_abl_drop_target_encoding",
        group="ablations",
        question="Los target encodings de alta cardinalidad aportan o solo anaden ruido?",
        patch={"features": {"exclude": TARGET_ENCODINGS}},
        replace={},
        tags=["ablation", "target-encoding"],
    ),
    # ── Confirmation: one hypothesis per experiment, derived from E01–E15 ───
    ExperimentSpec(
        experiment_id="e16_conf_te_spw_auto",
        group="confirmation",
        question=(
            "El beneficio del reweighting completo (e06) sobrevive al eliminar "
            "los target encodings (e15) o dependia de ellos?"
        ),
        patch={
            "features": {"exclude": TARGET_ENCODINGS},
            "model": {"params": {"scale_pos_weight_mode": "auto"}},
        },
        replace={},
        tags=["confirmation", "target-encoding", "imbalance"],
    ),
    ExperimentSpec(
        experiment_id="e17_conf_te_spw_auto_cold",
        group="confirmation",
        question=(
            "El flag de cold start (e09) aporta sobre la mejor combinacion "
            "sin target encodings y con reweighting completo?"
        ),
        patch={
            "features": {
                "exclude": TARGET_ENCODINGS,
                "extras": ["is_cold_start"],
            },
            "model": {"params": {"scale_pos_weight_mode": "auto"}},
        },
        replace={},
        tags=["confirmation", "target-encoding", "imbalance", "cold-start"],
    ),
    ExperimentSpec(
        experiment_id="e18_conf_full_hygiene",
        group="confirmation",
        question=(
            "La arquitectura completa (sin target encodings, sin velocity muerta "
            "en serving, con cold start y reweighting auto) supera a cada "
            "cambio aislado?"
        ),
        patch={
            "features": {
                "exclude": DEAD_AT_SERVE_VELOCITY + TARGET_ENCODINGS,
                "extras": ["is_cold_start"],
            },
            "model": {"params": {"scale_pos_weight_mode": "auto"}},
        },
        replace={},
        tags=["confirmation", "target-encoding", "imbalance", "cold-start", "hygiene"],
    ),
]

PHASES: Dict[str, List[str]] = {
    "reference": ["reference"],
    "lgbm_optimized": ["lgbm_optimized"],
    "imbalance": ["imbalance"],
    "models": ["models"],
    "features": ["features"],
    "ablations": ["ablations"],
    "confirmation": ["confirmation"],
    "all": [
        "reference",
        "lgbm_optimized",
        "imbalance",
        "models",
        "features",
        "ablations",
        "confirmation",
    ],
}


def _deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def base_config_path() -> Path:
    from src.experiment_lab.config import PROJECT_ROOT

    path = Path(BASE_CONFIG)
    return path if path.is_absolute() else PROJECT_ROOT / path


def build_spec_config(spec: ExperimentSpec, base_raw: Optional[Dict[str, Any]] = None) -> ExperimentConfig:
    """Materialise one experiment config from the production mirror."""
    if base_raw is None:
        base_raw = load_config(base_config_path()).to_dict()

    merged = _deep_merge(base_raw, spec.patch)
    for key, value in spec.replace.items():
        merged[key] = copy.deepcopy(value)

    merged["name"] = spec.experiment_id
    merged["description"] = spec.question
    tags = list(merged.get("tags", []) or [])
    for tag in spec.tags:
        if tag not in tags:
            tags.append(tag)
    merged["tags"] = tags
    return config_from_dict(merged)


def select_spec(experiment_id: str) -> ExperimentSpec:
    for spec in EXPERIMENTS:
        if spec.experiment_id == experiment_id:
            return spec
    raise LabError(f"Experimento no registrado en el programa: {experiment_id}")


def select_specs(phase: str = "all") -> List[ExperimentSpec]:
    if phase not in PHASES:
        raise LabError(f"Fase desconocida: {phase}. Validas: {sorted(PHASES)}")
    groups = set(PHASES[phase])
    specs = [spec for spec in EXPERIMENTS if spec.group in groups]
    if not specs:
        raise LabError(f"La fase '{phase}' no contiene experimentos.")
    return specs


def _deltas(frame: pd.DataFrame, baseline_row: pd.Series) -> pd.DataFrame:
    frame = frame.copy()
    pairs = {
        "pr_auc": "val_confirm_pr_auc",
        "precision": "val_confirm_precision",
        "recall": "val_confirm_recall",
        "fpr": "val_confirm_fpr",
        "cost": "val_confirm_cost",
        "tp": "val_confirm_tp",
        "fp": "val_confirm_fp",
        "fn": "val_confirm_fn",
    }
    for label, column in pairs.items():
        if column in frame.columns:
            frame[f"delta_{label}"] = frame[column] - baseline_row.get(column)
    return frame


def run_program(
    phase: str = "all",
    runs_root: Optional[str | Path] = None,
    overwrite: bool = False,
    verbose: bool = True,
    fail_fast: bool = False,
    experiment_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Run every experiment of a phase, recording failures instead of hiding them."""
    if experiment_ids:
        specs = [select_spec(experiment_id) for experiment_id in experiment_ids]
    else:
        specs = list(select_specs(phase))

    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    root.mkdir(parents=True, exist_ok=True)

    base_raw = load_config(base_config_path()).to_dict()
    configs = {spec.experiment_id: build_spec_config(spec, base_raw) for spec in specs}

    program_doc = {
        "started_at": utc_now(),
        "phase": phase,
        "git_sha": git_sha(),
        "environment": environment_versions(),
        "base_config": str(base_config_path()),
        "base_config_hash": load_config(base_config_path()).config_hash(),
        "experiments": [spec.to_dict() for spec in specs],
        "runs_root": str(root),
    }

    results: Dict[str, RunResult] = {}
    failures: List[Dict[str, Any]] = []

    for spec in specs:
        cfg = configs[spec.experiment_id]
        if verbose:
            print(f"\n[program] {spec.experiment_id}: {spec.question}")
        try:
            results[spec.experiment_id] = run_experiment(
                cfg, runs_root=root, overwrite=overwrite, verbose=verbose
            )
        except Exception as exc:  # noqa: BLE001 - a failed experiment must be recorded
            failures.append(
                {
                    "experiment_id": spec.experiment_id,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                    "config": cfg.to_dict(),
                }
            )
            if verbose:
                print(f"[program] FAILED {spec.experiment_id}: {type(exc).__name__}: {exc}")
            if fail_fast:
                break

    program_doc["finished_at"] = utc_now()
    program_doc["failures"] = failures
    program_doc["run_ids"] = {
        experiment_id: result.run_id for experiment_id, result in results.items()
    }
    write_json(root / f"program_{phase}.json", program_doc)
    if failures:
        write_json(root / f"failures_{phase}.json", failures)

    comparison = None
    if results:
        run_ids = [result.run_id for result in results.values()]
        comparison = compare_runs(
            runs_root=root,
            run_ids=run_ids,
            output=root / f"comparison_{phase}.csv",
            sort_by="created_at",
        )
        comparison["experiment_id"] = comparison["name"]
        baseline_name = "e01_lgbm_production_reference"
        baseline_rows = comparison[comparison["name"] == baseline_name]
        if len(baseline_rows):
            comparison = _deltas(comparison, baseline_rows.iloc[0])
            comparison.to_csv(root / f"comparison_{phase}.csv", index=False)

    return {
        "comparison": comparison,
        "results": results,
        "failures": failures,
        "program": program_doc,
        "runs_root": root,
    }


def write_matrix(path: str | Path) -> Path:
    """Persist the curated matrix (id, group, question, patch) for the report."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "base_config": str(base_config_path()),
        "experiments": [spec.to_dict() for spec in EXPERIMENTS],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return path


# ── Global comparison across every run of the study ─────────────────────────
BASELINE_NAME = "e01_lgbm_production_reference"


def _flag_set(run_dir: Path, threshold: float) -> Optional[np.ndarray]:
    """Boolean alert vector of a run on val_confirm, or None when unavailable.

    The persisted ``alert_at_selected`` flag is used when present: it is the
    exact decision taken by the runner. Recomputing ``score >= threshold``
    from the CSV can flip rows whose score sits one ULP below the threshold
    (models with many identical scores), which would silently change the
    confusion matrix.
    """
    predictions = run_dir / "predictions_val.csv"
    if not predictions.exists():
        return None
    frame = pd.read_csv(predictions)
    if "partition" in frame.columns:
        frame = frame[frame["partition"] == "val_confirm"]
    if frame.empty:
        return None
    if "alert_at_selected" in frame.columns:
        flags = frame["alert_at_selected"].to_numpy(dtype=int).astype(bool)
    else:
        flags = frame["score"].to_numpy(dtype=float) >= float(threshold)
    return flags, frame["y_true"].to_numpy(dtype=int)


def incremental_detection(
    frame: pd.DataFrame,
    runs_root: Path,
    baseline_name: str = BASELINE_NAME,
) -> pd.DataFrame:
    """Frauds detected on top of the baseline, and the FP cost of doing so.

    For every run the comparison uses its own threshold selected on
    ``val_select`` (the only legitimate selection rule) and measures the
    alerts that the baseline does **not** raise: how many frauds they rescue
    and how many false positives they add.
    """
    rows: List[Dict[str, Any]] = []
    baseline_rows = frame[frame["name"] == baseline_name]
    if baseline_rows.empty:
        return pd.DataFrame(columns=["run_id", "name", "added_tp", "added_fp", "added_precision"])
    base = baseline_rows.iloc[0]

    base_flags = None
    base_dir = Path(str(base["run_dir"]))
    if base_flags is None:
        base_flags = _flag_set(base_dir, float(base["selected_threshold"]))

    for _, row in frame.iterrows():
        run_dir = Path(str(row["run_dir"]))
        flags = _flag_set(run_dir, float(row["selected_threshold"]))
        if flags is None or base_flags is None:
            continue
        flagged, y_true = flags
        base_flagged, _ = base_flags
        if len(flagged) != len(base_flagged):
            continue

        extra = flagged & ~base_flagged
        added_tp = int(np.sum(extra & (y_true == 1)))
        added_fp = int(np.sum(extra & (y_true == 0)))
        missed_tp = int(np.sum(~flagged & (y_true == 1)))
        rows.append(
            {
                "run_id": row["run_id"],
                "name": row["name"],
                "added_tp": added_tp,
                "added_fp": added_fp,
                "added_alerts": added_tp + added_fp,
                "added_precision": (added_tp / (added_tp + added_fp)) if (added_tp + added_fp) else 0.0,
                "frauds_missed_vs_baseline": missed_tp,
                "cost_added": float(added_fp * 5.0 - added_tp * 150.0),
            }
        )
    return pd.DataFrame(rows)


def operating_range_table(
    runs_root: Optional[str | Path] = None,
    recall_targets: Sequence[float] = (0.70, 0.80, 0.90),
) -> pd.DataFrame:
    """Behaviour inside the operating range of interest.

    For every run this reads the *confirmation* threshold table and reports the
    best precision reachable while keeping recall at or above each target, with
    the FPR and the alert volume that implies. A model with a lower global
    PR-AUC can still dominate inside the range the business cares about.
    """
    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    rows: List[Dict[str, Any]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name == "fusion_studies":
            continue
        table_path = child / "threshold_analysis_confirm.csv"
        if not table_path.exists():
            continue
        table = pd.read_csv(table_path)
        if table.empty:
            continue
        name = child.name
        base_run_id = None
        run_file = child / "run.json"
        if run_file.exists():
            import json as _json

            with open(run_file, "r", encoding="utf-8") as f:
                run_doc = _json.load(f)
            name = run_doc.get("name", name)
            base_run_id = (run_doc.get("study") or {}).get("base_run_id")

        for target in recall_targets:
            feasible = table[table["recall"] >= float(target) - 1e-12]
            if feasible.empty:
                rows.append({
                    "name": name,
                    "base_run_id": base_run_id,
                    "recall_target": float(target),
                    "feasible": False,
                })
                continue
            best = feasible.sort_values(
                ["precision", "fpr"], ascending=[False, True], kind="mergesort"
            ).iloc[0]
            rows.append({
                "name": name,
                "base_run_id": base_run_id,
                "recall_target": float(target),
                "feasible": True,
                "threshold": float(best["threshold"]),
                "precision": float(best["precision"]),
                "recall": float(best["recall"]),
                "fpr": float(best["fpr"]),
                "alerts": int(best["alerts"]),
                "cost": float(best["cost"]),
            })
    return pd.DataFrame(rows)


def pr_auc_significance(
    y_true,
    scores_a,
    scores_b,
    n_boot: int = 300,
    seed: int = 42,
) -> Dict[str, Any]:
    """Paired bootstrap of the PR-AUC difference ``B - A``."""
    from sklearn.metrics import average_precision_score

    y = np.asarray(y_true, dtype=int).ravel()
    sa = np.asarray(scores_a, dtype=float).ravel()
    sb = np.asarray(scores_b, dtype=float).ravel()
    if len(y) != len(sa) or len(y) != len(sb):
        raise LabError("Las longitudes de y_true y de los scores no coinciden.")

    rng = np.random.default_rng(seed)
    deltas = np.empty(0, dtype=float)
    deltas_list: List[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), size=len(y))
        if len(np.unique(y[idx])) < 2:
            continue
        deltas_list.append(
            float(average_precision_score(y[idx], sb[idx]) - average_precision_score(y[idx], sa[idx]))
        )
    deltas = np.asarray(deltas_list, dtype=float)
    if len(deltas) == 0:
        raise LabError("El bootstrap no produjo muestras utilizables.")

    point = float(average_precision_score(y, sb) - average_precision_score(y, sa))
    return {
        "delta_pr_auc": point,
        "ci_low": float(np.percentile(deltas, 2.5)),
        "ci_high": float(np.percentile(deltas, 97.5)),
        "p_improvement": float(np.mean(deltas > 0)),
        "n_boot": int(len(deltas)),
    }


def pr_auc_significance_table(
    runs_root: Optional[str | Path] = None,
    baseline_name: str = BASELINE_NAME,
    n_boot: int = 300,
    seed: int = 42,
) -> pd.DataFrame:
    """PR-AUC difference of every run against the baseline, with a CI."""
    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    baseline_dir = None
    candidates: List[Tuple[str, Path]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name == "fusion_studies":
            continue
        if not (child / "predictions_val.csv").exists():
            continue
        name = child.name
        run_file = child / "run.json"
        if run_file.exists():
            import json as _json

            with open(run_file, "r", encoding="utf-8") as f:
                name = _json.load(f).get("name", name)
        if name == baseline_name:
            baseline_dir = child
        else:
            candidates.append((name, child))

    if baseline_dir is None:
        raise LabError(f"No se encontro la corrida base '{baseline_name}'.")

    def _confirm(run_dir: Path) -> tuple[np.ndarray, np.ndarray]:
        frame = pd.read_csv(run_dir / "predictions_val.csv")
        frame = frame[frame["partition"] == "val_confirm"]
        return (
            frame["y_true"].to_numpy(dtype=int),
            frame["score"].to_numpy(dtype=float),
        )

    y_base, s_base = _confirm(baseline_dir)
    rows: List[Dict[str, Any]] = []
    for name, run_dir in candidates:
        try:
            y, s = _confirm(run_dir)
        except Exception:  # noqa: BLE001 - a run without confirm rows is skipped
            continue
        if len(y) != len(y_base):
            continue
        if not np.array_equal(y, y_base):
            continue
        result = pr_auc_significance(y, s_base, s, n_boot=n_boot, seed=seed)
        rows.append({"name": name, **result})
    return pd.DataFrame(rows)


def cost_significance_table(
    runs_root: Optional[str | Path] = None,
    baseline_name: str = BASELINE_NAME,
    n_boot: int = 400,
    seed: int = 42,
) -> pd.DataFrame:
    """Bootstrap of the operating cost difference against the baseline.

    Every model is evaluated at **its own** threshold (the one selected on
    ``val_select``), so this measures the decision that would actually be
    deployed, not a re-tuned comparison. Positive delta means "cheaper than
    the baseline".
    """
    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    baseline_dir = None
    candidates: List[Tuple[str, Path]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name == "fusion_studies":
            continue
        if not (child / "predictions_val.csv").exists():
            continue
        name = child.name
        run_file = child / "run.json"
        if run_file.exists():
            import json as _json

            with open(run_file, "r", encoding="utf-8") as f:
                name = _json.load(f).get("name", name)
        if name == baseline_name:
            baseline_dir = child
        else:
            candidates.append((name, child))

    if baseline_dir is None:
        raise LabError(f"No se encontro la corrida base '{baseline_name}'.")

    def _confirm(run_dir: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (y, alert, fp_row, fn_row) for the confirmation partition."""
        frame = pd.read_csv(run_dir / "predictions_val.csv")
        frame = frame[frame["partition"] == "val_confirm"]
        y = frame["y_true"].to_numpy(dtype=int)
        if "alert_at_selected" in frame.columns:
            alert = frame["alert_at_selected"].to_numpy(dtype=int).astype(bool)
        else:
            alert = frame["score"].to_numpy(dtype=float) >= _threshold(run_dir)
        fp_row = (alert & (y == 0)).astype(float)
        fn_row = (~alert & (y == 1)).astype(float)
        return y, alert, fp_row, fn_row

    def _threshold(run_dir: Path) -> float:
        with open(run_dir / "metrics.json", "r", encoding="utf-8") as f:
            return float(json.load(f)["thresholds"]["selected"])

    y_base, _, fp_base, fn_base = _confirm(baseline_dir)
    base_cost = float(fp_base.sum() * 5.0 + fn_base.sum() * 150.0)

    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(y_base), size=(n_boot, len(y_base)))

    rows: List[Dict[str, Any]] = []
    for name, run_dir in candidates:
        y, _, fp_row, fn_row = _confirm(run_dir)
        if len(y) != len(y_base) or not np.array_equal(y, y_base):
            continue
        candidate_cost = float(fp_row.sum() * 5.0 + fn_row.sum() * 150.0)
        values: List[float] = []
        for idx in indices:
            base_sample = fp_base[idx].sum() * 5.0 + fn_base[idx].sum() * 150.0
            cand_sample = fp_row[idx].sum() * 5.0 + fn_row[idx].sum() * 150.0
            values.append(base_sample - cand_sample)
        deltas = np.asarray(values, dtype=float)
        rows.append(
            {
                "name": name,
                "baseline_cost": base_cost,
                "candidate_cost": candidate_cost,
                "delta_cost": base_cost - candidate_cost,
                "ci_low": float(np.percentile(deltas, 2.5)),
                "ci_high": float(np.percentile(deltas, 97.5)),
                "p_cheaper": float(np.mean(deltas > 0)),
                "n_boot": int(len(deltas)),
            }
        )
    return pd.DataFrame(rows)


def build_global_comparison(
    runs_root: Optional[str | Path] = None,
    baseline_name: str = BASELINE_NAME,
    output: Optional[str | Path] = None,
) -> pd.DataFrame:
    """Comparison table of every run in the lab, with deltas vs the baseline."""
    from src.experiment_lab.registry import load_run_summary

    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    rows: List[Dict[str, Any]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name == "fusion_studies":
            continue
        if not (child / "run.json").exists():
            continue
        rows.append(load_run_summary(child))

    if not rows:
        raise LabError(f"No hay corridas en {root} para comparar.")

    frame = pd.DataFrame(rows).sort_values("created_at", kind="mergesort").reset_index(drop=True)
    baseline_rows = frame[frame["name"] == baseline_name]
    if len(baseline_rows):
        frame = _deltas(frame, baseline_rows.iloc[0])

    gain = incremental_detection(frame, root, baseline_name=baseline_name)
    if len(gain):
        frame = frame.merge(gain.drop(columns=["name"]), on="run_id", how="left")

    target = Path(output or (root / "comparison_all.csv"))
    frame.to_csv(target, index=False)
    return frame


__all__ = [
    "BASELINE_NAME",
    "EXPERIMENTS",
    "PHASES",
    "build_global_comparison",
    "build_spec_config",
    "cost_significance_table",
    "incremental_detection",
    "operating_range_table",
    "pr_auc_significance",
    "pr_auc_significance_table",
    "run_program",
    "select_spec",
    "select_specs",
    "write_matrix",
]
