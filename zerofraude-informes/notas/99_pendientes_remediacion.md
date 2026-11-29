# Nota 99 — Inventario de pendientes de remediación y verificación

**Fecha:** 29 de noviembre de 2026 (consolidación de C-038…C-045; C-082 se reutiliza para C-043)

**Propósito:** Inventario independiente de verificaciones y mediciones pendientes del informe final ZeroFraudE. Este documento se consulta desde `informe/main.tex` y las secciones LaTeX mediante los IDs `C-xxx` de `notas/22_registro_afirmaciones.md`. Los IDs `C-074`…`C-078` corresponden a la serie anterior; la corrida de cierre emitió `C-079`…`C-084`; el siguiente ID libre es `C-085`.

**Regla:** ninguna cifra de este documento se afirma como resultado verificado a menos que exista un artefacto de medición publicado que la respalde.

---

## 1. Estado de C-038 a C-045 (clase B, notas/21)

| ID | Qué falta | Estado | Causa documentada | Evidencia consultada | Trazabilidad | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|--------------|------------------|
| C-038 | Paridad y efecto controlado de semántica velocity. | Cerrado para medición controlada | Protocolo común, semántica y resultados documentados; quedan reconstrucción de perfiles/despliegue y límites del dataset sintético. | `evidence/finalizacion/estado_cierre.md` §2.5; `evidence/finalizacion/RM-01/` | C-038 | No repetir la medición cerrada. Para despliegue, reconstruir perfiles y verificar sobre datos/serving correspondientes. |
| C-039 | Costes de negocio medidos y ranking. | BLOQUEADO_INPUT_EXTERNO | Solo supuestos FP=$5/FN=$150 y datos sintéticos; no hay tiempos/revisión, bloqueos legítimos, pérdida neta/recuperaciones, acciones efectivas ni capacidad. | `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md`; nota 14 | C-039 | Operaciones, Finanzas, Riesgo, Producto y Data Engineering deben aportar los campos/formato de la especificación. No publicar ranking como coste real. |
| C-040 | Regla score→banda→acción y punto medido. | Cerrado para laboratorio; política pendiente | Umbral Platt 0,0614631119 congelado en val_select; confirmación única s08@e18; MEDIUM de laboratorio no alerta en serving; coste supuesto. | `evidence/finalizacion/RM-04/decision_rule.json`, `umbral_congelado.json`; `estado_cierre.md` §3 | C-040 | Producto/Riesgo, con Finanzas, debe decidir integrar calibrador/umbral o mantener score crudo y HIGH/CRITICAL. No alterar la política hasta decisión. |
| C-041 | Platt y diagnóstico de calibración del manifiesto s08@e18. | Cerrado para diagnóstico; promoción pendiente | Ajuste en val_select y evaluación única en val_confirm; 91,35 % de scores de confirmación <0,1. No prueba aplicación runtime ni resuelve shift OOF↔serving. | `evidence/finalizacion/medicion_C041_platt_s08_e18.json`; `evidence/finalizacion/RM-05/` | C-041 | No recalibrar sobre confirmación. Resolver integración/shift y validar con datos operativos representativos antes de promoción. |
| C-042 | Latencia de cascada completa del candidato final servido. | BLOQUEADO_DEPENDENCIA_RUNTIME | Runtime 3.0.0 no carga el meta-modelo s08 persistido; preflight sin solicitudes. La medición C-082 no satisface C-042. | `evidence/finalizacion/RM-20/preflight_bloqueo.json`, `metodo_y_bloqueo.md` | C-042 | Persistir/integrar meta-modelo s08 con manifiesto único; luego ejecutar la carga especificada y fijar SLO por decisión. |
| C-043 | Capacidad integrada backend+ML. | Cerrado para release 3.0.0 y alcance medidos | C-082 acredita concurrencia 1/5/10, 240 solicitudes/nivel y cero errores en una prueba breve de un nodo. No es capacidad sostenida ni s08 servido. | `evidence/finalizacion/RM-21/validacion_C082.json`; `evidence/release_unico/rendimiento_00_metodo.json`, `rendimiento_01_resultados.json`, `rendimiento_02_crudos.json` | C-043 | No repetir para alcance C-043 cerrado; integrar s08 y medirlo como C-042 antes de atribuirle estos resultados. |
| C-044 | Efecto incremental de `is_cold_start`. | Cerrado para factorial de laboratorio | Factorial 2×2 separó velocity 24 h de cold start; efecto de cold es condicional. Costes mantienen supuesto $5/$150 y no cambian arquitectura editorial. | `evidence/finalizacion/RM-14/resumen_factorial.json`, `ablation_factorial.yaml`, `runs_validos/`; `estado_cierre.md` §3 | C-044 | No llamar efecto aislado a e18→e18′. Coste empresarial depende de C-039. |
| C-045 | Instrumentación y línea base de observabilidad operativa. | Instrumentación PARCIAL; baseline BLOQUEADO_INPUT_EXTERNO | Agregado backend compilado; no se encontraron tráfico real con labels maduros, cobertura representativa ni baseline de score/features. Synthetic/E2E excluidos. | `evidence/finalizacion/RM-22-25/instrumentacion_y_baseline.md`; `estado_cierre.md` §C-045 | C-045 | Data/Operaciones/Riesgo/Finanzas deben aportar tráfico, denominadores, madurez aprobada, cobertura por banda/muestreo y resultados. No repetir búsqueda sin fuentes nuevas. |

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

La corrida de C-082 sí satisface C-043 para capacidad integrada del release
`3.0.0` y su alcance medido, con límite de un nodo y prueba breve. No satisface
C-042: `s08@e18` no está integrado al runtime, por lo que no se midió su
cascada base+IF+meta. Las cifras de C-082 no se atribuyen a `s08@e18`.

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

## 3. Estado de tarjetas RM clase B relacionadas

| RM | Qué falta | Estado | Causa documentada | Evidencia consultada | Paso para cerrar |
|----|-----------|--------|-------------------|---------------------|------------------|
| RM-01 | Semántica batch/serving y efecto de velocity. | Medido/controlado | Paridad y métricas detalladas en estado común y evidencia RM-01. | `evidence/finalizacion/estado_cierre.md` §2.5 | C-038 se cierra para alcance controlado; despliegue de perfiles queda aparte. |
| RM-03 | Costes y ranking por coste de negocio. | Bloqueado | No hay entradas verificables para calibrar los supuestos. | `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md` | Aportar insumos externos; no usar importes sintéticos. |
| RM-05 | Platt para candidato canónico `s08@e18` (19 features). | Diagnóstico medido | Coeficientes, hashes, distribución y confirmación única archivados; shift/runtime pendientes. | `evidence/finalizacion/medicion_C041_platt_s08_e18.json`; `evidence/finalizacion/RM-05/` | C-041 cerrado para diagnóstico, no promoción. |
| RM-14 | Ablación factorial velocity 24 h × cold start. | Medido/controlado | Cuatro brazos y efecto condicional, no confundir con e18→e18′. | `evidence/finalizacion/RM-14/resumen_factorial.json` y `runs_validos/` | C-044 cerrado para condiciones medidas; costes dependen de RM-03. |
| RM-18/RM-20 | Latencia de la cascada final s08 servida. | Bloqueado | Preflight confirma meta-modelo s08 no persistido/integrado; no se hicieron solicitudes nuevas. | `evidence/finalizacion/RM-20/preflight_bloqueo.json`, `metodo_y_bloqueo.md` | Integrar candidato exacto y fijar manifiesto antes de carga. |
| RM-19 | Costo de IF en contexto de cascada. | Sigue pendiente para la cascada final | La medición aislada existente no equivale a cascada s08 servida. | `evidence/ml/rm19_if_cost.json`; C-042/RM-20 | Medir dentro de ruta integrada una vez desbloqueado C-042. |
| RM-21 | Capacidad integrada backend+ML del alcance C-043. | Medición reutilizada | C-082 satisface el criterio para release 3.0.0, no para s08 servido. | `evidence/finalizacion/RM-21/validacion_C082.json`; `evidence/release_unico/` | C-043 cerrado para release/volumen/nodo medidos. |

---

## 4. Resumen de estado (actualizado 29-11-2026)

- **Estado actualizado:** C-038 cerrado para medición controlada; C-039 bloqueado por insumos de negocio; C-040 cerrado para laboratorio con política pendiente; C-041 cerrado para diagnóstico; C-042 bloqueado por integración runtime; C-043 cerrado para release 3.0.0/alcance C-082; C-044 cerrado por factorial; C-045 instrumentación parcial y baseline bloqueado por datos externos.
- **C-082:** rendimiento integrado backend+ML verificado para release `3.0.0`, 240 solicitudes por concurrencia 1/5/10, 0 errores, un nodo y prueba breve; evidencia reutilizada para cerrar C-043 en ese alcance. No se atribuye a `s08@e18` ni al release remediado.
- **Carga mixta verificada:** Sí, con artefactos `3.0.0` (C-076 y C-077); una corrida nocturna con confusor documentado y una sensibilidad diurna. No se interpreta como estimación de falsos positivos.
- **Artículos de evidencia publicados:** `evidence/release_unico/` (manifiesto, trazas, capturas de interfaz, método y resultados de rendimiento, verificación de referencias; C-079…C-083); `evidence/e2e_v3_0_0_cierre/e2e_01`…`e2e_09_resumen.json`, `tablero_dashboard.png`, `tablero_captura.json` y `rendimiento_integrado_v3_0_0.json` (C-074/C-075); `evidence/e2e_v3_0_0_cierre/mixto/mix_01`…`mix_09_resumen.json`, `mixd_01`…`mixd_09_resumen.json`, `mix_tablero_dashboard.png`, `mix_tablero_captura.json` y `rendimiento_mixto_v3_0_0.json` (C-076/C-077/C-078); `evidence/ml/rm19_if_cost.json` (RM-19 aislado), `evidence/ml/rm20_latency.json` (RM-20 con 100 errores, no válido), `evidence/ml/rm21_capacity.json` (RM-21 solo servicio ML), `fraud_detection_ml/experiments/lab_runs/rm04_decision_rule/rm04_decision_rule.json` (RM-04 laboratorio e18, no release remediado).
- **Artefactos de cierre C-038…C-045:** `evidence/finalizacion/RM-01/`, `RM-03/inputs_negocio_requeridos.md`, `RM-04/`, `RM-05/`, `RM-14/`, `RM-20/`, `RM-21/`, `RM-22-25/` y `estado_cierre.md`. No se generaron cifras para C-039, C-042 ni baseline C-045.

---

**Nota:** Este documento no modifica `zerofraude-informes/fuentes/` (solo lectura). No se inventan cifras, resultados, causas ni referencias. Cuando una causa no consta documentada, se declara como "no documentada".
