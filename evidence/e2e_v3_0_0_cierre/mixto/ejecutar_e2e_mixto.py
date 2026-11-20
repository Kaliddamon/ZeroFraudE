"""Corrida E2E mixta de cierre: recepcion -> ML -> persistencia -> tablero -> alerta.

Amplia la corrida de 12 transacciones fraudulentas con 12 transacciones
etiquetadas como no fraudulentas en el dataset sintetico versionado. Las
credenciales se leen del entorno y NO se escriben en ningun artefacto.

Criterio de seleccion determinista: primeras N filas de cada clase en
`synthetic_transactions.csv` (`is_fraud` == 1 y == 0). Se conserva el
`transaction_id` original solo como traza de origen; la API recibe los mismos
campos que en la corrida anterior y el timestamp se fija al instante observado
de esta corrida para que el tablero (ventana por defecto de 24 h) las incluya.

Uso:
  $env:ZF_ADMIN_EMAIL=...; $env:ZF_ADMIN_PASSWORD=...; python ejecutar_e2e_mixto.py
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
BACKEND = "http://localhost:8085"
ML = "http://localhost:8100"
DATA = ROOT / "fraud_detection_ml" / "data" / "raw" / "synthetic_transactions.csv"
N_POR_CLASE = 12
# ZF_EVIDENCIA_PREFIJO permite una segunda corrida sin sobrescribir la primera.
# ZF_TIMESTAMP_FIJO permite sensibilizar la franja horaria (is_night = hora>=22 o <=5).
PREFIJO = os.environ.get("ZF_EVIDENCIA_PREFIJO", "mix_")
TO_TABLERO = os.environ.get("ZF_DASHBOARD_TO")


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


def _resumen_clase(respuestas, clase: str) -> dict:
    sel = [r for r in respuestas if r["clase_dataset"] == clase]
    analisis = [r["cuerpo"].get("analysis", {}) for r in sel if isinstance(r["cuerpo"], dict)]
    scores = [
        float(a["fraudProbability"])
        for a in analisis
        if isinstance(a, dict) and a.get("fraudProbability") is not None
    ]
    return {
        "clase_dataset": clase,
        "enviadas": len(sel),
        "estados_http": dict(Counter(r["estado_http"] for r in sel)),
        "analizadas": sum(
            1 for r in sel if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("status") == "ANALYZED"
        ),
        "distribucion_riesgo": dict(Counter(str(a.get("riskLevel")) for a in analisis if isinstance(a, dict))),
        "alertas_generadas": sum(
            1 for r in sel if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("alertGenerated") is True
        ),
        "score_min": min(scores) if scores else None,
        "score_max": max(scores) if scores else None,
        "versiones_modelo": dict(Counter(str(a.get("modelVersion")) for a in analisis if isinstance(a, dict))),
    }


def main() -> None:
    resumen: dict = {
        "protocolo": "E2E cierre ZeroFraudE (carga mixta fraud/no-fraud)",
        "inicio_utc": ahora(),
        "artefactos_ml": "3.0.0",
        "origen_datos": str(DATA.relative_to(ROOT)),
        "criterio_seleccion": "primeras 12 filas de is_fraud==1 y primeras 12 de is_fraud==0, en orden del CSV",
        "timestamp_impuesto_por_entorno": bool(os.environ.get("ZF_TIMESTAMP_FIJO")),
        "etapas": {},
    }

    # 0) salud de servicios
    salud = {
        "backend_actuator": llamar("GET", f"{BACKEND}/actuator/health"),
        "ml_health": llamar("GET", f"{ML}/health"),
        "frontend": llamar("GET", "http://localhost:5173/"),
    }
    resumen["etapas"]["0_salud"] = {
        k: v["estado_http"] for k, v in salud.items()
    }
    guardar(f"{PREFIJO}01_salud.json", salud)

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
            {k: v for k, v in login["cuerpo"].items() if k not in {"token", "password"}}
            if isinstance(login["cuerpo"], dict)
            else login["cuerpo"]
        ),
    }
    guardar(f"{PREFIJO}02_login.json", login_sanitizado)
    if login["estado_http"] != 200 or not isinstance(login["cuerpo"], dict):
        resumen["fin_utc"] = ahora()
        resumen["resultado"] = "detenido: autenticacion no exitosa"
        guardar(f"{PREFIJO}09_resumen.json", resumen)
        return
    token = login["cuerpo"].get("token", "")
    if not token:
        resumen["fin_utc"] = ahora()
        resumen["resultado"] = "detenido: respuesta sin token"
        guardar(f"{PREFIJO}09_resumen.json", resumen)
        return

    # 2) carga mixta etiquetada
    marco = os.environ.get("ZF_TIMESTAMP_FIJO") or datetime.now(timezone.utc).replace(
        microsecond=0
    ).isoformat()
    df = pd.read_csv(DATA)
    fraude = df[df["is_fraud"] == 1].head(N_POR_CLASE)
    legitimo = df[df["is_fraud"] == 0].head(N_POR_CLASE)
    solicitudes = []
    for clase, filas in (("fraude", fraude), ("no_fraude", legitimo)):
        for r in filas.itertuples():
            solicitudes.append(
                {
                    "clase_dataset": clase,
                    "id_fuente": str(r.transaction_id),
                    "etiqueta_fuente": int(r.is_fraud),
                    "cuerpo": {
                        "externalUserId": str(r.user_id),
                        "amount": float(r.amount),
                        "timestamp": marco,
                        "country": str(r.country),
                        "deviceId": str(r.device_id),
                        "merchantId": str(r.merchant_id),
                        "currency": "USD",
                    },
                }
            )
    guardar(
        f"{PREFIJO}03_solicitudes.json",
        {
            "descripcion": "Carga mixta: 12 filas fraudulentas y 12 no fraudulentas del dataset sintetico; timestamp fijado al instante de la corrida",
            "timestamp_usado": marco,
            "criterio": resumen["criterio_seleccion"],
            "solicitudes": solicitudes,
        },
    )

    respuestas = []
    for i, sol in enumerate(solicitudes):
        r = llamar(
            "POST",
            f"{BACKEND}/api/v1/transactions",
            sol["cuerpo"],
            token=token,
        )
        r["idempotency_key"] = str(uuid.uuid4())
        r["indice"] = i
        r["clase_dataset"] = sol["clase_dataset"]
        r["id_fuente"] = sol["id_fuente"]
        r["etiqueta_fuente"] = sol["etiqueta_fuente"]
        respuestas.append(r)
    guardar(f"{PREFIJO}04_respuestas.json", respuestas)
    resumen["etapas"]["2_recepcion_inferencia"] = {
        "por_clase": [
            _resumen_clase(respuestas, c) for c in ("fraude", "no_fraude")
        ]
    }

    ids = [
        r["cuerpo"].get("transactionId")
        for r in respuestas
        if isinstance(r["cuerpo"], dict) and r["cuerpo"].get("transactionId")
    ]
    grabados = []
    for r in respuestas:
        tid = r["cuerpo"].get("transactionId") if isinstance(r["cuerpo"], dict) else None
        if not tid:
            continue
        g = llamar("GET", f"{BACKEND}/api/v1/transactions/{tid}", token=token)
        grabados.append(
            {"transactionId": tid, "clase_dataset": r["clase_dataset"], **g}
        )
    guardar(f"{PREFIJO}05_persistencia.json", grabados)
    resumen["etapas"]["3_persistencia"] = {
        "por_clase": [
            {
                "clase_dataset": c,
                "consultadas": sum(1 for g in grabados if g["clase_dataset"] == c),
                "estados": [
                    g["estado_http"] for g in grabados if g["clase_dataset"] == c
                ],
            }
            for c in ("fraude", "no_fraude")
        ],
        "ids": ids,
    }

    # 4) alertas declaradas por el modelo
    por_clase_alertas = _resumen_clase(respuestas, "fraude"), _resumen_clase(respuestas, "no_fraude")
    alertas = llamar("GET", f"{BACKEND}/api/v1/alerts", token=token)
    guardar(
        f"{PREFIJO}06_alertas.json",
        {
            "por_clase": [
                {
                    "clase_dataset": c["clase_dataset"],
                    "alertas_generadas": c["alertas_generadas"],
                    "enviadas": c["enviadas"],
                }
                for c in por_clase_alertas
            ],
            "consulta_alertas": alertas,
        },
    )
    resumen["etapas"]["4_alertas"] = {
        "por_clase": [
            {
                "clase_dataset": c["clase_dataset"],
                "generadas_por_modelo": c["alertas_generadas"],
            }
            for c in por_clase_alertas
        ],
        "estado_http_consulta": alertas["estado_http"],
    }

    # 5) tablero (misma ventana de 24 h por defecto)
    params = urllib.parse.urlencode(
        {
            "from": datetime.fromisoformat(marco).isoformat().replace("+00:00", "Z"),
            "to": TO_TABLERO
            or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )
    tablero = llamar("GET", f"{BACKEND}/api/v1/statistics/dashboard?{params}", token=token)
    guardar(f"{PREFIJO}07_tablero.json", tablero)
    resumen["etapas"]["5_tablero"] = {
        "estado_http": tablero["estado_http"],
        "ventana_to_impuesta": bool(TO_TABLERO),
        "periodo": (
            tablero["cuerpo"].get("period") if isinstance(tablero["cuerpo"], dict) else None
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
    guardar(f"{PREFIJO}08_ml_metricas.json", metricas_ml)

    resumen["fin_utc"] = ahora()
    clases = resumen["etapas"]["2_recepcion_inferencia"]["por_clase"]
    persist = resumen["etapas"]["3_persistencia"]["por_clase"]
    resumen["resultado"] = (
        "cadena completa verificada"
        if (
            all(c["analizadas"] == c["enviadas"] for c in clases)
            and all(
                p["estados"] and all(e == 200 for e in p["estados"])
                for p in persist
            )
            and tablero["estado_http"] == 200
        )
        else "cadena incompleta: revisar etapas"
    )
    guardar(f"{PREFIJO}09_resumen.json", resumen)
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
