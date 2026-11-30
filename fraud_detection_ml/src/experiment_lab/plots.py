"""
src/experiment_lab/plots.py
===========================
Artifact plots for lab runs (headless matplotlib).

The plots are diagnostic artifacts only; selection is always based on the
numeric tables, never on the images.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402


def save_pr_curve(table: pd.DataFrame, path: str | Path, title: str = "Precision-Recall") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    ax.plot(table["recall"], table["precision"], color="#1f77b4", linewidth=2)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.02)
    ax.grid(alpha=0.3)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def save_cost_curve(
    cost_frame: pd.DataFrame,
    path: str | Path,
    selected_threshold: Optional[float] = None,
    primary_threshold: Optional[float] = None,
    title: str = "Cost vs threshold",
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    ax.plot(cost_frame["threshold"], cost_frame["cost"], color="#d62728", linewidth=2,
            label="Total cost")
    if primary_threshold is not None:
        ax.axvline(primary_threshold, color="#7f7f7f", linestyle=":", label="primary")
    if selected_threshold is not None:
        ax.axvline(selected_threshold, color="#2ca02c", linestyle="--", label="selected")
    ax.set_xlabel("Threshold")
    ax.set_ylabel("Cost ($)")
    ax.grid(alpha=0.3)
    ax.legend()
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def save_threshold_diagnostics(
    table: pd.DataFrame,
    path: str | Path,
    selected_threshold: Optional[float] = None,
    title: str = "Threshold diagnostics",
) -> Path:
    """Precision, recall, F1 and alerts vs threshold (4 panels)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), sharex=True)
    panels = [
        ("precision", "Precision", "#1f77b4"),
        ("recall", "Recall", "#2ca02c"),
        ("f1", "F1", "#9467bd"),
        ("alerts", "Alerts", "#ff7f0e"),
    ]
    for ax, (col, label, color) in zip(axes.ravel(), panels):
        ax.plot(table["threshold"], table[col], color=color, linewidth=1.8)
        if selected_threshold is not None:
            ax.axvline(selected_threshold, color="#2ca02c", linestyle="--", linewidth=1.0)
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)
    for ax in axes[-1]:
        ax.set_xlabel("Threshold")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path
