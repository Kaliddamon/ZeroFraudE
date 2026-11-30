"""Unit tests: registry isolation, append-only index and run comparison."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.experiment_lab.errors import LabError, RunExistsError
from src.experiment_lab.registry import (
    append_index,
    compare_runs,
    load_run_summary,
    prepare_run_dir,
    read_index,
    record_run,
)
from tests.lab_utils import make_config, make_synthetic_csv


def _write_minimal_run(run_dir: Path, run_id: str, name: str, pr_auc: float) -> None:
    from src.experiment_lab.registry import write_json

    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        run_dir / "run.json",
        {
            "run_id": run_id,
            "name": name,
            "created_at": "2025-01-01T00:00:00+00:00",
            "seed": 42,
            "config_hash": "abc123",
            "tags": ["t"],
            "model": {"kind": "lightgbm"},
            "dataset": {"source": "data.csv", "sha256": "deadbeef"},
            "partitions": {
                "train": {"n": 100},
                "val_select": {"n": 30},
                "val_confirm": {"n": 20},
            },
        },
    )
    write_json(
        run_dir / "metrics.json",
        {
            "thresholds": {
                "primary": 0.5,
                "selected": 0.42,
                "selection_metric": "cost",
            },
            "val_select": {
                "at_selected": {
                    "pr_auc": pr_auc,
                    "total_cost": 100.0,
                    "precision": 0.8,
                    "recall": 0.7,
                    "alerts": 12,
                }
            },
            "val_confirm": {
                "at_selected": {
                    "pr_auc": pr_auc - 0.01,
                    "total_cost": 120.0,
                    "precision": 0.78,
                    "recall": 0.69,
                    "false_positive_rate": 0.01,
                    "alerts": 14,
                }
            },
            "test": {"status": "sealed"},
        },
    )


def test_two_configs_get_isolated_directories(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=250)
    base = make_config(csv, name="isolation")
    variant = make_config(
        csv, name="isolation", model={"params": {"learning_rate": 0.11}}
    )
    assert base.run_id() != variant.run_id()

    root = tmp_path / "runs"
    first = prepare_run_dir(base, runs_root=root)
    second = prepare_run_dir(variant, runs_root=root)
    assert first != second
    assert first.name == base.run_id()


def test_index_is_append_only_and_comparison_works(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    root.mkdir()

    run_a = root / "run_a"
    run_b = root / "run_b"
    _write_minimal_run(run_a, "run_a", "A", pr_auc=0.70)
    _write_minimal_run(run_b, "run_b", "B", pr_auc=0.80)

    record_run(run_a, {"run_id": "run_a", "name": "A"})
    record_run(run_b, {"run_id": "run_b", "name": "B"})

    index = read_index(runs_root=root)
    assert len(index) == 2
    assert list(index["run_id"]) == ["run_a", "run_b"]

    # Appending again must not erase previous entries.
    append_index({"run_id": "run_c", "name": "C"}, runs_root=root)
    assert len(read_index(runs_root=root)) == 3

    frame = compare_runs(runs_root=root)
    assert len(frame) == 2
    assert set(frame["run_id"]) == {"run_a", "run_b"}
    assert frame.loc[frame["run_id"] == "run_b", "val_confirm_pr_auc"].iloc[0] == pytest.approx(
        0.79
    )
    assert (frame["test_status"] == "sealed").all()

    output = tmp_path / "comparison.csv"
    compare_runs(runs_root=root, output=output)
    assert output.exists()
    assert len(pd.read_csv(output)) == 2


def test_summary_requires_a_valid_run_dir(tmp_path: Path) -> None:
    with pytest.raises(LabError):
        load_run_summary(tmp_path / "empty")


def test_record_run_writes_entry_inside_run(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    run_dir = root / "run_x"
    _write_minimal_run(run_dir, "run_x", "X", pr_auc=0.6)

    record_run(run_dir, {"run_id": "run_x", "name": "X"})
    assert (run_dir / "index_entry.json").exists()


def test_prepare_run_dir_collision(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=250)
    cfg = make_config(csv)
    root = tmp_path / "runs"
    prepare_run_dir(cfg, runs_root=root)
    with pytest.raises(RunExistsError):
        prepare_run_dir(cfg, runs_root=root)
