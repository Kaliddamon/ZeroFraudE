# Nota 99 — Inventario de pendientes de remediación y verificación

**Fecha:** 29 de noviembre de 2026 (consolidación de C-038…C-045; C-082 se reutiliza para C-043)

**Propósito:** Inventario independiente de verificaciones y mediciones pendientes del informe final ZeroFraudE. Este documento se consulta desde `informe/main.tex` y las secciones LaTeX mediante los IDs `C-xxx` de `notas/22_registro_afirmaciones.md`. Los IDs `C-074`…`C-078` corresponden a la serie anterior; la corrida de cierre emitió `C-079`…`C-084`; el siguiente ID libre es `C-085`.

**Regla:** ninguna cifra de este documento se afirma como resultado verificado a menos que exista un artefacto de medición publicado que la respalde.

---

## 1. Estado de C-038 a C-045 (clase B, notas/21)

Convención: cada cifra declara dataset, candidato, partición y etiqueta de coste.
El dataset canónico es `fraud_detection_ml/data/raw/synthetic_transactions.csv`
(SHA-256 `c031d4b8…`); «coste supuesto» = FP=USD~5 / FN=USD~150, no validado
por C-039; «no aplica» cuando no hay importes. Test sellado sin evaluar.

| ID | Qué falta | Estado | Dataset; candidato; partición; coste | Causa / evidencia consultada | Trazabilidad | Paso para cerrar o siguiente acción |
|----|-----------|--------|--------------------------------------|------------------------------|--------------|--------------------------------------|
| C-038 | Nada para la medición controlada; queda el despliegue de perfiles. | **CERRADO** para medición controlada | Dataset canónico; base `e18` (19 features); `val_select`/`val_confirm`; coste supuesto. | 0/30.379 filas y 0/182.274 pares batch↔serving con historial no vacío; PR-AUC `val_confirm` 0,8515157→0,8567945 y coste USD~3.195→USD~2.940. `evidence/finalizacion/RM-01/comparacion_controlada.json`, `paridad_velocity.json`; estado común §2.5. | C-038 | No repetir la medición. Reconstruir perfiles persistidos y verificar fallback `recent_*` si aún aplica al despliegue `[[FALTA: reconstrucción de perfiles]]`. |
| C-039 | Costes de negocio medidos y ranking con coste validado. | **`BLOQUEADO_INPUT_EXTERNO`** | Sin dataset operativo; candidato no aplica; partición no aplica; coste no aplica. | Solo supuestos FP=USD~5/FN=USD~150 y datos sintéticos; búsqueda única del 29-11-2026 sin datos nuevos. `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md`; nota 14. | C-039 | El paquete único `RM-03-DATOS-01` debe aceptarse por AC-01…AC-11; solo después se acuerda la función de coste, se selecciona en `val_select` y se confirma en `val_confirm`. No publicar ranking como coste real. |
| C-040 | Decisión de política score→banda→acción. | **Medición CERRADA; `BLOQUEADO_DECISION_PRODUCTO`** | Dataset canónico; `s08@e18` con Platt fijado; `val_select`/`val_confirm`; coste supuesto. | Umbral 0,06146311185902115 en `val_select`; `val_confirm` 141/145/15/2763, 286 alertas, precisión 0,4930, recall 0,9038, FPR 0,04986, PR-AUC 0,852512, Brier 0,023906, coste USD~2.975; cae en MEDIUM, que serving no alerta. `RM-04/decision_rule.json`, `umbral_congelado.json`, `decision_producto_pendiente.md`. | C-040 | Producto/Riesgo, con Finanzas, responde A o B y aprueba acciones por banda. No alterar umbrales, acciones ni contrato hasta esa respuesta. |
| C-041 | Promoción a runtime y shift OOF↔serving (diagnóstico ya cerrado). | **CERRADO para diagnóstico; promoción y shift pendientes** | Dataset canónico; manifiesto canónico `s08@e18` (19 features); `val_select`/`val_confirm`; coste no aplica. | Brier 0,042936→0,023906; ECE 0,054434→0,016014 (10 bins); PR-AUC 0,852512 invariante; 2799/3064 scores (91,35 %) <0,1. `evidence/finalizacion/medicion_C041_platt_s08_e18.json`, `RM-05/distribucion_scores.json`. | C-041 | No recalibrar ni reajustar sobre `val_confirm`. Validar el shift en el camino real de serving y decidir por separado si el runtime aplica Platt (ligado a C-040). `[[FALTA: promoción y shift verificados]]`. |
| C-042 | Integración en el camino productivo y SLO (medición técnica ya cerrada). | **CERRADO para medición en runtime aislado; `BLOQUEADO_DEPENDENCIA_RUNTIME` para producción** | 240 fixtures sin etiquetas de `val_select`; `s08@e18`, manifiesto `s08_e18_lab/0.1.0`; `val_select` sin etiquetas; coste no aplica. | p50 con Platt desactivado 4.802,527/22.830,650/45.574,394 ms y activado 4.696,507/24.605,177/44.682,702 ms en concurrencia 1/5/10; 14 timeouts a 10 y sin SLO. `RM-20/integracion_s08/resultado_integracion_s08.md`, `RM-20/medicion_s08/resultados_s08.json`; bloqueo exacto en `RM-20/preflight_bloqueo.json`, `metodo_y_bloqueo.md`. | C-042 | Integrar el meta-modelo exacto en `FraudDetectionService` con manifiesto único, ejecutar la carga especificada y fijar SLO por decisión. No usar e18/3.0.0 como sustituto; no confundir con la decisión A/B de C-040. |
| C-043 | Nada para el release medido; queda medir el candidato no integrado. | **CERRADO para release 3.0.0 y alcance C-082** | Dataset canónico del manifiesto; release `3.0.0` (no `s08@e18`); sin partición (carga HTTP); coste no aplica. | 240 solicitudes/nivel a concurrencia 1/5/10, 0 errores; p50 67,776/238,501/463,607 ms; un nodo, prueba breve. `evidence/finalizacion/RM-21/validacion_C082.json`; `evidence/release_unico/rendimiento_*.json`. | C-043 | No repetir para el alcance cerrado; medir `s08@e18` como C-042 antes de atribuirle estas cifras. |
| C-044 | Nada para el factorial bajo condiciones medidas; queda la validez económica. | **CERRADO para factorial sintético** | Dataset canónico; base `e18` y tres variantes velocity/cold; `val_select`/`val_confirm`; coste supuesto. | Con velocity 24 h, ΔPR-AUC +0,042373 y coste −USD~100; sin velocity, −0,003476 y +USD~245. `RM-14/resumen_factorial.json`, `ablation_factorial.yaml`, `runs_validos/`. | C-044 | No llamar efecto aislado a e18→e18′ ni cambiar la decisión editorial; el coste empresarial depende de C-039. |
| C-045 | Baseline operativa con periodo, denominadores y etiquetas maduras. | **Instrumentación PARCIAL; `BLOQUEADO_INPUT_EXTERNO` para la baseline** | Sin dataset operativo; candidato no aplica; sin partición; coste no aplica. | Agregado LIVE compilado y verificado en código; cobertura de features y etiqueta madura devueltas como no calculables. `evidence/finalizacion/RM-22-25/instrumentacion_y_baseline.md`, `ficha_unica_insumo_operativo.md`. | C-045 | Data Engineering/Operaciones entrega tráfico, periodo, cobertura y manifiesto; Producto/Riesgo y Finanzas definen madurez y baseline versionado. No repetir búsqueda sin fuentes nuevas. |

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
C-042: sus cifras pertenecen al release servido y no se atribuyen a `s08@e18`.
La cascada de `s08@e18` sí se midió por separado en un runtime aislado de
laboratorio (`INTEGRADO_EN_LAB`, 240 solicitudes por nivel en concurrencia
1/5/10), sin que ello integre el candidato en `FraudDetectionService`/`app.py`;
ese camino conserva `BLOQUEADO_DEPENDENCIA_RUNTIME`.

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
| RM-18/RM-20 | Latencia de la cascada final s08 servida. | Medición técnica cerrada en laboratorio; integración productiva `BLOQUEADO_DEPENDENCIA_RUNTIME` | El meta exacto estaba persistido en `runs_root/fusion_studies/<base_run_id>/`; el preflight inicial revisó solo la carpeta del candidato y no envió solicitudes. La ruta aislada sí cargó base+IF+meta+Platt opcional y midió 240 solicitudes/nivel. | `evidence/finalizacion/RM-20/integracion_s08/resultado_integracion_s08.md`; `RM-20/medicion_s08/resultados_s08.json`, `preflight_s08.json`; bloqueo exacto en `RM-20/preflight_bloqueo.json`, `metodo_y_bloqueo.md` | Integrar el candidato exacto en `FraudDetectionService`, publicar manifiesto único y fijar SLO antes de atribuir latencia al camino productivo. |
| RM-19 | Costo de IF en contexto de cascada. | Sigue pendiente para la cascada final | La medición aislada existente no equivale a cascada s08 servida. | `evidence/evidence/ml/rm19_if_cost.json` (ruta verificada); C-042/RM-20 | Medir dentro de la ruta integrada una vez completada la integración productiva de C-042. |
| RM-21 | Capacidad integrada backend+ML del alcance C-043. | Medición reutilizada | C-082 satisface el criterio para release 3.0.0, no para s08 servido. | `evidence/finalizacion/RM-21/validacion_C082.json`; `evidence/release_unico/` | C-043 cerrado para release/volumen/nodo medidos. |

---

## 4. Resumen de estado (actualizado 29-11-2026)

- **Estado actualizado:** C-038 cerrado para medición controlada; `BLOQUEADO_INPUT_EXTERNO` en C-039 y en la baseline de C-045; C-040 con medición cerrada y `BLOQUEADO_DECISION_PRODUCTO`; C-041 cerrado para diagnóstico, con promoción y shift separados y pendientes; C-042 cerrado para medición en runtime aislado y `BLOQUEADO_DEPENDENCIA_RUNTIME` para el camino productivo; C-043 cerrado para release 3.0.0/alcance C-082; C-044 cerrado para factorial sintético con coste supuesto; C-045 con instrumentación parcial y baseline bloqueada.
- **C-082:** rendimiento integrado backend+ML verificado para release `3.0.0`, 240 solicitudes por concurrencia 1/5/10, 0 errores, un nodo y prueba breve; evidencia reutilizada para cerrar C-043 en ese alcance. No se atribuye a `s08@e18` ni al release remediado.
- **Carga mixta verificada:** Sí, con artefactos `3.0.0` (C-076 y C-077); una corrida nocturna con confusor documentado y una sensibilidad diurna. No se interpreta como estimación de falsos positivos.
- **Artefactos de evidencia publicados (rutas verificadas el 29-11-2026):** `evidence/release_unico/` (manifiesto, trazas, capturas de interfaz, método y resultados de rendimiento, verificación de referencias; C-079…C-083); `evidence/e2e_v3_0_0_cierre/e2e_01`…`e2e_09_resumen.json`, `tablero_dashboard.png`, `tablero_captura.json` y `rendimiento_integrado_v3_0_0.json` (C-074/C-075); `evidence/e2e_v3_0_0_cierre/mixto/mix_01`…`mix_09_resumen.json`, `mixd_01`…`mixd_09_resumen.json`, `mix_tablero_dashboard.png`, `mix_tablero_captura.json` y `rendimiento_mixto_v3_0_0.json` (C-076/C-077/C-078); `evidence/evidence/ml/rm19_if_cost.json` (RM-19 aislado), `evidence/evidence/ml/rm20_latency.json` (RM-20 con 100 errores, no válido), `evidence/evidence/ml/rm21_capacity.json` (RM-21 solo servicio ML), `fraud_detection_ml/experiments/lab_runs/rm04_decision_rule/rm04_decision_rule.json` (RM-04 laboratorio e18, no release remediado). Las tres rutas citadas antes como `evidence/ml/...` se corrigieron a `evidence/evidence/ml/...` después de verificar los archivos.
- **Artefactos de cierre C-038…C-045:** `evidence/finalizacion/RM-01/`, `RM-03/inputs_negocio_requeridos.md`, `RM-04/`, `RM-05/`, `RM-14/`, `RM-20/integracion_s08/` y `RM-20/medicion_s08/`, `RM-21/`, `RM-22-25/` y `estado_cierre.md`. No se generaron cifras para C-039 ni para la baseline de C-045; C-042 sí tiene cifras de la medición en runtime aislado, no del camino productivo.

---

## 3. Consolidación del 30-11-2026 (ensayo v2 y shadow)

| ID | Qué falta | Estado | Evidencia | Paso siguiente |
|----|-----------|--------|-----------|----------------|
| C-085 | Ensayo local v2 completo bajo carga | **CERRADO** | `evidence/produccion/ensayo_local_v2_20261130/resultado_ensayo_v2.json`: 13/13 pasos, 0 incidencias, hashes invariantes, kill switch bajo carga documentado (`HAL-KS-01`). | No repetir. Conservar evidencia. |
| C-086 | Paquete de shadow run | **PREPARADO; AUTORIZACIÓN PENDIENTE** | `evidence/produccion/cierre_modelo_s08/shadow/` (alcance, periodo, hashes, capacidad, métricas, etiquetas, detención, no efecto, datos permitidos). | Autorización explícita del responsable nominal + `D-POL-01` + `C-040` + gobernanza. |
| C-087 | Validación predictiva con datos reales maduros | **`BLOQUEADO_INPUT_EXTERNO`** | `validacion_real/resultado_busqueda_y_bloqueo.json`; sin paquete confirmatorio. | Recepción de `RM-03-DATOS-01` o autorización de recolección prospectiva. |
| C-088 | Decisión de política C-040 (A/B) | **`BLOQUEADO_DECISION_PRODUCTO`** | `ficha_decision_C040.md`; umbral 0,06146311185902115 en `val_select`. | Producto/Riesgo, con Finanzas, responde A o B. |

**Nota:** Este documento no modifica `zerofraude-informes/fuentes/` (solo lectura). No se inventan cifras, resultados, causas ni referencias. Cuando una causa no consta documentada, se declara como "no documentada".
