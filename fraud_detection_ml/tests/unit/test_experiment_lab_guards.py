"""Unit tests: artifact isolation, test-access gate and read-only fingerprints."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.experiment_lab.errors import GuardError, RunExistsError, TestSplitAccessError
from src.experiment_lab.guards import (
    ARTIFACTS_ROOT,
    DEFAULT_RUNS_ROOT,
    assert_writable_run_dir,
    production_artifacts_fingerprint,
    require_test_access,
)
from src.experiment_lab.registry import prepare_run_dir
from tests.lab_utils import make_config, make_synthetic_csv


def test_artifacts_are_protected() -> None:
    with pytest.raises(GuardError):
        assert_writable_run_dir(ARTIFACTS_ROOT / "3.0.0")
    with pytest.raises(GuardError):
        assert_writable_run_dir(ARTIFACTS_ROOT / "new_experiment")
    with pytest.raises(GuardError):
        assert_writable_run_dir(ARTIFACTS_ROOT)


def test_default_runs_root_is_allowed(tmp_path: Path) -> None:
    assert assert_writable_run_dir(DEFAULT_RUNS_ROOT) == DEFAULT_RUNS_ROOT
    assert assert_writable_run_dir(tmp_path / "run") == (tmp_path / "run").resolve()


def test_prepare_run_dir_rejects_artifacts(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=250)
    cfg = make_config(csv)
    with pytest.raises(GuardError):
        prepare_run_dir(cfg, runs_root=ARTIFACTS_ROOT)


def test_prepare_run_dir_never_overwrites(tmp_path: Path) -> None:
    csv = make_synthetic_csv(tmp_path / "data.csv", n_rows=250)
    cfg = make_config(csv)
    runs_root = tmp_path / "runs"

    first = prepare_run_dir(cfg, runs_root=runs_root)
    (first / "marker.txt").write_text("keep me", encoding="utf-8")

    with pytest.raises(RunExistsError):
        prepare_run_dir(cfg, runs_root=runs_root)

    second = prepare_run_dir(cfg, runs_root=runs_root, overwrite=True)
    assert second.exists()
    backups = list(runs_root.glob(f"{first.name}.prev-*"))
    assert len(backups) == 1
    assert (backups[0] / "marker.txt").read_text(encoding="utf-8") == "keep me"


def test_test_access_requires_three_tokens() -> None:
    with pytest.raises(TestSplitAccessError):
        require_test_access(False, True, environ={"ZFE_LAB_ALLOW_TEST": "1"})
    with pytest.raises(TestSplitAccessError):
        require_test_access(True, False, environ={"ZFE_LAB_ALLOW_TEST": "1"})
    with pytest.raises(TestSplitAccessError):
        require_test_access(True, True, environ={})

    assert require_test_access(True, True, environ={"ZFE_LAB_ALLOW_TEST": "1"}) is True
    assert require_test_access(True, True, environ={"ZFE_LAB_ALLOW_TEST": "true"}) is True


def test_fingerprint_is_stable_and_read_only() -> None:
    before = production_artifacts_fingerprint("3.0.0")
    after = production_artifacts_fingerprint("3.0.0")

    assert before["exists"] is True
    assert before["digest"] == after["digest"]
    assert "fraud_model.joblib" in before["files"]
    assert before["files"]["fraud_model.joblib"]["sha256"] == (
        after["files"]["fraud_model.joblib"]["sha256"]
    )


def test_fingerprint_detects_changes(tmp_path: Path) -> None:
    from src.experiment_lab.guards import fingerprint_tree

    target = tmp_path / "tree"
    target.mkdir()
    (target / "a.txt").write_text("one", encoding="utf-8")
    first = fingerprint_tree(target)

    (target / "a.txt").write_text("two", encoding="utf-8")
    second = fingerprint_tree(target)
    assert first["digest"] != second["digest"]

    (target / "b.txt").write_text("new", encoding="utf-8")
    third = fingerprint_tree(target)
    assert second["digest"] != third["digest"]
