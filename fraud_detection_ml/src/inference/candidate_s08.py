"""Cargador versionado del candidato congelado ``s08@e18`` para la ruta real.

Este modulo NO entrena, NO recalibra y NO activa la politica de laboratorio.
Solo carga el manifiesto congelado, valida sus hashes y su contrato, y expone
la puntuacion tecnica para que ``FraudDetectionService`` la sirva con la
politica operativa habitual (umbrales y acciones sin modificar).

La validacion de hashes y del orden de features se delega a
``LabS08Runtime.load`` y se refuerza aqui con la identidad del run y el estado
inactivo de politica/calibrador. Cualquier discrepancia lanza una excepcion:
no existe ruta de sustitucion silenciosa.
"""
from __future__ import annotations

import importlib.metadata
import json
import sys
from pathlib import Path
from typing import Any, Dict, Mapping

from src.inference.lab_s08_runtime import (
    BASE_FEATURES,
    LAB_ARTIFACT_VERSION,
    META_INPUTS,
    LabS08Runtime,
)

CANDIDATE_VARIANT = "s08@e18"
DEFAULT_CANDIDATE_DIRNAME = "s08_e18_lab_0.1.0"
EXPECTED_CANDIDATE_NAME = "s08@e18"
EXPECTED_RUN_ID = "s08_meta_logistic_oof__63aa74ef74ed"
EXPECTED_CONFIG_HASH = (
    "bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066"
)
EXPECTED_BASE_RUN_ID = "e18_conf_full_hygiene__96463c5d184b"
EXPECTED_BASE_CONFIG_HASH = (
    "96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c"
)

_DIST_NAMES = {
    "sklearn": "scikit-learn",
    "lightgbm": "lightgbm",
    "pandas": "pandas",
    "numpy": "numpy",
    "joblib": "joblib",
    "scipy": "scipy",
}


class CandidateLoadError(RuntimeError):
    """El candidato no puede cargarse sin violar el manifiesto congelado."""


class VersionedS08Candidate:
    """Runtime versionado del candidato, sin politica ni calibrador activos."""

    def __init__(self, runtime: LabS08Runtime, artifacts_dir: Path) -> None:
        self._runtime = runtime
        self._artifacts_dir = artifacts_dir
        self._manifest: Dict[str, Any] = dict(runtime.manifest)

    @classmethod
    def load(
        cls,
        artifacts_dir: str | Path,
        expected_artifact_version: str = LAB_ARTIFACT_VERSION,
        verify_runtime_versions: bool = True,
    ) -> "VersionedS08Candidate":
        base = Path(artifacts_dir).resolve()
        # LabS08Runtime.load valida: presencia de archivos, version, hashes de
        # todos los artefactos, 19 features ordenadas, 4 entradas del meta,
        # feature_config, meta_model.json y policy.json inactiva.
        runtime = LabS08Runtime.load(base, expected_artifact_version)
        manifest = dict(runtime.manifest)

        candidate = manifest.get("candidate") or {}
        expected_identity = {
            "name": EXPECTED_CANDIDATE_NAME,
            "run_id": EXPECTED_RUN_ID,
            "config_hash": EXPECTED_CONFIG_HASH,
            "base_run_id": EXPECTED_BASE_RUN_ID,
            "base_config_hash": EXPECTED_BASE_CONFIG_HASH,
        }
        for key, expected in expected_identity.items():
            if candidate.get(key) != expected:
                raise CandidateLoadError(
                    f"Identidad del candidato incorrecta en {key}: "
                    f"{candidate.get(key)!r} != {expected!r}"
                )

        contract = manifest.get("contract") or {}
        if contract.get("base_feature_count") != len(BASE_FEATURES):
            raise CandidateLoadError("El manifiesto no declara 19 features base.")
        if tuple(contract.get("base_features") or []) != BASE_FEATURES:
            raise CandidateLoadError("Orden de features base distinto del contrato congelado.")
        if contract.get("meta_input_count") != len(META_INPUTS):
            raise CandidateLoadError("El manifiesto no declara 4 entradas del meta-modelo.")
        if tuple(contract.get("meta_inputs") or []) != META_INPUTS:
            raise CandidateLoadError("Orden de entradas del meta-modelo distinto del contrato.")

        if manifest.get("production_policy_active") is not False:
            raise CandidateLoadError("production_policy_active debe ser false.")
        if (manifest.get("policy") or {}).get("production_policy_active") is not False:
            raise CandidateLoadError("policy.production_policy_active debe ser false.")
        if (manifest.get("policy") or {}).get("thresholds_modified") is not False:
            raise CandidateLoadError("policy.thresholds_modified debe ser false.")
        if (manifest.get("calibrator") or {}).get("enabled") is not False:
            raise CandidateLoadError("El calibrador Platt debe permanecer desactivado (C-040).")

        policy = json.loads((base / "policy.json").read_text(encoding="utf-8"))
        if policy.get("runtime_active") is not False:
            raise CandidateLoadError("policy.json no declara la regla de laboratorio inactiva.")

        if verify_runtime_versions:
            declared = manifest.get("code", {}).get("versions") or {}
            observed: Dict[str, str] = {}
            for key, dist_name in _DIST_NAMES.items():
                declared_version = declared.get(key)
                if declared_version is None:
                    raise CandidateLoadError(f"Version declarada ausente para {key}.")
                try:
                    actual = importlib.metadata.version(dist_name)
                except importlib.metadata.PackageNotFoundError as exc:
                    raise CandidateLoadError(f"Dependencia no instalada: {dist_name}") from exc
                if actual != declared_version:
                    raise CandidateLoadError(
                        f"Version incompatible para {dist_name}: {actual} != {declared_version}"
                    )
                observed[dist_name] = actual
            declared_python = manifest.get("code", {}).get("python")
            actual_python = ".".join(str(part) for part in sys.version_info[:3])
            if declared_python != actual_python:
                raise CandidateLoadError(
                    f"Version de Python incompatible: {actual_python} != {declared_python}"
                )
            manifest["runtime_versions_observed"] = observed
            manifest["runtime_python_observed"] = actual_python

        return cls(runtime, base)

    @property
    def version(self) -> str:
        return str(self._manifest.get("artifact_version"))

    @property
    def manifest(self) -> Mapping[str, Any]:
        return self._manifest

    @property
    def artifacts_dir(self) -> Path:
        return self._artifacts_dir

    @property
    def base_feature_order(self) -> tuple[str, ...]:
        return BASE_FEATURES

    @property
    def meta_input_order(self) -> tuple[str, ...]:
        return META_INPUTS

    @property
    def base_feature_count(self) -> int:
        return len(BASE_FEATURES)

    @property
    def meta_input_count(self) -> int:
        return len(META_INPUTS)

    def score(self, transaction: Any) -> Dict[str, Any]:
        """Puntua con el flujo base -> Isolation Forest -> meta-modelo.

        El resultado incluye el orden de features y de entradas del meta para
        que la ruta de servicio pueda comprobar el contrato en cada respuesta.
        """
        scored = self._runtime.predict(transaction)
        if tuple(scored.get("base_feature_order") or []) != BASE_FEATURES:
            raise CandidateLoadError("El orden de features cambio durante la prediccion.")
        if tuple(scored.get("meta_input_order") or []) != META_INPUTS:
            raise CandidateLoadError("El orden de entradas del meta cambio durante la prediccion.")
        if scored.get("calibrator_enabled") is not False:
            raise CandidateLoadError("El calibrador se activo durante la prediccion.")
        if scored.get("production_policy_active") is not False:
            raise CandidateLoadError("La politica de laboratorio se activo durante la prediccion.")
        return scored
