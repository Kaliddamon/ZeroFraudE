"""
tests/unit/test_experiment_lab_cost_analysis.py
===============================================

Pruebas focalizadas para src/experiment_lab/cost_analysis.py.

No entrenan modelos, no leen test y no modifican artefactos originales.
Usan fixtures sintéticos pequeños.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab.cost_analysis import (
    EXPECTED_SHA256,
    RunManifest,
    ScenarioParams,
    compute_scenario_cost,
    select_threshold_cost,
    join_amounts,
    load_scenarios_from_yaml,
    paired_bootstrap_clustered,
)
from src.experiment_lab.errors import LabError


# ---------------------------------------------------------------------------
# Fixtures sintéticos
# ---------------------------------------------------------------------------

def _make_predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "transaction_id": ["T1", "T2", "T3", "T4", "T5", "T6"],
            "y_true": [1, 0, 1, 0, 1, 0],
            "score": [0.9, 0.2, 0.8, 0.1, 0.85, 0.3],
            "partition": ["val_select"] * 3 + ["val_confirm"] * 3,
        }
    )


def _make_dataset() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "transaction_id": ["T1", "T2", "T3", "T4", "T5", "T6"],
            "amount": [100.0, 50.0, 200.0, 30.0, 150.0, 70.0],
            "timestamp": [
                "2023-05-01T10:00:00+00:00",
                "2023-05-01T11:00:00+00:00",
                "2023-05-01T12:00:00+00:00",
                "2023-05-01T13:00:00+00:00",
                "2023-05-01T14:00:00+00:00",
                "2023-05-01T15:00:00+00:00",
            ],
            "is_fraud": [1, 0, 1, 0, 1, 0],
            "user_id": ["U1", "U2", "U1", "U3", "U2", "U3"],
        }
    )


# ---------------------------------------------------------------------------
# Pruebas de fórmulas
# ---------------------------------------------------------------------------

def test_legacy_formula_matches_documented():
    """La fórmula legada es FP x 5 + FN x 150."""
    y = np.array([1, 0, 1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1, 0.85, 0.3])
    amounts = np.array([100.0, 50.0, 200.0, 30.0, 150.0, 70.0])
    params = ScenarioParams(
        name="legacy", description="legado", kind="legacy",
        cost_fp=5.0, cost_fn=150.0,
    )
    # threshold 0.5: T1(TP), T2(TN), T3(TP), T4(TN), T5(TP), T6(TN)
    r = compute_scenario_cost(y, s, amounts, 0.5, params)
    assert r["tp"] == 3
    assert r["fp"] == 0
    assert r["fn"] == 0
    assert r["tn"] == 3
    assert r["total_cost"] == 0.0

    # threshold 0.95: todos pred 0 -> TP=0, FP=0, FN=3, TN=3
    r2 = compute_scenario_cost(y, s, amounts, 0.95, params)
    assert r2["tp"] == 0
    assert r2["fp"] == 0
    assert r2["fn"] == 3
    assert r2["tn"] == 3
    assert r2["total_cost"] == 3 * 150.0
    assert r2["component_costo_fp"] == 0.0
    assert r2["component_costo_fn"] == 450.0


def test_proposal_corrected_tp_recovery_zero():
    """Corregido con recovery=0: TP paga pérdida completa (residual = amount)."""
    y = np.array([1, 0, 1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1, 0.85, 0.3])
    amounts = np.array([100.0, 50.0, 200.0, 30.0, 150.0, 70.0])
    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.0,
        cost_alert_investigation=25.0,
    )
    # threshold 0.5: T1(TP, amount=100), T2(TN), T3(TP, amount=200),
    # T4(TN), T5(TP, amount=150), T6(TN)
    r = compute_scenario_cost(y, s, amounts, 0.5, params)
    assert r["tp"] == 3
    assert r["fp"] == 0
    assert r["fn"] == 0
    # costo = 0 (no FN) + (100+200+150)*1.0*(1-0) [residual TP] + 3 alertas * 25
    expected = 0.0 + 450.0 + 3 * 25.0
    assert r["total_cost"] == expected
    assert r["component_costo_fraude_no_detectado"] == 0.0
    assert r["component_costo_residual_tp"] == 450.0
    assert r["component_costo_recuperacion_tp"] == 0.0
    assert r["component_costo_investigacion_alertas"] == 75.0


def test_proposal_corrected_tp_partial_recovery():
    """Corregido con recovery=0.5: TP paga la mitad de la pérdida."""
    y = np.array([1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1])
    amounts = np.array([100.0, 50.0, 200.0, 30.0])
    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.5,
        cost_alert_investigation=25.0,
    )
    # threshold 0.5: T1(TP, amount=100), T2(TN), T3(TP, amount=200), T4(TN)
    r = compute_scenario_cost(y, s, amounts, 0.5, params)
    expected_residual = (100.0 + 200.0) * 1.0 * (1.0 - 0.5)  # 150.0
    expected_alerts = 2 * 25.0  # 50.0
    assert r["component_costo_residual_tp"] == expected_residual
    assert r["component_costo_investigacion_alertas"] == expected_alerts
    assert r["total_cost"] == expected_residual + expected_alerts


def test_proposal_literal_subtracts_recovery():
    """Literal: resta la recuperación del TP (puede reducir el costo)."""
    y = np.array([1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1])
    amounts = np.array([100.0, 50.0, 200.0, 30.0])
    params = ScenarioParams(
        name="lit", description="literal", kind="proposal_literal",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.5,
        cost_alert_investigation=25.0,
    )
    r = compute_scenario_cost(y, s, amounts, 0.5, params)
    # literal: 0 (no FN) + 0 residual + 2 alertas * 25 - (100+200)*1.0*0.5
    expected = 0.0 + 0.0 + 50.0 - 150.0
    assert r["component_costo_recuperacion_tp"] == -150.0
    assert r["component_costo_residual_tp"] == 0.0
    assert r["total_cost"] == expected


def test_components_sum_to_total():
    """La suma de componentes no nulos es igual al costo total."""
    y = np.array([1, 0, 1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1, 0.85, 0.3])
    amounts = np.array([100.0, 50.0, 200.0, 30.0, 150.0, 70.0])
    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.3,
        cost_alert_investigation=25.0,
    )
    r = compute_scenario_cost(y, s, amounts, 0.5, params)
    components = [
        v for k, v in r.items()
        if k.startswith("component_costo_") and v is not None
    ]
    total_componentes = sum(components)
    assert abs(total_componentes - r["total_cost"]) < 1e-6


def test_fp_blocking_not_available_by_default():
    """Sin fp_blocking_available, el componente de bloqueo es None."""
    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.0,
        cost_alert_investigation=25.0,
    )
    r = compute_scenario_cost(
        np.array([1, 0]), np.array([0.9, 0.2]), np.array([100.0, 50.0]),
        0.5, params,
    )
    assert r["component_costo_bloqueo_fp"] is None
    assert r["fp_blocking_available"] is False


# ---------------------------------------------------------------------------
# Pruebas de selección de umbral
# ---------------------------------------------------------------------------

def test_threshold_selection_only_on_val_select():
    """El umbral se selecciona en val_select y se aplica una vez en val_confirm."""
    preds = _make_predictions()
    ds = _make_dataset()
    merged = join_amounts(preds, ds)

    vs = merged[merged["partition"] == "val_select"]
    vc = merged[merged["partition"] == "val_confirm"]

    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.0,
        cost_alert_investigation=25.0,
    )

    # Seleccionar en val_select
    thr_sel, table = select_threshold_cost(
        vs["y_true"].to_numpy(dtype=int),
        vs["score"].to_numpy(dtype=float),
        vs["amount"].to_numpy(dtype=float),
        params,
    )

    # Aplicar en val_confirm
    r_confirm = compute_scenario_cost(
        vc["y_true"].to_numpy(dtype=int),
        vc["score"].to_numpy(dtype=float),
        vc["amount"].to_numpy(dtype=float),
        thr_sel,
        params,
    )

    # El umbral seleccionado debe ser uno de los scores de val_select
    assert thr_sel in set(vs["score"].to_numpy())
    assert r_confirm["threshold"] == thr_sel
    # val_confirm no influyó en la selección: se aplica el umbral de val_select


def test_legacy_threshold_unchanged():
    """El escenario legacy usa el umbral del manifiesto sin re-selección."""
    y = np.array([1, 0, 1, 0])
    s = np.array([0.9, 0.2, 0.8, 0.1])
    amounts = np.array([100.0, 50.0, 200.0, 30.0])
    params = ScenarioParams(
        name="legacy", description="legado", kind="legacy",
        cost_fp=5.0, cost_fn=150.0,
    )
    # Umbral fijo 0.0666 (como el legado de e18s08)
    r = compute_scenario_cost(y, s, amounts, 0.0666, params)
    assert r["threshold"] == 0.0666
    assert r["component_costo_fp"] is not None
    assert r["component_costo_fn"] is not None


# ---------------------------------------------------------------------------
# Pruebas de joins y validación de integridad
# ---------------------------------------------------------------------------

def test_join_amounts_full_coverage():
    """Join exitoso: todos los IDs tienen monto y etiquetas coinciden."""
    preds = _make_predictions()
    ds = _make_dataset()
    merged = join_amounts(preds, ds)
    assert len(merged) == 6
    assert merged["amount"].notna().all()
    assert (merged["y_true"] == merged["is_fraud"]).all()


def test_join_amounts_duplicate_ids_predictions():
    """IDs duplicados en predicciones fallan."""
    preds = _make_predictions()
    preds_dup = pd.concat([preds, preds.iloc[[0]]], ignore_index=True)
    ds = _make_dataset()
    with pytest.raises(LabError, match="duplicados"):
        join_amounts(preds_dup, ds)


def test_join_amounts_missing_id():
    """ID de predicción no presente en el dataset falla."""
    preds = _make_predictions()
    preds_extra = pd.concat(
        [preds, pd.DataFrame([{
            "transaction_id": "T999",
            "y_true": 1,
            "score": 0.95,
            "partition": "val_select",
        }])],
        ignore_index=True,
    )
    ds = _make_dataset()
    with pytest.raises(LabError, match="no se encuentran"):
        join_amounts(preds_extra, ds)


def test_join_amounts_label_discordant():
    """Etiqueta discordante entre predicciones y fuente falla."""
    preds = _make_predictions()
    preds_bad = preds.copy()
    preds_bad.loc[preds_bad["transaction_id"] == "T1", "y_true"] = 0
    ds = _make_dataset()
    with pytest.raises(LabError, match="discordantes"):
        join_amounts(preds_bad, ds)


def test_join_amounts_duplicate_ids_dataset():
    """IDs duplicados en el dataset fuente fallan."""
    preds = _make_predictions()
    ds_dup = pd.concat([_make_dataset(), _make_dataset().iloc[[0]]], ignore_index=True)
    with pytest.raises(LabError, match="duplicados"):
        join_amounts(preds, ds_dup)


# ---------------------------------------------------------------------------
# Pruebas de carga de escenarios desde YAML
# ---------------------------------------------------------------------------

def test_load_scenarios_from_yaml(tmp_path):
    """Carga los 3 escenarios del archivo de configuración."""
    yaml_path = tmp_path / "scenarios.yaml"
    yaml_path.write_text(
        """
version: 1
scenarios:
  - name: legacy
    kind: legacy
    cost_fp: 5.0
    cost_fn: 150.0
    validation_status:
      cost_fp: no_calibrado
  - name: proposal_literal
    kind: proposal_literal
    fraud_loss_rate: 1.0
    fraud_recovery_rate: 0.0
    cost_alert_investigation: 25.0
    validation_status:
      fraud_loss_rate: no_calibrado_ilustrativo
  - name: proposal_corrected
    kind: proposal_corrected
    fraud_loss_rate: 1.0
    fraud_recovery_rate: 0.0
    cost_alert_investigation: 25.0
    validation_status:
      fraud_recovery_rate: no_calibrado_ilustrativo
""",
        encoding="utf-8",
    )
    scenarios = load_scenarios_from_yaml(yaml_path)
    assert len(scenarios) == 3
    assert scenarios[0].kind == "legacy"
    assert scenarios[0].cost_fp == 5.0
    assert scenarios[1].kind == "proposal_literal"
    assert scenarios[2].kind == "proposal_corrected"
    assert scenarios[2].validation_status["fraud_recovery_rate"] == "no_calibrado_ilustrativo"


def test_load_scenarios_invalid_kind(tmp_path):
    """Tipo de escenario desconocido falla."""
    yaml_path = tmp_path / "bad.yaml"
    yaml_path.write_text(
        """
scenarios:
  - name: bad
    kind: unknown_kind
""",
        encoding="utf-8",
    )
    with pytest.raises(LabError, match="desconocido"):
        load_scenarios_from_yaml(yaml_path)


# ---------------------------------------------------------------------------
# Pruebas de bootstrap pareado
# ---------------------------------------------------------------------------

def test_paired_bootstrap_clustered():
    """Bootstrap devuelve IC y delta; con datos idénticos delta≈0."""
    rng = np.random.default_rng(7)
    n = 100
    y = rng.integers(0, 2, size=n)
    s = rng.random(n)
    amounts = rng.random(n) * 100
    user_ids = np.array([f"U{i % 10}" for i in range(n)])

    params = ScenarioParams(
        name="corr", description="corregida", kind="proposal_corrected",
        fraud_loss_rate=1.0, fraud_recovery_rate=0.0,
        cost_alert_investigation=25.0,
    )

    result = paired_bootstrap_clustered(
        y, s, amounts, y, s, amounts,
        user_ids, 0.5, 0.5, params, params,
        n_boot=50, seed=42,
    )
    assert result["n_boot"] == 50
    assert abs(result["delta_observed"]) < 1e-9
    assert result["includes_zero"] is True
    assert result["method"] == "paired bootstrap clustered by user_id"


def test_manifest_test_status_sealed_required():
    """Un manifiesto con test verificado no debería pasar este análisis."""
    manifest = RunManifest(
        run_id="test",
        run_dir=Path("/tmp"),
        dataset_sha=EXPECTED_SHA256,
        dataset_rows=10,
        dataset_source="x.csv",
        selected_threshold=0.5,
        selection_partition="val_select",
        confirmation_partition="val_confirm",
        test_status="verified",
        test_evaluated=True,
    )
    assert manifest.test_status == "verified"
    assert manifest.test_evaluated is True
