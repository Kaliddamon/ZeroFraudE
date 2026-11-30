"""
src/inference/app.py
=====================

FastAPI application que expone el endpoint POST /predict.

Este es el punto de entrada HTTP que el Backend (Spring Boot) llama
a través del MLInferenceAdapter vía HTTP POST.

Endpoint principal:
    POST /predict
    Input:  TransactionInput (JSON body)
    Output: PredictionOutput (JSON body) o ErrorOutput (JSON body)

Endpoints auxiliares:
    GET  /health        → Estado del servicio, artefactos y controles
    GET  /ready         → Readiness con estado de artefactos y versión
    GET  /model-info    → Versión del modelo y metadatos
    GET  /metrics       → Contadores en vivo: requests, latencia, errores, cobertura

Los controles operativos v1 viven en ``src.inference.ops``. Este archivo no
cambia umbrales, bandas, pesos ni acciones de riesgo.
"""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.inference.ops import (
    PUBLIC_PATHS,
    REQUEST_ID_HEADER,
    SERVICE_VERSION,
    TOKEN_HEADER,
    MetricsCollector,
    OperationalConfig,
    bind_request_id,
    current_request_id,
    log_event,
)
from src.inference.service import FraudDetectionService
from src.validation.schemas import (
    BatchAnalyzeRequest,
    BatchAnalyzeResponse,
    BatchResultItem,
    ErrorOutput,
    PredictionOutput,
    TransactionInput,
)
from src.inference.batch_s08_scorer import BatchS08Scorer

# ── Estado global del servicio ─────────────────────────────────────────────────

_service: Optional[FraudDetectionService] = None
_load_error: Optional[str] = None
_batch_scorer: Optional[BatchS08Scorer] = None
_batch_load_error: Optional[str] = None
_config: Optional[OperationalConfig] = None
_config_error: Optional[str] = None
_admission: Optional[asyncio.Semaphore] = None
_metrics = MetricsCollector()


def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    model_version: str = "unknown",
) -> JSONResponse:
    # No se devuelve transaction_id: el request_id en la cabecera basta para
    # correlacionar y evita repetir un identificador de la transaccion.
    body = ErrorOutput(
        transaction_id=None,
        error=error_code,
        message=message,
        model_version=model_version,
    ).model_dump()
    return JSONResponse(status_code=status_code, content=body)


def _set_detail_headers(response: Response, details: dict) -> None:
    """Expone versión y estado de features sin tocar el cuerpo de la respuesta."""
    contract = details.get("feature_contract") or {}
    response.headers["X-Model-Variant"] = str(details.get("variant", "unknown"))
    response.headers["X-Model-Version"] = str(details.get("model_version", "unknown"))
    response.headers["X-Feature-Contract"] = (
        f"{contract.get('artifact_version', 'unknown')}:"
        f"{contract.get('base_feature_count', '?')}"
    )
    response.headers["X-Policy-Version"] = str(details.get("policy_version", "unknown"))
    response.headers["X-Calibrator-Enabled"] = (
        "true" if details.get("calibrator_enabled") else "false"
    )
    if details.get("meta_score") is not None:
        response.headers["X-S08-Meta-Score"] = f"{float(details['meta_score']):.12f}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Carga la configuración operativa y después los artefactos al iniciar."""
    global _service, _load_error, _config, _config_error, _admission, _batch_scorer, _batch_load_error
    try:
        _config = OperationalConfig.from_env()
        _config_error = None
        _admission = asyncio.Semaphore(_config.max_concurrency)
    except ValueError as exc:
        # Fail-closed: sin controles de seguridad no se sirve inferencia.
        _config = None
        _config_error = f"CONFIGURACION_OPERATIVA_INVALIDA: {exc}"
        _service = None
        log_event("operational_config_invalid", level="ERROR", status="NOT_READY",
                  error_code="CONFIGURACION_OPERATIVA_INVALIDA")
        yield
        return

    try:
        model_ver = os.getenv("MODEL_VERSION", "3.0.0")
        variant = os.getenv("MODEL_VARIANT") or None
        artifacts_dir = os.getenv("MODEL_ARTIFACTS_DIR") or None
        _service = FraudDetectionService.load(
            version=model_ver, variant=variant, artifacts_dir=artifacts_dir
        )
        _load_error = None
        log_event("service_loaded", status="READY", model_version=_service.model_version,
                  variant=_service.active_variant,
                  artifact_status=_service.artifact_state.get("status"))

        # Cargar scorer por lote s08@e18 de forma aislada (no muta el servicio).
        try:
            scorer_artifacts = artifacts_dir or str(Path(__file__).resolve().parents[2] / "artifacts" / "s08_e18_lab_0.1.0")
            _batch_scorer = BatchS08Scorer(scorer_artifacts)
            _batch_load_error = None
        except Exception as exc:
            _batch_scorer = None
            _batch_load_error = f"{type(exc).__name__}: {exc}"
    except Exception as exc:
        # Fallo visible: se conserva el motivo y no se degrada a otro modelo.
        _load_error = f"{type(exc).__name__}: {exc}"
        _service = None
        try:
            scorer_artifacts = os.getenv("MODEL_ARTIFACTS_DIR") or str(Path(__file__).resolve().parents[2] / "artifacts" / "s08_e18_lab_0.1.0")
            _batch_scorer = BatchS08Scorer(scorer_artifacts)
            _batch_load_error = None
        except Exception as exc2:
            _batch_scorer = None
            _batch_load_error = f"{type(exc2).__name__}: {exc2}"
        log_event("service_load_failed", level="ERROR", status="NOT_READY",
                  error_code=type(exc).__name__, reason="sin fallback automático")
    yield
    _service = None
    _batch_scorer = None
    _admission = None
    log_event("service_shutdown", status="STOPPED")


# ── Aplicación FastAPI ─────────────────────────────────────────────────────────

app = FastAPI(
    title="Fraud Detection ML Service",
    description=(
        "Componente de Machine Learning para detección adaptativa de fraude "
        "en transacciones de e-commerce. Recibe una transacción y retorna "
        "fraud_probability, anomaly_score, behavioral_deviation, risk_score, "
        "risk_level y explicaciones en lenguaje natural."
    ),
    version=SERVICE_VERSION,
    lifespan=lifespan,
)

# Sin '*' por defecto. La lista se lee del entorno antes de crear la app;
# el backend llama al servicio server-to-server y no necesita CORS.
_ALLOWED_ORIGINS = tuple(
    item.strip()
    for item in os.getenv("ML_ALLOWED_ORIGINS", "").split(",")
    if item.strip()
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_ALLOWED_ORIGINS),
    allow_methods=["GET", "POST"],
    allow_headers=[REQUEST_ID_HEADER, TOKEN_HEADER, "Content-Type"],
)


@app.middleware("http")
async def operational_middleware(request: Request, call_next):
    """Request ID, autenticación, límite declarado y log de fin de petición."""
    supplied = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
    request_id = supplied[:128] or f"req-{uuid.uuid4().hex[:12]}"
    bind_request_id(request_id)
    started = time.perf_counter()
    http_status = 500
    outcome = "ERROR"
    response: JSONResponse

    try:
        if _config is None or _config_error is not None:
            http_status = 503
            outcome = "NOT_READY"
            _metrics.record_unavailable()
            response = _error_response(
                503, "OPERATIONAL_CONFIG_INVALID",
                "Operational controls are not configured; inference is disabled.",
            )
        elif (request.url.path not in PUBLIC_PATHS
              and not _config.token_is_valid(request.headers.get(TOKEN_HEADER))):
            http_status = 401
            outcome = "REJECTED"
            _metrics.record_rejection("auth")
            response = _error_response(
                401, "UNAUTHORIZED", "A valid service token is required."
            )
        elif request.method in {"POST", "PUT", "PATCH"}:
            declared = request.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > _config.max_body_bytes:
                http_status = 413
                outcome = "REJECTED"
                _metrics.record_rejection("body_too_large")
                response = _error_response(
                    413, "BODY_TOO_LARGE",
                    f"Request body exceeds {_config.max_body_bytes} bytes.",
                )
            else:
                response = await call_next(request)
                http_status = response.status_code
                outcome = "OK" if http_status < 400 else "REJECTED"
        else:
            response = await call_next(request)
            http_status = response.status_code
            outcome = "OK" if http_status < 400 else "REJECTED"
    except Exception as exc:
        http_status = 500
        outcome = "ERROR"
        log_event("unhandled_request_error", level="ERROR", status=outcome,
                  http_status=http_status, path=request.url.path, method=request.method,
                  error_code=type(exc).__name__)
        response = _error_response(
            500, "INTERNAL_ERROR", "The request could not be processed."
        )

    duration_ms = (time.perf_counter() - started) * 1000
    response.headers[REQUEST_ID_HEADER] = request_id
    log_event("request_completed", status=outcome, http_status=http_status,
              duration_ms=duration_ms, path=request.url.path, method=request.method,
              model_version=_service.model_version if _service else "unknown")
    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """422 sin devolver valores de la petición (que podrían ser personales)."""
    fields = sorted({
        ".".join(str(part) for part in error.get("loc", ())[1:])
        for error in exc.errors()
    })
    _metrics.record_rejection("validation", fields)
    log_event("request_validation_failed", status="REJECTED", http_status=422,
              path=request.url.path, missing_fields_count=len(fields),
              model_version=_service.model_version if _service else "unknown")
    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Request does not match the input contract.",
            "fields": fields,
            "request_id": current_request_id(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    log_event("unhandled_exception", level="ERROR", status="ERROR", http_status=500,
              error_code=type(exc).__name__, path=request.url.path)
    return _error_response(500, "INTERNAL_ERROR", "The request could not be processed.")


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.post(
    "/admin/kill-switch",
    summary="Pausar el candidato y revertir al release current",
    description=(
        "Accion de contencion. Solo revierte; no existe ruta para activar el "
        "candidato en caliente. Requiere el token de servicio."
    ),
)
async def kill_switch() -> dict[str, Any]:
    global _service
    if _config is None or _service is None:
        return JSONResponse(
            status_code=503,
            content={
                "error": "NOT_READY",
                "message": "No variant is loaded; kill switch cannot run.",
                "request_id": current_request_id(),
            },
        )

    previous = {
        "variant": _service.active_variant,
        "model_version": _service.model_version,
        "artifact_status": _service.artifact_state.get("status"),
    }
    started = time.perf_counter()
    try:
        _service.switch_to_current()
    except Exception as exc:
        duration_ms = (time.perf_counter() - started) * 1000
        _service = None
        log_event("kill_switch_failed", level="ERROR", status="NOT_READY",
                  http_status=503, duration_ms=duration_ms,
                  error_code=type(exc).__name__, reason="rollback_to_current_failed")
        return JSONResponse(
            status_code=503,
            content={
                "error": "ROLLBACK_FAILED",
                "message": "Reversion to current failed; inference is disabled.",
                "previous_variant": previous["variant"],
                "request_id": current_request_id(),
            },
        )

    duration_ms = (time.perf_counter() - started) * 1000
    current = {
        "variant": _service.active_variant,
        "model_version": _service.model_version,
        "artifact_status": _service.artifact_state.get("status"),
    }
    log_event("kill_switch_applied", status="OK", http_status=200,
              duration_ms=duration_ms, model_version=current["model_version"],
              variant=current["variant"], artifact_status=current["artifact_status"])
    return {
        "status": "reverted_to_current",
        "previous": previous,
        "current": current,
        "request_id": current_request_id(),
    }


@app.post(
    "/predict",
    response_model=PredictionOutput,
    responses={
        401: {"model": ErrorOutput, "description": "Token de servicio ausente o inválido."},
        413: {"model": ErrorOutput, "description": "Cuerpo demasiado grande."},
        422: {"model": ErrorOutput, "description": "Input inválido."},
        429: {"model": ErrorOutput, "description": "Admisión saturada."},
        500: {"model": ErrorOutput, "description": "Error interno de inferencia."},
        503: {"model": ErrorOutput, "description": "Modelo no cargado o controles no configurados."},
        504: {"model": ErrorOutput, "description": "Timeout de inferencia."},
    },
    summary="Analizar una transacción de e-commerce",
    description=(
        "Recibe los datos de una transacción y retorna el análisis de riesgo "
        "completo sin modificar bandas, umbrales ni acciones de riesgo."
    ),
)
async def predict(request: Request, transaction: TransactionInput, response: Response):
    """Endpoint principal consumido por el Backend (Spring Boot)."""
    global _admission
    if _config is None or _config_error is not None:
        _metrics.record_unavailable()
        return _error_response(
            503, "OPERATIONAL_CONFIG_INVALID",
            "Operational controls are not configured; inference is disabled.",
        )

    raw = await request.body()
    if len(raw) > _config.max_body_bytes:
        _metrics.record_rejection("body_too_large")
        return _error_response(
            413, "BODY_TOO_LARGE",
            f"Request body exceeds {_config.max_body_bytes} bytes.",
        )

    if _service is None or not _service.is_ready:
        _metrics.record_unavailable()
        log_event("inference_unavailable", status="NOT_READY", http_status=503,
                  model_version="unknown", error_code="MODEL_NOT_LOADED")
        return _error_response(
            503, "MODEL_NOT_LOADED",
            "ML model artifacts are not loaded. The service is starting up or misconfigured.",
        )

    model_version = _service.model_version
    if _admission is None:
        _admission = asyncio.Semaphore(_config.max_concurrency)
    try:
        await asyncio.wait_for(
            _admission.acquire(), timeout=_config.admission_wait_ms / 1000
        )
    except TimeoutError:
        _metrics.record_rejection("admission")
        log_event("admission_rejected", status="REJECTED", http_status=429,
                  model_version=model_version, error_code="ADMISSION_FULL")
        return _error_response(
            429, "ADMISSION_FULL", "Inference capacity is temporarily full.",
            model_version=model_version,
        )

    t0 = time.perf_counter()
    try:
        loop = asyncio.get_running_loop()
        result, details = await asyncio.wait_for(
            loop.run_in_executor(None, _service.predict_with_details, transaction),
            timeout=_config.inference_timeout_ms / 1000,
        )
        _set_detail_headers(response, details)
        latency_ms = (time.perf_counter() - t0) * 1000
        _metrics.record_success(
            risk_band=result.risk_level,
            latency_ms=latency_ms,
            risk_score=result.risk_score,
            variant=details.get("variant", "unknown"),
            features_complete=True,
        )
        log_event(
            "inference_completed", status="OK", http_status=200,
            duration_ms=latency_ms, model_version=model_version,
            variant=details.get("variant", "unknown"),
            risk_band=result.risk_level,
            is_cold_start=result.is_cold_start,
            policy_version=details.get("policy_version"),
        )
        return result
    except TimeoutError:
        latency_ms = (time.perf_counter() - t0) * 1000
        _metrics.record_timeout(latency_ms)
        log_event("inference_timeout", level="WARNING", status="TIMEOUT",
                  http_status=504, duration_ms=latency_ms, model_version=model_version,
                  error_code="INFERENCE_TIMEOUT")
        return _error_response(
            504, "INFERENCE_TIMEOUT",
            "Inference exceeded the configured time budget.",
            model_version=model_version,
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000
        _metrics.record_error(latency_ms)
        log_event("inference_error", level="ERROR", status="ERROR", http_status=500,
                  duration_ms=latency_ms, model_version=model_version,
                  error_code=type(exc).__name__)
        return _error_response(
            500, "INFERENCE_ERROR", "Inference failed.",
            model_version=model_version,
        )
    finally:
        _admission.release()


def _run_batch(payload: BatchAnalyzeRequest, scorer: BatchS08Scorer) -> tuple[int, dict[str, Any]]:
    from src.inference.batch_feature_context import BatchFeatureContext

    ctx = BatchFeatureContext()
    transactions = list(payload.transactions)
    n = len(transactions)
    # Orden interno estable por (timestamp, input_index).
    ordered = sorted(enumerate(transactions), key=lambda item: (item[1].timestamp, item[0]))
    results: list[Optional[BatchResultItem]] = [None] * n
    sequence_index = {input_index: seq for seq, (input_index, _) in enumerate(ordered)}

    try:
        for seq, (input_index, tx) in enumerate(ordered):
            try:
                scored = scorer.score(tx, ctx)
                results[input_index] = BatchResultItem(
                    input_index=input_index,
                    sequence_index=seq,
                    transaction_id=tx.transaction_id,
                    status="SCORED",
                    fraud_probability=scored["fraud_probability"],
                    anomaly_score=scored["anomaly_score"],
                    behavioral_deviation=scored["behavioral_deviation"],
                    is_cold_start=scored["is_cold_start"],
                    meta_score=scored["meta_score"],
                    risk_score=scored["risk_score"],
                    risk_level=scored["risk_level"],
                    anomaly_alert=scored["anomaly_alert"],
                )
            except Exception as exc:
                results[input_index] = BatchResultItem(
                    input_index=input_index,
                    sequence_index=seq,
                    transaction_id=tx.transaction_id,
                    status="ERROR",
                    error=type(exc).__name__,
                    message="Inference failed for this item.",
                )
                # Marcar no puntuados y abortar.
                for j in range(n):
                    if results[j] is None:
                        results[j] = BatchResultItem(
                            input_index=j,
                            sequence_index=sequence_index[j],
                            transaction_id=transactions[j].transaction_id,
                            status="NOT_SCORED",
                        )
                response = {
                    "batch_id": str(__import__("uuid").uuid4()),
                    "status": "FAILED",
                    "model_variant": "s08@e18",
                    "artifact_version": scorer.manifest.get("artifact_version", "s08_e18_lab/0.1.0"),
                    "policy_version": "3.1.1",
                    "history_scope": "batch_ephemeral",
                    "processed_count": sum(1 for r in results if r and r.status == "SCORED"),
                    "results": [r.model_dump() for r in results if r is not None],
                    "meta_score_role": "informational_only",
                }
                return 500, response
    except Exception as exc:
        raise

    # batch_id generated by caller? generate here
    import uuid as _uuid
    response = {
        "batch_id": str(_uuid.uuid4()),
        "status": "COMPLETED",
        "model_variant": "s08@e18",
        "artifact_version": scorer.manifest.get("artifact_version", "s08_e18_lab/0.1.0"),
        "policy_version": "3.1.1",
        "history_scope": "batch_ephemeral",
        "processed_count": n,
        "results": [r.model_dump() for r in results if r is not None],
        "meta_score_role": "informational_only",
    }
    return 200, response


@app.post(
    "/predict/batch-sequential",
    responses={
        401: {"model": ErrorOutput, "description": "Token de servicio ausente o invalido."},
        413: {"model": ErrorOutput, "description": "Cuerpo demasiado grande."},
        422: {"model": ErrorOutput, "description": "Input invalido."},
        429: {"model": ErrorOutput, "description": "Admision saturada."},
        500: {"model": ErrorOutput, "description": "Error interno de inferencia."},
        503: {"model": ErrorOutput, "description": "Modelo no cargado."},
        504: {"model": ErrorOutput, "description": "Timeout de inferencia."},
    },
    summary="Analizar un lote de transacciones en secuencia",
)
async def predict_batch_sequential(request: Request, payload: BatchAnalyzeRequest, response: Response):
    global _admission
    if _config is None or _config_error is not None:
        _metrics.record_unavailable()
        return _error_response(503, "OPERATIONAL_CONFIG_INVALID",
                               "Operational controls are not configured; inference is disabled.")
    raw = await request.body()
    if len(raw) > _config.max_body_bytes:
        _metrics.record_rejection("body_too_large")
        return _error_response(413, "BODY_TOO_LARGE",
                               f"Request body exceeds {_config.max_body_bytes} bytes.")

    if _batch_scorer is None or not _batch_scorer.ready:
        _metrics.record_unavailable()
        return _error_response(503, "MODEL_NOT_LOADED",
                               "ML batch scorer is not loaded.",
                               model_version="s08_e18_lab/0.1.0")

    if _admission is None:
        _admission = asyncio.Semaphore(_config.max_concurrency)
    try:
        await asyncio.wait_for(_admission.acquire(), timeout=_config.admission_wait_ms / 1000)
    except TimeoutError:
        _metrics.record_rejection("admission")
        return _error_response(429, "ADMISSION_FULL", "Inference capacity is temporarily full.",
                               model_version="s08_e18_lab/0.1.0")

    t0 = time.perf_counter()
    try:
        loop = asyncio.get_running_loop()
        status_code, body = await asyncio.wait_for(
            loop.run_in_executor(None, _run_batch, payload, _batch_scorer),
            timeout=_config.inference_timeout_ms / 1000,
        )
        latency_ms = (time.perf_counter() - t0) * 1000
        if status_code == 200:
            _metrics.record_success(risk_band="LOW", latency_ms=latency_ms, variant="s08@e18",
                                    features_complete=True)
        else:
            _metrics.record_error(latency_ms)
        return JSONResponse(status_code=status_code, content=body)
    except TimeoutError:
        latency_ms = (time.perf_counter() - t0) * 1000
        _metrics.record_timeout(latency_ms)
        return _error_response(504, "INFERENCE_TIMEOUT", "Inference exceeded the configured time budget.",
                               model_version="s08_e18_lab/0.1.0")
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000
        _metrics.record_error(latency_ms)
        return _error_response(500, "INFERENCE_ERROR", "Inference failed.",
                               model_version="s08_e18_lab/0.1.0")
    finally:
        _admission.release()


def _artifact_view() -> dict[str, Any]:
    if _service is None:
        return {
            "status": "not_loaded",
            "manifest_sha256": None,
            "files": {},
            "load_error": _load_error or _config_error,
        }
    state = dict(_service.artifact_state)
    state["load_error"] = _load_error
    return state


@app.get("/health", summary="Health check con estado de artefactos y controles")
async def health():
    ready = _service is not None and _service.is_ready and _config is not None
    return {
        "status": "healthy" if ready else "degraded",
        "model_loaded": ready,
        "model_variant": _service.active_variant if _service else "unknown",
        "model_version": _service.model_version if _service else "unknown",
        "feature_contract": _service.feature_contract if _service else {},
        "artifacts": _artifact_view(),
        "controls": _config.public_dict() if _config else None,
        "kill_switch": {
            "available": _service is not None,
            "target_variant": "current",
            "endpoint": "POST /admin/kill-switch",
        },
        "config_error": _config_error,
        "load_error": _load_error,
        "service_version": SERVICE_VERSION,
    }


@app.get("/ready", summary="Readiness con estado de artefactos y versión")
async def ready():
    if _service is not None and _service.is_ready and _config is not None:
        artifacts = _artifact_view()
        checks = {
            "artifacts_available": artifacts.get("status") in {"verified", "loaded_unverified"},
            "auth_configured": _config.token_configured or _config.auth_mode == "none",
            "timeout_guard_enabled": _config.inference_timeout_ms > 0,
            "admission_enabled": _config.max_concurrency > 0,
        }
        return {
            "status": "ready",
            "model_version": _service.model_version,
            "model_variant": _service.active_variant,
            "artifact_version": artifacts.get("artifact_version"),
            "artifact_status": artifacts.get("status"),
            "feature_contract_version": (
                _service.feature_contract.get("artifact_version")
            ),
            "policy_version": _service.policy_info.get("thresholds_version"),
            "calibrator_enabled": _service.feature_contract.get("calibrator_enabled"),
            "service_version": SERVICE_VERSION,
            "checks": checks,
        }
    return JSONResponse(
        status_code=503,
        content={
            "status": "not_ready",
            "detail": "Model or operational controls not ready for inference.",
            "config_error": _config_error,
            "load_error": _load_error,
            "artifacts": _artifact_view(),
        },
    )


@app.get("/model-info", summary="Información del modelo")
async def model_info():
    if _service is None:
        return {
            "model_version": "not_loaded",
            "status": "unavailable",
            "load_error": _load_error,
            "config_error": _config_error,
        }
    return {
        "model_version": _service.model_version,
        "status": "ready" if _service.is_ready else "not_ready",
        "model_variant": _service.active_variant,
        "feature_contract": _service.feature_contract,
        "policy": _service.policy_info,
        "calibrator_enabled": False,
        "artifacts": _artifact_view(),
        "service_version": SERVICE_VERSION,
        "load_error": _load_error,
    }


@app.get("/metrics", summary="Métricas en vivo del servicio")
async def metrics():
    snapshot = _metrics.snapshot()
    snapshot["controls"] = _config.public_dict() if _config else None
    return snapshot


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.inference.app:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info",
    )
