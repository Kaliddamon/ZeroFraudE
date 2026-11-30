"""
src/experiment_lab/ablation.py
==============================
One-factor-at-a-time ablation experiments.

An ablation spec is a YAML file::

    base_config: baseline.yaml
    ablations:
      - name: drop_dead_velocity
        description: "Remove velocity features that are dead at serving time"
        patch:
          features:
            exclude: [tx_count_5min, tx_count_1h, amount_sum_1h, is_duplicate_candidate]

Every generated configuration keeps the **same data, split, evaluation costs
and seed** as the base config; only features/model/descriptive fields may
change. That is what makes the comparison "identical conditions".
"""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import yaml

from src.experiment_lab.config import (
    ExperimentConfig,
    config_from_dict,
    load_config,
)
from src.experiment_lab.errors import ConfigError, LabError
from src.experiment_lab.guards import DEFAULT_RUNS_ROOT
from src.experiment_lab.registry import compare_runs
from src.experiment_lab.runner import RunResult, run_experiment

# Fields that must stay identical for a valid ablation comparison.
LOCKED_PATCH_KEYS = {"data", "split", "evaluation", "allow_test", "seed"}


def _deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", text).strip("_").lower()


def _read_yaml(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"El YAML debe ser un mapeo: {path}")
    return data


def build_ablation_configs(spec_path: str | Path) -> List[ExperimentConfig]:
    """Materialise every ablation config from a spec file."""
    spec_path = Path(spec_path)
    spec = _read_yaml(spec_path)

    base_ref = spec.get("base_config")
    if not base_ref:
        raise ConfigError("La especificacion de ablacion requiere 'base_config'.")
    base_path = Path(base_ref)
    if not base_path.is_absolute():
        base_path = (spec_path.parent / base_path).resolve()
    base_raw = _read_yaml(base_path)

    ablations = spec.get("ablations")
    if not isinstance(ablations, list) or not ablations:
        raise ConfigError("La especificacion requiere una lista 'ablations' no vacia.")

    base_name = str(base_raw.get("name", "base")).strip()
    configs: List[ExperimentConfig] = []
    seen_names: set[str] = set()

    for item in ablations:
        if not isinstance(item, dict) or "name" not in item:
            raise ConfigError(f"Cada ablacion debe ser un mapeo con 'name': {item!r}")
        patch = item.get("patch") or {}
        if not isinstance(patch, dict):
            raise ConfigError(f"'patch' debe ser un mapeo en la ablacion {item['name']!r}.")

        forbidden = sorted(set(patch) & LOCKED_PATCH_KEYS)
        if forbidden:
            raise ConfigError(
                f"La ablacion {item['name']!r} intenta cambiar campos bloqueados: {forbidden}. "
                "Las comparaciones deben mantener data, split, evaluation y seed."
            )

        merged = _deep_merge(base_raw, patch)
        merged["name"] = f"{base_name}__{_slug(str(item['name']))}"
        merged["description"] = item.get(
            "description", f"Ablation '{item['name']}' over '{base_name}'."
        )
        tags = list(merged.get("tags", []) or [])
        if "ablation" not in tags:
            tags.append("ablation")
        merged["tags"] = tags

        cfg = config_from_dict(merged)
        if cfg.name in seen_names:
            raise ConfigError(f"Nombre de ablacion duplicado: {cfg.name}")
        seen_names.add(cfg.name)
        configs.append(cfg)

    return configs


def assert_same_conditions(configs: List[ExperimentConfig]) -> None:
    """Fail if configs differ in data, split, evaluation or seed."""
    if len(configs) < 2:
        raise LabError("Se necesitan al menos dos configuraciones para comparar.")
    reference = configs[0]
    for cfg in configs[1:]:
        for field in ("data", "split", "evaluation"):
            if getattr(cfg, field) != getattr(reference, field):
                raise ConfigError(
                    f"Condiciones distintas en '{field}': {cfg.name} vs {reference.name}."
                )
        if cfg.seed != reference.seed:
            raise ConfigError(
                f"Seeds distintos: {cfg.name}={cfg.seed} vs {reference.name}={reference.seed}."
            )


def run_ablation(
    spec_path: str | Path,
    runs_root: Optional[str | Path] = None,
    allow_test: bool = False,
    overwrite: bool = False,
    verbose: bool = True,
) -> Tuple[pd.DataFrame, List[RunResult]]:
    """Run every ablation and write a same-conditions comparison CSV."""
    configs = build_ablation_configs(spec_path)
    assert_same_conditions(configs)

    root = Path(runs_root or DEFAULT_RUNS_ROOT)
    results: List[RunResult] = []
    for cfg in configs:
        if verbose:
            print(f"\n[ablation] {cfg.name}")
        results.append(
            run_experiment(
                cfg,
                runs_root=root,
                allow_test=allow_test,
                overwrite=overwrite,
                verbose=verbose,
            )
        )

    summary_path = root / f"ablation_summary__{_slug(Path(spec_path).stem)}.csv"
    frame = compare_runs(
        runs_root=root,
        run_ids=[r.run_id for r in results],
        output=summary_path,
    )
    if verbose:
        print(f"\n[ablation] summary: {summary_path}")
    return frame, results


def load_ablation_base(spec_path: str | Path) -> ExperimentConfig:
    """Load just the validated base config of a spec (useful for dry checks)."""
    spec = _read_yaml(Path(spec_path))
    base_ref = spec.get("base_config")
    if not base_ref:
        raise ConfigError("La especificacion de ablacion requiere 'base_config'.")
    base_path = Path(base_ref)
    if not base_path.is_absolute():
        base_path = (Path(spec_path).parent / base_path).resolve()
    return load_config(base_path)
