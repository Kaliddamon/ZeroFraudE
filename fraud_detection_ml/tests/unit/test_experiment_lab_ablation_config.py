"""Unit tests: ablation spec expansion and same-conditions enforcement."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.experiment_lab.ablation import (
    assert_same_conditions,
    build_ablation_configs,
)
from src.experiment_lab.config import ConfigError
from tests.lab_utils import make_config_dict, make_synthetic_csv


def _write_spec(tmp_path: Path, patch: dict | None = None, name: str = "drop_one") -> Path:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=300)
    base = make_config_dict(csv, name="ablation-base")
    base_path = tmp_path / "base.yaml"
    base_path.write_text(yaml.safe_dump(base, sort_keys=False), encoding="utf-8")

    spec = {
        "base_config": "base.yaml",
        "ablations": [
            {
                "name": name,
                "description": "test ablation",
                "patch": patch or {"features": {"exclude": ["tx_count_5min"]}},
            }
        ],
    }
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    return spec_path


def test_ablation_inherits_same_conditions(tmp_path: Path) -> None:
    spec = _write_spec(tmp_path)
    configs = build_ablation_configs(spec)

    assert len(configs) == 1
    cfg = configs[0]
    assert cfg.name == "ablation-base__drop_one"
    assert "ablation" in cfg.tags
    assert "tx_count_5min" not in cfg.feature_list()
    assert_same_conditions([configs[0], build_ablation_configs(spec)[0]])


def test_ablation_cannot_change_data_or_seed(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="campos bloqueados"):
        build_ablation_configs(_write_spec(tmp_path / "a", patch={"data": {"max_rows": 300}}))

    with pytest.raises(ConfigError, match="campos bloqueados"):
        build_ablation_configs(_write_spec(tmp_path / "b", patch={"seed": 7}))


def test_same_conditions_detects_differences(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=300)
    first = build_ablation_configs(_write_spec(tmp_path / "c"))[0]
    other = build_ablation_configs(_write_spec(tmp_path / "d", name="other"))[0]

    # Different evaluation costs violate the same-conditions contract.
    object.__setattr__(other.evaluation, "cost_fn", 999.0)
    with pytest.raises(ConfigError):
        assert_same_conditions([first, other])
