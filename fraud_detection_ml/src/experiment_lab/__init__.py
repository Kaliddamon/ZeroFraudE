"""
src/experiment_lab
==================
Reproducible experimentation laboratory for the ZeroFraudE ML subsystem.

The lab is intentionally decoupled from serving: it reuses production
components (temporal split, feature engineering, transformers, LightGBM
wrapper, metrics) and writes every result to
``experiments/lab_runs/<run_id>/``. It never writes to ``artifacts/``, never
changes production Risk Fusion weights and never evaluates on the test split
without three explicit authorisation tokens.

Public entry points live in the submodules:

    config    -> ExperimentConfig / load_config
    runner    -> run_experiment
    ablation  -> run_ablation
    oof       -> generate_oof_predictions (calibration / meta-models)
    registry  -> compare_runs
    metrics   -> threshold tables and extended metrics
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
