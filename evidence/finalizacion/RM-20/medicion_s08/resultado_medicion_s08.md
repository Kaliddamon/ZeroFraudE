# C-042 / RM-20 — Medición técnica de latencia de `s08@e18`

**Fecha:** 29 de noviembre de 2026.
**Estado:** **CERRADO para la medición técnica en la ruta aislada de laboratorio**. No constituye promoción a producción ni evaluación de calidad predictiva.

## Identidad medida

| Campo | Valor |
|---|---|
| Candidato | `s08@e18`, `s08_meta_logistic_oof__63aa74ef74ed` |
| Config hash | `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` |
| Base | `e18_conf_full_hygiene__96463c5d184b` |
| Artefacto | `s08_e18_lab/0.1.0` |
| Manifiesto | `manifest_s08.json`, SHA-256 `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` |
| Módulo de ruta | `lab_s08_runtime.py`, SHA-256 `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c` |
| Base / IF / meta | `a0de9bb0643cf6f2009226d10dc7949c78a43d54541257d0fa89d92155afbd47` / `7a8e147e1cb12b5cc6069857d16390c46142b85aa498d46d223a0d4823c7a56c` / `cc4ddf44fdfaf88492b2d018e4aab6cc86ff56227a8af5f29282451bb9565915` |
| Calibrador Platt | `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb`, cargado; medido en dos rutas, con y sin aplicación |
| Contrato | 19 features base en orden; 4 entradas del meta en orden |
| Política | `production_policy_active=false`; banda de referencia calculada, sin acción productiva |

`preflight_s08.json` registró `passed=true` y `benchmark_requests_sent=0` antes de iniciar la carga. `app.py` no registra esta ruta: el servidor usado es `servidor_s08_lab.py`, aislado del servicio productivo.

## Método

Ruta medida: `POST /predict` → `lab_s08_runtime.predict` → preparación de features → modelo base → Isolation Forest → meta-modelo → Platt opcional → política de referencia → serialización → HTTP.

- 20 solicitudes de calentamiento por nivel, excluidas de las métricas.
- 240 solicitudes medidas por nivel en concurrencias 1, 5 y 10.
- Dos configuraciones separadas, sin cambiar parámetros entre ellas: `calibracion_desactivada` y `calibracion_activada`.
- Un proceso de servidor por configuración; sin cambios de código ni artefactos dentro de cada corrida.
- Cliente `httpx`, timeout de lectura de 60 s; cuantiles con interpolación lineal de NumPy.
- Throughput: 240 solicitudes emitidas y finalizadas en el nivel, incluidos los timeouts, dividido por los segundos de pared del nivel.
- Sin etiquetas en los fixtures y sin juicio de aceptabilidad: no hay SLO aprobado.

La ejecución válida no necesitó reintentos. Los fallos anteriores por URL relativa se conservan en `incidencias_s08.json` y `*_FALLIDO_URL.json`; no produjeron solicitudes HTTP de benchmark.

## Resultados HTTP

Los percentiles y el máximo se calculan sobre las respuestas `200`. Los timeouts se excluyen de esos cuantiles, pero se cuentan en `errores`/`timeouts` y en el denominador temporal del throughput.

| Configuración | Conc. | n resp. | p50 (ms) | p95 (ms) | máx. (ms) | Throughput (sol/s) | Errores | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Platt desactivado | 1 | 240 | 4.802,527 | 5.369,648 | 6.831,854 | 0,206 | 0 | 0 |
| Platt desactivado | 5 | 240 | 22.830,650 | 26.337,084 | 30.020,396 | 0,221 | 0 | 0 |
| Platt desactivado | 10 | 238 | 45.574,394 | 54.033,807 | 59.976,859 | 0,230 | 2 | 2 |
| Platt activado | 1 | 240 | 4.696,507 | 5.332,928 | 5.616,714 | 0,213 | 0 | 0 |
| Platt activado | 5 | 240 | 24.605,177 | 31.209,642 | 35.493,491 | 0,198 | 0 | 0 |
| Platt activado | 10 | 228 | 44.682,702 | 56.828,972 | 60.083,424 | 0,218 | 12 | 12 |

Los 14 timeouts son `ReadTimeout` del cliente a ~60 s; 2 en `calibracion_desactivada`/concurrencia 10 y 12 en `calibracion_activada`/concurrencia 10. No hubo otros errores HTTP. Como el cliente corta en 60 s, el máximo observado no caracteriza la cola por encima de ese límite.

## Desglose observado (p50, ms)

| Componente | Desactivado c=1 | Desactivado c=5 | Desactivado c=10 | Activado c=1 | Activado c=5 | Activado c=10 |
|---|---:|---:|---:|---:|---:|---:|
| Preparación de features | 2.371,706 | 10.238,950 | 17.154,588 | 2.326,326 | 11.287,450 | 17.225,051 |
| Señales auxiliares | 2.353,523 | 9.939,857 | 16.392,118 | 2.290,812 | 11.058,036 | 16.005,561 |
| Modelo base | 3,520 | 1.982,375 | 9.237,041 | 3,431 | 1.882,181 | 8.666,612 |
| Isolation Forest | 24,367 | 139,993 | 158,439 | 23,640 | 139,371 | 182,391 |
| Meta-modelo | 0,935 | 0,901 | 0,894 | 0,888 | 0,941 | 0,871 |
| Calibración Platt | 0,000 | 0,000 | 0,000 | 0,314 | 0,308 | 0,280 |
| Política (residual) | 5,496 | 4,496 | 4,373 | 5,180 | 4,736 | 4,379 |
| Serialización | 0,058 | 0,056 | 0,056 | 0,059 | 0,059 | 0,057 |
| Total en servidor | 4.794,604 | 22.530,618 | 44.824,071 | 4.688,837 | 24.252,387 | 43.877,030 |

`señales auxiliares` es parte de la preparación de features, no un componente adicional sumable. `política` se mide como residual de `predict()` y, en la ruta con Platt, incluye además el cómputo de banda posterior a la calibración. El desglose completo con p95 y máximo está en `resultados_s08.json`.

## Alcance

Esta medición describe la distribución observada en este entorno y en esta ruta aislada. No estima capacidad de producción, no valida la política productiva y no incorpora métricas de precisión, PR-AUC ni calidad predictiva. Sin SLO aprobado no se emite juicio de aceptabilidad.

## Evidencia

- `metodo_s08.json`, `manifest_s08.json`, `manifest_s08.sha256`.
- `preflight_s08.json`, `preflight_s08.py`.
- `resultados_s08.json`, `crudos_s08.json`, `resumir_medicion_s08.py`.
- `servidor_s08_lab.py`, `medir_latencia_s08.py`, logs `servidor_*_20261129T193352Z.log` y `smoke_server.log`.
- `incidencias_s08.json`, artefactos `*_FALLIDO_URL.json` y logs fallidos anteriores.
