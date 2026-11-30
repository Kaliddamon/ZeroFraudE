"""Unit tests: hand-computed metrics, threshold tables and operating points."""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.evaluation.metrics import compute_all_metrics
from src.experiment_lab import metrics as lab_metrics
from src.experiment_lab.config import EvaluationConfig

Y = np.array([0, 0, 1, 1])
S = np.array([0.10, 0.90, 0.80, 0.95])


def test_hand_computed_metrics() -> None:
    m = lab_metrics.compute_metrics(Y, S, threshold=0.50, cost_fp=5.0, cost_fn=150.0, k_values=[2])

    assert m["true_positives"] == 2
    assert m["false_positives"] == 1
    assert m["false_negatives"] == 0
    assert m["true_negatives"] == 1
    assert m["precision"] == pytest.approx(2 / 3)
    assert m["recall"] == pytest.approx(1.0)
    assert m["f1"] == pytest.approx(0.8)
    assert m["false_positive_rate"] == pytest.approx(0.5)
    assert m["false_discovery_rate"] == pytest.approx(1 / 3)
    assert m["alerts"] == 3
    assert m["alerts_per_1000"] == pytest.approx(750.0)
    assert m["total_cost"] == pytest.approx(5.0)
    assert m["brier_score"] == pytest.approx(np.mean((S - Y) ** 2))

    # Top-2 scores are 0.95 (fraud) and 0.90 (legit).
    assert m["precision_at_2"] == pytest.approx(0.5)
    assert m["recall_at_2"] == pytest.approx(0.5)


def test_metrics_match_production_bundle() -> None:
    lab = lab_metrics.compute_metrics(Y, S, threshold=0.80, cost_fp=5.0, cost_fn=150.0)
    production = compute_all_metrics(Y, S, threshold=0.80, cost_fp=5.0, cost_fn=150.0)

    for key in (
        "pr_auc", "roc_auc", "precision", "recall", "f1",
        "true_positives", "false_positives", "true_negatives", "false_negatives",
        "false_positive_rate", "total_cost",
    ):
        assert lab[key] == pytest.approx(production[key])


def test_threshold_table_matches_confusion_at_each_threshold() -> None:
    table = lab_metrics.threshold_table(Y, S, cost_fp=5.0, cost_fn=150.0)
    assert len(table) == len(np.unique(S))
    assert table["threshold"].is_monotonic_increasing

    for _, row in table.iterrows():
        prod = compute_all_metrics(Y, S, threshold=row["threshold"], cost_fp=5.0, cost_fn=150.0)
        assert int(row["tp"]) == prod["true_positives"]
        assert int(row["fp"]) == prod["false_positives"]
        assert int(row["fn"]) == prod["false_negatives"]
        assert int(row["tn"]) == prod["true_negatives"]
        assert row["precision"] == pytest.approx(prod["precision"])
        assert row["recall"] == pytest.approx(prod["recall"])
        assert row["cost"] == pytest.approx(prod["total_cost"])


def test_threshold_table_monotonicity() -> None:
    table = lab_metrics.threshold_table(Y, S)
    # Ascending thresholds: fewer alerts, never more TP/FP.
    assert np.all(np.diff(table["tp"]) <= 0)
    assert np.all(np.diff(table["fp"]) <= 0)
    assert np.all(np.diff(table["alerts"]) <= 0)


def test_select_threshold_cost_and_f1() -> None:
    table = lab_metrics.threshold_table(Y, S, cost_fp=5.0, cost_fn=150.0)
    cost_threshold = lab_metrics.select_threshold(table, "cost")
    assert cost_threshold == pytest.approx(0.80)
    assert table.loc[table["threshold"] == cost_threshold, "cost"].iloc[0] == pytest.approx(5.0)

    f1_threshold = lab_metrics.select_threshold(table, "f1")
    assert table.loc[table["threshold"] == f1_threshold, "f1"].iloc[0] == pytest.approx(
        table["f1"].max()
    )


def test_operating_points_precision_and_recall_targets() -> None:
    cfg = EvaluationConfig(
        precision_targets=[0.90, 1.0],
        recall_targets=[0.5, 1.0],
        k_values=[2],
    )
    table = lab_metrics.threshold_table(Y, S)
    points = lab_metrics.operating_points(table, cfg)

    assert points["min_cost"]["threshold"] == pytest.approx(0.80)
    assert points["precision_0.90"]["feasible"] is True
    assert points["precision_0.90"]["precision"] >= 0.90
    assert points["precision_1.00"]["feasible"] is True
    assert points["precision_1.00"]["precision"] == pytest.approx(1.0)
    assert points["recall_0.50"]["feasible"] is True
    assert points["recall_0.50"]["recall"] >= 0.50
    assert points["recall_1.00"]["feasible"] is True

    # A target can be infeasible: here the top score is a legitimate row.
    infeasible_table = lab_metrics.threshold_table(
        np.array([0, 1]), np.array([0.90, 0.50])
    )
    infeasible = lab_metrics.operating_points(
        infeasible_table,
        EvaluationConfig(precision_targets=[0.90], recall_targets=[1.0], k_values=[1]),
    )
    assert infeasible["precision_0.90"]["feasible"] is False
    assert infeasible["recall_1.00"]["feasible"] is True


def test_precision_and_recall_at_k() -> None:
    assert lab_metrics.precision_at_k(Y, S, 1) == pytest.approx(1.0)
    assert lab_metrics.recall_at_k(Y, S, 1) == pytest.approx(0.5)
    assert lab_metrics.precision_at_k(Y, S, 4) == pytest.approx(0.5)
    assert lab_metrics.recall_at_k(Y, S, 4) == pytest.approx(1.0)


def test_cost_curve_grid() -> None:
    frame = lab_metrics.cost_curve_frame(Y, S, n_points=5)
    assert len(frame) == 5
    assert frame["threshold"].iloc[0] == pytest.approx(0.01)
    assert frame["threshold"].iloc[-1] == pytest.approx(0.99)
    assert (frame["cost"] >= 0).all()


def test_bootstrap_ci_is_deterministic_for_same_seed() -> None:
    other = S + 0.01
    a = lab_metrics.paired_bootstrap_ci(Y, S, other, 0.5, n_boot=50, seed=123)
    b = lab_metrics.paired_bootstrap_ci(Y, S, other, 0.5, n_boot=50, seed=123)
    assert a == b
    assert a["ci_low"] <= a["ci_high"]


def test_single_class_partition_does_not_crash() -> None:
    m = lab_metrics.compute_metrics(np.zeros(5), np.linspace(0, 1, 5), 0.5, k_values=[2])
    assert math.isnan(m["pr_auc"])
    assert m["true_positives"] == 0
