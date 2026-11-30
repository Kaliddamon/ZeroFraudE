"""Tests focalizados para el experimento reproducible e18s08.

Verifican:
  * la configuracion apunta a data/processed/transactions.csv con max_rows: null;
  * e18s08 conserva el diseno de E18 (e18s06) y solo cambia nombre, descripcion y tags;
  * el run_id de e18s08 difiere del de e18s06 (no reuso);
  * el comando compuesto run-e18s08 default-archea a s08_meta_logistic_oof;
  * S08 usa 3 bloques temporales (2 folds expandidas) con integridad temporal estricta;
  * el OOF y el ajuste meta usan solo la particion train; val y test quedan excluidos;
  * las cuatro senales de S08 se alinean en orden y filas;
  * la fusion S08 guarda meta_model.joblib, oof_predictions.csv y deja el test sellado.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.experiment_lab import fusion
from src.experiment_lab.config import load_config
from src.experiment_lab.__main__ import build_parser, _add_e18_fusion_parser
from src.experiment_lab.fusion import (
    ARCHITECTURES,
    architecture,
    fit_meta_model,
    load_base_signals,
    meta_features,
    run_fusion_study,
)
from src.experiment_lab.oof import (
    assert_fold_integrity,
    generate_oof_predictions,
    split_oof_by_time,
    temporal_folds,
)
from src.experiment_lab.runner import run_experiment
from src.experiment_lab.splits import build_lab_split
from tests.lab_utils import make_config, make_synthetic_csv

PROJECT_CONFIG = Path(__file__).resolve().parents[2] / "experiments" / "lab_configs" / "e18s08.yaml"
E18S06_CONFIG = Path(__file__).resolve().parents[2] / "experiments" / "lab_configs" / "e18s06.yaml"


# ── Configuracion y fuente ──────────────────────────────────────────────────


def test_e18s08_config_points_to_processed_with_max_rows_null() -> None:
    cfg = load_config(PROJECT_CONFIG)
    assert cfg.data.source.endswith("data/processed/transactions.csv")
    assert cfg.data.max_rows is None
    assert cfg.allow_test is False
    assert cfg.name == "e18s08"
    assert cfg.seed == 42
    # E18: sin target encodings, sin velocidad muerta, con cold start, spw auto.
    assert "tx_count_5min" in cfg.features.exclude
    assert "country_encoded" in cfg.features.exclude
    assert "is_cold_start" in cfg.features.extras
    assert cfg.model.params["scale_pos_weight_mode"] == "auto"
    assert cfg.model.kind == "lightgbm"


def test_e18s08_conserves_e18s06_design_except_identity() -> None:
    e18s08 = load_config(PROJECT_CONFIG)
    e18s06 = load_config(E18S06_CONFIG)

    # Campos de diseño idénticos (fuente, partición, features, modelo, evaluación).
    assert e18s08.data.source == e18s06.data.source
    assert e18s08.data.max_rows == e18s06.data.max_rows == None  # noqa: E711
    assert e18s08.split == e18s06.split
    assert e18s08.features == e18s06.features
    assert e18s08.model == e18s06.model
    assert e18s08.evaluation == e18s06.evaluation
    assert e18s08.seed == e18s06.seed
    assert e18s08.allow_test == e18s06.allow_test is False

    # Solo cambian nombre, descripción y tags.
    assert e18s08.name == "e18s08"
    assert e18s06.name == "e18s06"
    assert "e18s08" in e18s08.tags
    assert "meta-oof" in e18s08.tags
    assert e18s08.tags != e18s06.tags
    assert e18s08.description != e18s06.description


def test_e18s08_run_id_differs_from_e18s06() -> None:
    e18s08 = load_config(PROJECT_CONFIG)
    e18s06 = load_config(E18S06_CONFIG)
    assert e18s08.run_id() != e18s06.run_id()
    assert e18s08.config_hash() != e18s06.config_hash()
    assert e18s08.run_id().startswith("e18s08__")


# ── Comando compuesto ───────────────────────────────────────────────────────


def test_run_e18s08_parser_defaults_to_s08_meta_logistic_oof() -> None:
    p = build_parser()
    ns = p.parse_args(["run-e18s08", "--config", str(PROJECT_CONFIG)])
    assert ns.command == "run-e18s08"
    assert ns.arch == "s08_meta_logistic_oof"
    assert ns.allow_test is False
    assert ns.overwrite is False

    # run-e18s06 conserva su arquitectura por defecto sin duplicar orquestacion.
    ns6 = p.parse_args(["run-e18s06", "--config", str(E18S06_CONFIG)])
    assert ns6.command == "run-e18s06"
    assert ns6.arch == "s06_fusion_cold_start_weights"
    assert ns.func is ns6.func


# ── S08: bloques, folds e integridad temporal ───────────────────────────────


def test_s08_architecture_declares_three_blocks() -> None:
    arch = architecture("s08_meta_logistic_oof")
    assert arch["id"] == "s08_meta_logistic_oof"
    assert arch["kind"] == "meta_oof"
    assert arch["folds"] == 3


def test_three_blocks_produce_two_expanding_folds_strictly_ordered() -> None:
    n = 120
    ts = pd.Series(pd.date_range("2025-01-01", periods=n, freq="h", tz="UTC"))
    folds = temporal_folds(ts, n_blocks=3, min_train_blocks=1)
    assert len(folds) == 2  # range(1, 3)
    for fold in folds:
        assert len(fold.train_idx) > 0
        assert len(fold.predict_idx) > 0
        assert np.intersect1d(fold.train_idx, fold.predict_idx).size == 0
        assert ts.iloc[fold.train_idx].max() < ts.iloc[fold.predict_idx].min()
    # Cada fila despues del primer bloque se predice exactamente una vez.
    predicted = np.concatenate([f.predict_idx for f in folds])
    assert len(predicted) == len(np.unique(predicted))
    assert set(predicted) == set(np.flatnonzero(temporal_blocks_if_needed(ts, 3) > 0))


def temporal_blocks_if_needed(ts: pd.Series, n_blocks: int) -> np.ndarray:
    from src.experiment_lab.oof import temporal_blocks

    return temporal_blocks(ts, n_blocks)


def test_assert_fold_integrity_rejects_leak() -> None:
    ts = pd.date_range("2025-01-01", periods=30, freq="h", tz="UTC")
    frame = pd.DataFrame({"timestamp": ts})
    folds = temporal_folds(ts, n_blocks=3)
    folds[0].predict_idx = folds[0].train_idx[:5]  # fuga deliberada
    with pytest.raises(Exception):
        assert_fold_integrity(frame, folds)


# ── OOF y ajuste meta: exclusion de val y test ─────────────────────────────


def test_oof_uses_only_train_partition(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=900, seed=11)
    cfg = make_config(
        csv,
        name="e18s08-oof-isolation",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 3}},
    )
    split = build_lab_split(pd.read_csv(csv), cfg)

    oof = generate_oof_predictions(pd.read_csv(csv), cfg, n_folds=3, include_signals=True)

    # El OOF es un subconjunto de train (el primer bloque solo entrena; los
    # bloques posteriores se predicen). Nunca incluye val ni test.
    train_ids = set(split.train["transaction_id"].astype(str))
    oof_ids = set(oof["transaction_id"].astype(str))
    assert oof_ids <= train_ids
    assert not set(split.val["transaction_id"].astype(str)) & oof_ids
    assert not set(split.val_select["transaction_id"].astype(str)) & oof_ids
    assert not set(split.val_confirm["transaction_id"].astype(str)) & oof_ids
    # Cada fila predicha pertenece a train y no hay duplicados.
    assert len(oof_ids) == len(oof)

    # Integridad temporal fold a fold sobre el frame de train ordenado.
    work = split.train.sort_values(cfg.data.timestamp_col, kind="mergesort").reset_index(drop=True)
    ts_work = pd.Series(pd.to_datetime(work[cfg.data.timestamp_col], utc=True))
    folds = temporal_folds(ts_work, n_blocks=3, min_train_blocks=1)
    assert_fold_integrity(work, folds, timestamp_col=cfg.data.timestamp_col)


def test_meta_fit_excludes_val_and_test(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=900, seed=12)
    cfg = make_config(
        csv,
        name="e18s08-meta-exclusion",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 3}},
    )
    split = build_lab_split(pd.read_csv(csv), cfg)

    oof = generate_oof_predictions(pd.read_csv(csv), cfg, n_folds=3, include_signals=True)
    meta_fit, meta_confirm = split_oof_by_time(oof, 0.60)

    # El ajuste meta y su confirmacion son subconjuntos del OOF (solo train).
    all_meta = pd.concat([meta_fit, meta_confirm], ignore_index=True)
    train_ids = set(split.train["transaction_id"].astype(str))
    assert set(all_meta["transaction_id"].astype(str)) <= train_ids
    assert not set(split.val["transaction_id"].astype(str)) & set(all_meta["transaction_id"].astype(str))
    assert len(meta_fit) + len(meta_confirm) == len(oof)


# ── Alineacion de senales S08 ──────────────────────────────────────────────


def test_meta_features_signal_order_and_alignment() -> None:
    frame = pd.DataFrame(
        {
            "fraud_probability": [0.1, 0.9, 0.4],
            "anomaly_score": [0.2, 0.3, 0.1],
            "behavioral_deviation": [0.0, 0.5, 1.0],
            "is_cold_start": [0, 1, 0],
        }
    )
    X = meta_features(frame)
    assert X.shape == (3, 4)
    assert np.isfinite(X).all()
    # Orden: logit(p), anomaly_score, behavioral_deviation, is_cold_start.
    assert X[1, 0] == pytest.approx(np.log(0.9 / 0.1))
    assert X[:, 1].tolist() == [0.2, 0.3, 0.1]
    assert X[:, 2].tolist() == [0.0, 0.5, 1.0]
    assert X[:, 3].tolist() == [0.0, 1.0, 0.0]


# ── Fusion S08: artefactos, test sellado, aislamiento de cache ─────────────


def test_fusion_s08_writes_artifacts_and_seals_test(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=900, seed=13)
    cfg = make_config(
        csv,
        name="e18s08-fusion-artefacts",
        model={"params": {"n_estimators": 10, "early_stopping_rounds": 3}},
    )
    runs_root = tmp_path / "runs"
    base = run_experiment(cfg, runs_root=runs_root, overwrite=False, verbose=False)

    outcome = run_fusion_study(
        base.run_dir,
        runs_root=runs_root,
        architectures=["s08_meta_logistic_oof"],
        verbose=False,
    )

    s08 = [r for r in outcome["results"] if r["architecture"] == "s08_meta_logistic_oof"]
    assert len(s08) == 1
    assert s08[0]["status"] == "created"

    study_dir = outcome["study_dir"]
    assert (study_dir / "meta_model.joblib").exists()
    assert (study_dir / "oof_predictions.csv").exists()
    assert (study_dir / "study_summary.json").exists()

    meta_doc = json.loads((study_dir / "meta_model.json").read_text()) if (study_dir / "meta_model.json").exists() else outcome["meta_model"]
    assert meta_doc is not None
    assert meta_doc["n_oof"] > 0
    assert meta_doc["n_meta_fit"] > 0
    assert meta_doc["n_meta_confirm"] > 0
    assert meta_doc["refit_on_all_oof"] is True

    # Cada arquitectura fusion produce su propio run con test sellado.
    run_dir = Path(s08[0]["run_dir"])
    assert (run_dir / "run.json").exists()
    assert (run_dir / "metrics.json").exists()
    metrics = json.loads((run_dir / "metrics.json").read_text())
    assert metrics["test"]["status"] == "sealed"
    assert metrics["thresholds"]["selection_partition"] == "val_select"
    assert metrics["thresholds"]["confirmation_partition"] == "val_confirm"

    run_doc = json.loads((run_dir / "run.json").read_text())
    assert run_doc["model"]["kind"] == "fusion"
    assert run_doc["study"]["base_run_id"] == base.run_id
    assert run_doc["test_policy"]["evaluated"] is False

    # El meta-modelo y el OOF quedan bajo un identificador unico de la base nueva,
    # no confundibles con corridas previas.
    assert base.run_id.startswith("e18s08-fusion-artefacts__")
    assert outcome["base_run_id"] == base.run_id


def test_e18s08_config_allows_no_test_access() -> None:
    cfg = load_config(PROJECT_CONFIG)
    assert cfg.allow_test is False


def test_add_e18_fusion_parser_registers_both_commands() -> None:
    from argparse import ArgumentParser
    parser = ArgumentParser()
    sub = parser.add_subparsers(dest="command")
    _add_e18_fusion_parser(sub, "run-e18s08", "h", "s08_meta_logistic_oof")
    _add_e18_fusion_parser(sub, "run-e18s06", "h", "s06_fusion_cold_start_weights")
    ns = parser.parse_args(["run-e18s08", "--config", "c.yaml"])
    assert ns.command == "run-e18s08"
    assert ns.arch == "s08_meta_logistic_oof"
    ns6 = parser.parse_args(["run-e18s06", "--config", "c.yaml"])
    assert ns6.command == "run-e18s06"
    assert ns6.arch == "s06_fusion_cold_start_weights"
