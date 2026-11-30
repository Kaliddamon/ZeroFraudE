"""
src/experiment_lab/registry.py
==============================
Run registry and artifact isolation.

Every experiment gets its own immutable-by-default directory:

    experiments/lab_runs/<slug>__<config_hash[:12]>/

An append-only ``index.jsonl`` keeps the catalogue of runs, and
``compare_runs`` builds a tidy CSV for same-conditions model comparisons.

Existing run directories are never overwritten implicitly. ``overwrite=True``
renames the previous directory to ``<run_id>.prev-<utc timestamp>`` first, so no
result is ever destroyed.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd

from src.experiment_lab.config import ExperimentConfig, PROJECT_ROOT
from src.experiment_lab.errors import LabError, RunExistsError
from src.experiment_lab.guards import (
    DEFAULT_RUNS_ROOT,
    assert_run_dir_available,
    assert_writable_run_dir,
)

INDEX_FILENAME = "index.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git_sha(repo_root: Optional[Path] = None) -> Optional[str]:
    """Current commit SHA, or None when git is unavailable."""
    root = Path(repo_root or PROJECT_ROOT)
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.stdout.strip()
    return sha or None


def environment_versions() -> Dict[str, str]:
    from importlib import metadata

    versions = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    for package in ("lightgbm", "scikit-learn", "pandas", "numpy", "joblib"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = "not-installed"
    return versions


def prepare_run_dir(
    cfg: ExperimentConfig,
    runs_root: Optional[str | Path] = None,
    overwrite: bool = False,
) -> Path:
    """Create (or recycle) the directory of a run under the lab runs root."""
    root = assert_writable_run_dir(runs_root or DEFAULT_RUNS_ROOT)
    root.mkdir(parents=True, exist_ok=True)

    run_dir = assert_run_dir_available(root / cfg.run_id(), overwrite=overwrite)
    if run_dir.exists() and overwrite:
        backup = root / f"{run_dir.name}.prev-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
        if backup.exists():
            raise RunExistsError(f"El backup de la corrida anterior ya existe: {backup}")
        os.replace(run_dir, backup)

    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir


def write_json(path: str | Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(to_jsonable(data), f, indent=2, ensure_ascii=False)


def to_jsonable(value: Any) -> Any:
    """Recursively convert numpy/pandas scalars to plain JSON types."""
    import numpy as np

    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float) and (value != value):  # NaN
        return None
    if isinstance(value, Path):
        return str(value)
    return value


def index_path(runs_root: Optional[str | Path] = None) -> Path:
    root = assert_writable_run_dir(runs_root or DEFAULT_RUNS_ROOT)
    return root / INDEX_FILENAME


def append_index(entry: Dict[str, Any], runs_root: Optional[str | Path] = None) -> Path:
    """Append one line to the catalogue and return the index path."""
    path = index_path(runs_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(to_jsonable(entry), ensure_ascii=False) + "\n")
    return path


def record_run(run_dir: str | Path, entry: Dict[str, Any]) -> None:
    """Persist the run entry both inside the run and in the global index."""
    run_dir = Path(run_dir)
    write_json(run_dir / "index_entry.json", entry)
    append_index(entry, runs_root=run_dir.parent)


def read_index(runs_root: Optional[str | Path] = None) -> pd.DataFrame:
    path = index_path(runs_root)
    if not path.exists():
        return pd.DataFrame()
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def _get(metrics: Dict[str, Any], *path: str, default: Any = None) -> Any:
    current: Any = metrics
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _config_summary(run: Dict[str, Any]) -> Optional[str]:
    """Compact human-readable configuration string for comparison tables."""
    cfg = run.get("config") or {}
    if not cfg:
        return None
    features = cfg.get("features") or {}
    model = cfg.get("model") or {}
    kind = model.get("kind") or _get(run, "model", "kind", default=None)
    params = model.get("params") or {}
    keys = (
        "n_estimators", "learning_rate", "num_leaves", "min_child_samples",
        "max_depth", "scale_pos_weight_mode", "scale_pos_weight", "class_weight",
        "C", "max_iter",
    )
    bits = [f"{key}={params[key]}" for key in keys if key in params]
    summary = str(kind)
    if bits:
        summary += " | " + ",".join(bits)
    extras = features.get("extras") or []
    exclude = features.get("exclude") or []
    if extras:
        summary += " | +extras=" + ",".join(extras)
    if exclude:
        summary += " | -feat=" + ",".join(exclude)
    if features.get("use_scaler"):
        summary += " | scaler"
    return summary


def load_run_summary(run_dir: str | Path) -> Dict[str, Any]:
    """Flatten one run into a comparison row (missing files tolerated)."""
    run_dir = Path(run_dir)
    run = {}
    metrics = {}
    run_file = run_dir / "run.json"
    metrics_file = run_dir / "metrics.json"
    if run_file.exists():
        with open(run_file, "r", encoding="utf-8") as f:
            run = json.load(f)
    if metrics_file.exists():
        with open(metrics_file, "r", encoding="utf-8") as f:
            metrics = json.load(f)

    if not run and not metrics:
        raise LabError(f"No parece un directorio de corrida valido: {run_dir}")

    confirm = ("val_confirm", "at_selected")
    select = ("val_select", "at_selected")
    primary = ("val_confirm", "at_primary")
    capacity = metrics.get("capacity") or {}
    summary = {
        "run_id": run.get("run_id", run_dir.name),
        "name": run.get("name"),
        "created_at": run.get("created_at"),
        "tags": ",".join(run.get("tags", []) or []),
        "model_kind": _get(run, "model", "kind", default=None),
        "base_run_id": _get(run, "study", "base_run_id", default=None),
        "config_summary": _config_summary(run),
        "seed": run.get("seed"),
        "config_hash": run.get("config_hash"),
        "dataset_source": _get(run, "dataset", "source", default=None),
        "dataset_sha256": _get(run, "dataset", "sha256", default=None),
        "n_train": _get(run, "partitions", "train", "n", default=None),
        "n_val_select": _get(run, "partitions", "val_select", "n", default=None),
        "n_val_confirm": _get(run, "partitions", "val_confirm", "n", default=None),
        "selection_metric": _get(metrics, "thresholds", "selection_metric", default=None),
        "selected_threshold": _get(metrics, "thresholds", "selected", default=None),
        "primary_threshold": _get(metrics, "thresholds", "primary", default=None),
        "val_select_pr_auc": _get(metrics, *select, "pr_auc", default=None),
        "val_select_cost": _get(metrics, *select, "total_cost", default=None),
        "val_select_precision": _get(metrics, *select, "precision", default=None),
        "val_select_recall": _get(metrics, *select, "recall", default=None),
        "val_select_f1": _get(metrics, *select, "f1", default=None),
        "val_select_alerts": _get(metrics, *select, "alerts", default=None),
        "val_confirm_pr_auc": _get(metrics, *confirm, "pr_auc", default=None),
        "val_confirm_cost": _get(metrics, *confirm, "total_cost", default=None),
        "val_confirm_precision": _get(metrics, *confirm, "precision", default=None),
        "val_confirm_recall": _get(metrics, *confirm, "recall", default=None),
        "val_confirm_f1": _get(metrics, *confirm, "f1", default=None),
        "val_confirm_fpr": _get(metrics, *confirm, "false_positive_rate", default=None),
        "val_confirm_brier": _get(metrics, *confirm, "brier_score", default=None),
        "val_confirm_tp": _get(metrics, *confirm, "true_positives", default=None),
        "val_confirm_fp": _get(metrics, *confirm, "false_positives", default=None),
        "val_confirm_fn": _get(metrics, *confirm, "false_negatives", default=None),
        "val_confirm_tn": _get(metrics, *confirm, "true_negatives", default=None),
        "val_confirm_alerts": _get(metrics, *confirm, "alerts", default=None),
        "val_confirm_precision_at_primary": _get(metrics, *primary, "precision", default=None),
        "val_confirm_recall_at_primary": _get(metrics, *primary, "recall", default=None),
        "val_confirm_fpr_at_primary": _get(metrics, *primary, "false_positive_rate", default=None),
        "val_confirm_cost_at_primary": _get(metrics, *primary, "total_cost", default=None),
        "val_confirm_tp_at_primary": _get(metrics, *primary, "true_positives", default=None),
        "val_confirm_fp_at_primary": _get(metrics, *primary, "false_positives", default=None),
        "val_confirm_fn_at_primary": _get(metrics, *primary, "false_negatives", default=None),
        "test_status": _get(metrics, "test", "status", default="not-run"),
        "run_dir": str(run_dir),
    }
    for key in sorted(capacity, key=lambda value: int(value)):
        entry = capacity[key] or {}
        summary[f"val_confirm_precision_at_{key}"] = entry.get("precision_at_k")
        summary[f"val_confirm_recall_at_{key}"] = entry.get("recall_at_k")
    return summary


def compare_runs(
    runs_root: Optional[str | Path] = None,
    run_ids: Optional[Iterable[str]] = None,
    output: Optional[str | Path] = None,
    sort_by: str = "created_at",
) -> pd.DataFrame:
    """Build a comparison table for runs evaluated under identical conditions."""
    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    if not root.exists():
        raise LabError(f"No existe el directorio de corridas: {root}")

    if run_ids is not None:
        dirs = [root / run_id for run_id in run_ids]
    else:
        dirs = sorted(
            p for p in root.iterdir()
            if p.is_dir() and not ".prev-" in p.name and (p / "run.json").exists()
        )

    rows = []
    for run_dir in dirs:
        if not run_dir.exists():
            raise LabError(f"Corrida inexistente: {run_dir}")
        rows.append(load_run_summary(run_dir))

    frame = pd.DataFrame(rows)
    if len(frame) and sort_by in frame.columns:
        frame = frame.sort_values(sort_by, kind="mergesort").reset_index(drop=True)

    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(output, index=False)
    return frame
