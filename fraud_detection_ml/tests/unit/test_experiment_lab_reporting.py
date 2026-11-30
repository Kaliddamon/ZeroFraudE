"""Unit tests: shared reporting artifacts (confusion matrices, bundles)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from src.experiment_lab import reporting
from tests.lab_utils import make_config, make_synthetic_csv

Y = np.array([0, 0, 1, 1])
S = np.array([0.10, 0.90, 0.80, 0.95])


def test_confusion_counts_hand_computed() -> None:
    counts = reporting.confusion_counts(Y, S, 0.80, cost_fp=5.0, cost_fn=150.0)

    assert counts["tp"] == 2
    assert counts["fp"] == 1
    assert counts["fn"] == 0
    assert counts["tn"] == 1
    assert counts["precision"] == pytest.approx(2 / 3)
    assert counts["recall"] == pytest.approx(1.0)
    assert counts["fpr"] == pytest.approx(0.5)
    assert counts["fnr"] == pytest.approx(0.0)
    assert counts["alerts"] == 3
    assert counts["alerts_per_1000"] == pytest.approx(750.0)
    assert counts["cost"] == pytest.approx(5.0)
    assert counts["n"] == 4
    assert counts["n_fraud"] == 2


def test_confusion_counts_threshold_is_inclusive() -> None:
    counts = reporting.confusion_counts(np.array([1]), np.array([0.5]), 0.5)
    assert counts["tp"] == 1


def test_confusion_counts_rejects_mismatched_lengths() -> None:
    from src.experiment_lab.errors import LabError

    with pytest.raises(LabError):
        reporting.confusion_counts(np.array([0, 1]), np.array([0.5]), 0.5)


def test_evaluation_bundle_exposes_primary_and_selected(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=200)
    cfg = make_config(csv)
    bundle = reporting.evaluation_bundle(Y, S, cfg, selected=0.80)

    # Scores sorted desc: 0.95 (fraud), 0.90 (legit), 0.80 (fraud), 0.10 (legit).
    assert bundle["pr_auc"] == pytest.approx((1.0 + 2 / 3) / 2)
    assert bundle["at_primary"]["threshold_used"] == pytest.approx(0.50)
    assert bundle["at_selected"]["threshold_used"] == pytest.approx(0.80)
    assert bundle["at_selected"]["total_cost"] == pytest.approx(5.0)


def test_capacity_bundle_counts_reviews(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=200)
    bundle = reporting.capacity_bundle(Y, S, [1, 2, 4])

    assert bundle["1"]["precision_at_k"] == pytest.approx(1.0)
    assert bundle["1"]["recall_at_k"] == pytest.approx(0.5)
    assert bundle["2"]["precision_at_k"] == pytest.approx(0.5)
    assert bundle["4"]["recall_at_k"] == pytest.approx(1.0)
    assert bundle["2"]["share_of_transactions"] == pytest.approx(0.5)


def test_write_confusion_artifacts_roundtrip(tmp_path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    document = reporting.write_confusion_artifacts(
        run_dir,
        {"val_select": (Y, S), "val_confirm": (Y, S + 0.01)},
        {"selected": 0.80, "primary": 0.50},
    )

    assert set(document) == {"val_select", "val_confirm"}
    for partition in document.values():
        assert set(partition) == {"selected", "primary"}

    persisted = json.loads((run_dir / "confusion_matrix.json").read_text(encoding="utf-8"))
    assert persisted == document

    import pandas as pd

    frame = pd.read_csv(run_dir / "confusion_matrices.csv")
    assert len(frame) == 4
    assert set(frame["partition"]) == {"val_select", "val_confirm"}
    assert set(frame["operating_point"]) == {"selected", "primary"}


def test_write_curve_artifacts_creates_both_partitions(tmp_path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=200)
    cfg = make_config(csv)
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    rng = np.random.default_rng(0)
    y_select = (rng.random(120) < 0.2).astype(int)
    s_select = np.clip(y_select * 0.5 + rng.random(120) * 0.6, 0, 1)
    y_confirm = (rng.random(80) < 0.2).astype(int)
    s_confirm = np.clip(y_confirm * 0.5 + rng.random(80) * 0.6, 0, 1)

    tables = reporting.write_curve_artifacts(
        run_dir, "unit", y_select, s_select, y_confirm, s_confirm, cfg, selected=0.5
    )

    for name in (
        "threshold_analysis.csv",
        "threshold_analysis_confirm.csv",
        "pr_curve.csv",
        "pr_curve_confirm.csv",
        "cost_curve.csv",
        "pr_curve.png",
        "pr_curve_confirm.png",
        "cost_curve.png",
        "threshold_diagnostics.png",
    ):
        assert (run_dir / name).exists(), name

    assert len(tables["select"]) > 0 and len(tables["confirm"]) > 0
