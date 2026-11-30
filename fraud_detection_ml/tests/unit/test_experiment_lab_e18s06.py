"""Tests focalizados para el experimento reproducible e18s06.

Verifican:
  * la configuracion apunta a data/processed/transactions.csv con max_rows: null;
  * el cambio de fuente produce un config_hash/run_id distinto (no reuso);
  * la ejecucion desde una raiz de corridas nueva es aislada y deja el test sellado;
  * el pipeline reporta las filas realmente cargadas (deteccion de truncamiento);
  * el run_id ya existente lanza RunExistsError sin --overwrite (proteccion contra
    sobrescritura/reuso);
  * los pesos historicos de S06 difieren de configs/risk_fusion.yaml (documentado,
    sin modificar ese archivo).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from src.experiment_lab.config import config_from_dict, load_config
from src.experiment_lab.errors import RunExistsError
from src.experiment_lab.runner import run_experiment
from tests.lab_utils import make_config, make_config_dict, make_synthetic_csv

PROJECT_CONFIG = Path(__file__).resolve().parents[2] / "experiments" / "lab_configs" / "e18s06.yaml"
PROCESSED_CSV = Path(__file__).resolve().parents[2] / "data" / "processed" / "transactions.csv"
RISK_FUSION_CONFIG = (
    Path(__file__).resolve().parents[2] / "configs" / "risk_fusion.yaml"
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ── Configuracion ──────────────────────────────────────────────────────────


def test_e18s06_config_points_to_processed_with_max_rows_null() -> None:
    cfg = load_config(PROJECT_CONFIG)
    assert cfg.data.source.endswith("data/processed/transactions.csv")
    assert cfg.data.max_rows is None
    assert cfg.allow_test is False
    assert cfg.name == "e18s06"
    # E18: sin target encodings, sin velocidad muerta, con cold start, spw auto.
    assert "tx_count_5min" in cfg.features.exclude
    assert "country_encoded" in cfg.features.exclude
    assert "tx_count_24h" not in cfg.features.exclude
    assert "is_cold_start" in cfg.features.extras
    assert cfg.model.params["scale_pos_weight_mode"] == "auto"


def test_e18s06_config_hash_changes_when_source_changes() -> None:
    processed = load_config(PROJECT_CONFIG)
    raw_dict = make_config_dict(
        Path(__file__).resolve().parents[2] / "data" / "raw" / "synthetic_transactions.csv",
        name="e18s06",
    )
    raw_cfg = config_from_dict(raw_dict)
    assert raw_cfg.config_hash() != processed.config_hash()
    assert raw_cfg.run_id() != processed.run_id()


# ── Ejecucion desde raiz nueva / aislamiento / test sellado ────────────────


def test_execution_from_new_root_is_isolated_and_sealed(tmp_path: Path) -> None:
    csv_path = make_synthetic_csv(tmp_path / "data.csv", n_rows=1200)
    cfg = make_config(csv_path, name="e18s06-isolated")

    runs_root = tmp_path / "runs"
    result = run_experiment(cfg, runs_root=runs_root, overwrite=False, verbose=False)

    run_dir = Path(result.run_dir)
    assert run_dir.exists()
    assert run_dir.parent == runs_root.resolve()
    assert (run_dir / "run.json").exists()
    assert (run_dir / "metrics.json").exists()
    assert (run_dir / "model.joblib").exists()
    assert (run_dir / "feature_config.json").exists()
    assert (run_dir / "predictions_val.csv").exists()

    # Test sellado: no se usa ni se escribe nada de test.
    assert result.metrics["test"]["status"] == "sealed"
    assert not (run_dir / "predictions_test.csv").exists()
    assert result.test_evaluated is False

    # Hash y filas cargadas corresponden al CSV fuente.
    dataset = json.loads((run_dir / "run.json").read_text())["dataset"]
    assert dataset["sha256"] == _sha256_file(csv_path)
    assert dataset["rows_loaded"] == 1200

    # Particion temporal cubre el dataset completo sin huecos ni solapamientos.
    parts = json.loads((run_dir / "run.json").read_text())["partitions"]
    assert parts["n_rows_used"] == 1200
    observed = (
        parts["partitions"]["train"]["n"]
        + parts["partitions"]["val"]["n"]
        + parts["test"]["n"]
    )
    assert observed == parts["n_rows_used"]


def test_run_id_reuse_without_overwrite_raises(tmp_path: Path) -> None:
    csv_path = make_synthetic_csv(tmp_path / "data.csv", n_rows=1200)
    cfg = make_config(csv_path, name="e18s06-reuse")

    runs_root = tmp_path / "runs"
    run_experiment(cfg, runs_root=runs_root, overwrite=False, verbose=False)
    with pytest.raises(RunExistsError):
        run_experiment(cfg, runs_root=runs_root, overwrite=False, verbose=False)


def test_overwrite_preserves_previous_run(tmp_path: Path) -> None:
    csv_path = make_synthetic_csv(tmp_path / "data.csv", n_rows=1200)
    cfg = make_config(csv_path, name="e18s06-overwrite")

    runs_root = tmp_path / "runs"
    first = run_experiment(cfg, runs_root=runs_root, overwrite=False, verbose=False)
    run_dir = Path(first.run_dir)
    first_mtime = run_dir.stat().st_mtime

    # --overwrite renombra la previa a <run_id>.prev-<ts> y crea una nueva.
    second = run_experiment(cfg, runs_root=runs_root, overwrite=True, verbose=False)
    assert Path(second.run_dir).exists()
    prev_dirs = [p for p in runs_root.iterdir() if p.name.startswith(run_dir.name + ".prev-")]
    assert len(prev_dirs) == 1, "la corrida previa debe conservarse como .prev-"


# ── Proteccion contra truncamiento ─────────────────────────────────────────


def test_max_rows_truncation_is_visible_in_rows_loaded(tmp_path: Path) -> None:
    csv_path = make_synthetic_csv(tmp_path / "data.csv", n_rows=1200)
    cfg = make_config(csv_path, name="e18s06-trunc")
    cfg.data.max_rows = 300  # truncamiento artificial (>= 200, < 1200)

    result = run_experiment(cfg, runs_root=tmp_path / "runs", overwrite=False, verbose=False)
    run_doc = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
    # El truncamiento aplicado por build_lab_split se refleja en n_rows_used.
    assert run_doc["partitions"]["n_rows_used"] == 300
    # Una configuracion e18s06 valida nunca debe truncar: max_rows es null.
    assert load_config(PROJECT_CONFIG).data.max_rows is None


# ── Pesos S06 historicos vs configs/risk_fusion.yaml (documentar diferencia) ──


def test_s06_cold_weights_differ_from_risk_fusion_config() -> None:
    # Definicion historica de S06: cold_aware(w_anomaly_cold=0.30) =>
    # frio = 0.70*fraud + 0.30*anomalia; normal = solo fraud.
    from src.experiment_lab.fusion import cold_aware

    import numpy as np

    primary = np.array([0.5, 0.5])
    anomaly = np.array([0.9, 0.1])
    is_cold = np.array([1, 0])
    fused = cold_aware(primary, anomaly, is_cold, w_anomaly_cold=0.30)
    assert fused[0] == pytest.approx(0.7 * 0.5 + 0.3 * 0.9)  # frio: 0.70/0.30
    assert fused[1] == pytest.approx(0.5)  # normal: solo fraud

    # configs/risk_fusion.yaml declara cold_start_weights 0.85/0.15 -> DIFIERE.
    raw = yaml.safe_load(RISK_FUSION_CONFIG.read_text(encoding="utf-8"))
    risk = raw["cold_start_weights"]
    assert risk["fraud_probability"] == 0.85
    assert risk["anomaly_score"] == 0.15
    assert (risk["fraud_probability"], risk["anomaly_score"]) != (0.70, 0.30)
    # El archivo de riesgo no se modifica en este experimento.
