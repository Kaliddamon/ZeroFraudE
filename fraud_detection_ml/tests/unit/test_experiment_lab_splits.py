"""Unit tests: temporal partitions, leakage assertions and sealed test.

Production cutoffs are reused; every assertion below is about ordering,
disjointness and the absence of test materialisation in ordinary runs.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab.errors import LabError
from src.experiment_lab.splits import (
    assert_temporal_integrity,
    build_lab_split,
    materialise_test,
)
from tests.lab_utils import make_config, make_synthetic_csv


@pytest.fixture()
def dataset(tmp_path: Path) -> Path:
    return make_synthetic_csv(tmp_path / "data.csv", n_rows=500)


def test_partitions_are_disjoint_and_ordered(dataset: Path) -> None:
    cfg = make_config(dataset)
    frame = pd.read_csv(dataset)
    split = build_lab_split(frame, cfg)

    total = len(split.train) + len(split.val) + split.metadata["test"]["n"]
    assert total == split.metadata["n_rows_used"] == len(frame)

    # Temporal ordering across partition boundaries.
    assert split.train["timestamp"].max() <= split.val["timestamp"].min()
    assert split.train_fit["timestamp"].max() <= split.train_tail["timestamp"].min()
    assert split.val_select["timestamp"].max() <= split.val_confirm["timestamp"].min()

    train_ids = set(split.train["transaction_id"])
    val_ids = set(split.val["transaction_id"])
    test_ids_digest = split.metadata["test"]["transaction_ids_sha256"]
    assert train_ids.isdisjoint(val_ids)
    assert isinstance(test_ids_digest, str) and len(test_ids_digest) == 64

    # Validation split partitions are contiguous slices of val.
    assert len(split.val_select) + len(split.val_confirm) == len(split.val)
    assert split.val_select["transaction_id"].iloc[0] == split.val["transaction_id"].iloc[0]
    assert split.val_confirm["transaction_id"].iloc[-1] == split.val["transaction_id"].iloc[-1]


def test_split_sorts_shuffled_input(dataset: Path) -> None:
    cfg = make_config(dataset)
    frame = pd.read_csv(dataset)
    shuffled = frame.sample(frac=1.0, random_state=11).reset_index(drop=True)

    ordered_split = build_lab_split(frame, cfg)
    shuffled_split = build_lab_split(shuffled, cfg)

    for attribute in ("train", "val", "val_select", "val_confirm"):
        left = set(getattr(ordered_split, attribute)["transaction_id"])
        right = set(getattr(shuffled_split, attribute)["transaction_id"])
        assert left == right


def test_temporal_integrity_detects_leakage(dataset: Path) -> None:
    cfg = make_config(dataset)
    split = build_lab_split(pd.read_csv(dataset), cfg)

    # Deliberately move a validation row into the past, before train ends.
    leaky = split.val.copy()
    leaky.loc[leaky.index[0], "timestamp"] = split.train["timestamp"].min()
    leaky = leaky.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    split.val = leaky
    with pytest.raises(LabError, match="Leakage|no esta ordenada"):
        assert_temporal_integrity(split)


def test_test_frame_is_only_materialised_on_demand(dataset: Path) -> None:
    cfg = make_config(dataset)
    frame = pd.read_csv(dataset)
    split = build_lab_split(frame, cfg)

    assert not hasattr(split, "test")
    assert split.metadata["test"]["status"] == "sealed"

    test = materialise_test(frame, cfg, split)
    assert len(test) == split.metadata["test"]["n"]
    assert test["timestamp"].min() > split.val["timestamp"].max()
    assert set(test["transaction_id"]).isdisjoint(set(split.train["transaction_id"]))
    assert set(test["transaction_id"]).isdisjoint(set(split.val["transaction_id"]))


def test_max_rows_keeps_temporal_head(dataset: Path) -> None:
    cfg = make_config(dataset, data={"source": str(dataset), "max_rows": 300})
    split = build_lab_split(pd.read_csv(dataset), cfg)
    raw = pd.read_csv(dataset)
    raw["timestamp"] = pd.to_datetime(raw["timestamp"], utc=True)
    assert split.metadata["n_rows_used"] == 300
    assert split.train["timestamp"].min() == raw["timestamp"].min()


def test_leaky_es_boundary_is_rejected(dataset: Path) -> None:
    cfg = make_config(dataset)
    split = build_lab_split(pd.read_csv(dataset), cfg)

    # Move the first train_tail row before the last train_fit row.
    tail = split.train_tail.copy()
    tail.loc[tail.index[0], "timestamp"] = split.train_fit["timestamp"].min()
    tail = tail.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    split.train_tail = tail
    with pytest.raises(LabError):
        assert_temporal_integrity(split)
