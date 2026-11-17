# Nota 99 — Inventario de pendientes de remediación y verificación

**Fecha:** 17 de noviembre de 2026  
**Propósito:** Inventario independiente de las verificaciones y mediciones todavía pendientes para el informe final ZeroFraudE. Este documento se consulta desde `informe/main.tex` y las secciones LaTeX mediante los IDs `C-xxx` de `notas/22_registro_afirmaciones.md`. No se inventan IDs nuevos: los IDs `C-xxx` ya existen en `notas/22`; el siguiente ID libre sería `C-074` pero no se asigna ninguno aquí.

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

## 2. Pendientes de ejecución integrada (flujo frontend → backend → ML → persistencia → tablero)

| ID | Qué falta | Estado | Causa documentada | Evidencia consultada | Trazabilidad | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|--------------|------------------|
| — | Flujo end-to-end verificado: transacción enviada por `/api/v1/transactions`, persistida, analizada por ML, visualizada en `/statistics/dashboard`. | Pendiente | Documentada: backend Spring Boot no pudo iniciarse en el entorno inicial (PostgreSQL no disponible; perfil test/H2 no mantuvo el proceso vivo) (evidence-demo/REPORTE-EJECUCION.md). `registro_ejecucion.md` del 14 nov levanta PostgreSQL pero pasos 3.1–3.6 están marcados "Pendiente". | evidence-demo/README-EVIDENCIA.md; evidence-demo/REPORTE-EJECUCION.md; evidence/infra/registro_ejecucion.md | [notas/22 · C-023…C-025] | Levantar PostgreSQL, backend, ML service; verificar `/api/v1/transactions` y `/statistics/dashboard`; capturar tablero con transacción procesada. |
| — | Capturas del tablero con transacción procesada. | Pendiente | No hay backend levantado, por tanto no hay endpoint `/statistics/dashboard` ni persistencia verificable. | evidence-demo/README-EVIDENCIA.md §"¿Por qué no hay capturas del tablero?" | — | Una vez el flujo integrado esté operativo, generar capturas del tablero y conservarlas en `evidence/`. |

---

## 3. Pendientes de medición de tarjetas RM clase B adicionales

| RM | Qué falta | Estado | Causa documentada | Evidencia consultada | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|------------------|
| RM-01 | Efecto de paridad de semántica de velocity sobre PR-AUC y coste. | Pendiente | No documentada explícitamente. | notas/21 RM-01 | Medición sobre `val_confirm` con semántica igualada. |
| RM-03 | Valores y ranking reales con costes derivados de medición. | Pendiente | Costes $5/$150 son placeholders sin derivación (notas/07 CR-01/CR-02). | notas/21 RM-03 | Medición de costes reales y re-ranking. |
| RM-05 | Brier final de `s08` tras Platt sobre `e18'`. | Pendiente | Diagnóstico, no aplicado (notas/05 A-14). | notas/21 RM-05 | Aplicar Platt y medir en `val_confirm`. |
| RM-14 | Efecto de `is_cold_start` como entrada del base sobre PR-AUC/coste de `e18'`. | Pendiente | Reentrenar invalida números publicados (notas/08 RM-14). | notas/21 RM-14 | Reentrenar y medir en `val_confirm`. |
| RM-18 | Latencia post-fix de vectorización de `to_datetime`. | Pendiente | Latencia post-fix falta (notas/21 RM-18). | notas/21 RM-18 | Medición de latencia p50/p95 post-remediación. |
| RM-19 | Costo del Isolation Forest en la cascada final. | Pendiente | Costo en la cascada final falta (notas/21 RM-19); `rm19_if_cost.json` mide score_single aislado (27,519 ms p50). | notas/21 RM-19; `evidence/ml/rm19_if_cost.json` | Medición de IF en contexto de cascada completa. |
| RM-20 | Valores de latencia p50/p95 de la cascada completa. | Pendiente | No existe objetivo de latencia ni prueba de carga (notas/21 RM-20). | notas/21 RM-20 | Prueba de carga de la cascada completa. |
| RM-21 | Capacidad post-fix de decisiones por segundo. | Pendiente | Capacidad post-fix falta (notas/21 RM-21). | notas/21 RM-21 | Medición de capacidad del release integrado. |

---

## 4. Resumen de estado

- **IDs C pendientes de re-medición:** 8 (C-038 a C-045).
- **Ejecución integrada verificada:** No. Solo se verificó el servicio ML (layer de inferencia) con datos sintéticos; backend, persistencia y tablero no están verificados.
- **Artículos de evidencia publicados:** `evidence/ml/rm19_if_cost.json` (RM-19 aislado), `evidence/ml/rm20_latency.json` (RM-20 con 100 errores, no válido), `evidence/ml/rm21_capacity.json` (RM-21 solo servicio ML), `fraud_detection_ml/experiments/lab_runs/rm04_decision_rule/rm04_decision_rule.json` (RM-04 laboratorio e18, no release remediado).
- **Archivos de evidencia sin publicar (pendientes de generar):** JSON de medición para RM-01, RM-03, RM-05, RM-14, RM-18, RM-20, RM-21, RM-42, RM-43, RM-45; capturas del tablero; logs de backend integrado.

---

**Nota:** Este documento no modifica `zerofraude-informes/fuentes/` (solo lectura). No se inventan cifras, resultados, causas ni referencias. Cuando una causa no consta documentada, se declara como "no documentada".
