# Nota 22 — Registro de afirmaciones para el artículo (C-001…C-084)

**Fuente base:** `notas/02`–`notas/08` (auditorías #1–#6 y roadmap), más
`evidence/finalizacion/estado_cierre.md` y artefactos RM-01…RM-22-25 verificados
el 29-11-2026, con las
decisiones editoriales del autor del 2026-11-12 (`[AUTOR-DEC-B]` arquitectura
final `s08@e18`; `[AUTOR-DEC-A]` `is_cold_start` entra al vector). Ver
`notas/20_genealogia.md` y `notas/21_matriz_remediacion.md`.

**Reglas de uso del registro:**

1. **Ninguna cifra se atribuye a la "versión final"**: cada cifra se atribuye al
   artefacto y partición donde se midió (`e01`, `e18`, `s08@e18`, release
   3.0.0, etc.). Las afirmaciones de laboratorio se etiquetan "(laboratorio)"
   cuando su contexto es `val_select`/`val_confirm` del estudio.
2. Los estados son: **RESPALDADA** (verificada por auditoría o medición
   directa), **DISEÑO ADOPTADO** (decisión de arquitectura/política narrable
   sin cifra nueva), **PENDIENTE DE RE-MEDICIÓN** (requiere cifra nueva, se
   escribe con `[[FALTA: re-medir ...]]`) y **NO USAR** (refutada; se da la
   reformulación defendible).
3. Los IDs son estables desde la sesión de trabajo del 2026-11-12; las
   secciones agrupan por estado, de modo que los IDs nuevos (C-064 en adelante)
   aparecen al final aunque su estado sea distinto. C-038…C-045 conservan su ID
   y su alcance exacto de laboratorio/release/bloqueo.
4. En el `.tex` se cita como `% [C-xxx]` junto al ID de la nota de origen.

---

## 1. RESPALDADAS (C-001…C-025, C-064…C-067, C-072, C-074…C-084)

| ID | Texto sugerido para el artículo | Fuente (nota y §) | Estado |
|---|---|---|---|
| C-001 | "Frente al baseline, e18 reduce el coste de $4.560 a $3.195 y el FPR de 0,1279 a 0,0444 (−65,3 %), con precision 0,2706→0,5187." | Nota 02 R-05/R-06; nota 01 H-01 | RESPALDADA |
| C-002 | "La mejora de coste de e18 es robusta al esquema de remuestreo: filas [$250,$2.360], jackknife por usuario [$71,$2.659], bloques diarios [$30,$3.050]; positiva en 10/10 días ($775–$1.690)." | Nota 03 D-11/§5 | RESPALDADA |
| C-003 | "La mejora de PR-AUC (+0,0353; IC por filas [+0,0094,+0,0669]) es positiva en 10/10 días, pero deja de excluir el cero con jackknife por usuario ([−0,0096,+0,0802])." | Nota 03 D-11 | RESPALDADA (condicional) |
| C-004 | "Al menos una de las 34 arquitecturas mejora al baseline: IC del máximo [+0,0168,+0,0714] en PR-AUC y [$725,$2.777] en coste." | Nota 03 D-06 | RESPALDADA |
| C-005 | "Con control de multiplicidad (max-T) ninguna de las 33 comparaciones individuales conserva significación; sin corrección sobreviven 8/33 en PR-AUC y 7/33 en coste." | Nota 03 D-07 | RESPALDADA |
| C-006 | "Los tres candidatos finales son estadísticamente indistinguibles: 6/6 intervalos pareados incluyen el cero." | Nota 03 D-14; nota 05 §12.3 | RESPALDADA |
| C-007 | "e18 gana 7 fraudes y pierde 6 frente a e01, con 20 FP nuevos y 263 FP evitados; el efecto neto es +1 TP." | Nota 02 R-07; nota 05 §12.1 | RESPALDADA |
| C-008 | "s06@e18 tiene el PR-AUC máximo (0,8588); s08@e18 el coste mínimo ($2.975); e18 es el mejor supervisado de una sola etapa." | Nota 02 R-14/D-01 | RESPALDADA |
| C-009 | "El test permaneció sellado en 34/34 corridas, con 0 filas materializadas; las particiones se reconstruyen exactamente (51.058 filas, 2.808 fraudes; `val_confirm` 3.064/156)." | Nota 02 R-09/R-11; nota 03 D-01/D-02 | RESPALDADA |
| C-010 | "El bootstrap pareado se reproduce bit a bit (semilla 42) y es estable frente a 20 semillas." | Nota 02 R-04; nota 03 D-10 | RESPALDADA |
| C-011 | "e05 (sin reweighting) es peor que `sqrt`/`auto`: ΔPR-AUC −0,0204, Δcoste +$1.050." | Nota 01 H-02; nota 03 D-13 | RESPALDADA |
| C-012 | "La regresión logística es peor (ΔPR-AUC −0,1245; IC [−0,1691,−0,0792]), con la salvedad de que e07 se entrenó con 17,6 % más filas." | Nota 03 D-03/§5 | RESPALDADA (con salvedad) |
| C-013 | "La fusión por rangos ECDF destruye el score (ΔPR-AUC −0,1422/−0,1543)." | Nota 03 §5 | RESPALDADA |
| C-014 | "Las señales auxiliares aisladas son débiles: `anomaly_score` PR-AUC 0,5461/ROC 0,8465; `behavioral_deviation` 0,4274/0,7096." | Nota 02 R-15 | RESPALDADA |
| C-015 | "Los target encodings son estructuralmente inestables: el 100 % de las filas cambia de valor entre OOF y full-fit; el OOF barajado introduce información futura en el 81,2 %." | Nota 04 D-04/D-06 | RESPALDADA |
| C-016 | "Las features de velocity son constantes cero en la validación (10 de 15.318 filas no nulas), por el hueco de 15,77 días; con semántica online, `tx_count_5min` alcanza PR-AUC 0,4012." | Nota 04 D-09; nota 06 §B.2.5 | RESPALDADA |
| C-017 | "El perfil de comportamiento se persiste y recarga: 4.995 usuarios, el 100 % con historial reciente (media 7,16 tx)." | Nota 04 D-10 | RESPALDADA |
| C-018 | "El cold start concentra el 66,5 % del coste de e18 ($2.125 de $3.195), con PR-AUC 0,6420 frente a 0,9400 en warm y lift 0,856." | Nota 04 D-14; nota 05 A-18 | RESPALDADA |
| C-019 | "El reweighting cambia el ranking (18,05 % de pares discordantes), desplaza el umbral ×17 y empeora la calibración; e05 es el mejor calibrado (Brier 0,0189)." | Nota 04 D-16/D-17/D-18 | RESPALDADA |
| C-020 | "s08 no está calibrado (Brier 0,04294; pendiente 0,339); un Platt ajustado en `val_select` lo llevaría a 0,01704 sin alterar el ranking (diagnóstico, no aplicado)." | Nota 05 A-13/A-14 | RESPALDADA (diagnóstico) |
| C-021 | "s08 presenta un shift OOF↔servicio: KS D 0,7846; 84,9 % de las puntuaciones fuera del rango de entrenamiento." | Nota 05 A-11 | RESPALDADA |
| C-022 | "s06 evaluó pesos retirados (0,70/0,30 frente a 0,85/0,15 vigentes); su igualdad de coste con e18 es aritmética (+90 FP/+3 TP = 30 FP por fraude)." | Nota 05 A-01/A-02/A-07 | RESPALDADA |
| C-023 | "El estado vivo ocupa el 86,8 % del release; con cuatro escritores concurrentes, 231 de 240 lecturas fallaron." | Nota 06 AR-01/AR-02 | RESPALDADA |
| C-024 | "La latencia de decisión es de 121–173 ms de mediana (p95 178–252 ms); el 61,8 % del tiempo es `pandas.to_datetime` y la capacidad es de 5–8 decisiones/s." | Nota 06 AR-07/AR-08 | RESPALDADA |
| C-025 | "El historial de serving excluye el 6,79 % de las transacciones y borra el 78,57 % de las ráfagas, que son el 96,43 % del fraude." | Nota 06 AR-05 | RESPALDADA |
| C-074 | "Con artefactos 3.0.0 se verificó la cadena recepción→inferencia→persistencia→tablero→alerta sobre 12 transacciones sintéticas, con captura del tablero." | `evidence/e2e_v3_0_0_cierre/e2e_09_resumen.json`; `e2e_07_tablero.json`; `tablero_dashboard.png` | RESPALDADA (corrida aislada, copia temporal del backend) |
| C-075 | "Flujo integrado 3.0.0 a concurrencia 1: p50 80,2 ms, p95 88,8 ms, 12,20 dec/s, 0 % errores; a concurrencia 10 p50 545,0 ms, p95 637,8 ms, 15,79 dec/s; ML aislado: p50 45,5 ms, 20,36 dec/s." | `evidence/e2e_v3_0_0_cierre/rendimiento_integrado_v3_0_0.json` | RESPALDADA (12 transacciones, un nodo, no prueba de carga de producción). Cifras corregidas el 20-11-2026: la versión previa de esta fila no coincidía con el artefacto citado |
| C-076 | "Corrida mixta 3.0.0 con 12 filas fraudulentas y 12 no fraudulentas y timestamp fijado a la hora de la corrida (01:11 UTC): las 24 transacciones fueron CRITICAL y generaron 24 alertas; los rangos de score se solaparon (fraude 0,9565–0,9985; no fraude 0,9227–0,9949) y todas las explicaciones no fraudulentas incluyeron 'unusual nighttime hour'." | `evidence/e2e_v3_0_0_cierre/mixto/mix_09_resumen.json`; `mix_04_respuestas.json`; `mix_06_alertas.json` | RESPALDADA (corrida aislada; `is_night` = hora ≥22 o ≤5, `transaction_features.py`/`feature_pipeline.py`) |
| C-077 | "Con el mismo conjunto mixto y timestamp diurno impuesto (2026-11-19T14:00 UTC), las 12 filas no fraudulentas puntuaron LOW sin alertas (score 0,0004–0,0207); las 12 fraudulentas presentaron 5 LOW, 2 MEDIUM, 1 HIGH y 4 CRITICAL, con 5 alertas (score 0,0014–0,9633). Cadena recepción→persistencia→alerta verificada en las 24." | `evidence/e2e_v3_0_0_cierre/mixto/mixd_09_resumen.json`; `mixd_04_respuestas.json`; `mix_tablero_dashboard.png`; `mix_tablero_captura.json` | RESPALDADA (sensibilidad de una sola corrida; no estima tasa de falsos positivos) |
| C-078 | "Medición con carga mixta (12+12) y artefactos 3.0.0: integrado a concurrencia 1 p50 113,8 ms, p95 151,5 ms, 8,32 dec/s y 0 % errores; a concurrencia 10 p50 844,5 ms, p95 6.523,3 ms y 3,46 dec/s; ML aislado a concurrencia 1 p50 96,0 ms." | `evidence/e2e_v3_0_0_cierre/mixto/rendimiento_mixto_v3_0_0.json` | RESPALDADA (no comparable directamente con C-075: mismo entorno con estado acumulado; una sola repetición) |
| C-079 | "El release único se construyó desde el repositorio real (sin copias temporales ni mocks), con PostgreSQL limpio, 15 migraciones Flyway aplicadas desde cero y Hibernate `ddl-auto=validate` sin override; los digests de imágenes, hashes de artefactos y el hash del diff de fuentes quedan registrados." | `evidence/release_unico/traza_00_manifiesto.json`, `traza_01_salud.json`, logs de `zf_release_backend` (V15) | RESPALDADA (corrida de cierre 20-11-2026) |
| C-080 | "Traza de una transacción sintética (`e8947787-e9df-4930-92b2-ff92e85b64b7`, correlación `ZFREL-D12AEF69B9`): recepción 201 → ANALYZED → persistencia 200 → banda CRITICAL (score 0,8979, modelo 3.0.0, explicaciones presentes) → alerta OPEN vinculada por id → tablero 200 sin clave de moneda nula." | `evidence/release_unico/traza_03_entrada.json` … `traza_09_correlacion.json` | RESPALDADA (misma corrida que C-079) |
| C-081 | "La interfaz mostró la transacción de C-080 en la tabla y en el drawer de detalle con el mismo id, banda CRITICAL, versión v3.0.0, alerta OPEN, probabilidad de fraude y explicabilidad SHAP; sin skeleton y con 0 errores de consola." | `evidence/release_unico/verificar_ui.mjs`, `traza_ui_verificacion.json`, `traza_ui_lista.png`, `traza_ui_detalle.png` | RESPALDADA (captura centrada en la transacción; no contador agregado) |
| C-082 | "Rendimiento del mismo release, sin cambios de código: base limpia y 20 solicitudes de calentamiento no medidas por nivel; 240 solicitudes por nivel (3 réplicas de 80, declaradas=ejecutadas), cuantil con interpolación lineal R tipo 7, 0 errores. Concurrencia 1: p50 67,776 ms, p95 88,881 ms, 14,20 dec/s. Concurrencia 5: p50 238,501 ms, p95 322,144 ms, 20,11 dec/s. Concurrencia 10: p50 463,607 ms, p95 686,057 ms, 20,754 dec/s." | `evidence/release_unico/rendimiento_00_metodo.json`, `rendimiento_01_resultados.json`, `rendimiento_02_crudos.json` | RESPALDADA (n=240 por nivel, un nodo; no estima capacidad de producción) |
| C-083 | "Las 9 entradas de `refs.bib` están verificadas por DOI (Crossref) o URL abierta (NeurIPS, arXiv, AWS)." | `evidence/release_unico/verificacion_referencias.md` | RESPALDADA (20-11-2026) |
| C-084 | "El release único incorporó correcciones acotadas sobre el árbol de trabajo: coma final en `TransactionService`, saneamiento de claves de moneda en `StatisticsService` con test de regresión, migración V15, guard de build alineado con URLs relativas, `.dockerignore` y `.env.production` con API relativa; `mvn clean test` 112 pruebas en verde y `npm run build` correcto." | `fraud-detection-backend/src/...`, `fraud-detection-frontend/scripts/check-build-env.mjs`, `%TEMP%\zf_mvn.log`, salida de `npm run build` | RESPALDADA (verificación local previa a la corrida) |

## 2. DISEÑO ADOPTADO (C-026…C-035, C-068…C-071, C-073)

| ID | Texto sugerido para el artículo | Fuente (nota y §) | Estado |
|---|---|---|---|
| C-026 | "La arquitectura final separa artefactos inmutables de estado vivo (`var/state/<version>`) y escribe el estado de forma atómica y sincronizada." | Nota 08 RM-07/RM-08 | DISEÑO ADOPTADO |
| C-027 | "El contrato versionado cubre las dos etapas: 19 features del base, entradas del meta-modelo, scaler, umbral y hash; un único `feature_contract.json` por release, validado al arrancar." | Nota 08 RM-13 | DISEÑO ADOPTADO |
| C-028 | "Política de arranque: fallo duro si falta el modelo base; degradación declarada y fallback explícito para las entradas del meta-modelo." | Nota 08 RM-10; nota 05 A-19 | DISEÑO ADOPTADO |
| C-029 | "Análisis de laboratorio previo sobre s08 usa umbral crudo 0,4802; regla posterior con calibración Platt usa otro umbral y no está desplegada." | Nota 05 A-15; `evidence/finalizacion/RM-04/` | DISEÑO/MEDICIÓN DE LABORATORIO; no combinar umbrales. |
| C-030 | "La ventana de velocity comparte semántica entre batch y serving; el filtro anti-envenenamiento se limita al perfil agregado." | Nota 08 RM-01 | DISEÑO ADOPTADO |
| C-031 | "Canal de etiquetas con maduración y muestreo aleatorio de LOW/MEDIUM." | Nota 08 RM-02/RM-23 | DISEÑO ADOPTADO |
| C-032 | "Observabilidad de las dos etapas: score base, score meta, calibración, shift, cold start, cobertura de señales, prevalencia y drift." | Nota 08 RM-22/RM-24/RM-25 | DISEÑO ADOPTADO |
| C-033 | "Estado compartido entre réplicas mediante registro de eventos *append-only*." | Nota 08 RM-16 | DISEÑO ADOPTADO |
| C-034 | "Se adopta `s08@e18` por compatibilidad con la política de umbrales y coste mínimo del estudio, no por superioridad estadística: los tres candidatos son indistinguibles (6/6 IC incluyen 0)." | Nota 05 A-15/§14.E; nota 03 D-14; nota 08 RM-05 | DISEÑO ADOPTADO |
| C-035 | "`is_cold_start` entra al vector del modelo base; el meta-modelo no lo vuelve a ponderar para evitar doble conteo; contrato y umbrales se re-derivan." | Nota 08 RM-14; nota 05 A-04/A-06 | DISEÑO ADOPTADO |
| C-036 | "La evidencia del laboratorio se versiona (config, hash, métricas, contrato, puntos de operación); la reproducibilidad es verificable, no solo reejecutable." | Nota 08 RM-11 | DISEÑO ADOPTADO |
| C-068 | "El `s08` de laboratorio no persiste el meta-modelo; la arquitectura final persiste scaler, logística, IF, umbral y contrato." | Nota 06 PR-40; nota 08 RM-05 | DISEÑO ADOPTADO |
| C-069 | "SHAP explica el modelo base; la arquitectura final declara la explicación de la cascada o etiqueta la explicación como 'modelo base'." | Nota 05 A-20 | DISEÑO ADOPTADO |
| C-070 | "El laboratorio no define degradación ante señal auxiliar ausente; la arquitectura final define un fallback explícito." | Nota 05 A-19 | DISEÑO ADOPTADO |
| C-071 | "El `s08` de laboratorio tiene colinealidad cold/behavioral: cold coeficiente 1,844, behavioral 1,159, y behavioral=0 en las 964 filas cold. El diseño final trata el cold una sola vez." | Nota 05 A-04/A-06 | DISEÑO ADOPTADO |
| C-073 | "`s06` no se promueve con los números publicados: pesos retirados y FPR +70 % relativo." | Nota 05 A-01/A-07/§14.E | DISEÑO ADOPTADO |

## 3. CIERRES Y PENDIENTES (C-038…C-045)

Convención de cifras: dataset sintético canónico
`fraud_detection_ml/data/raw/synthetic_transactions.csv` (SHA-256 `c031d4b8…`)
salvo C-042/C-043/C-045; «coste supuesto» = FP=USD~5 / FN=USD~150, no
validado por C-039; «no aplica» cuando la medición no contiene importes. El test
permanece sellado en todas las mediciones de modelo.

| ID | Afirmación defendible / evidencia | Dataset; candidato; partición; etiqueta de coste | Estado y siguiente acción |
|---|---|---|---|
| C-038 | Semántica de velocity igualada y verificada: 0/30.379 filas y 0/182.274 pares batch↔serving con historial no vacío; PR-AUC en `val_confirm` 0,8515157→0,8567945 y coste supuesto USD~3.195→USD~2.940. No atribuir universalidad operativa. `evidence/finalizacion/RM-01/comparacion_controlada.json`, `paridad_velocity.json`; estado común §2. | Dataset canónico; candidato base `e18` (19 features); `val_select` (selección) y `val_confirm` (confirmación única); coste supuesto. | **CERRADO** para medición controlada. No repetir; reconstrucción de perfiles/fallback de serving pendiente si aún aplica al despliegue `[[FALTA: reconstrucción de perfiles persistidos]]`. |
| C-039 | `[[FALTA: costes de negocio medidos y ranking con coste validado]]`. FP=USD~5/FN=USD~150 son supuestos; la búsqueda única del 29-11-2026 no añadió datos operativos. `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md` (`RM-03-DATOS-01`); nota 14. | Sin dataset operativo; candidato no aplica; partición no aplica; coste no aplica (solicitud de insumos). | **BLOQUEADO_INPUT_EXTERNO**. Esperar el paquete único `RM-03-DATOS-01` y aceptarlo por AC-01…AC-11 antes de acordar función de coste, seleccionar y confirmar; no publicar ranking como coste real. |
| C-040 | Platt congelado para `s08@e18`: umbral 0,06146311185902115 elegido en `val_select`; en `val_confirm` TP/FP/FN/TN=141/145/15/2763, 286 alertas, precisión 0,4930, recall 0,9038, FPR 0,04986, PR-AUC 0,852512, Brier 0,023906 y coste supuesto USD~2.975. Cae en MEDIUM, que serving no alerta. `evidence/finalizacion/RM-04/decision_rule.json`, `umbral_congelado.json`, `decision_producto_pendiente.md`. | Dataset canónico; candidato `s08@e18` con Platt fijado; `val_select`/`val_confirm`; coste supuesto. | **Medición CERRADA; `BLOQUEADO_DECISION_PRODUCTO`**. Ficha única A/B para Producto/Riesgo con Finanzas; sin decisión aplicada ni servicio modificado. |
| C-041 | Platt sobre `val_select` (19 features): Brier 0,042936→0,023906, ECE 0,054434→0,016014 (10 bins), PR-AUC 0,852512 invariante; 2799/3064 scores (91,35 %) <0,1 en confirmación. `evidence/finalizacion/medicion_C041_platt_s08_e18.json`, `RM-05/distribucion_scores.json`. | Dataset canónico; candidato canónico `s08@e18`; `val_select` (ajuste) y `val_confirm` (confirmación); coste no aplica (diagnóstico de calibración). | **CERRADO para diagnóstico**. Promoción al runtime y validación del shift OOF↔serving se registran por separado y siguen pendientes `[[FALTA: promoción y shift verificados]]`; no recalibrar. |
| C-042 | Cascada `s08@e18` cargada en runtime aislado de laboratorio (`INTEGRADO_EN_LAB`): p50 con Platt desactivado 4.802,527/22.830,650/45.574,394 ms en concurrencia 1/5/10 (activado: 4.696,507/24.605,177/44.682,702 ms); 14 timeouts a concurrencia 10 y sin SLO aprobado. `evidence/finalizacion/RM-20/integracion_s08/resultado_integracion_s08.md`, `medicion_s08/resultado_medicion_s08.md`, `resultados_s08.json`, `preflight_s08.json`. | 240 fixtures sin etiquetas de `val_select`; candidato `s08@e18`, manifiesto `s08_e18_lab/0.1.0`; partición `val_select` sin etiquetas; coste no aplica. | **CERRADO para medición técnica en runtime aislado**. `FraudDetectionService`/`app.py` conserva `BLOQUEADO_DEPENDENCIA_RUNTIME` exacto (`preflight_bloqueo.json`, `metodo_y_bloqueo.md`): no usar e18/3.0.0 como sustituto; integrar en el camino productivo y fijar SLO. Decisión C-040 aparte. |
| C-043 | C-082 acredita capacidad integrada backend+ML del release `3.0.0`: 240 solicitudes por concurrencia 1/5/10, 0 errores; p50 67,776/238,501/463,607 ms. Un nodo, prueba breve; no capacidad sostenida ni `s08@e18` servido. `evidence/finalizacion/RM-21/validacion_C082.json`; `evidence/release_unico/rendimiento_00_metodo.json`, `rendimiento_01_resultados.json`, `rendimiento_02_crudos.json`. | Dataset canónico declarado en el manifiesto; candidato release `3.0.0` (no `s08@e18`); partición no aplica (carga HTTP); coste no aplica. | **CERRADO solo para release 3.0.0 y alcance C-082**. No repetir; medir `s08@e18` como C-042 antes de atribuirle estas cifras. |
| C-044 | Factorial 2×2: con velocity~24 h, incluir `is_cold_start` da ΔPR-AUC +0,042373 y coste supuesto −USD~100; sin velocity, −0,003476 y +USD~245. Efecto condicional; e18→e18′ no es efecto aislado. `evidence/finalizacion/RM-14/resumen_factorial.json`, `ablation_factorial.yaml`, `runs_validos/`. | Dataset canónico; candidato base `e18` y tres variantes velocity/cold; `val_select` (umbral por brazo) y `val_confirm` (confirmación única); coste supuesto. | **CERRADO bajo las condiciones sintéticas y el coste supuesto documentados**. No cambia la decisión editorial; validez económica depende de C-039. |
| C-045 | `[[FALTA: línea base operativa de drift, prevalencia, FPR y cold start con cobertura y etiquetas maduras]]`. El agregado `GET /api/v1/statistics/operational-observability` está compilado y verificado en código; no demuestra despliegue ni crea datos. `evidence/finalizacion/RM-22-25/instrumentacion_y_baseline.md`, `ficha_unica_insumo_operativo.md`. | Sin dataset operativo; candidato no aplica; partición no aplica; coste no aplica. | **Instrumentación PARCIAL; baseline `BLOQUEADO_INPUT_EXTERNO`**. Aportar tráfico LIVE con periodo, denominadores, cobertura, madurez aprobada y baseline versionado; no repetir búsqueda sin fuentes nuevas. |

## 4. NO USAR (C-046…C-063): afirmaciones del informe v3.2 refutadas y su reformulación

| ID | Afirmación que NO debe repetirse | Reformulación defendible | Fuente |
|---|---|---|---|
| C-046 | "e18 domina todos los rangos operativos." | "e18 es el mejor supervisado de una sola etapa; en recall ≥0,90 `s08@e18` alcanza mayor precision (0,5018 vs 0,4505) y las diferencias entre candidatos no son separables." | Nota 02 AUD-I04; nota 03 D-14 |
| C-047 | "Mismo recall (0,891)." | "Prácticamente idéntico: un fraude de diferencia (139 vs 138 TP), con +7 ganados y −6 perdidos." | Nota 02 AUD-I05 |
| C-048 | "P = 0,997" como p-valor. | "299/300 remuestreos a favor (proporción bootstrap, no p-valor); el IC por filas excluye 0; error de Monte Carlo 0,0032." | Nota 02 AUD-I03; nota 03 D-09 |
| C-049 | "Única opción que mejora significativamente PR-AUC y coste." | "La familia de arquitecturas mejora al baseline; con max-T ninguna comparación individual sobrevive; la identidad del ganador no está establecida." | Nota 03 D-07; nota 02 AUD-D09 |
| C-050 | "e18 es el mejor resultado del estudio." | "Mejor supervisado de una sola etapa; `s06@e18` tiene el PR-AUC máximo y `s08@e18` el coste mínimo." | Nota 02 AUD-D01 |
| C-051 | "e18 usa 21 features." | "19 features (25 − 7 + 1); el 21 corresponde a e13." | Nota 02 AUD-I07; nota 04 D-19 |
| C-052 | "Las tres piezas son necesarias." | "El efecto es compuesto, no aditivo; la contribución de velocity es −0,0007 de PR-AUC y ≈2 % del ahorro." | Nota 02 AUD-D02 |
| C-053 | "e18 es un pipeline más simple." | "Modelo más simple (19 features), pero el contrato de serving (25) debe ampliarse con `is_cold_start`." | Nota 02 AUD-D03; nota 06 AR-12 |
| C-054 | "Los target encodings se correlacionan con el artefacto `D_NEW_*`." | "La inestabilidad es estructural: el 100 % de las filas cambia entre OOF y full-fit; el 81,2 % recibe soporte futuro." | Nota 02 AUD-I09; nota 04 D-04/D-06 |
| C-055 | "La velocity no es reproducible en serving." | "La semántica del historial no está alineada: el filtro anti-envenenamiento borra el 78,57 % de las ráfagas." | Nota 04 D-10; nota 06 AR-05 |
| C-056 | "El cold start identifica usuarios más arriesgados." | "Es un marcador de fiabilidad del perfil (lift ≈ 0,86–1,00) y concentra el 66,5 % del coste." | Nota 04 D-13; nota 05 A-18 |
| C-057 | "s06 es e18 con más detección en cold start." | "s06 reordena el segmento cold y desplaza el umbral global; evaluó pesos retirados." | Nota 05 A-01/A-07 |
| C-058 | "s08 es la mejor arquitectura de fusión." | "`s08` es el candidato compatible con la política de umbrales y el de menor coste del estudio; su ventaja no es separable y exige corregir calibración y shift." | Nota 05 A-16/§12.3 |
| C-059 | "El baseline es mejor en el rango conservador." | "En recall ≥0,70 e18 gana en precision (0,8271 vs 0,8209), FPR (0,00791 vs 0,00825), alertas (133 vs 134) y coste ($7.015 vs $7.020); la diferencia no es concluyente." | Nota 02 AUD-I06 |
| C-060 | "Fraudes perdidos vs baseline" como columna. | "Desglose bidireccional: +7 ganados / −6 perdidos; el 17 es el FN propio de e18." | Nota 02 AUD-I02; nota 05 §12.1 |
| C-061 | "Costes $5/$150 validados." | "Supuesto explícito, no validado; la media real del fraude es $233,26." | Nota 07 CR-01/CR-03 |
| C-062 | "e15 es un cambio mínimo sin tocar features de servicio." | "Reduce el vector de 25 a 22; a umbral 0,50 es peor que el baseline ($7.530 vs $6.740)." | Nota 02 AUD-D04 |
| C-063 | "El servicio implementa la decisión del laboratorio." | "El umbral coste-óptimo cae en MEDIUM y no genera alertas con `critical=0,50`." | Nota 06 AR-13; nota 07 CR-14 |

**También NO USAR** (sin ID propio, agrupadas por afinidad):

- "spw=auto solo funciona con cold start" — hipótesis post-hoc sobre un
  factorial incompleto (5 de 8 celdas); reformular como hipótesis no
  verificable. (Nota 02 AUD-D06.)
- "af180ebe es el estado del commit" — es el digest SHA-256 del árbol de
  `artifacts/3.0.0`, no un objeto de Git. (Nota 02 C-16.)
- "El sistema reduce pérdidas" — el sistema detecta y prioriza revisión; el FN
  de $150 no se materializa en el flujo actual. (Nota 07 §5.4.)
- "La calibración descalifica a s08" — la calibración es separable del ranking;
  el defecto duro es el shift OOF↔serving. (Nota 05 §5.2/A-11.)
- "PR-AUC 0,8525 (+0,0363) y recall 0,9038 (+0,013)" en la misma viñeta — dos
  referencias mezcladas (+0,0363 vs e01; +0,013 vs e18). (Nota 02 AUD-I13.)

## 5. Claims nuevos de la decisión editorial (C-064…C-067, C-072)

| ID | Texto sugerido | Fuente (nota y §) | Estado |
|---|---|---|---|
| C-064 | "`s08` es el único candidato compatible con el umbral de producción 0,50: umbral 0,4802; a 0,50, 281 alertas (+5) y $2.950 (−$25)." | Nota 05 A-15 | RESPALDADA (laboratorio) |
| C-065 | "`s08` comparte el 87,8 % de sus alertas con `e18` (Jaccard 0,878); su ventaja de coste no es separable (IC jackknife [−$199,+$639])." | Nota 05 A-16/§12.3 | RESPALDADA |
| C-066 | "`s08` presenta un shift OOF↔serving grave: KS D 0,7846; 84,9 % de las puntuaciones fuera del rango de entrenamiento; lift de cold invertido (1,091→0,856)." | Nota 05 A-11/A-12 | RESPALDADA (diagnóstico) |
| C-067 | "La calibración de `s08` es corregible con Platt en `val_select`: Brier 0,04294→0,01704, ECE 0,05443→0,00707, PR-AUC invariante (0,85251). Diagnóstico, no aplicado." | Nota 05 A-14 | RESPALDADA (diagnóstico) |
| C-072 | "El coste de la cascada no domina la latencia: IF 7,69 ms + meta 0,177 ms frente a 121–173 ms del estado." | Nota 06 §B.5.5 | RESPALDADA |

---

## 6. Conteo y uso

- **Respaldadas**: 25 (C-001…C-025) + 5 nuevas (C-064…C-067, C-072) + 2 de cierre (C-074, C-075) + 3 de carga mixta (C-076…C-078) + 6 de release único (C-079…C-084) = **41**, más los estados por alcance de C-038…C-045 descritos abajo.
- **Diseño adoptado**: 11 (C-026…C-036) + 5 nuevas (C-068…C-071, C-073) = **16**.
- **Cerrados para alcance medido**: C-038 (controlado), C-040 (laboratorio; decisión A/B pendiente), C-041 (diagnóstico), C-042 (medición técnica en runtime aislado), C-043 (release 3.0.0/alcance C-082) y C-044 (factorial sintético).
- **Bloqueados, sin convertir en completado**: `BLOQUEADO_INPUT_EXTERNO` para C-039 y para la baseline de C-045; `BLOQUEADO_DECISION_PRODUCTO` para la política de C-040; `BLOQUEADO_DEPENDENCIA_RUNTIME` para el camino productivo de C-042. La instrumentación de C-045 es parcial; esto no cierra su baseline.
- **No usar**: **18** (C-046…C-063) + 5 agrupadas sin ID = **23**.
- Total: **84** claims con ID + 5 agrupadas.

**Nota de cierre C-038…C-045 (29-11-2026, consolidación):** la tabla §3 registra
por separado la medición cerrada y la dependencia que sigue abierta. C-042 quedó
medido con `s08@e18` cargado en runtime aislado de laboratorio, mientras el
camino de `FraudDetectionService`/`app.py` conserva `BLOQUEADO_DEPENDENCIA_RUNTIME`.
C-043 reutiliza C-082 solo para release 3.0.0; C-044 es factorial bajo condiciones
sintéticas y coste supuesto, no el contraste confundido e18→e18′. C-040 conserva
`BLOQUEADO_DECISION_PRODUCTO`; C-039 y la baseline de C-045 conservan
`BLOQUEADO_INPUT_EXTERNO`. No importar las filas/estados antiguos de este registro.

**Recordatorio de redacción**: las afirmaciones DISEÑO ADOPTADO se escriben en
presente de arquitectura ("el sistema separa…", "la política define…"), nunca
como resultados medidos; las PENDIENTE DE RE-MEDICIÓN llevan su `[[FALTA]]`
en el texto hasta que exista la medición.

---

## 7. Consolidación del 30-11-2026 (C-085…C-088)

| ID | Texto sugerido para el artículo | Fuente | Estado |
|---|---|---|---|
| C-085 | "El ensayo local v2 del candidato `s08@e18` aprobó 13/13 escenarios, incluyendo kill switch bajo carga representativa, con hashes invariantes y sin incidencias de arnés." | `evidence/produccion/ensayo_local_v2_20261130/resultado_ensayo_v2.json`; `informe_ensayo_local_v2.md` | RESPALDADA (local, sin tráfico real) |
| C-086 | "Se preparó un paquete de shadow run (`SHADOW-PKG-S08-2026-11-30`) con alcance, periodo, hashes, capacidad, métricas y criterios de detención; la autorización para tráfico real está pendiente." | `evidence/produccion/cierre_modelo_s08/shadow/README.md` | DISEÑO ADOPTADO (no ejecutado) |
| C-087 | "La validación predictiva con datos reales maduros permanece bloqueada por ausencia de paquete confirmatorio (`BLOQUEADO_INPUT_EXTERNO`)." | `evidence/produccion/cierre_modelo_s08/validacion_real/resultado_busqueda_y_bloqueo.json` | BLOQUEADO (externo) |
| C-088 | "La decisión de política C-040 (A/B) permanece bloqueada por decisión de producto (`BLOQUEADO_DECISION_PRODUCTO`)." | `ficha_decision_C040.md` | BLOQUEADO (externo) |

---

**IDs de trazabilidad emitidos en esta nota:** `[C-001]`…`[C-088]` y las cinco
agrupadas de la sección 4. [INFERIDO] la agrupación por estado y los textos
sugeridos; las cifras son [DOCUMENTADO] en las notas de origen con el ID
indicado.
