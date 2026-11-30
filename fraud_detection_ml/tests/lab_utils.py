"""Shared fixtures/helpers for the experiment-lab tests."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

from src.experiment_lab.config import config_from_dict


def make_synthetic_csv(path: str | Path, n_rows: int = 1200, seed: int = 7) -> Path:
    """Tiny deterministic transaction dataset with a learnable fraud signal."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    users = [f"U{i:03d}" for i in range(40)]
    merchants = [f"M{i:03d}" for i in range(20)]
    countries = ["US", "ES", "MX", "BR", "FR"]
    home = {
        user: (countries[idx % len(countries)], f"D{idx:03d}")
        for idx, user in enumerate(users)
    }

    start = pd.Timestamp("2025-01-01", tz="UTC")
    records = []
    for i in range(n_rows):
        user = users[i % len(users)]
        base_ts = start + pd.Timedelta(minutes=90 * i)
        merchant = merchants[int(rng.integers(0, len(merchants)))]
        home_country, home_device = home[user]
        base_amount = float(rng.lognormal(mean=4.0, sigma=0.6))

        is_fraud = int(rng.random() < 0.10)
        if is_fraud:
            amount = base_amount * float(rng.uniform(4.0, 12.0))
            device = f"D_NEW_{int(rng.integers(0, 300)):04d}"
            country = countries[int(rng.integers(0, len(countries)))]
            hour = int(rng.integers(0, 24))
        else:
            amount = base_amount
            device = home_device
            country = home_country
            hour = int(rng.integers(8, 22))

        ts = base_ts.replace(hour=hour) + pd.Timedelta(seconds=i)
        records.append(
            {
                "transaction_id": f"T{i:06d}",
                "user_id": user,
                "amount": round(amount, 2),
                "timestamp": ts,
                "country": country,
                "device_id": device,
                "merchant_id": merchant,
                "is_fraud": is_fraud,
            }
        )

    frame = pd.DataFrame(records).sort_values("timestamp", kind="mergesort")
    frame = frame.reset_index(drop=True)
    frame.to_csv(path, index=False)
    return path


def _deep_update(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_update(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def make_config_dict(csv_path: str | Path, name: str = "lab-test", replace: Dict[str, Any] | None = None, **overrides):
    base: Dict[str, Any] = {
        "name": name,
        "description": "tiny lab test",
        "seed": 42,
        "tags": ["test"],
        "allow_test": False,
        "data": {
            "source": str(csv_path),
            "target_col": "is_fraud",
            "timestamp_col": "timestamp",
            "max_rows": None,
        },
        "split": {
            "val_select_fraction": 0.60,
            "es_fraction": 0.15,
            "es_mode": "train_tail",
        },
        "features": {
            "feature_set": "production",
            "include": None,
            "exclude": [],
            "extras": [],
            "use_scaler": False,
        },
        "model": {
            "kind": "lightgbm",
            "params": {
                "n_estimators": 30,
                "learning_rate": 0.2,
                "num_leaves": 7,
                "min_child_samples": 10,
                "colsample_bytree": 1.0,
                "subsample": 1.0,
                "subsample_freq": 0,
                "early_stopping_rounds": 10,
                "max_depth": 4,
                "reg_alpha": 0.0,
                "reg_lambda": 0.0,
                "n_jobs": 1,
                "random_state": 42,
            },
        },
        "evaluation": {
            "cost_fp": 5.0,
            "cost_fn": 150.0,
            "primary_threshold": 0.50,
            "k_values": [10, 25],
            "selection_metric": "cost",
            "precision_targets": [0.90, 0.95],
            "recall_targets": [0.70, 0.75],
        },
    }
    merged = _deep_update(base, overrides)
    # ``replace`` swaps whole sections (e.g. a different model family), which
    # a deep merge cannot express.
    for section, payload in (replace or {}).items():
        merged[section] = copy.deepcopy(payload)
    return merged


def make_config(csv_path: str | Path, name: str = "lab-test", replace: Dict[str, Any] | None = None, **overrides):
    return config_from_dict(make_config_dict(csv_path, name=name, replace=replace, **overrides))
