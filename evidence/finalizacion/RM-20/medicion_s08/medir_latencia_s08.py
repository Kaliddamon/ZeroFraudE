"""Medicion de latencia de la cascada s08@e18 en el runtime aislado.

Precondicion: preflight_s08.json con passed=true. Si no existe, no se envia
ninguna solicitud. 20 calentamiento por nivel (excluidos), 240 medidos por
nivel en concurrencia 1/5/10. Maximo un reintento, solo ante causa de
infraestructura documentada; se conserva el artefacto fallido.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent
ML = ROOT / "fraud_detection_ml"
ARTIFACTS = ML / "artifacts" / "s08_e18_lab_0.1.0"
FIXTURES = ROOT / "evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json"
PREFLIGHT = EVIDENCE / "preflight_s08.json"
SERVER = EVIDENCE / "servidor_s08_lab.py"
PYTHON = ML / "venv/Scripts/python.exe"

WARMUP = 20
PER_LEVEL = 240
CONCURRENCIES = (1, 5, 10)
CLIENT_TIMEOUT_S = 60.0
HEALTH_TIMEOUT_S = 90.0
CONFIGS = (
    {"name": "calibracion_desactivada", "enabled": False, "port": 8765},
    {"name": "calibracion_activada", "enabled": True, "port": 8766},
)


class InfrastructureError(RuntimeError):
    """Fallo de proceso/puerto/salud del servidor, no del modelo."""


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(values: list[float]) -> dict:
    x = np.asarray(values, dtype=float)
    if x.size == 0:
        return {"n": 0, "p50_ms": None, "p95_ms": None, "max_ms": None, "mean_ms": None}
    return {
        "n": int(x.size),
        "p50_ms": float(np.percentile(x, 50)),
        "p95_ms": float(np.percentile(x, 95)),
        "max_ms": float(x.max()),
        "mean_ms": float(x.mean()),
    }


async def _send(client: httpx.AsyncClient, base_url: str, tx: dict, idx: int, sem: asyncio.Semaphore) -> dict:
    async with sem:
        t0 = time.perf_counter()
        try:
            response = await client.post(f"{base_url}/predict", json=tx)
            latency = (time.perf_counter() - t0) * 1000.0
            body = {}
            try:
                body = response.json()
            except Exception:  # noqa: BLE001
                pass
            return {
                "i": idx,
                "latency_ms": latency,
                "status": response.status_code,
                "timeout": False,
                "error": None if response.status_code == 200 else f"HTTP {response.status_code}",
                "timings_ms": body.get("timings_ms"),
                "meta_score": body.get("meta_score"),
                "calibrator_enabled": body.get("calibrator_enabled"),
                "serialization_ms": float(response.headers.get("X-S08-Serialization-Ms", 0.0)),
                "server_total_ms": float(response.headers.get("X-S08-Server-Total-Ms", 0.0)),
            }
        except httpx.TimeoutException as exc:
            return {
                "i": idx,
                "latency_ms": (time.perf_counter() - t0) * 1000.0,
                "status": None,
                "timeout": True,
                "error": f"{type(exc).__name__}: {exc}",
                "timings_ms": None,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "i": idx,
                "latency_ms": (time.perf_counter() - t0) * 1000.0,
                "status": None,
                "timeout": False,
                "error": f"{type(exc).__name__}: {exc}",
                "timings_ms": None,
            }


async def _phase(client: httpx.AsyncClient, base_url: str, fixtures: list[dict], n: int, concurrency: int) -> tuple[list[dict], float]:
    sem = asyncio.Semaphore(concurrency)
    t0 = time.perf_counter()
    records = await asyncio.gather(*[
        _send(client, base_url, fixtures[i % len(fixtures)], i, sem) for i in range(n)
    ])
    wall = time.perf_counter() - t0
    return list(records), wall


async def _all_phases(base_url: str, fixtures: list[dict]) -> tuple[dict, dict]:
    """Un solo event loop y un solo cliente para todas las concurrencias."""
    raw_by_level: dict[str, list[dict]] = {}
    summary_by_level: dict[str, dict] = {}
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(CLIENT_TIMEOUT_S, connect=5.0),
        limits=httpx.Limits(max_connections=max(CONCURRENCIES) * 2,
                            max_keepalive_connections=max(CONCURRENCIES)),
    ) as client:
        for concurrency in CONCURRENCIES:
            warm_records, _ = await _phase(client, base_url, fixtures, WARMUP, concurrency)
            records, wall = await _phase(client, base_url, fixtures, PER_LEVEL, concurrency)
            ok = [r for r in records if r["status"] == 200 and r["error"] is None]
            timed = [r for r in ok if r["timeout"] is False]
            level = {
                "concurrency": concurrency,
                "warmup_requests": len(warm_records),
                "warmup_included_in_metrics": False,
                "measured_requests": len(records),
                "wall_seconds": wall,
                "throughput_rps": len(records) / wall,
                "errors": sum(1 for r in records if r["error"] is not None),
                "timeouts": sum(1 for r in records if r["timeout"]),
                "http_latency": stats([r["latency_ms"] for r in ok]),
            }
            for component in (
                "feature_preparation_ms", "base_model_ms", "if_model_ms",
                "auxiliary_signals_ms", "meta_model_ms", "policy_ms",
                "calibration_ms", "total_predict_ms", "serialization_ms",
                "server_total_ms",
            ):
                if component in ("serialization_ms", "server_total_ms"):
                    values = [float(r[component]) for r in ok if r.get(component) is not None]
                else:
                    values = [
                        float((r["timings_ms"] or {})[component])
                        for r in timed if (r["timings_ms"] or {}).get(component) is not None
                    ]
                level[component] = stats(values)
            summary_by_level[str(concurrency)] = level
            raw_by_level[str(concurrency)] = records
    return summary_by_level, raw_by_level


def _start_server(config: dict, log_path: Path) -> subprocess.Popen:
    env = os.environ.copy()
    env.update({
        "S08_ARTIFACTS_DIR": str(ARTIFACTS),
        "S08_CALIBRATION_ENABLED": "1" if config["enabled"] else "0",
        "S08_PORT": str(config["port"]),
        "PYTHONUNBUFFERED": "1",
    })
    handle = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [str(PYTHON), str(SERVER)], env=env, stdout=handle, stderr=subprocess.STDOUT, cwd=str(ROOT)
    )
    return proc


def _wait_health(client: httpx.Client, base_url: str, deadline_s: float = HEALTH_TIMEOUT_S) -> dict:
    started = time.perf_counter()
    last = None
    while time.perf_counter() - started < deadline_s:
        try:
            r = client.get(f"{base_url}/health")
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.5)
    raise InfrastructureError(f"health no disponible tras {deadline_s}s: {last}")


def run_config(config: dict, attempt: int, manifest: dict, run_tag: str) -> dict:
    tag = f"{config['name']}_intento_{attempt}_{run_tag}"
    log_path = EVIDENCE / f"servidor_{tag}.log"
    proc = _start_server(config, log_path)
    base_url = f"http://127.0.0.1:{config['port']}"
    try:
        with httpx.Client(timeout=5.0) as probe:
            health = _wait_health(probe, base_url)
        expected = {
            "base_sha256": manifest["files"]["fraud_model.joblib"],
            "if_sha256": manifest["files"]["anomaly_model.joblib"],
            "meta_sha256": manifest["files"]["meta_model.joblib"],
            "calibrator_sha256": manifest["files"]["platt_s08_e18.joblib"],
        }
        bad_hash = {k: {"servidor": health.get(k), "manifiesto": v} for k, v in expected.items() if health.get(k) != v}
        if bad_hash:
            raise RuntimeError(f" hashes de ruta no coinciden con el manifiesto: {bad_hash}")
        if health.get("calibration_enabled") is not config["enabled"]:
            raise RuntimeError(" estado del calibrador no coincide con la configuracion solicitada")

        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        summary_by_level, raw_by_level = asyncio.run(_all_phases(base_url, fixtures))
        return {
            "config": {
                "name": config["name"],
                "calibration_enabled": config["enabled"],
                "port": config["port"],
                "attempt": attempt,
            },
            "health": health,
            "levels": summary_by_level,
            "raw": raw_by_level,
            "server_log": str(log_path.relative_to(ROOT)),
        }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


def main() -> int:
    if not PREFLIGHT.is_file():
        print(json.dumps({"error": "preflight ausente; cero solicitudes enviadas"}, ensure_ascii=False))
        return 3
    preflight = json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    if not preflight.get("passed"):
        print(json.dumps({"error": "preflight fallido; cero solicitudes enviadas"}, ensure_ascii=False))
        return 3

    manifest = json.loads((ARTIFACTS / "manifest.json").read_text(encoding="utf-8"))
    started = datetime.now(timezone.utc).isoformat()
    method = {
        "id": "C-042/RM-20 medicion_s08",
        "started_utc": started,
        "candidate": manifest["candidate"],
        "artifact_version": manifest["artifact_version"],
        "manifest_sha256": sha(ARTIFACTS / "manifest.json"),
        "runtime_module_sha256": sha(ML / "src/inference/lab_s08_runtime.py"),
        "server_script_sha256": sha(SERVER),
        "benchmark_script_sha256": sha(Path(__file__)),
        "fixtures_sha256": sha(FIXTURES),
        "preflight_sha256": sha(PREFLIGHT),
        "git_head": preflight["git_head"],
        "code_and_images": {
            "nota": "runtime local de laboratorio; sin imagen Docker. Se fijan versiones del interprete y dependencias como huella de entorno.",
            "versions": preflight["environment"],
            "platform": preflight["platform"],
        },
        "diseno": {
            "calentamiento_por_nivel": WARMUP,
            "calentamiento_incluido": False,
            "solicitudes_por_nivel": PER_LEVEL,
            "concurrencias": list(CONCURRENCIES),
            "cuantiles": "numpy.percentile, interpolacion lineal (R tipo 7)",
            "throughput": "respuestas recibidas (exitosas o no) / segundos de pared del nivel medido",
            "timeout_cliente_s": CLIENT_TIMEOUT_S,
            "una_configuracion_por_corrida": "un proceso de servidor por configuracion, sin cambios de codigo ni artefactos dentro de la corrida",
        },
        "ruta": "HTTP POST /predict -> lab_s08_runtime.predict -> features(19) -> base -> IF -> meta(4 entradas) -> [Platt opcional] -> politica(referencia inactiva) -> serializacion -> HTTP",
        "etiquetas": "ninguna; fixtures sin columnas de etiqueta",
        "slo": "no definido; no se emite juicio de aceptabilidad",
        "interpretacion": "n=240 por nivel describe la distribucion observada en este entorno; no estima capacidad de produccion ni estabilidad bajo carga sostenida",
    }
    (EVIDENCE / "metodo_s08.json").write_text(
        json.dumps(method, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    results = []
    retry_notes = []
    run_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for config in CONFIGS:
        cfg = dict(config)
        # Sin reintento automatico: cualquier reintento se ejecuta manualmente
        # despues de documentar y corregir una causa de infraestructura.
        try:
            results.append(run_config(cfg, 1, manifest, run_tag))
        except Exception as exc:  # noqa: BLE001
            failed = {
                "config": cfg,
                "attempt": 1,
                "error": f"{type(exc).__name__}: {exc}",
                "preserved": True,
                "run_tag": run_tag,
            }
            (EVIDENCE / f"fallo_{cfg['name']}_intento_1_{run_tag}.json").write_text(
                json.dumps(failed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            raise

    compact = [
        {
            "config": r["config"],
            "health": r["health"],
            "levels": r["levels"],
            "server_log": r["server_log"],
        }
        for r in results
    ]
    (EVIDENCE / "resultados_s08.json").write_text(
        json.dumps({"id": "C-042/RM-20 resultados_s08", "configs": compact, "reintentos": retry_notes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (EVIDENCE / "crudos_s08.json").write_text(
        json.dumps({"id": "C-042/RM-20 crudos_s08", "configs": [
            {"config": r["config"], "warmup_excluido": WARMUP, "raw": r["raw"]} for r in results
        ]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "configs": [r["config"]["name"] for r in results],
        "levels": [list(r["levels"].keys()) for r in results],
        "reintentos": retry_notes,
        "outputs": ["metodo_s08.json", "resultados_s08.json", "crudos_s08.json"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
