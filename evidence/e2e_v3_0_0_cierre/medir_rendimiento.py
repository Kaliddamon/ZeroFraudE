"""Medicion de rendimiento de la version integrada y del endpoint ML aislado.

La corrida usa los mismos artefactos 3.0.0 y la misma carga sintetica que la
corrida E2E. Reporta por separado:
  - flujo integrado: POST /api/v1/transactions (backend -> ML -> PostgreSQL)
  - endpoint ML aislado: POST /predict
No se combinan resultados de releases distintos.

Uso:
  $env:ZF_ADMIN_EMAIL=...; $env:ZF_ADMIN_PASSWORD=...; python medir_rendimiento.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
BACKEND = "http://localhost:8085/api/v1"
ML = "http://localhost:8100"
NIVELES = [1, 5, 10]
REPS = 30
CALENTAMIENTO = 5


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def guardar(nombre: str, objeto) -> None:
    (OUT / nombre).write_text(
        json.dumps(objeto, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def llamar(metodo: str, url: str, cuerpo=None, token: str | None = None):
    datos = None
    cabeceras = {"Accept": "application/json"}
    if cuerpo is not None:
        datos = json.dumps(cuerpo).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=datos, headers=cabeceras, method=metodo)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            texto = resp.read().decode("utf-8")
            estado = resp.status
    except urllib.error.HTTPError as exc:
        exc.read()
        estado = exc.code
    except Exception as exc:
        estado = 0
        texto = str(exc)
    t1 = time.perf_counter()
    try:
        cuerpo_resp = json.loads(texto) if texto else None
    except Exception:
        cuerpo_resp = None
    return round((t1 - t0) * 1000, 3), estado, cuerpo_resp


def entorno() -> dict:
    pom = (ROOT / "fraud-detection-backend" / "pom.xml").read_text(encoding="utf-8")
    pkg = json.loads(
        (ROOT / "fraud-detection-frontend" / "package.json").read_text(encoding="utf-8")
    )
    yaml = (ROOT / "fraud_detection_ml" / "configs" / "pipeline.yaml").read_text(
        encoding="utf-8"
    )
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    artefactos = ROOT / "fraud_detection_ml" / "artifacts" / "3.0.0"
    digests = {}
    for p in sorted(artefactos.iterdir()):
        if p.is_file():
            digests[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {
        "observado_utc": ahora(),
        "release_modelo": re.search(r'model_version:\s*"([^"]+)"', yaml).group(1),
        "commit_repositorio": head,
        "backend_version": re.search(
            r"<artifactId>fraud-detection-backend</artifactId>\s*<version>([\d.]+)</version>",
            pom,
        ).group(1),
        "frontend_version": pkg.get("version"),
        "backend_puerto": 8085,
        "frontend_puerto": 5173,
        "ml_puerto": 8100,
        "configuracion": {
            "seed": re.search(r"seed:\s*(\d+)", yaml).group(1),
            "model_version": re.search(r'model_version:\s*"([^"]+)"', yaml).group(1),
            "velocity_windows_minutes": [5, 60, 1440],
            "cold_start_min_transactions": 5,
            "coste_fp_fn_declarado": [5, 150],
        },
        "digests_artefactos_3_0_0": digests,
        "entorno_ejecucion": "Docker Compose aislado: PostgreSQL 16 alpine, Python 3.11 slim, Eclipse Temurin 21, Nginx alpine",
        "calentamiento_peticiones": CALENTAMIENTO,
        "repeticiones_por_nivel": REPS,
        "concurrencia": NIVELES,
        "carga": "12 transacciones sinteticas derivadas del dataset con SHA-256 c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2; timestamp reobservado en la corrida E2E",
    }


def medir_grupo(funciona, args_por_peticion, nivel: int, etiqueta: str) -> dict:
    for cuerpo in args_por_peticion[:CALENTAMIENTO]:
        funciona(cuerpo)
    latencias: list[float] = []
    estados: list[int] = []
    inicio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=nivel) as ex:
        futuros = [ex.submit(funciona, c) for c in args_por_peticion]
        for f in as_completed(futuros):
            lat, est, _ = f.result()
            latencias.append(lat)
            estados.append(est)
    total = time.perf_counter() - inicio
    ok = sorted(lat for lat, est in zip(latencias, estados) if 200 <= est < 300)
    n = len(ok)
    def pct(q: float):
        if not ok:
            return None
        idx = max(0, min(n - 1, int(n * q) - 1))
        return ok[idx]
    return {
        "etiqueta": etiqueta,
        "concurrencia": nivel,
        "peticiones": len(args_por_peticion),
        "correctas": n,
        "errores": len(args_por_peticion) - n,
        "tasa_error_pct": round(100 * (len(args_por_peticion) - n) / len(args_por_peticion), 2),
        "estados_http": {str(e): estados.count(e) for e in sorted(set(estados))},
        "latencia_p50_ms": pct(0.50),
        "latencia_p95_ms": pct(0.95),
        "latencia_min_ms": ok[0] if ok else None,
        "latencia_max_ms": ok[-1] if ok else None,
        "tiempo_total_s": round(total, 3),
        "rendimiento_decisiones_por_s": round(n / total, 3) if total > 0 else None,
    }


def main() -> None:
    base = entorno()
    datos = json.loads((OUT / "e2e_03_solicitudes.json").read_text(encoding="utf-8"))
    solicitudes = datos["solicitudes"]
    email = os.environ.get("ZF_ADMIN_EMAIL", "")
    password = os.environ.get("ZF_ADMIN_PASSWORD", "")
    if not email or not password:
        raise SystemExit("Faltan ZF_ADMIN_EMAIL / ZF_ADMIN_PASSWORD en el entorno")
    _, est, login = llamar("POST", f"{BACKEND}/auth/login", {"email": email, "password": password})
    if est != 200 or not isinstance(login, dict) or not login.get("token"):
        raise SystemExit(f"Login fallido: estado {est}")
    token = login["token"]

    def integrada(cuerpo):
        c = dict(cuerpo)
        c["timestamp"] = datos["timestamp_usado"]
        return llamar("POST", f"{BACKEND}/transactions", c, token=token)

    def ml(cuerpo):
        c = {
            "transaction_id": str(uuid.uuid4()),
            "user_id": cuerpo["externalUserId"],
            "amount": cuerpo["amount"],
            "timestamp": cuerpo["timestamp"],
            "country": cuerpo["country"],
            "device_id": cuerpo["deviceId"],
            "merchant_id": cuerpo["merchantId"],
        }
        return llamar("POST", f"{ML}/predict", c)

    carga = [dict(c, timestamp=datos["timestamp_usado"]) for c in solicitudes]
    resultados = {
        "contexto": base,
        "inicio_utc": ahora(),
        "integrado": [],
        "ml_aislado": [],
    }
    for nivel in NIVELES:
        resultados["integrado"].append(
            medir_grupo(integrada, carga, nivel, "POST /api/v1/transactions")
        )
        resultados["ml_aislado"].append(
            medir_grupo(ml, carga, nivel, "POST /predict")
        )
    resultados["fin_utc"] = ahora()
    guardar("rendimiento_integrado_v3_0_0.json", resultados)
    print(json.dumps({k: v for k, v in resultados.items() if k != "contexto"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
