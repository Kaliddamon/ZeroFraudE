"""Controles operativos v1 para el servicio de inferencia.

Este modulo no modifica la politica de riesgo: no lee umbrales, no activa el
calibrador y no decide bandas. Solo provee configuracion fail-closed, logs
estructurados sin datos de la transaccion y metricas operativas.

Los valores iniciales estan propuestos y congelados en
``evidence/produccion/controles/criterios_v1.md``. No son SLO aprobado.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

SERVICE_VERSION = "1.2.0-controles-v1"
REQUEST_ID_HEADER = "X-Request-ID"
TOKEN_HEADER = "X-ML-Service-Token"
PUBLIC_PATHS = frozenset({"/health", "/ready"})
SCORE_BINS = (
    "0.0-0.1", "0.1-0.2", "0.2-0.3", "0.3-0.4", "0.4-0.5",
    "0.5-0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", "0.9-1.0",
)
RISK_BANDS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

_LOG = logging.getLogger("fraud.ml.ops")
_REQUEST_ID: ContextVar[str] = ContextVar("zf_request_id", default="unknown")

# Solo estas claves pueden llegar a un log estructurado. No se incluyen
# transaction_id, user_id, amount, device_id, merchant_id ni country.
_ALLOWED_LOG_FIELDS = frozenset({
    "variant", "artifact_status", "feature_contract_version", "policy_version",
    "calibrator_enabled", "risk_band", "is_cold_start", "is_replay",
    "error_code", "http_status", "path", "method", "missing_fields_count",
    "feature_coverage_status", "reason", "manifest_sha256",
})


def bind_request_id(value: str) -> None:
    """Asocia el request ID al contexto de la tarea actual."""
    _REQUEST_ID.set(value or "unknown")


def current_request_id() -> str:
    return _REQUEST_ID.get()


def log_event(
    event: str,
    *,
    level: str = "INFO",
    status: str | None = None,
    http_status: int | None = None,
    duration_ms: float | None = None,
    model_version: str | None = None,
    **fields: Any,
) -> None:
    """Emite un unico evento JSON por linea, sin valores de la peticion."""
    payload: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        "request_id": current_request_id(),
        "service_version": SERVICE_VERSION,
    }
    if status is not None:
        payload["status"] = status
    if http_status is not None:
        payload["http_status"] = http_status
    if duration_ms is not None:
        payload["duration_ms"] = round(float(duration_ms), 3)
    if model_version is not None:
        payload["model_version"] = str(model_version)
    for key, value in fields.items():
        if key in _ALLOWED_LOG_FIELDS and value is not None:
            payload[key] = value
    _LOG.log(getattr(logging, level.upper(), logging.INFO),
             json.dumps(payload, sort_keys=True, ensure_ascii=False))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class OperationalConfig:
    """Valores iniciales; fail-closed cuando faltan insumos de seguridad."""

    auth_mode: str
    token_configured: bool
    service_token: str | None
    allowed_origins: tuple[str, ...]
    max_body_bytes: int
    inference_timeout_ms: int
    max_concurrency: int
    admission_wait_ms: int
    log_retention_days_proposed: int

    @classmethod
    def from_env(cls, environ: Any = None) -> "OperationalConfig":
        env = environ if environ is not None else os.environ

        def positive_int(name: str, default: int) -> int:
            raw = env.get(name, str(default))
            try:
                value = int(raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{name} debe ser entero; recibido {raw!r}") from exc
            if value <= 0:
                raise ValueError(f"{name} debe ser > 0; recibido {value}")
            return value

        auth_mode = env.get("ML_AUTH_MODE", "token").strip().lower()
        if auth_mode not in {"token", "none"}:
            raise ValueError("ML_AUTH_MODE debe ser 'token' o 'none'")
        token = env.get("ML_SERVICE_TOKEN") or None
        if auth_mode == "token":
            if token is None:
                raise ValueError("ML_SERVICE_TOKEN es obligatorio en modo token")
            if len(token) < 16:
                raise ValueError("ML_SERVICE_TOKEN debe tener al menos 16 caracteres")
        elif env.get("ZF_ALLOW_INSECURE_LOCAL") != "1":
            raise ValueError(
                "ML_AUTH_MODE=none solo es permitido con ZF_ALLOW_INSECURE_LOCAL=1"
            )

        origins = tuple(
            item.strip()
            for item in env.get("ML_ALLOWED_ORIGINS", "").split(",")
            if item.strip()
        )
        return cls(
            auth_mode=auth_mode,
            token_configured=token is not None,
            service_token=token,
            allowed_origins=origins,
            max_body_bytes=positive_int("ML_MAX_BODY_BYTES", 65_536),
            inference_timeout_ms=positive_int("ML_INFERENCE_TIMEOUT_MS", 10_000),
            max_concurrency=positive_int("ML_MAX_CONCURRENCY", 5),
            admission_wait_ms=positive_int("ML_ADMISSION_WAIT_MS", 2_000),
            log_retention_days_proposed=positive_int("ZF_LOG_RETENTION_DAYS", 7),
        )

    def public_dict(self) -> dict[str, Any]:
        """Exposicion segura en health; nunca incluye el secreto."""
        return {
            "auth_mode": self.auth_mode,
            "token_configured": self.token_configured,
            "allowed_origins": list(self.allowed_origins),
            "max_body_bytes": self.max_body_bytes,
            "inference_timeout_ms": self.inference_timeout_ms,
            "max_concurrency": self.max_concurrency,
            "admission_wait_ms": self.admission_wait_ms,
            "log_retention_days_proposed": self.log_retention_days_proposed,
        }

    def token_is_valid(self, presented: str | None) -> bool:
        if self.auth_mode == "none":
            return True
        if not presented or self.service_token is None:
            return False
        return hmac.compare_digest(presented, self.service_token)


class MetricsCollector:
    """Metricas de proceso, thread-safe y sin datos personales.

    Identidad: total = successful + errors_inference + errors_unavailable + timeouts.
    Los rechazos (auth, tamano, admision, validacion) se contabilizan aparte y
    no entran en ``total`` para no mezclar peticiones admitidas con rechazos.
    """

    _LATENCY_WINDOW = 1_000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = datetime.now(timezone.utc)
        self._total = 0
        self._successful = 0
        self._errors = 0
        self._unavailable = 0
        self._timeouts = 0
        self._rejected: dict[str, int] = {
            "auth": 0, "body_too_large": 0, "admission": 0, "validation": 0,
        }
        self._missing_fields: dict[str, int] = {}
        self._complete_vectors = 0
        self._incomplete_vectors = 0
        self._risk_bands = {band: 0 for band in RISK_BANDS}
        self._score_histogram = {bucket: 0 for bucket in SCORE_BINS}
        self._score_observations = 0
        self._variant_counts: dict[str, int] = {}
        self._latencies: list[float] = []

    def record_success(
        self,
        risk_band: str,
        latency_ms: float,
        risk_score: float | None = None,
        variant: str = "unknown",
        features_complete: bool = True,
    ) -> None:
        with self._lock:
            self._total += 1
            self._successful += 1
            self._risk_bands[risk_band] = self._risk_bands.get(risk_band, 0) + 1
            self._variant_counts[variant] = self._variant_counts.get(variant, 0) + 1
            if features_complete:
                self._complete_vectors += 1
            else:
                self._incomplete_vectors += 1
            if risk_score is not None:
                index = max(0, min(9, int(float(risk_score) * 10)))
                self._score_histogram[SCORE_BINS[index]] += 1
                self._score_observations += 1
            self._latencies.append(float(latency_ms))
            if len(self._latencies) > self._LATENCY_WINDOW:
                self._latencies = self._latencies[-self._LATENCY_WINDOW:]

    def record_error(self, latency_ms: float) -> None:
        with self._lock:
            self._total += 1
            self._errors += 1
            self._latencies.append(float(latency_ms))
            if len(self._latencies) > self._LATENCY_WINDOW:
                self._latencies = self._latencies[-self._LATENCY_WINDOW:]

    def record_unavailable(self) -> None:
        with self._lock:
            self._total += 1
            self._unavailable += 1

    def record_timeout(self, latency_ms: float) -> None:
        with self._lock:
            self._total += 1
            self._timeouts += 1
            self._latencies.append(float(latency_ms))
            if len(self._latencies) > self._LATENCY_WINDOW:
                self._latencies = self._latencies[-self._LATENCY_WINDOW:]

    def record_rejection(self, kind: str, missing_fields: Iterable[str] = ()) -> None:
        with self._lock:
            if kind in self._rejected:
                self._rejected[kind] += 1
            for field in missing_fields:
                self._missing_fields[field] = self._missing_fields.get(field, 0) + 1

    @staticmethod
    def _percentiles(values: list[float]) -> dict[str, Any]:
        if not values:
            return {
                "p50_ms": None, "p95_ms": None, "min_ms": None, "max_ms": None,
                "mean_ms": None, "sample_size": 0, "window_max": MetricsCollector._LATENCY_WINDOW,
            }
        ordered = sorted(values)
        n = len(ordered)
        return {
            "p50_ms": round(ordered[max(0, int(n * 0.50) - 1)], 3),
            "p95_ms": round(ordered[max(0, int(n * 0.95) - 1)], 3),
            "min_ms": round(ordered[0], 3),
            "max_ms": round(ordered[-1], 3),
            "mean_ms": round(sum(ordered) / n, 3),
            "sample_size": n,
            "window_max": MetricsCollector._LATENCY_WINDOW,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = self._total
            successful = self._successful
            bands = dict(self._risk_bands)
            histogram = dict(self._score_histogram)
            rejected = dict(self._rejected)
            missing = dict(self._missing_fields)
            complete = self._complete_vectors
            incomplete = self._incomplete_vectors
            score_obs = self._score_observations
            variants = dict(self._variant_counts)
            latencies = list(self._latencies)
            started_at = self._started_at.isoformat()
            elapsed = (datetime.now(timezone.utc) - self._started_at).total_seconds()
            errors = self._errors
            unavailable = self._unavailable
            timeouts = self._timeouts

        risk_distribution = {
            band: {
                "count": bands[band],
                "pct": round(bands[band] / successful * 100, 2) if successful else 0.0,
            }
            for band in RISK_BANDS
        }
        coverage_known = complete + incomplete
        return {
            "service": {
                "started_at": started_at,
                "uptime_seconds": round(elapsed, 1),
                "service_version": SERVICE_VERSION,
            },
            "requests": {
                "total": total,
                "successful": successful,
                "errors_inference": errors,
                "errors_unavailable": unavailable,
                "timeouts": timeouts,
                "success_rate_pct": round(successful / total * 100, 2) if total else None,
                "identity_ok": total == successful + errors + unavailable + timeouts,
            },
            "rejected_requests": rejected,
            "risk_level_distribution": risk_distribution,
            "latency": self._percentiles(latencies),
            "missing_features": {
                "by_field": missing,
                "validation_rejections": rejected["validation"],
            },
            "feature_coverage": {
                "complete_vectors": complete,
                "incomplete_vectors": incomplete,
                "ratio": round(complete / coverage_known, 6) if coverage_known else None,
                "status": "MEASURED" if coverage_known else "NO_CALCULABLE",
            },
            "score_distribution": {
                "observations": score_obs,
                "histogram_10_bins": histogram,
                "status": "MEASURED" if score_obs else "NO_CALCULABLE",
            },
            "variant_distribution": variants,
            "labels": {
                "label_fields_collected": [],
                "note": "El servicio ML no recibe etiquetas; ausencia o NO_DECISION nunca se imputa a negativo.",
            },
        }
