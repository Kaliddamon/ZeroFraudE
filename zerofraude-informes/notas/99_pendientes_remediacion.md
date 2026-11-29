# Nota 99 — Inventario de pendientes de remediación y verificación

**Fecha:** 20 de noviembre de 2026 (actualización: corrida de cierre sobre una única huella desde el repositorio real)

**Propósito:** Inventario independiente de las verificaciones y mediciones todavía pendientes para el informe final ZeroFraudE. Este documento se consulta desde `informe/main.tex` y las secciones LaTeX mediante los IDs `C-xxx` de `notas/22_registro_afirmaciones.md`. Los IDs `C-074`…`C-078` corresponden a la serie anterior; la corrida de cierre emitió `C-079`…`C-084` en `notas/22`, de modo que el siguiente ID libre es `C-085` y no se asigna ninguno aquí.

**Regla:** ninguna cifra de este documento se afirma como resultado verificado a menos que exista un artefacto de medición publicado que la respalde.

---

## 1. Pendientes de re-medición (clase B, notas/21) — IDs C-038 a C-045

| ID | Qué falta | Estado | Causa documentada | Evidencia consultada | Trazabilidad | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|--------------|------------------|
| C-038 | Paridad de semántica de velocity batch/serving: medición de PR-AUC y coste con semántica de velocity igualada entre entrenamiento y serving. | Pendiente | No documentada ([AUTOR-04] responde "No sé" sobre si se sabía que velocity medía cero al decidir exclusión). | notas/21 RM-01; notas/01 H-04; notas/04 D-09/D-10; notas/06 AR-05 | C-038 | Ejecutar medición de PR-AUC y coste con ventana de velocity que comparta semántica batch/serving; publicar JSON de medición. |
| C-039 | Ranking de candidatos con costes derivados de medición: valores y ranking reales sobre `val_confirm` con función de coste medida (no el supuesto $5/$150). | Pendiente | Documentada: los costes $5/$150 son literales del primer commit sin derivación (notas/07 CR-01/CR-02); [AUTOR-08] los declara placeholders. | notas/21 RM-03; notas/07 CR-01…CR-07; fuentes/cost_and_risk_policy_audit.md | C-039 | Medir costes reales (FP = importe legítimo bloqueado, FN = importe del fraude omitido) sobre `val_confirm`; publicar ranking y JSON de medición. |
| C-040 | Punto de operación y coste finales bajo regla única de decisión (umbral 0,4802 reconciliado con banda crítica 0,50). | Pendiente | Documentada: el umbral coste-óptimo cae en MEDIUM y no genera alertas con `critical=0,50`; tres umbrales circulan (notas/07 CR-14). | notas/21 RM-04; notas/07 CR-14/CR-15/CR-28; artefacto `rm04_decision_rule.json` (laboratorio, e18, no release remediado) | C-040 | Medir punto de operación y coste bajo la regla única en el release remediado; publicar JSON de medición. |
| C-041 | Brier/ECE del `s08` final tras Platt sobre `e18'` en `val_confirm` (Platt ajustado en `val_select`, nunca en `val_confirm`). | Pendiente | Documentada: calibración corregible con Platt en `val_select` como diagnóstico, "no aplicado" (notas/05 A-14); requiere P-05/P-08 antes de adoptar. | notas/21 RM-05; notas/05 A-13/A-14; notas/22 C-020/C-067 | C-041 | Aplicar Platt sobre `val_select`, evaluar en `val_confirm`, publicar Brier/ECE y JSON de medición. |
| C-042 | Latencia p50/p95 de la cascada completa (base + IF + meta) post-remediación. | Pendiente | Documentada: no existe objetivo de latencia ni prueba de carga (notas/08 RM-20); p50 121–173 ms es del release previo a remediación (notas/06 AR-07). RM-20 en `evidence/ml/rm20_latency.json` tuvo 100 errores (corrida fallida). | notas/21 RM-18/RM-20; notas/06 AR-07; `evidence/ml/rm20_latency.json` | C-042 | Ejecutar prueba de carga de la cascada completa sobre el release remediado; publicar JSON de latencia p50/p95. |
| C-043 | Capacidad (decisiones/s) tras desacoplar trabajo bloqueante en el release integrado (backend + ML). | Pendiente | Documentada: endpoint `async def` con trabajo síncrono bloqueante; un proceso, una predicción a la vez (notas/06 AR-08). `rm21_capacity.json` mide solo el servicio ML (17.56 dec/s en concurrencia 1), no el release integrado. | notas/21 RM-21; notas/06 AR-08; `evidence/ml/rm21_capacity.json`; commit `de55bb3` | C-043 | Medir capacidad del release integrado (backend + ML service) tras desacoplamiento; publicar JSON de capacidad. |
| C-044 | Efecto de `is_cold_start` como entrada del base sobre PR-AUC y coste de `e18'` en `val_confirm`. | Pendiente | Documentada: [AUTOR-DEC-A] decide que entre al vector, pero reentrenar invalida números publicados de e18 y s08 (notas/08 RM-14). No existe JSON de medición para `e18'`. | notas/21 RM-14; notas/06 PR-12; notas/22 C-044 | C-044 | Reentrenar con `is_cold_start` en el vector; medir PR-AUC/coste en `val_confirm`; publicar JSON de medición. |
| C-045 | Valores de referencia de drift, ratio FP y cold start en operación. | Pendiente | Documentada: no existe observabilidad de degradación en el servicio (notas/06 AR-10); `/metrics` expone solo 4 contadores y 5 percentiles. | notas/21 RM-22/RM-24/RM-25; notas/06 AR-10 | C-045 | Implementar observabilidad (drift, ratio FP, cold start) en el servicio; medir valores de referencia en operación; publicar JSON. |

---

## 2. Ejecución integrada (flujo frontend → backend → ML → persistencia → tablero)

**Estado: verificada con artefactos `3.0.0` el 19 de noviembre de 2026.** El
entorno aislado levantó PostgreSQL, backend, servicio ML y frontend; 12
transacciones sintéticas recorrieron recepción → inferencia → persistencia →
consulta del tablero → alerta visible, con captura del tablero. La medición de
rendimiento del flujo integrado y del servicio ML aislado quedó registrada por
separado. El backend se compiló desde una copia temporal con tres ajustes que
no alteran la cadena de decisión (corrección sintáctica, desactivación de la
validación de esquema de Hibernate y saneamiento del mapa de montos por moneda
del tablero); el repositorio no se modificó. Esa serie quedó **sustituida** por
la corrida de cierre del 20 de noviembre, construida desde el repositorio real
sin copias temporales ni mocks, con 15 migraciones y validación de esquema
activa: una transacción se correlacionó recepción → inferencia → persistencia →
alerta → tablero → detalle de interfaz, y el mismo árbol se midió con 240
solicitudes por concurrencia sin errores. El resumen y el abstract del informe
usan la corrida de cierre, no la serie anterior.

| Verification | Estado | Evidencia | Trazabilidad |
|---|---|---|---|
| Flujo `/api/v1/transactions` → ML → PostgreSQL → `/statistics/dashboard` | Verificada | `evidence/e2e_v3_0_0_cierre/e2e_01`…`e2e_09_resumen.json` | [C-074] |
| Alerta visible y captura del tablero | Verificada | `evidence/e2e_v3_0_0_cierre/e2e_06_alertas.json`; `tablero_dashboard.png`; `tablero_captura.json` | [C-074] |
| Latencia y capacidad del flujo integrado y del ML aislado | Verificada (3.0.0, 12 transacciones, un nodo) | `evidence/e2e_v3_0_0_cierre/rendimiento_integrado_v3_0_0.json` | [C-075] |
| Carga mixta (12 fraude + 12 no fraude) con timestamp de la corrida | Verificada (3.0.0): 24 analizadas, 24 CRITICAL, 24 alertas; rangos de score solapados | `evidence/e2e_v3_0_0_cierre/mixto/mix_09_resumen.json`; `mix_04_respuestas.json` | [C-076] |
| Sensibilidad con timestamp diurno (14:00 UTC) | Verificada (3.0.0): no fraude 12 LOW / 0 alertas; fraude 5 LOW, 2 MEDIUM, 1 HIGH, 4 CRITICAL / 5 alertas | `evidence/e2e_v3_0_0_cierre/mixto/mixd_09_resumen.json`; `mixd_04_respuestas.json` | [C-077] |
| Tablero con la mezcla acumulada | Verificada: captura del tablero, 0 errores de consola | `evidence/e2e_v3_0_0_cierre/mixto/mix_tablero_dashboard.png`; `mix_tablero_captura.json` | [C-077] |
| Medición de rendimiento con carga mixta | Verificada (3.0.0, 24 transacciones, un nodo, estado acumulado) | `evidence/e2e_v3_0_0_cierre/mixto/rendimiento_mixto_v3_0_0.json` | [C-078] |
| Huella única desde el repositorio real (15 migraciones, `validate`, digests) | Verificada | `evidence/release_unico/traza_00_manifiesto.json`, `traza_01_salud.json` | [C-079] |
| Traza correlacionada de una transacción hasta alerta y tablero | Verificada | `evidence/release_unico/traza_03_entrada.json`…`traza_09_correlacion.json` | [C-080] |
| Detalle de interfaz con el mismo identificador, sin skeleton ni errores | Verificada | `evidence/release_unico/traza_ui_verificacion.json`, `traza_ui_detalle.png` | [C-081] |
| Rendimiento del mismo release (240 solicitudes/nivel, 0 errores) | Verificada | `evidence/release_unico/rendimiento_00_metodo.json`, `rendimiento_01_resultados.json`, `rendimiento_02_crudos.json` | [C-082] |
| Verificación de las 9 referencias | Verificada | `evidence/release_unico/verificacion_referencias.md` | [C-083] |

Dos acotaciones sobre la evidencia mixta. Primero, en la corrida con timestamp de
la corrida (01:11 UTC) la franja es nocturna y `is_night` es un disparador
determinista del generador (`transaction_features.py` define `is_night` para
horas ≥22 o ≤5); todas las explicaciones de las filas no fraudulentas incluyen
"unusual nighttime hour". Por tanto, esas 24 transacciones no conservan la
condición bajo la que se generó la etiqueta `is_fraud=0` de origen y el resultado
no estima una tasa de falsos positivos. Segundo, en la sensibilidad diurna se
acotó la ventana del tablero al timestamp impuesto (14:00–14:00:30 UTC); el
campo `riskDistribution` se calcula sobre `analyzedAt` (hora real de análisis,
01:13 UTC) y por eso aparece en cero, mientras `totalTransactions` (24) y
`alertedTransactions` (5) sí corresponden a la ventana impuesta. La evidencia
por clase se toma de las respuestas y la persistencia, no de esa agregación.

La corrida no sustituye a las verificaciones del release remediado: las
cifras de latencia y capacidad obtenidas describen el release `3.0.0` servido,
no la cascada post-remediación de C-042 y C-043.

**Revisión de trazabilidad del 20 de noviembre de 2026.** Al contrastar el
informe con los artefactos se detectó que las cifras de C-075 (p50 87,4 ms,
p95 112,0 ms, 10,99 dec/s; ML 47,2 ms) no coincidían con
`rendimiento_integrado_v3_0_0.json`, que registra 80,213 ms, 88,78 ms,
12,199 dec/s y 45,527 ms. Se corrigieron C-075, el resumen y el abstract,
`arquitectura.tex` y `06-alcance-y-trabajo-futuro.tex` con los valores del
artefacto. También se precisaron dos redacciones: las 24 transacciones
*recibieron la banda CRITICAL* (no «24 bandas CRITICAL») y las cinco alertas
diurnas fueron cuatro CRITICAL y una HIGH (no «repartidas entre las cuatro
bandas»). El resumen y el abstract pasan a explicitar las dos corridas, la
inicial de 12 transacciones y la mixta de 24, con sus capturas de tablero.

---

## 3. Pendientes de medición de tarjetas RM clase B adicionales

| RM | Qué falta | Estado | Causa documentada | Evidencia consultada | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|------------------|
| RM-01 | Efecto de paridad de semántica de velocity sobre PR-AUC y coste. | Pendiente | No documentada explícitamente. | notas/21 RM-01 | Medición sobre `val_confirm` con semántica igualada. |
| RM-03 | Valores y ranking reales con costes derivados de medición. | Pendiente | Costes $5/$150 son placeholders sin derivación (notas/07 CR-01/CR-02). | notas/21 RM-03 | Medición de costes reales y re-ranking. |
| RM-05 | Brier final de `s08` tras Platt sobre `e18'`. | Pendiente | Diagnóstico, no aplicado (notas/05 A-14). | notas/21 RM-05 | Aplicar Platt y medir en `val_confirm`. |
| RM-14 | Efecto de `is_cold_start` como entrada del base sobre PR-AUC/coste de `e18'`. | Completado | Artefacto medido y publicado: `lab_runs/e18_prime_rm14__bad94bbcea76/rm14_e18prime.json` (2026-11-15, estado completado, PR-AUC 0,8384, coste $3.400, precisión 0,2517, recall 0,9487, FPR 0,1513, TP 148/FP 440/FN 8, Brier 0,0331; umbral 0,1460 en val_select; dataset 51.058, hash c031d4b8…). Contradice notas/22 que lo marcaban pendiente. | notas/21 RM-14 | Medición ya publicada; no requiere re-medición salvo sobre release remediado. |
| RM-18 | Latencia post-fix de vectorización de `to_datetime`. | Pendiente | Latencia post-fix falta (notas/21 RM-18). | notas/21 RM-18 | Medición de latencia p50/p95 post-remediación. |
| RM-19 | Costo del Isolation Forest en la cascada final. | Pendiente | Costo en la cascada final falta (notas/21 RM-19); `rm19_if_cost.json` mide score_single aislado (27,519 ms p50). | notas/21 RM-19; `evidence/ml/rm19_if_cost.json` | Medición de IF en contexto de cascada completa. |
| RM-20 | Valores de latencia p50/p95 de la cascada completa. | Pendiente | No existe objetivo de latencia ni prueba de carga (notas/21 RM-20). | notas/21 RM-20 | Prueba de carga de la cascada completa. |
| RM-21 | Capacidad post-fix de decisiones por segundo. | Pendiente | Capacidad post-fix falta (notas/21 RM-21). | notas/21 RM-21 | Medición de capacidad del release integrado. |

---

## 4. Resumen de estado

- **IDs C pendientes de re-medición:** 7 (C-038, C-039, C-040, C-041, C-042, C-043, C-045). C-044 está completado (artefacto `rm14_e18prime.json`, estado completado, 2026-11-15). C-042 y C-043 conservan su estado porque la medición disponible (C-075) corresponde al release `3.0.0`, no al remediado.
- **Ejecución integrada verificada:** Sí, con artefactos `3.0.0` sobre una única huella construida desde el repositorio real (C-079…C-082); no con el release remediado. La serie anterior (C-074/C-075) queda como evidencia histórica sustituida.
- **Carga mixta verificada:** Sí, con artefactos `3.0.0` (C-076 y C-077); una corrida nocturna con confusor documentado y una sensibilidad diurna. No se interpreta como estimación de falsos positivos.
- **Artículos de evidencia publicados:** `evidence/release_unico/` (manifiesto, trazas, capturas de interfaz, método y resultados de rendimiento, verificación de referencias; C-079…C-083); `evidence/e2e_v3_0_0_cierre/e2e_01`…`e2e_09_resumen.json`, `tablero_dashboard.png`, `tablero_captura.json` y `rendimiento_integrado_v3_0_0.json` (C-074/C-075); `evidence/e2e_v3_0_0_cierre/mixto/mix_01`…`mix_09_resumen.json`, `mixd_01`…`mixd_09_resumen.json`, `mix_tablero_dashboard.png`, `mix_tablero_captura.json` y `rendimiento_mixto_v3_0_0.json` (C-076/C-077/C-078); `evidence/ml/rm19_if_cost.json` (RM-19 aislado), `evidence/ml/rm20_latency.json` (RM-20 con 100 errores, no válido), `evidence/ml/rm21_capacity.json` (RM-21 solo servicio ML), `fraud_detection_ml/experiments/lab_runs/rm04_decision_rule/rm04_decision_rule.json` (RM-04 laboratorio e18, no release remediado).
- **Archivos de evidencia sin publicar (pendientes de generar):** JSON de medición para RM-01, RM-03, RM-05, RM-14, RM-18, RM-20, RM-21, RM-42, RM-43, RM-45 sobre el release remediado; capturas y logs del release remediado.

---

**Nota:** Este documento no modifica `zerofraude-informes/fuentes/` (solo lectura). No se inventan cifras, resultados, causas ni referencias. Cuando una causa no consta documentada, se declara como "no documentada".
