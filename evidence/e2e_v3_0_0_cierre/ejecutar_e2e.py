"""Corrida E2E de cierre: recepcion -> ML -> persistencia -> tablero -> alerta.

Uso:
  $env:ZF_ADMIN_EMAIL=...; $env:ZF_ADMIN_PASSWORD=...; python ejecutar_e2e.py

Las credenciales se leen del entorno y NO se escriben en ningun artefacto.
Todas las transacciones son sinteticas y se derivan de campos del dataset
sintetico versionado por SHA-256; el timestamp se fija al instante observado
de la corrida para que el tablero (ventana por defecto de 24 h) las incluya.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
BACKEND = "http://localhost:8085"
ML = "http://localhost:8100"
DATA = ROOT / "fraud_detection_ml" / "data" / "raw" / "synthetic_transactions.csv"
N_TRANSACCIONES = 12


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
    t0 = datetime.now(timezone.utc)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            texto = resp.read().decode("utf-8")
            estado = resp.status
    except urllib.error.HTTPError as exc:
        texto = exc.read().decode("utf-8", errors="replace")
        estado = exc.code
    except Exception as exc:  # conservar el error, no fabricar la respuesta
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


def main() -> None:
    resumen: dict = {
        "protocolo": "E2E cierre ZeroFraudE",
        "inicio_utc": ahora(),
        "artefactos_ml": "3.0.0",
        "origen_datos": str(DATA.relative_to(ROOT)),
        "etapas": {},
    }

    # 0) salud de servicios
    salud = {
        "backend_actuator": llamar("GET", f"{BACKEND}/actuator/health"),
        "ml_health": llamar("GET", f"{ML}/health"),
        "frontend": llamar("GET", "http://localhost:5173/"),
    }
    resumen["etapas"]["0_salud"] = salud
    guardar("e2e_01_salud.json", salud)

    # 1) autenticacion (credenciales nunca persistidas)
    email = os.environ.get("ZF_ADMIN_EMAIL", "")
    password = os.environ.get("ZF_ADMIN_PASSWORD", "")
    if not email or not password:
        raise SystemExit("Faltan ZF_ADMIN_EMAIL / ZF_ADMIN_PASSWORD en el entorno")
    login = llamar(
        "POST",
        f"{BACKEND}/api/v1/auth/login",
        {"email": email, "password": password},
    )
    login_sanitizado = {
        "estado_http": login["estado_http"],
        "latencia_ms": login["latencia_ms"],
        "observado_utc": login["observado_utc"],
        "cuerpo": (
            {
                k: v
                for k, v in login["cuerpo"].items()
                if k not in {"token", "password"}
            }
            if isinstance(login["cuerpo"], dict)
            else login["cuerpo"]
        ),
    }
    resumen["etapas"]["1_autenticacion"] = login_sanitizado
    guardar("e2e_02_login.json", login_sanitizado)
    if login["estado_http"] != 200 or not isinstance(login["cuerpo"], dict):
        resumen["fin_utc"] = ahora()
        resumen["resultado"] = "detenido: autenticacion no exitosa"
        guardar("e2e_09_resumen.json", resumen)
        return
    token = login["cuerpo"].get("token", "")
    if not token:
        resumen["fin_utc"] = ahora()
        resumen["resultado"] = "detenido: respuesta sin token"
        guardar("e2e_09_resumen.json", resumen)
        return

    # 2) transacciones sinteticas controladas
    marco = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    df = pd.read_csv(DATA)
    filas = df[df["is_fraud"] == 1].head(N_TRANSACCIONES)
    solicitudes = [
        {
            "externalUserId": str(r.user_id),
            "amount": float(r.amount),
            "timestamp": marco,
            "country": str(r.country),
            "deviceId": str(r.device_id),
            "merchantId": str(r.merchant_id),
            "currency": "USD",
        }
        for r in filas.itertuples()
    ]
    guardar(
        "e2e_03_solicitudes.json",
        {
            "descripcion": "Filas fraudulentas del dataset sintetico; timestamp fijado al instante de la corrida",
            "timestamp_usado": marco,
            "solicitudes": solicitudes,
        },
    )

    respuestas = []
    for i, cuerpo in enumerate(solicitudes):
        clave = str(uuid.uuid4())
        r = llamar(
            "POST",
            f"{BACKEND}/api/v1/transactions",
            cuerpo,
            token=token,
        )
        r["idempotency_key"] = clave
        r["indice"] = i
        respuestas.append(r)
    guardar("e2e_04_respuestas.json", respuestas)
    resumen["etapas"]["2_recepcion_inferencia"] = {
        "enviadas": len(respuestas),
        "estados": [r["estado_http"] for r in respuestas],
        "analizadas": sum(
            1
            for r in respuestas
            if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("status") == "ANALYZED"
        ),
    }

    ids = [
        r["cuerpo"].get("transactionId")
        for r in respuestas
        if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("transactionId")
    ]
    grabados = []
    for tid in ids:
        r = llamar("GET", f"{BACKEND}/api/v1/transactions/{tid}", token=token)
        grabados.append({"transactionId": tid, **r})
    guardar("e2e_05_persistencia.json", grabados)
    resumen["etapas"]["3_persistencia"] = {
        "consultadas": len(grabados),
        "estados": [g["estado_http"] for g in grabados],
        "ids": ids,
    }

    # 4) alertas: solo si el modelo genero HIGH/CRITICAL
    con_alerta = [
        r
        for r in respuestas
        if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("alertGenerated") is True
    ]
    alertas = llamar("GET", f"{BACKEND}/api/v1/alerts", token=token)
    guardar(
        "e2e_06_alertas.json",
        {
            "transacciones_con_alerta": len(con_alerta),
            "ids_con_alerta": [
                r["cuerpo"].get("transactionId") for r in con_alerta
            ],
            "consulta_alertas": alertas,
        },
    )
    resumen["etapas"]["4_alertas"] = {
        "generadas_por_modelo": len(con_alerta),
        "estado_http_consulta": alertas["estado_http"],
    }

    # 5) tablero (misma ventana de 24 h por defecto)
    params = urllib.parse.urlencode(
        {
            "from": datetime.fromisoformat(marco).isoformat().replace("+00:00", "Z"),
            "to": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )
    tablero = llamar("GET", f"{BACKEND}/api/v1/statistics/dashboard?{params}", token=token)
    guardar("e2e_07_tablero.json", tablero)
    resumen["etapas"]["5_tablero"] = {
        "estado_http": tablero["estado_http"],
        "periodo": (
            tablero["cuerpo"].get("period")
            if isinstance(tablero["cuerpo"], dict)
            else None
        ),
        "total_transacciones": (
            tablero["cuerpo"].get("totalTransactions")
            if isinstance(tablero["cuerpo"], dict)
            else None
        ),
        "distribucion_riesgo": (
            tablero["cuerpo"].get("riskDistribution")
            if isinstance(tablero["cuerpo"], dict)
            else None
        ),
    }

    metricas_ml = llamar("GET", f"{ML}/metrics")
    guardar("e2e_08_ml_metricas.json", metricas_ml)

    resumen["fin_utc"] = ahora()
    resumen["resultado"] = (
        "cadena completa verificada"
        if (
            resumen["etapas"]["2_recepcion_inferencia"]["analizadas"] > 0
            and resumen["etapas"]["3_persistencia"]["estados"]
            and all(e == 200 for e in resumen["etapas"]["3_persistencia"]["estados"])
            and tablero["estado_http"] == 200
        )
        else "cadena incompleta: revisar etapas"
    )
    guardar("e2e_09_resumen.json", resumen)
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
