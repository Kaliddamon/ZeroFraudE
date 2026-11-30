"""
src/experiment_lab/guards.py
============================
Protection rules for the experimentation lab.

Two invariants are enforced here:

1. No experiment may write inside ``artifacts/`` (and therefore can never
   overwrite the production model under ``artifacts/3.0.0``).
2. No experiment may read the test split unless three independent tokens are
   present: the config flag, the runner flag and the environment variable
   ``ZFE_LAB_ALLOW_TEST=1``.

The module also provides read-only fingerprints used by tests to prove that
the production artifacts were not modified by a lab run.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Dict, Optional

from src.experiment_lab.config import PROJECT_ROOT
from src.experiment_lab.errors import GuardError, TestSplitAccessError

ARTIFACTS_ROOT = (PROJECT_ROOT / "artifacts").resolve()
DEFAULT_RUNS_ROOT = (PROJECT_ROOT / "experiments" / "lab_runs").resolve()

# Directorios del proyecto que el laboratorio nunca debe usar como salida.
PROTECTED_DIRS = (
    ARTIFACTS_ROOT,
    (PROJECT_ROOT / "configs").resolve(),
    (PROJECT_ROOT / "data").resolve(),
    (PROJECT_ROOT / "src").resolve(),
)

TEST_ACCESS_ENV = "ZFE_LAB_ALLOW_TEST"


def _resolved(path: str | Path) -> Path:
    return Path(path).expanduser().resolve()


def assert_writable_run_dir(path: str | Path) -> Path:
    """Validate that ``path`` is a safe place to write experiment artifacts.

    Returns the resolved path. Raises :class:`GuardError` when the path is the
    project root, a protected production directory or a descendant of one.
    """
    resolved = _resolved(path)

    if resolved == PROJECT_ROOT.resolve():
        raise GuardError("El laboratorio no puede escribir en la raiz del proyecto.")

    for protected in PROTECTED_DIRS:
        if resolved == protected or protected in resolved.parents:
            raise GuardError(
                f"Ruta de escritura prohibida: {resolved} (dentro de {protected}). "
                "Los experimentos deben guardarse fuera de artifacts/, configs/, data/ y src/."
            )

    return resolved


def assert_run_dir_available(path: str | Path, overwrite: bool = False) -> Path:
    """Guard + collision check. Never deletes existing data on its own."""
    resolved = assert_writable_run_dir(path)
    if resolved.exists() and not overwrite:
        from src.experiment_lab.errors import RunExistsError

        raise RunExistsError(
            f"El directorio de la corrida ya existe: {resolved}. "
            "Usa overwrite=True para conservarlo como copia previa."
        )
    return resolved


def require_test_access(
    config_allow_test: bool,
    runner_allow_test: bool,
    environ: Optional[Dict[str, str]] = None,
) -> bool:
    """Return True only when all three test-access tokens are present.

    This is intentionally redundant: a config typo, a CLI typo or a shell
    export alone cannot unlock the reserved test split.
    """
    env = os.environ if environ is None else environ
    env_ok = env.get(TEST_ACCESS_ENV, "0").strip().lower() in ("1", "true", "yes")

    missing = []
    if not config_allow_test:
        missing.append("config.allow_test=true")
    if not runner_allow_test:
        missing.append("runner allow_test=true")
    if not env_ok:
        missing.append(f"{TEST_ACCESS_ENV}=1")

    if missing:
        raise TestSplitAccessError(
            "Acceso al test set denegado. Faltan autorizaciones: " + ", ".join(missing)
        )
    return True


def _sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint_tree(path: str | Path) -> Dict[str, object]:
    """Read-only SHA-256 fingerprint of every file below ``path``.

    The result is JSON-serializable and stable across runs. A missing path is
    represented explicitly instead of raising so tests can fingerprint optional
    directories.
    """
    root = _resolved(path)
    if not root.exists():
        return {"path": str(root), "exists": False, "digest": None, "files": {}}

    files: Dict[str, Dict[str, object]] = {}
    overall = hashlib.sha256()
    for file_path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = file_path.relative_to(root).as_posix()
        file_hash = _sha256_file(file_path)
        size = file_path.stat().st_size
        files[rel] = {"sha256": file_hash, "size": size}
        overall.update(rel.encode("utf-8"))
        overall.update(file_hash.encode("utf-8"))

    return {
        "path": str(root),
        "exists": True,
        "digest": overall.hexdigest(),
        "files": files,
    }


def production_artifacts_fingerprint(version: str = "3.0.0") -> Dict[str, object]:
    """Fingerprint of the production artifact directory (default 3.0.0)."""
    return fingerprint_tree(ARTIFACTS_ROOT / version)
