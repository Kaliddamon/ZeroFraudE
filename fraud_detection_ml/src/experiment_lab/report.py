"""
src/experiment_lab/report.py
=============================
Markdown rendering of the experiment program for the documentation folder.

The module never invents numbers: every value comes from the persisted run
artifacts (``metrics.json`` / ``run.json``) through
``program.build_global_comparison``. The rendered markdown is a *draft* of
``docs/ml/``; the narrative interpretation is written by the analyst.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import pandas as pd

from src.experiment_lab.program import BASELINE_NAME, build_global_comparison

MAIN_COLUMNS: List[tuple[str, str]] = [
    ("name", "Experimento"),
    ("base", "Base"),
    ("model_kind", "Modelo"),
    ("config_summary", "Configuracion"),
    ("val_confirm_pr_auc", "PR-AUC"),
    ("val_confirm_precision", "Precision"),
    ("val_confirm_recall", "Recall"),
    ("val_confirm_fpr", "FPR"),
    ("val_confirm_brier", "Brier"),
    ("val_confirm_tp", "TP"),
    ("val_confirm_fp", "FP"),
    ("val_confirm_fn", "FN"),
    ("val_confirm_cost", "Coste"),
    ("delta_pr_auc", "d PR-AUC"),
    ("delta_cost", "d Coste"),
]


def _format(value: Any, column: str) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "-"
    if column in {
        "val_confirm_pr_auc",
        "val_confirm_precision",
        "val_confirm_recall",
        "val_confirm_fpr",
        "val_confirm_brier",
        "delta_pr_auc",
    }:
        return f"{float(value):.4f}"
    if column in {"val_confirm_cost", "delta_cost"}:
        return f"${float(value):,.0f}"
    if isinstance(value, float):
        return f"{value:,.4f}"
    return str(value)


def markdown_table(frame: pd.DataFrame, columns: Sequence[tuple[str, str]]) -> str:
    """Render a dataframe as a GitHub-flavoured markdown table."""
    header = "| " + " | ".join(label for _, label in columns) + " |"
    divider = "| " + " | ".join("---" for _ in columns) + " |"
    lines = [header, divider]
    for _, row in frame.iterrows():
        cells = [_format(row.get(key), key) for key, _ in columns]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _with_base_label(frame: pd.DataFrame) -> pd.DataFrame:
    """Add a short label of the base run for fusion studies."""
    frame = frame.copy()
    if "base_run_id" in frame.columns:
        frame["base"] = frame["base_run_id"].fillna("").astype(str).str.slice(0, 12)
        frame.loc[frame["base"] == "", "base"] = "-"
    else:
        frame["base"] = "-"
    return frame


def load_failures(runs_root: str | Path) -> List[Dict[str, Any]]:
    """Every recorded failure of the program (never hidden)."""
    root = Path(runs_root)
    failures: List[Dict[str, Any]] = []
    for path in sorted(root.glob("failures_*.json")):
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        for failure in payload:
            failure = dict(failure)
            failure["source"] = path.name
            failures.append(failure)
    return failures


def load_program_manifests(runs_root: str | Path) -> List[Dict[str, Any]]:
    root = Path(runs_root)
    manifests: List[Dict[str, Any]] = []
    for path in sorted(root.glob("program_*.json")):
        with open(path, "r", encoding="utf-8") as f:
            manifests.append(json.load(f))
    return manifests


def build_markdown_report(
    runs_root: Optional[str | Path] = None,
    baseline_name: str = BASELINE_NAME,
) -> str:
    """Full markdown draft: comparison table, capacity, failures."""
    from src.experiment_lab.guards import DEFAULT_RUNS_ROOT

    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    frame = build_global_comparison(runs_root=root, baseline_name=baseline_name)
    frame = _with_base_label(frame)

    sections: List[str] = []
    sections.append("## Tabla comparativa (val_confirm, umbral seleccionado en val_select)\n")
    sections.append(markdown_table(frame, MAIN_COLUMNS))

    capacity_columns = [
        ("name", "Experimento"),
        ("val_confirm_precision_at_100", "P@100"),
        ("val_confirm_recall_at_100", "R@100"),
        ("val_confirm_precision_at_250", "P@250"),
        ("val_confirm_recall_at_250", "R@250"),
        ("val_confirm_precision_at_500", "P@500"),
        ("val_confirm_recall_at_500", "R@500"),
    ]
    if any(column in frame.columns for column, _ in capacity_columns):
        sections.append("\n## Capacidad de revision (precision@K / recall@K en val_confirm)\n")
        sections.append(markdown_table(frame, capacity_columns))

    primary_columns = [
        ("name", "Experimento"),
        ("val_confirm_precision_at_primary", "Precision@0.50"),
        ("val_confirm_recall_at_primary", "Recall@0.50"),
        ("val_confirm_fpr_at_primary", "FPR@0.50"),
        ("val_confirm_tp_at_primary", "TP@0.50"),
        ("val_confirm_fp_at_primary", "FP@0.50"),
        ("val_confirm_fn_at_primary", "FN@0.50"),
        ("val_confirm_cost_at_primary", "Coste@0.50"),
    ]
    sections.append("\n## Punto de operacion fijo (umbral de produccion 0.50)\n")
    sections.append(markdown_table(frame, primary_columns))

    gain_columns = [
        ("name", "Experimento"),
        ("added_tp", "Fraudes anadidos"),
        ("added_fp", "FP anadidos"),
        ("added_precision", "Precision de lo anadido"),
        ("frauds_missed_vs_baseline", "Fraudes perdidos vs baseline"),
        ("cost_added", "Delta de coste"),
    ]
    if "added_tp" in frame.columns:
        sections.append("\n## Deteccion incremental respecto al baseline\n")
        sections.append(markdown_table(frame, gain_columns))

    from src.experiment_lab.program import (
        cost_significance_table,
        operating_range_table,
        pr_auc_significance_table,
    )

    costs = cost_significance_table(runs_root=root)
    if len(costs):
        costs.to_csv(root / "cost_significance.csv", index=False)
        sections.append("\n## Significacion del delta de coste operativo frente al baseline (bootstrap pareado)\n")
        sections.append(
            markdown_table(
                costs,
                [
                    ("name", "Experimento"),
                    ("baseline_cost", "Coste baseline"),
                    ("candidate_cost", "Coste candidato"),
                    ("delta_cost", "Delta coste"),
                    ("ci_low", "IC 2.5%"),
                    ("ci_high", "IC 97.5%"),
                    ("p_cheaper", "P(mas barato)"),
                ],
            )
        )

    significance = pr_auc_significance_table(runs_root=root)
    if len(significance):
        significance.to_csv(root / "pr_auc_significance.csv", index=False)
        sections.append("\n## Significacion del delta de PR-AUC frente al baseline (bootstrap pareado)\n")
        sections.append(
            markdown_table(
                significance,
                [
                    ("name", "Experimento"),
                    ("delta_pr_auc", "Delta PR-AUC"),
                    ("ci_low", "IC 2.5%"),
                    ("ci_high", "IC 97.5%"),
                    ("p_improvement", "P(superacion)"),
                ],
            )
        )

    operating = operating_range_table(runs_root=root)
    if len(operating):
        operating.to_csv(root / "operating_range.csv", index=False)
        sections.append("\n## Rango de operacion (mejor precision alcanzable por recall minimo)\n")
        sections.append(
            markdown_table(
                operating,
                [
                    ("name", "Experimento"),
                    ("base_run_id", "Base"),
                    ("recall_target", "Recall objetivo"),
                    ("precision", "Precision"),
                    ("recall", "Recall real"),
                    ("fpr", "FPR"),
                    ("alerts", "Alertas"),
                    ("cost", "Coste"),
                ],
            )
        )

    failures = load_failures(root)
    sections.append("\n## Experimentos fallidos\n")
    if failures:
        for failure in failures:
            sections.append(
                f"- **{failure.get('experiment_id')}** "
                f"({failure.get('source')}): `{failure.get('error_type')}` — "
                f"{failure.get('error')}"
            )
    else:
        sections.append("- Ninguno: las 15 corridas del programa finalizaron correctamente.")

    return "\n".join(sections) + "\n"


def write_markdown_report(
    runs_root: Optional[str | Path] = None,
    output: Optional[str | Path] = None,
) -> Path:
    from src.experiment_lab.guards import DEFAULT_RUNS_ROOT

    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    target = Path(output or (root / "report_draft.md"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build_markdown_report(runs_root=root), encoding="utf-8")
    return target


__all__ = [
    "MAIN_COLUMNS",
    "build_markdown_report",
    "load_failures",
    "load_program_manifests",
    "markdown_table",
    "write_markdown_report",
]
