"""
src/experiment_lab/runner.py
============================
End-to-end orchestration of one reproducible experiment.

A run:

1. validates guards (test access + artifact isolation),
2. builds leak-free temporal partitions,
3. fits the feature bundle only on ``train_fit``,
4. trains the production LightGBM wrapper (early stopping on ``train_tail``),
5. selects a threshold on ``val_select`` and confirms on ``val_confirm``,
6. writes a self-contained artifact directory and appends to the registry,
7. optionally performs the single authorised verification on the test split.

Artifacts never leave ``experiments/lab_runs/<run_id>/`` and the production
``artifacts/3.0.0`` fingerprint is checked before and after the run.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import yaml

from src.evaluation.metrics import find_optimal_threshold
from src.experiment_lab import metrics as lab_metrics
from src.experiment_lab import reporting
from src.experiment_lab.config import ExperimentConfig, PROJECT_ROOT
from src.experiment_lab.errors import GuardError, LabError
from src.experiment_lab.features import FeatureBundle
from src.experiment_lab.guards import (
    production_artifacts_fingerprint,
    require_test_access,
)
from src.experiment_lab.registry import (
    compare_runs,
    environment_versions,
    git_sha,
    prepare_run_dir,
    record_run,
    utc_now,
    write_json,
)
from src.experiment_lab.splits import build_lab_split
from src.experiment_lab.training import train_model

LAB_VERSION = "0.1.0"


@dataclass
class RunResult:
    run_id: str
    run_dir: Path
    metrics: Dict[str, Any]
    threshold_table: pd.DataFrame
    operating_points: Dict[str, Any]
    predictions_val: pd.DataFrame
    test_evaluated: bool


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _dataset_meta(cfg: ExperimentConfig) -> Dict[str, Any]:
    source = cfg.data.resolved_source()
    try:
        display = str(source.relative_to(PROJECT_ROOT))
    except ValueError:
        display = str(source)
    df_meta: Dict[str, Any] = {
        "source": display,
        "sha256": _sha256_file(source),
        "bytes": int(source.stat().st_size),
    }
    # Dataset version metadata written by the generator (when available).
    metadata_file = source.parent / "metadata.json"
    if metadata_file.exists():
        try:
            import json

            with open(metadata_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
            df_meta["version"] = {
                "generator_version": meta.get("generator_version"),
                "seed": meta.get("seed"),
                "rows": meta.get("rows"),
                "sha256": meta.get("sha256"),
                "md5": meta.get("md5"),
                "date_range": meta.get("date_range"),
            }
        except (OSError, ValueError):
            df_meta["version"] = None
    else:
        df_meta["version"] = None
    return df_meta


def _predictions_frame(
    df: pd.DataFrame,
    y_true,
    scores,
    partition: str,
    selected_threshold: float,
    primary_threshold: float,
    timestamp_col: str,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "transaction_id": df["transaction_id"].astype(str).to_numpy(),
            "timestamp": pd.to_datetime(df[timestamp_col], utc=True).to_numpy(),
            "y_true": np.asarray(y_true, dtype=int),
            "score": np.asarray(scores, dtype=float),
            "partition": partition,
            "alert_at_selected": (np.asarray(scores) >= selected_threshold).astype(int),
            "alert_at_primary": (np.asarray(scores) >= primary_threshold).astype(int),
        }
    )


def _evaluate_partition(
    y_true,
    scores,
    cfg: ExperimentConfig,
    selected: float,
) -> Dict[str, Any]:
    return reporting.evaluation_bundle(y_true, scores, cfg, selected)


def _write_config_copy(cfg: ExperimentConfig, run_dir: Path) -> None:
    with open(run_dir / "config.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg.to_dict(), f, sort_keys=True, allow_unicode=True)


def _write_feature_importances(result, feature_list: List[str], run_dir: Path) -> None:
    importances = result.model.feature_importances
    if importances is None:
        pd.DataFrame(columns=["feature", "importance", "share"]).to_csv(
            run_dir / "feature_importances.csv", index=False
        )
        return
    values = np.asarray(importances, dtype=float)
    names = result.model.feature_names or feature_list
    total = values.sum() or 1.0
    frame = pd.DataFrame(
        {"feature": names, "importance": values, "share": values / total}
    ).sort_values("importance", ascending=False, kind="mergesort")
    frame.to_csv(run_dir / "feature_importances.csv", index=False)


def run_experiment(
    cfg: ExperimentConfig,
    runs_root: Optional[str | Path] = None,
    allow_test: bool = False,
    overwrite: bool = False,
    verbose: bool = True,
) -> RunResult:
    """Execute one experiment under all lab guards."""
    cfg = cfg.validate()

    # ── Guards first: fail before any data or artifact work ────────────────
    test_evaluated = False
    if allow_test or cfg.allow_test:
        require_test_access(cfg.allow_test, allow_test)
        test_evaluated = True

    seed = int(cfg.seed)
    random.seed(seed)
    np.random.seed(seed)

    artifacts_before = production_artifacts_fingerprint()

    run_dir = prepare_run_dir(cfg, runs_root=runs_root, overwrite=overwrite)
    created_at = utc_now()

    warnings: List[str] = []
    if cfg.split.es_mode == "val":
        warnings.append(
            "es_mode='val' usa val_select para early stopping y para seleccionar "
            "umbral; la confirmacion en val_confirm sigue siendo independiente."
        )
    if cfg.data.max_rows is not None:
        warnings.append(
            f"data.max_rows={cfg.data.max_rows}: corrida de smoke test, no es el dataset completo."
        )
    if "device_seen_in_train" in cfg.features.extras:
        warnings.append(
            "device_seen_in_train explota el artefacto sintetico de dispositivos "
            "D_NEW_; el resultado es una cota superior del generador."
        )
    if cfg.model.kind == "logistic" and cfg.split.es_mode != "none":
        warnings.append(
            "model.kind='logistic' ignora el early stopping; se usa es_mode='none'."
        )

    if verbose:
        print(f"[lab] run_id   : {cfg.run_id()}")
        print(f"[lab] run_dir  : {run_dir}")
        print(f"[lab] dataset  : {cfg.data.source}")

    # ── Data + temporal partitions ──────────────────────────────────────────
    source = cfg.data.resolved_source()
    raw = pd.read_csv(source)
    dataset_meta = _dataset_meta(cfg)
    dataset_meta["rows_loaded"] = int(len(raw))

    split = build_lab_split(raw, cfg)
    if verbose:
        print(f"[lab] partitions: {split.metadata['partitions']}")

    # ── Feature bundle (fit on train_fit only) ──────────────────────────────
    bundle = FeatureBundle(
        feature_list=cfg.feature_list(),
        extras=cfg.features.extras,
        use_scaler=cfg.features.use_scaler,
    )
    X_fit, y_fit = bundle.fit(split.train_fit, split.y(split.train_fit))

    X_es = None
    y_es = None
    if cfg.split.es_mode == "train_tail" and len(split.train_tail):
        X_es = bundle.transform(split.train_tail)
        y_es = split.y(split.train_tail)
    elif cfg.split.es_mode == "val":
        X_es = bundle.transform(split.val_select)
        y_es = split.y(split.val_select)

    X_val = bundle.transform(split.val)
    n_select = len(split.val_select)
    X_select = X_val.iloc[:n_select].reset_index(drop=True)
    X_confirm = X_val.iloc[n_select:].reset_index(drop=True)

    # ── Train ───────────────────────────────────────────────────────────────
    train_result = train_model(cfg, X_fit, y_fit, X_es, y_es)
    if verbose:
        print(f"[lab] trained: best_iteration={train_result.best_iteration} "
              f"n_train={train_result.n_train} n_es={train_result.n_early_stopping}")

    # ── Scores on validation ────────────────────────────────────────────────
    scores_val = np.asarray(train_result.model.predict_proba(X_val), dtype=float)
    scores_select = scores_val[:n_select]
    scores_confirm = scores_val[n_select:]

    y_select = split.y(split.val_select).to_numpy()
    y_confirm = split.y(split.val_confirm).to_numpy()
    y_full = np.concatenate([y_select, y_confirm])
    scores_full = np.concatenate([scores_select, scores_confirm])

    if len(np.unique(y_select)) < 2:
        raise LabError("val_select no contiene ambas clases; no se puede seleccionar umbral.")

    n_fraud_select = int(y_select.sum())
    if n_fraud_select < 30:
        warnings.append(
            f"val_select solo contiene {n_fraud_select} fraudes: los umbrales por "
            "objetivo son inestables, revisar val_confirm."
        )

    # ── Threshold selection (val_select) + production parity check ─────────
    table = lab_metrics.threshold_table(
        y_select, scores_select, cfg.evaluation.cost_fp, cfg.evaluation.cost_fn
    )
    table_selected = lab_metrics.select_threshold(table, cfg.evaluation.selection_metric)
    try:
        production_threshold, _ = find_optimal_threshold(
            y_select,
            scores_select,
            cost_fp=cfg.evaluation.cost_fp,
            cost_fn=cfg.evaluation.cost_fn,
            criterion=cfg.evaluation.selection_metric,
        )
    except ValueError:
        production_threshold = table_selected

    parity = abs(float(production_threshold) - float(table_selected))
    if parity <= 1e-9:
        selected = float(production_threshold)
    else:
        warnings.append(
            f"Umbral de produccion ({production_threshold:.6f}) y tabla "
            f"({table_selected:.6f}) difieren ({parity:.2e}); se usa la tabla."
        )
        selected = float(table_selected)

    points = lab_metrics.operating_points(table, cfg.evaluation)

    # ── Capacity / scenario E on the confirmation partition ─────────────────
    capacity = reporting.capacity_bundle(
        y_confirm, scores_confirm, cfg.evaluation.k_values
    )

    # ── Metrics: selection and confirmation stays separate ─────────────────
    primary = cfg.evaluation.primary_threshold
    metrics_doc: Dict[str, Any] = {
        "run_id": cfg.run_id(),
        "config_hash": cfg.config_hash(),
        "created_at": created_at,
        "thresholds": {
            "primary": float(primary),
            "selected": float(selected),
            "selection_metric": cfg.evaluation.selection_metric,
            "selection_partition": "val_select",
            "confirmation_partition": "val_confirm",
            "production_threshold": float(production_threshold),
            "table_threshold": float(table_selected),
            "parity_abs_diff": float(parity),
        },
        "val_select": {
            **_evaluate_partition(y_select, scores_select, cfg, selected),
            "n": int(len(y_select)),
            "n_fraud": int(y_select.sum()),
        },
        "val_confirm": {
            **_evaluate_partition(y_confirm, scores_confirm, cfg, selected),
            "n": int(len(y_confirm)),
            "n_fraud": int(y_confirm.sum()),
        },
        "val_full": {
            **_evaluate_partition(y_full, scores_full, cfg, selected),
            "n": int(len(y_full)),
            "n_fraud": int(y_full.sum()),
        },
        "operating_points": points,
        "capacity": capacity,
        "test": {"status": "sealed"},
    }

    # ── Optional single test verification (never used for selection) ───────
    predictions_test: Optional[pd.DataFrame] = None
    if test_evaluated:
        from src.experiment_lab.splits import materialise_test

        test_df = materialise_test(raw, cfg, split)
        X_test = bundle.transform(test_df)
        scores_test = np.asarray(train_result.model.predict_proba(X_test), dtype=float)
        y_test = test_df[cfg.data.target_col].to_numpy()
        test_metrics = lab_metrics.compute_metrics(
            y_test, scores_test, selected,
            cfg.evaluation.cost_fp, cfg.evaluation.cost_fn, cfg.evaluation.k_values,
        )
        metrics_doc["test"] = {
            "status": "verified",
            "authorized_by": ["config.allow_test", "runner.allow_test", "env:ZFE_LAB_ALLOW_TEST"],
            "metrics_at_selected": test_metrics,
            "n": int(len(y_test)),
            "n_fraud": int(y_test.sum()),
            "partition": split.metadata["test"],
        }
        predictions_test = _predictions_frame(
            test_df, y_test, scores_test, "test",
            selected, primary, cfg.data.timestamp_col,
        )

    # ── Threshold / curve / confusion artifacts ─────────────────────────────
    reporting.write_curve_artifacts(
        run_dir, cfg.name,
        y_select, scores_select,
        y_confirm, scores_confirm,
        cfg, selected,
    )
    write_json(run_dir / "operating_points.json", points)
    reporting.write_confusion_artifacts(
        run_dir,
        {"val_select": (y_select, scores_select), "val_confirm": (y_confirm, scores_confirm)},
        {"selected": selected, "primary": primary},
        cfg.evaluation.cost_fp,
        cfg.evaluation.cost_fn,
    )

    # ── Predictions (validation and test are separate files) ───────────────
    pred_select = _predictions_frame(
        split.val_select, y_select, scores_select, "val_select",
        selected, primary, cfg.data.timestamp_col,
    )
    pred_confirm = _predictions_frame(
        split.val_confirm, y_confirm, scores_confirm, "val_confirm",
        selected, primary, cfg.data.timestamp_col,
    )
    predictions_val = pd.concat([pred_select, pred_confirm], ignore_index=True)
    predictions_val.to_csv(run_dir / "predictions_val.csv", index=False)

    if predictions_test is not None:
        predictions_test.to_csv(run_dir / "predictions_test.csv", index=False)

    # ── Model + transformers ────────────────────────────────────────────────
    train_result.model.save(run_dir / "model.joblib")
    bundle.save(run_dir)
    _write_feature_importances(train_result, cfg.feature_list(), run_dir)
    _write_config_copy(cfg, run_dir)

    # ── Run manifest ────────────────────────────────────────────────────────
    run_doc: Dict[str, Any] = {
        "lab_version": LAB_VERSION,
        "run_id": cfg.run_id(),
        "name": cfg.name,
        "description": cfg.description,
        "tags": list(cfg.tags),
        "created_at": created_at,
        "seed": seed,
        "config_hash": cfg.config_hash(),
        "config": cfg.to_dict(),
        "git_sha": git_sha(),
        "environment": environment_versions(),
        "dataset": dataset_meta,
        "partitions": split.metadata,
        "features": {
            "feature_list": cfg.feature_list(),
            "n_features": len(cfg.feature_list()),
            "extras": list(cfg.features.extras),
            "excluded": list(cfg.features.exclude),
            "use_scaler": cfg.features.use_scaler,
        },
        "model": {
            "kind": cfg.model.kind,
            "params": train_result.params,
            "best_iteration": train_result.best_iteration,
            "class_balance": train_result.class_balance,
        },
        "early_stopping": {
            "mode": cfg.split.es_mode,
            "fraction": cfg.split.es_fraction,
            "n_rows": train_result.n_early_stopping,
        },
        "test_policy": {
            "evaluated": test_evaluated,
            "requirements": [
                "config.allow_test=true",
                "runner allow_test=true",
                "ZFE_LAB_ALLOW_TEST=1",
            ],
        },
        "warnings": warnings,
        "guard": {
            "production_artifacts_version": "3.0.0",
            "production_artifacts_digest_before": artifacts_before.get("digest"),
        },
    }

    # ── Guard: production artifacts must be byte-identical after the run ───
    artifacts_after = production_artifacts_fingerprint()
    if artifacts_after.get("digest") != artifacts_before.get("digest"):
        raise GuardError(
            "Los artefactos de produccion cambiaron durante la corrida. "
            f"Antes={artifacts_before.get('digest')} Despues={artifacts_after.get('digest')}"
        )
    run_doc["guard"]["production_artifacts_digest_after"] = artifacts_after.get("digest")
    run_doc["guard"]["production_artifacts_unchanged"] = True

    write_json(run_dir / "run.json", run_doc)
    write_json(run_dir / "metrics.json", metrics_doc)

    entry = {
        "run_id": cfg.run_id(),
        "name": cfg.name,
        "created_at": created_at,
        "config_hash": cfg.config_hash(),
        "seed": seed,
        "tags": list(cfg.tags),
        "run_dir": str(run_dir),
        "dataset_source": dataset_meta["source"],
        "dataset_sha256": dataset_meta["sha256"],
        "selection_metric": cfg.evaluation.selection_metric,
        "selected_threshold": float(selected),
        "val_confirm_at_selected": metrics_doc["val_confirm"]["at_selected"],
        "test_status": metrics_doc["test"]["status"],
    }
    record_run(run_dir, entry)

    if verbose:
        confirm = metrics_doc["val_confirm"]["at_selected"]
        print(f"[lab] threshold : {selected:.4f} ({cfg.evaluation.selection_metric})")
        print(
            "[lab] val_confirm: "
            f"precision={confirm['precision']:.3f} recall={confirm['recall']:.3f} "
            f"fpr={confirm['false_positive_rate']:.4f} cost=${confirm['total_cost']:,.0f} "
            f"alerts={confirm['alerts']}"
        )

    return RunResult(
        run_id=cfg.run_id(),
        run_dir=run_dir,
        metrics=metrics_doc,
        threshold_table=table,
        operating_points=points,
        predictions_val=predictions_val,
        test_evaluated=test_evaluated,
    )


# ── Sealed test ─────────────────────────────────────────────────────────────
# Test rows are materialised only inside the authorised branch above, via
# ``splits.materialise_test`` (which reuses the production splitter). Ordinary
# runs never build features or predictions on test.

__all__ = ["RunResult", "run_experiment", "compare_runs"]
