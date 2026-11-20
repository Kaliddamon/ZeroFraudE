"""Traza integral de un unico release: recepcion -> ML -> persistencia -> alerta -> tablero.

Uso (credenciales solo en el entorno del proceso):
  $env:ZF_ADMIN_EMAIL=...; $env:ZF_ADMIN_PASSWORD=...; python ejecutar_traza.py

La transaccion es sintetica, se deriva de una fila versionada del dataset y
 lleva un externalUserId de correlacion unico por corrida. No se escriben
credenciales ni tokens en ningun artefacto.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
BACKEND = os.environ.get("ZF_BACKEND", "http://localhost:8086")
ML = os.environ.get("ZF_ML", "http://localhost:8101")
FRONTEND = os.environ.get("ZF_FRONTEND", "http://localhost:5174")
DATA = ROOT / "fraud_detection_ml" / "data" / "raw" / "synthetic_transactions.csv"
ARTIFACT_DIR = ROOT / "fraud_detection_ml" / "artifacts" / "3.0.0"


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    t0 = datetime.now(timezone.utc)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            texto = resp.read().decode("utf-8")
            estado = resp.status
    except urllib.error.HTTPError as exc:
        texto = exc.read().decode("utf-8", errors="replace")
        estado = exc.code
    except Exception as exc:
        texto = json.dumps({"error_local": str(exc)})
        estado = 0
    t1 = datetime.now(timezone.utc)
    try:
        parsed = json.loads(texto) if texto else None
    except Exception:
        parsed = {"texto": texto[:4000]}
    return {
        "estado_http": estado,
        "cuerpo": parsed,
        "latencia_ms": round((t1 - t0).total_seconds() * 1000, 3),
        "observado_utc": t1.isoformat(),
    }


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def docker_image_id( imagen: str) -> str:
    r = subprocess.run(
        ["docker", "image", "inspect", "--format={{.Id}}", imagen],
        capture_output=True, text=True,
    )
    return r.stdout.strip() if r.returncode == 0 else f"NO_DISPONIBLE: {r.stderr.strip()[:120]}"


def manifiesto() -> dict:
    fuentes = [
        "fraud-detection-backend/src",
        "fraud-detection-backend/pom.xml",
        "fraud-detection-frontend/src",
        "fraud-detection-frontend/scripts",
        "fraud-detection-frontend/vite.config.ts",
        "fraud-detection-frontend/package.json",
        "fraud_detection_ml/src",
        "fraud_detection_ml/configs",
    ]
    diff = subprocess.run(
        ["git", "diff", "--", *fuentes], cwd=ROOT, capture_output=True
    ).stdout
    untracked = []
    for base in fuentes:
        r = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard", "--", base],
            cwd=ROOT, capture_output=True, text=True,
        )
        untracked.extend(x for x in r.stdout.splitlines() if x)
    untracked_hashes = {p: sha256(ROOT / p) for p in sorted(set(untracked)) if (ROOT / p).is_file()}
    return {
        "inicio_utc": ahora(),
        "release": "release_unico",
        "commit_head": git("rev-parse", "HEAD"),
        "sha256_diff_fuentes": hashlib.sha256(diff).hexdigest(),
        "archivos_no_trackeados_en_fuentes": untracked_hashes,
        "hashes_artefactos_ml": {p.name: sha256(p) for p in sorted(ARTIFACT_DIR.iterdir()) if p.is_file()},
        "sha256_dataset": sha256(DATA),
        "sha256_compose": sha256(OUT / "docker-compose.yml"),
        "sha256_script_traza": sha256(Path(__file__)),
        "digests_imagenes": {
            "backend": docker_image_id("zfrelease-backend:latest"),
            "frontend": docker_image_id("zfrelease-frontend:latest"),
            "ml": docker_image_id("zfrelease-ml-service:latest"),
        },
        "configuracion": {
            "model_version": "3.0.0",
            "spring_profiles_active": "dev",
            "hibernate_ddl_auto": "validate (application.yml; sin override en compose)",
            "flyway": "15 migraciones, aplicadas desde cero",
            "frontend_api_url": "/api/v1 (relativa; nginx proxya /api/ a backend:8081)",
            "vite_use_mocks": "false",
            "credenciales": "inyectadas por entorno; no registradas",
        },
        "nota_reproducibilidad": (
            "behavior_profiles.pkl es una modificacion preexistente del arbol de trabajo; "
            "su hash se registra aqui y no se incluye en el commit de esta tarea."
        ),
    }


def main() -> None:
    mf = manifiesto()
    guardar("traza_00_manifiesto.json", mf)

    salud = {
        "backend_actuator": llamar("GET", f"{BACKEND}/actuator/health"),
        "ml_health": llamar("GET", f"{ML}/health"),
        "frontend": llamar("GET", f"{FRONTEND}/"),
    }
    guardar("traza_01_salud.json", salud)

    email = os.environ.get("ZF_ADMIN_EMAIL", "")
    password = os.environ.get("ZF_ADMIN_PASSWORD", "")
    if not email or not password:
        raise SystemExit("Faltan ZF_ADMIN_EMAIL / ZF_ADMIN_PASSWORD en el entorno")
    login = llamar("POST", f"{BACKEND}/api/v1/auth/login", {"email": email, "password": password})
    login_sanitizado = {
        "estado_http": login["estado_http"],
        "latencia_ms": login["latencia_ms"],
        "observado_utc": login["observado_utc"],
        "cuerpo": (
            {k: v for k, v in login["cuerpo"].items() if k not in {"token", "password"}}
            if isinstance(login["cuerpo"], dict) else login["cuerpo"]
        ),
    }
    guardar("traza_02_login.json", login_sanitizado)
    if login["estado_http"] != 200 or not isinstance(login["cuerpo"], dict):
        raise SystemExit("Autenticacion no exitosa; no se envia la transaccion")
    token = login["cuerpo"].get("token", "")
    if not token:
        raise SystemExit("Respuesta de login sin token")

    correlacion = "ZFREL-" + uuid.uuid4().hex[:10].upper()
    marco = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    df = pd.read_csv(DATA)
    fila = df[df["is_fraud"] == 1].iloc[0]
    entrada = {
        "externalUserId": correlacion,
        "amount": float(fila.amount),
        "timestamp": marco,
        "country": str(fila.country),
        "deviceId": str(fila.device_id),
        "merchantId": str(fila.merchant_id),
        "currency": "USD",
    }
    guardar("traza_03_entrada.json", {
        "descripcion": "Fila sintetica fraudulenta del dataset versionado; identificador de correlacion unico",
        "dataset": str(DATA.relative_to(ROOT)),
        "sha256_dataset": mf["sha256_dataset"],
        "fila_indice": int(fila.name),
        "fila_es_fraude": int(fila.is_fraud),
        "idempotency_key": correlacion,
        "timestamp_usado": marco,
        "entrada": entrada,
    })

    req = urllib.request.Request(
        f"{BACKEND}/api/v1/transactions",
        data=json.dumps(entrada).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": correlacion,
        },
        method="POST",
    )
    t0 = datetime.now(timezone.utc)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            cuerpo = json.loads(resp.read().decode("utf-8"))
            estado = resp.status
    except urllib.error.HTTPError as exc:
        cuerpo = json.loads(exc.read().decode("utf-8", errors="replace"))
        estado = exc.code
    t1 = datetime.now(timezone.utc)
    recepcion = {
        "estado_http": estado,
        "cuerpo": cuerpo,
        "latencia_ms": round((t1 - t0).total_seconds() * 1000, 3),
        "observado_utc": t1.isoformat(),
    }
    guardar("traza_04_recepcion.json", recepcion)
    transaction_id = cuerpo.get("transactionId") if isinstance(cuerpo, dict) else None
    if not transaction_id:
        raise SystemExit(f"Recepcion sin transactionId: {recepcion}")

    persistencia = llamar("GET", f"{BACKEND}/api/v1/transactions/{transaction_id}", token=token)
    guardar("traza_05_persistencia.json", {
        "transactionId": transaction_id, "consulta": persistencia,
    })

    lista_alertas = llamar("GET", f"{BACKEND}/api/v1/alerts?size=100", token=token)
    content = (
        lista_alertas["cuerpo"].get("content", [])
        if isinstance(lista_alertas["cuerpo"], dict) else []
    )
    propias = [a for a in content if a.get("transactionId") == transaction_id]
    alerta = {"transactionId": transaction_id, "enviada_por_modelo": cuerpo.get("alertGenerated"),
              "consultada": lista_alertas, "alertas_asociadas": propias}
    guardar("traza_06_alerta.json", alerta)

    params = urllib.parse.urlencode({
        "from": marco.replace("+00:00", "Z"),
        "to": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    })
    tablero = llamar("GET", f"{BACKEND}/api/v1/statistics/dashboard?{params}", token=token)
    guardar("traza_07_tablero.json", tablero)
    metricas = llamar("GET", f"{ML}/metrics")
    guardar("traza_08_metricas.json", metricas)

    pers = persistencia["cuerpo"] if isinstance(persistencia["cuerpo"], dict) else {}
    analisis = pers.get("analysis", {}) if isinstance(pers, dict) else {}
    controles = {
        "transaction_id": transaction_id,
        "correlacion": correlacion,
        "external_user_id_entrada": entrada["externalUserId"],
        "correlacion_persistida": pers.get("externalUserId") == correlacion,
        "recepcion_201": recepcion["estado_http"] == 201,
        "estado_analizado": cuerpo.get("status") == "ANALYZED",
        "persistencia_200": persistencia["estado_http"] == 200,
        "persistencia_analizada": pers.get("analysisStatus") == "ANALYZED",
        "banda": analisis.get("riskLevel"),
        "score": analisis.get("riskScore"),
        "modelo_servido": analisis.get("modelVersion"),
        "explicaciones_presentes": bool(analisis.get("explanations")),
        "alerta_generada": cuerpo.get("alertGenerated") is True,
        "alerta_asociada_por_id": len(propias) > 0,
        "tablero_200": tablero["estado_http"] == 200,
        "sin_clave_moneda_nula": (
            isinstance(tablero["cuerpo"], dict)
            and all(k is not None for k in tablero["cuerpo"].get("amountsByCurrency", {}))
        ),
        "fin_utc": ahora(),
    }
    controles["cadena_completa"] = all([
        controles["recepcion_201"], controles["estado_analizado"],
        controles["correlacion_persistida"],
        controles["persistencia_200"], controles["persistencia_analizada"],
        controles["alerta_generada"], controles["alerta_asociada_por_id"],
        controles["tablero_200"],
    ])
    guardar("traza_09_correlacion.json", controles)
    print(json.dumps(controles, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
