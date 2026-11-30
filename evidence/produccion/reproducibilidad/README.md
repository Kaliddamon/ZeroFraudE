# Evidencia de reproducibilidad — `s08@e18`

**ID:** `REPRO-S08-E18-LIMPIO-2026-11-29`.
**Objetivo:** acreditar que la ruta integrada se reconstruye desde un clon limpio usando solo archivos versionados y dependencias declaradas, sin cambiar el candidato.

## Comando de reproducción

Desde la raíz del repositorio:

```powershell
py -3.14 fraud_detection_ml/scripts/verificar_instalacion_limpia.py
```

El verificador clona `HEAD`, crea un entorno virtual aislado, instala
`fraud_detection_ml/requirements.s08-e18.lock.txt`, valida hashes, arranca con
`MODEL_VARIANT=s08@e18`, envía tres solicitudes sintéticas y repite la comprobación
tras reiniciar. Cada ejecución escribe `02_<marca>.log` y `03_<marca>.json` con una
marca UTC; ningún archivo existente se sobrescribe.

## Archivos de esta carpeta

| Archivo | Contenido |
|---|---|
| `01_linea_base_HEAD_sin_versionar.txt` | Clon de `43a10b7e…`: falta selección de variante, cargador y paquete de laboratorio. |
| `manifiesto_servicio_s08_e18.json` | Contrato versionado: 80 hashes de código, configuraciones, lockfile y artefactos; identidad del candidato y política servida. |
| `02_instalacion_limpia_20261130T012019Z.log` / `03_…json` | Fallo: `manifest.json` renormalizado a LF dejaba el hash `0448e5fe…` frente al congelado `27512071…`. |
| `02_instalacion_limpia_20261130T012555Z.log` / `03_…json` | Fallo: comprobación marcaba `experiments/lab_runs/` como prohibido pese a contener dos archivos versionados ajenos al candidato. |
| `02_instalacion_limpia_20261130T012705Z.log` / `03_…json` | Fallo: falso positivo de ruta Windows en el escape `\n` de una cadena de Python. |
| `02_instalacion_limpia_20261130T012835Z.log` / `03_…json` | **PASS**, 52/52 comprobaciones. Comandos, respuestas HTTP y salidas completas. |
| `servicio_arranque_20261130T012835Z.log`, `servicio_reinicio_20261130T012835Z.log` | Salida de `uvicorn` en el arranque y tras el reinicio. |

## Resultado de la ejecución válida

- HEAD verificado: `0e1c44d007eb71d55affe229f3eefa9dd7d6670b`.
- Python `3.14.3`; 24 dependencias con pin exacto; sin cachés ni copias locales.
- 15/15 hashes de artefactos y 80/80 hashes del manifiesto de serving.
- `/health` `healthy`, `/ready` y `/model-info` 200; `model_variant=s08@e18`,
  `model_version=s08_e18_lab/0.1.0`, contrato 19 features / 4 entradas del meta,
  Platt `false`, bandas v3.1.1 sin cambio, `artifacts.status=verified`.
- Tres solicitudes sintéticas por ciclo, con la misma señal y cabeceras antes y
  después del reinicio. `meta_score` permanece solo en cabecera.
- Sin datos reales, etiquetas, recalibración ni carga sostenida.

Las correcciones fueron de empaquetado y documentación: versionar el código de
integración y los controles operativos, fijar dependencias, conservar los bytes
exactos de los artefactos y añadir el manifiesto de serving. No se modificaron
datos, modelo, umbrales, pesos, calibrador ni política. El estado operativo global
sigue siendo `SIN DECISIÓN OPERATIVA`; véase `../estado_produccion.md` §13.
