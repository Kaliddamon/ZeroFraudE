"""Servidor HTTP aislado para medir la cascada completa de s08@e18.

No sustituye a FraudDetectionService ni se registra en app.py. La unica
configuracion de codigo/artefactos se fija por variables de entorno:
  S08_ARTIFACTS_DIR, S08_CALIBRATION_ENABLED (0/1), S08_PORT.

La instrumentacion se aplica por envoltura sobre la instancia cargada, sin
modificar lab_s08_runtime.py (cuyo hash esta fijado en el manifiesto).
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import numpy as np
from fastapi import FastAPI
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[4]
ML = ROOT / "fraud_detection_ml"
sys.path.insert(0, str(ML))

from src.inference.lab_s08_runtime import BASE_FEATURES, META_INPUTS, LabS08Runtime  # noqa: E402

ARTIFACTS = Path(os.environ["S08_ARTIFACTS_DIR"]).resolve()
CAL_ENABLED = os.environ.get("S08_CALIBRATION_ENABLED", "0") == "1"
PORT = int(os.environ.get("S08_PORT", "8765"))

_tls = threading.local()


def _timed(name: str, fn):
    def wrapper(*args, **kwargs):
        started = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            store = getattr(_tls, "store", None)
            if store is not None:
                store[name] = store.get(name, 0.0) + (time.perf_counter() - started) * 1000.0

    return wrapper


def _band(score: float, thresholds: dict) -> str:
    for name in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        entry = thresholds.get(name) or {}
        lower, upper = entry.get("lower"), entry.get("upper")
        if lower is not None and upper is not None and lower <= score < upper:
            return name
    return "UNKNOWN"


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime = LabS08Runtime.load(ARTIFACTS)
    # Envolturas de componentes dentro de la MISMA ruta predict().
    runtime._bundle.transform = _timed("feature_preparation_ms", runtime._bundle.transform)
    runtime._bundle.aux_signals = _timed("auxiliary_signals_ms", runtime._bundle.aux_signals)
    runtime._fraud_model.predict_proba = _timed("base_model_ms", runtime._fraud_model.predict_proba)
    runtime._anomaly_detector.score_single = _timed("if_model_ms", runtime._anomaly_detector.score_single)
    runtime._meta_model.predict_proba = _timed("meta_model_ms", runtime._meta_model.predict_proba)
    calibrator = joblib.load(ARTIFACTS / "platt_s08_e18.joblib") if CAL_ENABLED else None
    app.state.runtime = runtime
    app.state.calibrator = calibrator
    app.state.manifest = runtime.manifest
    yield


app = FastAPI(lifespan=lifespan, title="s08-e18-lab-latency", docs_url=None, redoc_url=None)


@app.get("/health")
async def health():
    manifest = app.state.manifest
    return {
        "ready": bool(app.state.runtime.ready),
        "artifact_version": manifest["artifact_version"],
        "calibration_enabled": CAL_ENABLED,
        "base_sha256": manifest["files"]["fraud_model.joblib"],
        "if_sha256": manifest["files"]["anomaly_model.joblib"],
        "meta_sha256": manifest["files"]["meta_model.joblib"],
        "calibrator_sha256": manifest["files"]["platt_s08_e18.joblib"],
        "base_features_count": len(BASE_FEATURES),
        "base_feature_order": list(BASE_FEATURES),
        "meta_inputs": list(META_INPUTS),
        "production_policy_active": False,
    }


def _predict_sync(transaction: dict):
    _tls.store = {}
    runtime = app.state.runtime
    started = time.perf_counter()
    out = runtime.predict(transaction)
    total_predict_ms = (time.perf_counter() - started) * 1000.0
    components = dict(_tls.store)

    # La politica esta dentro de predict(); se mide como residual, sin
    # duplicar los componentes ya instrumentados.
    measured = ("feature_preparation_ms", "base_model_ms", "if_model_ms",
                "auxiliary_signals_ms", "meta_model_ms")
    policy_ms = total_predict_ms - sum(components.get(k, 0.0) for k in measured)

    score = float(out["meta_score"])
    band = out["reference_band_not_active"]
    calibration_ms = 0.0
    if CAL_ENABLED:
        t0 = time.perf_counter()
        score = float(app.state.calibrator.predict_proba(np.asarray([[score]], dtype=float))[0, 1])
        calibration_ms = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        band = _band(score, runtime._policy.get("reference_thresholds") or {})
        policy_ms += (time.perf_counter() - t1) * 1000.0

    t2 = time.perf_counter()
    body = json.dumps(
        {
            "model_version": out["model_version"],
            "meta_score": score,
            "raw_meta_score": float(out["meta_score"]),
            "reference_band_not_active": band,
            "base_features_count": out["base_features_count"],
            "calibrator_enabled": CAL_ENABLED,
            "production_policy_active": False,
            "timings_ms": {
                **components,
                "policy_ms": max(0.0, policy_ms),
                "calibration_ms": calibration_ms,
                "total_predict_ms": total_predict_ms,
            },
        },
        separators=(",", ":"),
    ).encode("utf-8")
    serialization_ms = (time.perf_counter() - t2) * 1000.0
    headers = {
        "X-S08-Serialization-Ms": f"{serialization_ms:.6f}",
        "X-S08-Server-Total-Ms": f"{(time.perf_counter() - started) * 1000.0:.6f}",
    }
    return body, headers


@app.post("/predict")
async def predict(transaction: dict):
    body, headers = await run_in_threadpool(_predict_sync, transaction)
    return Response(content=body, media_type="application/json", headers=headers)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=PORT, workers=1, log_level="info")
