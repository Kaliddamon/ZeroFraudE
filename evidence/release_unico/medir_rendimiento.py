"""Medicion de rendimiento del MISMO release que la traza integral.

Diseno declarado (no se modifica entre la traza y esta corrida):
  - base limpia por nivel: se descarta el volumen y se reinicia la pila;
  - calentamiento: 20 solicitudes NO medidas por nivel;
  - medicion: 3 replicas de 80 solicitudes = 240 solicitudes por nivel;
  - concurrencias: 1, 5 y 10;
  - cuantiles: interpolacion lineal entre ordenes estadisticos (R tipo 7,
    equivalente a numpy.percentile por defecto);
  - throughput = solicitudes completadas / tiempo de pared del nivel.

Uso:
  $env:DB_PASSWORD=...; $env:JWT_SECRET=...; $env:DEV_ADMIN_EMAIL=...;
  $env:DEV_ADMIN_PASSWORD=...; $env:ZF_ADMIN_EMAIL=...; $env:ZF_ADMIN_PASSWORD=...;
  python medir_rendimiento.py
Las credenciales nunca se escriben en los artefactos.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
BACKEND = os.environ.get("ZF_BACKEND", "http://localhost:8086")
DATA = ROOT / "fraud_detection_ml" / "data" / "raw" / "synthetic_transactions.csv"

NIVELES = [1, 5, 10]
CALENTAMIENTO = 20
REPLICAS = 3
SOLICITUDES_POR_REPLICA = 80
REPETICIONES_POR_NIVEL = REPLICAS * SOLICITUDES_POR_REPLICA  # 240


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guardar(nombre: str, objeto) -> None:
    (OUT / nombre).write_text(json.dumps(objeto, ensure_ascii=False, indent=2), encoding="utf-8")


def cuantil(valores: list[float], q: float) -> float:
    """Cuantil con interpolacion lineal (R tipo 7). q en [0,1]."""
    ordenados = sorted(valores)
    if not ordenados:
        return float("nan")
    if len(ordenados) == 1:
        return round(ordenados[0], 3)
    pos = (len(ordenados) - 1) * q
    bajo = math.floor(pos)
    alto = math.ceil(pos)
    if bajo == alto:
        valor = ordenados[bajo]
    else:
        valor = ordenados[bajo] + (ordenados[alto] - ordenados[bajo]) * (pos - bajo)
    return round(valor, 3)


def login() -> str:
    cuerpo = json.dumps({
        "email": os.environ["ZF_ADMIN_EMAIL"],
        "password": os.environ["ZF_ADMIN_PASSWORD"],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{BACKEND}/api/v1/auth/login", data=cuerpo,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf8"))["token"]


def enviar(token: str, cuerpo: dict, clave: str) -> dict:
    datos = json.dumps(cuerpo).encode("utf-8")
    req = urllib.request.Request(
        f"{BACKEND}/api/v1/transactions", data=datos,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": clave,
        },
        method="POST",
    )
    t0 = time.perf_counter()
    estado = 0
    detalle = ""
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            estado = resp.status
            resp.read()
    except urllib.error.HTTPError as exc:
        estado = exc.code
        detalle = exc.read().decode("utf8", errors="replace")[:200]
    except Exception as exc:  # no fabricar respuesta: conservar el error
        detalle = f"{type(exc).__name__}: {exc}"[:200]
    return {
        "latencia_ms": round((time.perf_counter() - t0) * 1000, 3),
        "estado_http": estado,
        "detalle_error": detalle,
    }


def base_limpia() -> str:
    compose = ["docker", "compose", "-p", "zfrelease", "-f",
               str(OUT / "docker-compose.yml")]
    subprocess.run([*compose, "down", "-v"], capture_output=True, text=True)
    r = subprocess.run([*compose, "up", "-d"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"No se pudo levantar la pila: {r.stderr[:500]}")
    # Esperar a que el backend este healthy antes de medir.
    for _ in range(90):
        try:
            with urllib.request.urlopen(f"{BACKEND}/actuator/health", timeout=3) as resp:
                if resp.status == 200:
                    return ahora()
        except Exception:
            time.sleep(1)
    raise SystemExit("El backend no alcanzo estado healthy tras reiniciar la base")


def main() -> None:
    df = pd.read_csv(DATA)
    filas = [r for r in df[df["is_fraud"] == 1].head(300).itertuples()]
    marco = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def payload(indice: int) -> dict:
        r = filas[indice % len(filas)]
        return {
            "externalUserId": f"ZFPERF-{uuid.uuid4().hex[:12].upper()}",
            "amount": float(r.amount),
            "timestamp": marco,
            "country": str(r.country),
            "deviceId": str(r.device_id),
            "merchantId": str(r.merchant_id),
            "currency": "USD",
        }

    metodo = {
        "inicio_utc": ahora(),
        "release": "release_unico",
        "commit_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                      capture_output=True, text=True).stdout.strip(),
        "sha256_script": sha256(Path(__file__)),
        "sha256_dataset": sha256(DATA),
        "sha256_compose": sha256(OUT / "docker-compose.yml"),
        "misma_huella_que_traza": (
            "sin cambios de codigo ni de imagenes entre ejecutar_traza.py y este script"
        ),
        "base": "volumen PostgreSQL descartado y recreado antes de cada nivel",
        "calentamiento": {
            "solicitudes_por_nivel": CALENTAMIENTO,
            "incluidas_en_medicion": False,
            "proposito": "descartar coste de JIT, pool de conexiones y primera inferencia",
        },
        "diseno": {
            "concurrencias": NIVELES,
            "replicas": REPLICAS,
            "solicitudes_por_replica": SOLICITUDES_POR_REPLICA,
            "repeticiones_declaradas_por_nivel": REPETICIONES_POR_NIVEL,
            "criterio": "repeticiones declaradas == solicitudes medidas por nivel",
        },
        "carga": {
            "origen": str(DATA.relative_to(ROOT)),
            "tipo": "filas fraudulentas del dataset sintetico, con externalUserId unico por solicitud",
            "timestamp": marco,
            "operacion": "POST /api/v1/transactions (recepcion + inferencia ML + persistencia + alerta)",
            "estado_acumulado": "cada nivel parte de una base limpia; dentro del nivel se acumula estado",
        },
        "cuantiles": "interpolacion lineal entre ordenes estadisticos (R tipo 7 / numpy.percentile)",
        "throughput": "solicitudes con respuesta (exitosas o no) / segundos de pared del nivel",
        "interpretacion": (
            "n=240 por nivel permite describir la distribucion observada; no constituye "
            "un estimador de capacidad de produccion ni garantiza estabilidad de p95 "
            "bajo cargas sostenidas o datos reales"
        ),
        "credenciales": "inyectadas por entorno; no registradas",
    }
    guardar("rendimiento_00_metodo.json", metodo)

    resultados = []
    crudos = {}
    for concurrencia in NIVELES:
        reinicio = base_limpia()
        token = login()

        for i in range(CALENTAMIENTO):
            enviar(token, payload(i), f"ZFWARM-{concurrencia}-{i}-{uuid.uuid4().hex[:6]}")

        mediciones = []
        inicio = time.perf_counter()
        contador = 0
        for replica in range(REPLICAS):
            lote = [payload(contador + i) for i in range(SOLICITUDES_POR_REPLICA)]
            contador += SOLICITUDES_POR_REPLICA
            with ThreadPoolExecutor(max_workers=concurrencia) as pool:
                futuros = [
                    pool.submit(enviar, token, cuerpo, f"ZFMED-{concurrencia}-{replica}-{i}-{uuid.uuid4().hex[:6]}")
                    for i, cuerpo in enumerate(lote)
                ]
                for f in as_completed(futuros):
                    mediciones.append(f.result())
        segundos = time.perf_counter() - inicio

        enviadas = contador
        completadas = len(mediciones)
        exitosas = [m for m in mediciones if 200 <= m["estado_http"] < 300]
        fallidas = [m for m in mediciones if not (200 <= m["estado_http"] < 300)]
        latencias = [m["latencia_ms"] for m in mediciones]
        nivel = {
            "concurrencia": concurrencia,
            "replicas": REPLICAS,
            "solicitudes_por_replica": SOLICITUDES_POR_REPLICA,
            "repeticiones_declaradas": REPETICIONES_POR_NIVEL,
            "solicitudes_enviadas": enviadas,
            "solicitudes_completadas": completadas,
            "coinciden_declaradas_y_ejecutadas": enviadas == REPETICIONES_POR_NIVEL == completadas,
            "solicitudes_exitosas": len(exitosas),
            "errores": len(fallidas),
            "tasa_error": round(len(fallidas) / completadas, 6) if completadas else None,
            "segundos_pared": round(segundos, 3),
            "throughput_solicitudes_por_segundo": round(completadas / segundos, 3) if segundos else None,
            "p50_ms": cuantil(latencias, 0.50),
            "p95_ms": cuantil(latencias, 0.95),
            "min_ms": round(min(latencias), 3) if latencias else None,
            "max_ms": round(max(latencias), 3) if latencias else None,
            "base_limpia_utc": reinicio,
            "fin_nivel_utc": ahora(),
        }
        resultados.append(nivel)
        crudos[str(concurrencia)] = mediciones
        print(json.dumps(nivel, ensure_ascii=False))

    guardar("rendimiento_01_resultados.json", {
        "metodo": "rendimiento_00_metodo.json",
        "niveles": resultados,
        "fin_utc": ahora(),
    })
    guardar("rendimiento_02_crudos.json", crudos)


if __name__ == "__main__":
    main()
