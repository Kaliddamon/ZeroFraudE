"""
src/experiment_lab/reporting.py
==============================
Shared evaluation/report artifacts for runs and studies.

The runner and the fusion study must report exactly the same quantities, so
the computation lives here once:

    * ``confusion_counts``      : TP/FP/FN/TN and derived rates at a threshold
    * ``evaluation_bundle``     : pr_auc + metrics @primary + @selected
    * ``capacity_bundle``       : precision@K / recall@K on a partition
    * ``write_confusion_artifacts`` : JSON + long CSV of confusion matrices
    * ``write_curve_artifacts`` : threshold table + PR/cost curves + PNG

All functions are pure except the ``write_*`` helpers, which only write inside
the run directory they receive (already validated by ``guards``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd

from src.experiment_lab import metrics as lab_metrics
from src.experiment_lab.config import ExperimentConfig
from src.experiment_lab.errors import LabError
from src.experiment_lab.plots import (
    save_cost_curve,
    save_pr_curve,
    save_threshold_diagnostics,
)
from src.experiment_lab.registry import write_json


def _safe_div(num: float, den: float) -> float:
    return float(num / den) if den else 0.0


def _arrays(y_true, y_score) -> Tuple[np.ndarray, np.ndarray]:
    y = np.asarray(y_true, dtype=int).ravel()
    s = np.asarray(y_score, dtype=float).ravel()
    if len(y) != len(s):
        raise LabError(f"y_true y y_score tienen longitudes distintas: {len(y)} vs {len(s)}.")
    if len(y) == 0:
        raise LabError("No se pueden calcular metricas sobre un conjunto vacio.")
    return y, s


def confusion_counts(
    y_true,
    y_score,
    threshold: float,
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
) -> Dict[str, Any]:
    """Confusion matrix at ``score >= threshold`` (the production rule)."""
    y, s = _arrays(y_true, y_score)
    t = float(threshold)
    flagged = s >= t
    tp = int(np.sum((y == 1) & flagged))
    fp = int(np.sum((y == 0) & flagged))
    fn = int(np.sum((y == 1) & ~flagged))
    tn = int(np.sum((y == 0) & ~flagged))
    return {
        "threshold": t,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": _safe_div(tp, tp + fp),
        "recall": _safe_div(tp, tp + fn),
        "fpr": _safe_div(fp, fp + tn),
        "fnr": _safe_div(fn, fn + tp),
        "alerts": tp + fp,
        "alerts_per_1000": float((tp + fp) * 1000.0 / len(y)),
        "cost": float(fp * cost_fp + fn * cost_fn),
        "n": int(len(y)),
        "n_fraud": int(y.sum()),
    }


def evaluation_bundle(
    y_true,
    scores,
    cfg: ExperimentConfig,
    selected: float,
) -> Dict[str, Any]:
    """Metrics at the primary threshold and at the val_select threshold."""
    primary = cfg.evaluation.primary_threshold
    k_values = cfg.evaluation.k_values
    at_primary = lab_metrics.compute_metrics(
        y_true, scores, primary, cfg.evaluation.cost_fp,
        cfg.evaluation.cost_fn, k_values,
    )
    at_selected = lab_metrics.compute_metrics(
        y_true, scores, selected, cfg.evaluation.cost_fp,
        cfg.evaluation.cost_fn, k_values,
    )
    return {
        "pr_auc": float(at_primary["pr_auc"]),
        "at_primary": at_primary,
        "at_selected": at_selected,
    }


def capacity_bundle(y_true, scores, k_values: Sequence[int]) -> Dict[str, Any]:
    """Alert-budget behaviour (scenario E): precision/recall at K reviews."""
    y, s = _arrays(y_true, scores)
    out: Dict[str, Any] = {}
    for k in k_values:
        out[str(int(k))] = {
            "k": int(k),
            "precision_at_k": lab_metrics.precision_at_k(y, s, k),
            "recall_at_k": lab_metrics.recall_at_k(y, s, k),
            "share_of_transactions": float(int(k) / max(len(y), 1)),
        }
    return out


def write_confusion_artifacts(
    run_dir: str | Path,
    partitions: Mapping[str, Tuple[Any, Any]],
    thresholds: Mapping[str, float],
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
    prefix: str = "",
) -> Dict[str, Any]:
    """Persist confusion matrices for every partition/operating point."""
    run_dir = Path(run_dir)
    document: Dict[str, Any] = {}
    rows = []
    for partition, (y, scores) in partitions.items():
        document[partition] = {}
        for label, threshold in thresholds.items():
            counts = confusion_counts(y, scores, threshold, cost_fp, cost_fn)
            document[partition][label] = counts
            rows.append({"partition": partition, "operating_point": label, **counts})

    write_json(run_dir / f"{prefix}confusion_matrix.json", document)
    pd.DataFrame(rows).to_csv(run_dir / f"{prefix}confusion_matrices.csv", index=False)
    return document


def write_curve_artifacts(
    run_dir: str | Path,
    name: str,
    y_select,
    scores_select,
    y_confirm,
    scores_confirm,
    cfg: ExperimentConfig,
    selected: float,
    prefix: str = "",
) -> Dict[str, Any]:
    """Threshold table, PR/cost curves and diagnostics for both partitions.

    ``threshold_analysis.csv`` / ``pr_curve.csv`` refer to the selection
    partition (the only one used to choose the threshold); the confirmation
    partition gets ``*_confirm`` files so both PR curves are available.
    """
    run_dir = Path(run_dir)
    cost_fp = cfg.evaluation.cost_fp
    cost_fn = cfg.evaluation.cost_fn
    primary = cfg.evaluation.primary_threshold

    table_select = lab_metrics.threshold_table(y_select, scores_select, cost_fp, cost_fn)
    table_confirm = lab_metrics.threshold_table(y_confirm, scores_confirm, cost_fp, cost_fn)

    table_select.to_csv(run_dir / f"{prefix}threshold_analysis.csv", index=False)
    table_confirm.to_csv(run_dir / f"{prefix}threshold_analysis_confirm.csv", index=False)
    lab_metrics.pr_curve_frame(table_select).to_csv(run_dir / f"{prefix}pr_curve.csv", index=False)
    lab_metrics.pr_curve_frame(table_confirm).to_csv(
        run_dir / f"{prefix}pr_curve_confirm.csv", index=False
    )

    cost_frame = lab_metrics.cost_curve_frame(y_select, scores_select, cost_fp, cost_fn)
    cost_frame.to_csv(run_dir / f"{prefix}cost_curve.csv", index=False)

    save_pr_curve(table_select, run_dir / f"{prefix}pr_curve.png",
                  title=f"PR — {name} (val_select)")
    save_pr_curve(table_confirm, run_dir / f"{prefix}pr_curve_confirm.png",
                  title=f"PR — {name} (val_confirm)")
    save_cost_curve(cost_frame, run_dir / f"{prefix}cost_curve.png",
                    selected_threshold=selected, primary_threshold=primary,
                    title=f"Cost — {name} (val_select)")
    save_threshold_diagnostics(
        table_select, run_dir / f"{prefix}threshold_diagnostics.png",
        selected_threshold=selected, title=f"Thresholds — {name} (val_select)",
    )
    return {"select": table_select, "confirm": table_confirm, "cost": cost_frame}
