"""
src/experiment_lab/metrics.py
=============================
Standardised evaluation for the lab.

The production metric implementation (``compute_all_metrics``) is reused for
PR-AUC, ROC-AUC, precision, recall, F1, FPR, confusion matrix and cost. On top
of it the lab adds the metrics required by the experimental plan:

    Brier score, false discovery rate, alert volume, alerts per 1k
    transactions, precision@K / recall@K, threshold tables and operating
    points for the research scenarios A-E.

All functions are pure (no disk writes) and return JSON-serializable values.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

from src.evaluation.metrics import compute_all_metrics
from src.experiment_lab.config import EvaluationConfig
from src.experiment_lab.errors import LabError


def _safe_div(num: float, den: float, default: float = 0.0) -> float:
    return float(num / den) if den else float(default)


def _as_arrays(y_true, y_score):
    y = np.asarray(y_true, dtype=int).ravel()
    s = np.asarray(y_score, dtype=float).ravel()
    if len(y) != len(s):
        raise LabError(f"y_true y y_score tienen longitudes distintas: {len(y)} vs {len(s)}")
    if len(y) == 0:
        raise LabError("No se pueden calcular metricas sobre un conjunto vacio.")
    return y, s


def _confusion(y: np.ndarray, s: np.ndarray, threshold: float):
    pred = (s >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return int(tn), int(fp), int(fn), int(tp)


def precision_at_k(y_true, y_score, k: int) -> float:
    """Precision among the ``k`` highest-scored transactions."""
    y, s = _as_arrays(y_true, y_score)
    m = min(int(k), len(y))
    if m <= 0:
        return 0.0
    order = np.argsort(-s, kind="mergesort")
    return float(y[order[:m]].sum() / m)


def recall_at_k(y_true, y_score, k: int) -> float:
    """Recall captured by alerting the ``k`` highest-scored transactions."""
    y, s = _as_arrays(y_true, y_score)
    positives = int(y.sum())
    if positives == 0:
        return 0.0
    m = min(int(k), len(y))
    order = np.argsort(-s, kind="mergesort")
    return float(y[order[:m]].sum() / positives)


def compute_metrics(
    y_true,
    y_score,
    threshold: float,
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
    k_values: Optional[Iterable[int]] = None,
    prefix: str = "",
) -> Dict[str, Any]:
    """Full metric bundle at a fixed threshold.

    ``prefix`` allows building flat dictionaries such as
    ``precision_at_primary`` while keeping the base metric names intact.
    """
    y, s = _as_arrays(y_true, y_score)
    k_list = list(k_values or [])

    if len(np.unique(y)) == 2:
        base = compute_all_metrics(y, s, threshold=threshold, cost_fp=cost_fp, cost_fn=cost_fn)
    else:
        tn, fp, fn, tp = _confusion(y, s, threshold)
        base = {
            "pr_auc": float("nan"),
            "roc_auc": float("nan"),
            "f1": _safe_div(2 * tp, 2 * tp + fp + fn),
            "precision": _safe_div(tp, tp + fp),
            "recall": _safe_div(tp, tp + fn),
            "true_positives": tp,
            "false_positives": fp,
            "true_negatives": tn,
            "false_negatives": fn,
            "false_positive_rate": _safe_div(fp, fp + tn),
            "false_negative_rate": _safe_div(fn, fn + tp),
            "total_cost": float(fp * cost_fp + fn * cost_fn),
            "cost_fp": cost_fp,
            "cost_fn": cost_fn,
            "threshold_used": threshold,
            "n_samples": int(len(y)),
            "n_fraud": int(y.sum()),
            "fraud_rate": float(y.mean()),
        }

    tn = int(base["true_negatives"])
    fp = int(base["false_positives"])
    fn = int(base["false_negatives"])
    tp = int(base["true_positives"])
    alerts = tp + fp

    result: Dict[str, Any] = dict(base)
    result.update(
        {
            "brier_score": float(np.mean((s - y) ** 2)),
            "false_discovery_rate": _safe_div(fp, tp + fp),
            "alerts": int(alerts),
            "alerts_per_1000": float(alerts * 1000.0 / len(y)),
            "cost_per_1000": float(base["total_cost"] * 1000.0 / len(y)),
        }
    )
    for k in k_list:
        result[f"precision_at_{int(k)}"] = precision_at_k(y, s, k)
        result[f"recall_at_{int(k)}"] = recall_at_k(y, s, k)

    if prefix:
        return {f"{prefix}{key}": value for key, value in result.items()}
    return result


def threshold_table(
    y_true,
    y_score,
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
) -> pd.DataFrame:
    """Metrics for every distinct score value (ascending thresholds).

    ``score >= threshold`` matches the production decision rule. Thresholds
    that are equal to a score exactly reproduce the achievable confusion
    matrices, without adding arbitrary grid points.
    """
    y, s = _as_arrays(y_true, y_score)
    order = np.argsort(-s, kind="mergesort")
    s_desc = s[order]
    y_desc = y[order]

    # Last position of each group of equal scores.
    last_idx = np.r_[np.where(np.diff(s_desc) != 0)[0], len(s_desc) - 1]
    tp_cum = np.cumsum(y_desc)[last_idx]
    included = last_idx + 1
    fp_cum = included - tp_cum

    total_pos = int(y.sum())
    total_neg = int(len(y) - total_pos)

    # Ascending for readability and parity with sklearn's threshold ordering.
    tp = tp_cum[::-1].astype(int)
    fp = fp_cum[::-1].astype(int)
    thresholds = s_desc[last_idx][::-1]

    fn = total_pos - tp
    tn = total_neg - fp
    precision = np.divide(tp, tp + fp, out=np.zeros(len(tp), dtype=float), where=(tp + fp) > 0)
    recall = np.divide(tp, total_pos, out=np.zeros(len(tp), dtype=float), where=total_pos > 0)
    f1 = np.divide(2 * tp, 2 * tp + fp + fn, out=np.zeros(len(tp), dtype=float),
                   where=(2 * tp + fp + fn) > 0)
    f2 = np.divide(5 * tp, 5 * tp + fp + 4 * fn, out=np.zeros(len(tp), dtype=float),
                   where=(5 * tp + fp + 4 * fn) > 0)
    fpr = np.divide(fp, total_neg, out=np.zeros(len(fp), dtype=float), where=total_neg > 0)
    fdr = np.divide(fp, tp + fp, out=np.zeros(len(fp), dtype=float), where=(tp + fp) > 0)
    cost = fp * cost_fp + fn * cost_fn

    return pd.DataFrame(
        {
            "threshold": thresholds.astype(float),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "f2": f2,
            "fpr": fpr,
            "fdr": fdr,
            "alerts": tp + fp,
            "cost": cost.astype(float),
            "alerts_per_1000": (tp + fp) * 1000.0 / len(y),
        }
    )


def select_threshold(table: pd.DataFrame, metric: str = "cost") -> float:
    """Pick a threshold from a threshold table with deterministic tie-breaking.

    The table is ascending in threshold; ``idxmin``/``idxmax`` therefore return
    the lowest threshold among ties, matching the production
    ``find_optimal_threshold`` iteration order.
    """
    if table is None or len(table) == 0:
        raise LabError("Tabla de umbrales vacia: no se puede seleccionar umbral.")
    if metric == "cost":
        row_idx = table["cost"].idxmin()
    elif metric == "f1":
        row_idx = table["f1"].idxmax()
    elif metric == "f2":
        row_idx = table["f2"].idxmax()
    else:
        raise LabError(f"Metrica de seleccion no soportada: {metric}")
    return float(table.loc[row_idx, "threshold"])


def _point(row: pd.Series) -> Dict[str, Any]:
    return {
        "threshold": float(row["threshold"]),
        "tp": int(row["tp"]),
        "fp": int(row["fp"]),
        "fn": int(row["fn"]),
        "tn": int(row["tn"]),
        "precision": float(row["precision"]),
        "recall": float(row["recall"]),
        "f1": float(row["f1"]),
        "f2": float(row["f2"]),
        "fpr": float(row["fpr"]),
        "fdr": float(row["fdr"]),
        "alerts": int(row["alerts"]),
        "cost": float(row["cost"]),
    }


def operating_points(table: pd.DataFrame, cfg: EvaluationConfig) -> Dict[str, Any]:
    """Research scenarios A-E read off the validation threshold table.

    - min_cost          : scenario D
    - best_f1 / best_f2 : balanced / recall-oriented references
    - precision_>=x     : scenario B (0.90) and C (0.95)
    - recall_>=x        : scenario A (keep recall, maximise precision)
    - alert budget      : scenario E is derived from precision@K elsewhere
    """
    if table is None or len(table) == 0:
        raise LabError("Tabla de umbrales vacia.")

    points: Dict[str, Any] = {
        "min_cost": _point(table.loc[table["cost"].idxmin()]),
        "best_f1": _point(table.loc[table["f1"].idxmax()]),
        "best_f2": _point(table.loc[table["f2"].idxmax()]),
    }

    for target in cfg.precision_targets:
        feasible = table[table["precision"] >= float(target)]
        key = f"precision_{target:.2f}"
        if len(feasible) == 0:
            points[key] = {"feasible": False, "target": float(target)}
        else:
            # Maximise recall, then minimise cost, then prefer higher threshold.
            chosen = feasible.sort_values(
                ["recall", "cost", "threshold"], ascending=[False, True, False]
            ).iloc[0]
            points[key] = {"feasible": True, "target": float(target), **_point(chosen)}

    for target in cfg.recall_targets:
        feasible = table[table["recall"] >= float(target)]
        key = f"recall_{target:.2f}"
        if len(feasible) == 0:
            points[key] = {"feasible": False, "target": float(target)}
        else:
            chosen = feasible.sort_values(
                ["precision", "cost", "threshold"], ascending=[False, True, False]
            ).iloc[0]
            points[key] = {"feasible": True, "target": float(target), **_point(chosen)}

    return points


def pr_curve_frame(table: pd.DataFrame) -> pd.DataFrame:
    """Compact PR curve (threshold, precision, recall, tp/fp/fn)."""
    cols = ["threshold", "precision", "recall", "tp", "fp", "fn", "cost"]
    return table[cols].copy()


def cost_curve_frame(
    y_true,
    y_score,
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
    n_points: int = 99,
) -> pd.DataFrame:
    """Cost and alert volume over a regular threshold grid (0.01..0.99)."""
    y, s = _as_arrays(y_true, y_score)
    rows: List[Dict[str, Any]] = []
    for threshold in np.linspace(0.01, 0.99, n_points):
        tn, fp, fn, tp = _confusion(y, s, float(threshold))
        rows.append(
            {
                "threshold": float(threshold),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": _safe_div(tp, tp + fp),
                "recall": _safe_div(tp, tp + fn),
                "alerts": tp + fp,
                "cost": float(fp * cost_fp + fn * cost_fn),
            }
        )
    return pd.DataFrame(rows)


def paired_bootstrap_ci(
    y_true,
    y_score_a,
    y_score_b,
    threshold: float,
    cost_fp: float = 5.0,
    cost_fn: float = 150.0,
    metric: str = "cost",
    n_boot: int = 300,
    seed: int = 42,
) -> Dict[str, float]:
    """Bootstrap CI for the difference ``metric(B) - metric(A)``.

    Uses paired resampling of rows so both systems see identical resamples.
    Positive deltas favour model B for ``metric='cost'`` (reported as A - B so
    positive always means "B is better").
    """
    y, sa = _as_arrays(y_true, y_score_a)
    _, sb = _as_arrays(y_true, y_score_b)
    if metric not in ("cost", "precision", "recall"):
        raise LabError("Bootstrap soportado para cost, precision o recall.")

    def _metric(yy: np.ndarray, ss: np.ndarray) -> float:
        _, fp, fn, tp = _confusion(yy, ss, threshold)
        if metric == "cost":
            return float(fp * cost_fp + fn * cost_fn)
        if metric == "precision":
            return _safe_div(tp, tp + fp)
        return _safe_div(tp, tp + fn)

    rng = np.random.default_rng(seed)
    n = len(y)
    deltas = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        idx = rng.integers(0, n, size=n)
        a = _metric(y[idx], sa[idx])
        b = _metric(y[idx], sb[idx])
        deltas[i] = (a - b) if metric == "cost" else (b - a)

    return {
        "delta": float(_metric(y, sb) - _metric(y, sa)) if metric != "cost"
        else float(_metric(y, sa) - _metric(y, sb)),
        "ci_low": float(np.percentile(deltas, 2.5)),
        "ci_high": float(np.percentile(deltas, 97.5)),
        "p_improvement": float(np.mean(deltas > 0)),
        "n_boot": int(n_boot),
        "threshold": float(threshold),
        "metric": metric,
    }
