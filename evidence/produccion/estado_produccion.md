# Estado de preparación para integración, piloto y operación — ZeroFraudE

**Fecha:** 29 de noviembre de 2026.
**Pregunta que responde este archivo:** ¿qué versión concreta tiene evidencia suficiente para pasar a integración técnica, piloto controlado u operación general?
**Regla de lectura:** se mantienen tres planos separados: (1) medición aislada de laboratorio de `s08@e18`, (2) release `3.0.0`, (3) servicio productivo. Una cifra de un plano no se traslada a otro.
**Estado global:** `SIN DECISIÓN OPERATIVA`. No se declara listo para piloto ni para operación general. No se ha ejecutado carga, modificado `serving`, reentrenado ni recalibrado nada. El SLO del piloto está congelado como `PROPUESTO` (`SLO-PILOTO-S08-2026-11-29`, §4.1); no equivale a aprobación de `D-SLO-01`. **RM-30:** `DIAGNÓSTICO SIN SLO APROBADO`, sin ejecución: no se envió tráfico porque las puertas 1–3 están abiertas (§5.1). **Validación predictiva de producción:** `BLOQUEADO_INPUT_EXTERNO` (`VAL-PROD-S08-2026-11-29`, §5.2); no hay conjunto etiquetado externo y no se han leído etiquetas nuevas.

| Puerta | Estado inicial |
|---|---|
| `INTEGRACIÓN TÉCNICA` | `BLOQUEADO_DEPENDENCIA_RUNTIME` en el camino productivo; `INTEGRADO_EN_LAB` solo en la ruta aislada [C-042]. |
| `PILOTO CONTROLADO` | No iniciada: sin integración del candidato exacto, sin SLO aprobado, sin plan de reversión verificado y sin decisión de política resuelta [C-040, C-042]. |
| `OPERACIÓN GENERAL` | No procedente: costes supuestos, línea base bloqueada y datos operativos ausentes [C-039, C-045]. |

La adopción editorial de `s08@e18` y la inclusión de `is_cold_start` en el vector del modelo base son decisiones del autor (`[AUTOR-DEC-B]`, `[AUTOR-DEC-A]`), registradas en `zerofraude-informes/informe/secciones/decisiones.tex`. No son aprobación de Producto/Riesgo ni autorización de producción.

---

## 1. Identidad exacta del candidato y del entorno medido

| Campo | Valor verificado | Trazabilidad |
|---|---|---|
| Candidato | `s08@e18` | `evidence/finalizacion/manifiesto_candidato.md`, SHA-256 `beb2cd7b1426126392370cecd44f2010b23359eabb398c311ec11f62193224a9` |
| Run | `s08_meta_logistic_oof__63aa74ef74ed` | `RM-20/medicion_s08/metodo_s08.json`, SHA-256 `bdd2ac4b6320eb5e9ea669af26dc5fba4e0dd81d883edf7e4b69f1995727bbd7` |
| `config_hash` | `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` | ídem; `RM-20/integracion_s08/resultado_integracion_s08.md` |
| Base | `e18_conf_full_hygiene__96463c5d184b`, `config_hash` `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` | ídem |
| Dataset canónico | `synthetic_transactions.csv`, SHA-256 `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` | `evidence/finalizacion/estado_cierre.md`, SHA-256 `778d23ba2a2ee227125f08ac1b62f6272fc1df60bdc8c1a1e633df8c79b14a32` |
| Semilla | `42` | ídem |
| Artefacto aislado | `s08_e18_lab/0.1.0`, `status=LAB_ONLY_NOT_PRODUCTION_POLICY`, `production_policy_active=false` | `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/manifest.json`, SHA-256 `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` |
| Módulo aislado | `fraud_detection_ml/src/inference/lab_s08_runtime.py` | SHA-256 `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c` [C-042] |
| Componentes | base `a0de9bb0…`, IF `7a8e147e…`, meta `cc4ddf44…`, Platt `7952b11e…` | hashes completos en `RM-20/integracion_s08/resultado_integracion_s08.md` |
| Umbrales servidos | `thresholds.json` v3.1.1: `0,05 / 0,25 / 0,50`, `anomaly_alert=0,70` | `fraud_detection_ml/configs/thresholds.json`, SHA-256 `cf27a9bad7edce573c7ef186812fca52b3caff329ddf3ce00be9f2e076945af7` |
| HEAD actual / HEAD de la medición | `8483830864b13e66f75f3e55051bb5e28501bb2a` / `3fa583fd535b0ac10b7a715576670ff5b2d07bb0` | `git rev-parse HEAD` local; `RM-20/medicion_s08/metodo_s08.json` |

---

## 2. Estado inicial por dimensión

Cada fila declara criterio, alcance, limitación y una única acción siguiente. Ninguna de esas acciones se ejecutó al redactar este archivo.

| Dimensión | Estado | Ruta / versión o hash | Criterio que falta o se cumplió | Alcance y limitación | Siguiente acción única |
|---|---|---|---|---|---|
| Identidad del candidato | Identidad fijada; sin promoción productiva | `manifiesto_candidato.md`; `s08_e18_lab_0.1.0/manifest.json` `27512071…` [C-042] | Servir el run exacto con manifiesto verificado | Laboratorio con 19 features; no equivale a release desplegado | Mantener la identidad congelada en cualquier cambio posterior |
| Integración en el camino productivo | `BLOQUEADO_DEPENDENCIA_RUNTIME` | `evidence/finalizacion/RM-20/preflight_bloqueo.json` `a1b88ca6…`; `metodo_y_bloqueo.md` `ad5aaa63…` | `FraudDetectionService`/`app.py` deben cargar y exponer el candidato exacto | `service.py` SHA-256 `a7cd7f60…` produce 25 features; el candidato usa 19; `is_cold_start` no está en el vector de 25; `app.py` SHA-256 `6ade9e97…` no registra la ruta aislada | Autorizar e implementar la integración en una versión con manifiesto, sin tocar umbrales hasta resolver C-040 |
| Paridad y shift | `INTEGRADO_EN_LAB`; `SHIFT_OOF_SERVING_GRAVE` como impedimento de promoción | `RM-20/integracion_s08/resultado_integracion_s08.md` `3d353ca5…` | Igualdad de cómputo y distribución OOF↔serving | 240/240 fixtures reproducen `predictions_val.csv` (`max_abs_diff=1.1102230246251565e-16`), pero 240/240 `fraud_probability` difieren en serving; `delta_p95=-0,994885…`, `delta_frac_bin0=+0,132032…` | Medir el shift pareado después de integrar el candidato exacto, con criterio congelado antes de mirar `val_confirm` |
| Calibración Platt | Medición diagnóstica cerrada; promoción `NO` | `RM-05/platt_s08_e18.joblib` `7952b11e…`; `estado_cierre.md` §C-041 | Validar shift y decidir si `runtime` aplica el calibrador | Brier `0,042936→0,023906`, ECE `0,054434→0,016014`, PR-AUC invariante `0,852512`; cargado en laboratorio pero `enabled=false`; 91,35 % de scores calibrados en `[0,0,1)` | Esperar la respuesta A/B de C-040; solo con A, promover el artefacto ya medido sin recalibrar |
| Política de decisión | `BLOQUEADO_DECISION_PRODUCTO` | `RM-04/decision_producto_pendiente.md` `296e5555…`; `decision_rule.json` `c3562adb…` | Una respuesta A o B con acciones por banda aprobadas | Serving clasifica `risk_score` crudo con v3.1.1 y alerta solo HIGH/CRITICAL; regla calibrada `≥0,06146311185902115` cae en MEDIUM y no está desplegada; no hay bloqueo automático | Emitir la respuesta única A o B de la ficha C-040 |
| Perfiles y velocity | Paridad de semántica cerrada; persistencia de serving pendiente | `estado_cierre.md` §2.5; `artifacts/3.0.0/behavior_profiles.pkl` `6cacf472…` | Reconstruir perfiles con `velocity_*` para sustituir el fallback | 4.994 de 4.995 perfiles servidos caen en `recent_*`; la medición controlada usa historial igualado y no implica estado desplegado | Reconstruir los perfiles versionados fuera de la ruta de petición |
| Latencia de `s08@e18` | **Medición cerrada en runtime aislado; integración y medición del servicio productivo pendientes** [C-042] | `RM-20/medicion_s08/resultado_medicion_s08.md` `238e4146…`; `resultados_s08.json` `deedf343…` | Definir y aprobar un SLO antes de emitir juicio de aceptabilidad | p50 ≈ `4,7–4,8 s` a concurrencia 1; p95 c10 `54.033,807 ms` (Platt off) y `56.828,972 ms` (Platt on); 14 `ReadTimeout` de cliente a 60 s; sin etiquetas y sin SLO aprobado | No repetir la corrida aislada; aprobar primero el presupuesto de latencia y el pico de tráfico |
| Carga y capacidad | Cerrado solo para release `3.0.0` / C-082 | `estado_cierre.md` §C-043; `arquitectura.tex` líneas 105–111 | Medir capacidad del candidato integrado bajo tráfico declarado | Un nodo, 240 solicitudes por nivel; p50 `67,776 / 238,501 / 463,607 ms` a concurrencia `1/5/10` y 0 errores; pertenecen a `3.0.0`, no a `s08@e18`; no estiman carga sostenida | Diseñar el piloto con pico real declarado, sin reutilizar C-082 como sustituto |
| Observabilidad y línea base | Instrumentación parcial; `baseline BLOQUEADO_INPUT_EXTERNO` | `RM-22-25/instrumentacion_y_baseline.md`; `ficha_unica_insumo_operativo.md` `26b22c72…` [C-045] | Periodo, denominadores, cobertura y etiquetas maduras representativas | Agregados LIVE verificados en código; cobertura de features y etiqueta madura no calculables; tasas sin denominador se devuelven nulas, nunca cero | Entregar la ficha única de insumo operativo de RM-22-25 |
| Costes de negocio | `BLOQUEADO_INPUT_EXTERNO` | `RM-03/inputs_negocio_requeridos.md` `9de87540…`; `estado_cierre.md` §3 [C-039] | Paquete `RM-03-DATOS-01` aceptado según AC-01…AC-11 | `FP=USD~5 / FN=USD~150` son supuestos; no hay coste horario, tiempo de revisión, pérdidas netas ni acciones ejecutadas por banda | Recibir el paquete único `RM-03-DATOS-01` completo |
| Reversibilidad y salud del release | Ausente en la auditoría de referencia | `zerofraude-informes/fuentes/production_readiness_audit.md` `3c0c6a0e…`, §F.1 ítems 2–9 | Separar estado de versión y disponer de rollback sin arrastrar estado | `behavior_profiles.pkl` comparte directorio y versión con el modelo; escritura in situ sin lock; no hay verificación de digest en `load()`; rollback limpio declarado ausente | Diseñar el esquema de versión/estado y la prueba de reversión antes de cualquier piloto |

---

## 3. Decisiones pendientes

No hay decisión operativa tomada por este trabajo. Las decisiones del autor ya registradas no se cuentan aquí.

| ID | Decisión pendiente | Responsable | Estado |
|---|---|---|---|
| `D-POL-01` | Responder A o B a la ficha C-040, con acciones aprobadas por banda | Producto y Riesgo; Finanzas si se evalúa A | `BLOQUEADO_DECISION_PRODUCTO` |
| `D-PROM-01` | Autorizar la integración técnica de `s08@e18` con Platt desactivado y contrato actual sin modificar | Para la autorización operativa: Producto/Riesgo con Ingeniería (pendiente). La decisión académica corresponde al autor del proyecto | **Opción A del autor registrada** el 29-11-2026 en `evidence/produccion/decision_candidato.md`: candidato para el piloto y autorización para integrar el contrato de 19 features, IF y meta-modelo. No ejecutada; no equivale a aprobación de Producto/Riesgo ni a uso con transacciones reales; no resuelve C-040 ni la paridad `BLOQUEADO` [C-042] |
| `D-SLO-01` | Declarar presupuesto p50/p95 y pico de tráfico real | Producto | `PROPUESTO` congelado en `slo_congelado.json` / `slo_congelado.md` (`SLO-PILOTO-S08-2026-11-29`, 29-11-2026); **aprobación pendiente**, ver §4.1 |
| `D-ENV-01` | Proveedor/entorno, volumen y origen de tráfico autorizado para piloto | Producto/Ingeniería | Pendiente (`DEPLOYMENT.md` §9, SHA-256 `ba484c4b…`) |
| `D-CAL-01` | Promover o no Platt a `runtime` y validar shift OOF↔serving | Producto/Riesgo + Ingeniería | Subordinada a `D-POL-01` [C-041] |
| `D-PERF-01` | Reconstruir perfiles con `velocity_*` | Ingeniería/Data | Pendiente [C-038] |
| `D-DAT-01` | Entregar y aceptar `RM-03-DATOS-01` | Operaciones, Finanzas, Riesgo, Producto, Data Engineering | Pendiente [C-039] |
| `D-BASE-01` | Aprobar fuente, periodo, cobertura y reglas de maduración de la línea base | Data Engineering/Operaciones con Producto/Riesgo y Finanzas | Pendiente [C-045]; bloquea también la validación predictiva, ver §5.2 |
| `D-REL-01` | Aprobar el diseño de reversión y separación estado/versión | Ingeniería/Riesgo | Pendiente (auditoría §F.1) |

---

## 4. Conflicto de requisitos de latencia y propuesta técnica

Existen requisitos declarados incompatibles entre sí. Se citan todos; ninguno se reemplaza silenciosamente.

| Fuente | Valor declarado | Estado | Tratamiento en este archivo |
|---|---|---|---|
| `README.md` `edaf0e41…` y `docs/model-card.md` `0068c371…` | `p95 < 25 ms` como objetivo de arquitectura; en la model card figura como no medido empíricamente | Objetivo documentado, sin evidencia de aprobación como SLO operativo | Se conserva como requisito citado |
| `zerofraude-informes/fuentes/production_readiness_audit.md` `3c0c6a0e…`, §B.5.1 | «presupuesto razonable» de `50 ms` | Referencia de auditoría [AR-07], no SLO aprobado | Se conserva como hallazgo, no como umbral de aceptación |
| `zerofraude-informes/fuentes/remediation_roadmap.md` `66b33ede…`, E-13 | No existe objetivo de latencia ni pico de tráfico declarado; exige presupuesto p50/p95 y pico real | Hueco de medición [DOCUMENTADO] | Se mantiene abierto |
| `DEPLOYMENT.md` `ba484c4b…`, §9.6 | «Presupuesto de latencia aceptable: p50/p95 objetivo en producción» | Decisión previa al despliegue, pendiente | Se mantiene pendiente |
| `RM-20/medicion_s08/metodo_s08.json` `bdd2ac4b…` | `slo: no definido; no se emite juicio de aceptabilidad` | Hecho de la medición [C-042] | No se convierte en aprobación ni en rechazo |

Propuesta técnica para el piloto síncrono. **Todos los renglones están marcados `PROPUESTA TÉCNICA NO APROBADA`.** No se han fijado después de mirar C-042 para hacerlo pasar ni se usan para reclasificar esa medición; requieren aprobación de `D-SLO-01` antes de diseñar cualquier prueba.

| Parámetro | Valor propuesto | Estado |
|---|---|---|
| p95 | `≤ 1 s` | `PROPUESTA TÉCNICA NO APROBADA` |
| p99 | `≤ 2 s` | `PROPUESTA TÉCNICA NO APROBADA` |
| Errores y timeouts | `≤ 0,5 %` | `PROPUESTA TÉCNICA NO APROBADA` |
| Duración a carga prevista | `30 minutos` | `PROPUESTA TÉCNICA NO APROBADA` |
| Pico | `2×` la carga prevista declarada | `PROPUESTA TÉCNICA NO APROBADA` |

La propuesta de `1 s` no sustituye los objetivos de `25 ms` ni el presupuesto de `50 ms` citados arriba. Si Producto aprueba un valor distinto, el aprobado prevalece y este cuadro queda como propuesta no aprobada.

### 4.1. SLO congelado antes de cualquier medición nueva

Se congeló `SLO-PILOTO-S08-2026-11-29` en `evidence/produccion/slo_congelado.json` y `slo_congelado.md`, con **estado `PROPUESTO`**, fecha 29-11-2026 y responsable Producto (dueño de `D-SLO-01`; nombre de persona `[[FALTA: nombre del responsable de Producto]]`). No hay requisito aprobado que lo eleve a `APROBADO`.

El documento fija, antes de observar nuevas mediciones: inicio y fin de la latencia en el socket del servidor con `monotonic_ns()`; inclusión de preparación, modelos, política, serialización y escritura local, con exclusión explícita del tránsito de red y del cliente; éxito `201 ANALYZED` (y `200` de replay), con `202 PENDING_ANALYSIS` contado en el presupuesto de errores del SLO síncrono; tratamiento de timeouts, reintentos internos y del reaper, calentamiento y datos inválidos; percentiles `nearest-rank` sobre todas las solicitudes admitidas; criterio de detención normal y anticipada; y los campos de carga, concurrencia, tamaño, distribución, hardware, versiones, instancias y deadline que permanecen como `[[FALTA: …]]` por no estar declarados.

La alternativa basada en el contrato real queda registrada pero **no elegida**: `202` como éxito de la respuesta síncrona y finalización asíncrona como SLO separado, con dependencia de `D-POL-01` y de una versión de contrato publicada.

Mientras el estado sea `PROPUESTO`: se permite benchmark **diagnóstico**; se prohíbe emitir «cumple SLO», usarlo como puerta de piloto o cambiar el criterio después de la prueba. Las cifras de C-042 y C-043 no se usaron para elegir los umbrales aquí congelados.

---

## 5. Matriz de puertas

| Puerta | Criterios de entrada | Evidencia requerida | Criterio de salida | Condición de detención |
|---|---|---|---|---|
| `INTEGRACIÓN TÉCNICA` | Identidad `s08@e18` congelada; `D-PROM-01` autorizado; C-040 resuelta o política inactiva formalmente mantenida; sin cambio de umbrales por este trabajo | `FraudDetectionService`/`app.py` cargando el manifiesto `27512071…` y los hashes de componentes; contrato 19 features o adaptación documentada; prueba de 240 fixtures sin etiquetas con paridad verificada; medición de shift pareado; hashes antes/después; `val_confirm` no usado para seleccionar | Candidato exacto servido por la ruta productiva en versión con manifiesto; `/ready` acorde; sin errores en humo; shift cuantificado y sin `SHIFT_OOF_SERVING_GRAVE` sin resolver | Desajuste de hash o contrato; `app.py` sin ruta registrada; shift grave sin dar por cerrado; uso de `val_confirm` para escoger; apertura del test sellado |
| `PILOTO CONTROLADO` | Puerta anterior cerrada; `D-SLO-01` aprobado; `D-ENV-01` con volumen y origen de tráfico; `D-REL-01` con prueba de reversión; monitorización C-045 con denominadores aceptada; la línea base completa se exige solo para operación general | Prueba de `30 min` a carga prevista y pico aprobado; p95/p99/errores/timeouts con el SLO aprobado; agregados C-045 con cobertura y denominadores; capacidad de cola de alertas; manifiesto desplegado; bitácora de reversión | SLO aprobado cumplido; sin timeouts fuera del umbral aprobado; distribución de score sin shift no explicado; monitorización usable; reversión ejecutada con éxito; decisión escrita de avance | Incumplimiento del SLO aprobado; errores/timeouts por encima del umbral aprobado; cola de revisión saturada; cobertura o calidad de datos insuficiente; cambio de política sin aprobación |
| `OPERACIÓN GENERAL` | Piloto cerrado con evidencia aceptada; `D-POL-01`, `D-DAT-01`, `D-BASE-01` y `D-REL-01` resueltos; contrato y versión de política publicados | Paquete `RM-03-DATOS-01` aceptado; línea base versionada; función de coste aprobada y umbral seleccionado una vez en `val_select` y confirmado una vez en `val_confirm`; métricas de operación sostenida; validación independiente del conjunto sintético (`VAL-PROD-S08-2026-11-29`, actualmente `BLOQUEADO_INPUT_EXTERNO`, §5.2) | Aprobación explícita de Producto/Riesgo; política y contrato versionados; sin `[[FALTA: …]]` en insumos críticos; monitorización y reversión operativas | Uso de costes supuestos o datos sintéticos como evidencia de negocio; línea base ausente; política no aprobada; test sellado utilizado; regressiones de latencia o errores frente al SLO aprobado |

Nota de alcance: la operación general no se declara con dataset sintético, costes supuestos ni línea base inexistente. Las banderas `[[FALTA: …]]` de las fichas citadas permanecen abiertas. El SLO congelado en §4.1 está en estado `PROPUESTO`: no habilita la puerta `PILOTO CONTROLADO`, que sigue exigiendo `D-SLO-01` aprobado.

### 5.1. RM-30 — prueba de carga integrada no ejecutada

**Estado RM-30:** `DIAGNÓSTICO SIN SLO APROBADO` (**sin corrida**). No se declara `CUMPLE` ni `NO CUMPLE`; no se emite juicio de calidad predictiva.

| Puerta exigida al prompt | Resultado | Evidencia |
|---|---|---|
| Paridad verificada | Abierta: `BLOQUEADO` / pendiente | `paridad/contrato_y_diferencias.md` §§4–7 |
| Candidato exacto integrado; manifiesto coincide con código desplegado | Abierta: integración no iniciada, sin manifiesto de serving | `integracion_bloqueo.md` §§1–3 |
| Política aplicada corresponde a decisión registrada | Abierta: `BLOQUEADO_DECISION_PRODUCTO`, cambio `NO AUTORIZADO` | `RM-04/ficha_decision_C040.md` §§1–3 |
| SLO congelado | Cerrada como `PROPUESTO`, no aprobado | `slo_congelado.json` / `.md` §4.1 |

Al fallar tres de las cuatro condiciones, no se construyó imagen, no se inició servidor, no se enviaron solicitudes y no se repitió RM-20 ni C-082. El protocolo preparado, los contadores en cero, los campos de métrica en `null`, los hashes calculados y los directorios vacíos de crudos y logs están en `evidence/produccion/RM-30/`. Si en el futuro se ejecuta con SLO todavía `PROPUESTO`, toda salida debe etiquetarse como diagnóstico; si el SLO se aprueba, el protocolo completo se aplica sin cambiar criterios y una optimización crea nueva versión/hash.

### 5.2. Validación predictiva de producción — sin conjunto confirmatorio

**Estado:** `BLOQUEADO_INPUT_EXTERNO` (`VAL-PROD-S08-2026-11-29`). No se declara `APROBADO` ni `FALLIDO`: no hay medición confirmatoria que sostenga cualquiera de los dos juicios.

No existe evidencia de un conjunto etiquetado independiente, representativo y temporalmente posterior con etiquetas maduras y procedencia verificable. Los únicos datos disponibles son el dataset sintético canónico (`c031d4b8…`), sus particiones `val_select`/`val_confirm` y fixtures sin etiquetas. La ficha única `FICHA-C045-OPERATIVO-UNICO` sigue `SIN DATOS`: fuente, periodo, denominador, cobertura, definición de fraude, regla de maduración, exclusiones, prevalencia y hash permanecen `[[FALTA: …]]`, `null` o `NO_CALCULABLE`. La búsqueda operativa ya estaba cerrada (`RM-22-25/instrumentacion_y_baseline.md` §6) y no se reabrió. Paridad e integración siguen bloqueadas (§5.1), por lo que tampoco hay versión desplegada del candidato exacto a la que atribuir la validación.

Se congelaron antes de cualquier lectura de etiquetas: candidato `s08@e18`, Platt de `RM-05`, umbral `0,06146311185902115`, bandas 0,05/0,25/0,50 y decisión de política pendiente. Los hashes están en `evidence/produccion/validacion_predictiva/hashes.json`; los criterios y el paquete mínimo en `criterios.json` y `bloqueo_input_externo.md`. No se abrió el test sellado, no se releýó `val_confirm` para ajustar, no se simuló tráfico etiquetado, no se presentó el dataset sintético como validación real y no se recalibró ni movió umbral alguno. No se reportan PR-AUC, precisión, recall, FPR, matriz de confusión, Brier, ECE ni intervalos: no hay conjunto ni etiquetas leídas.

Siguiente acción única: Data/Operaciones entrega el paquete mínimo versionado con responsable real, fecha y hash; después se fijan criterios de aceptación antes de leer etiquetas y se evalúa una sola vez. Cualquier recalibración exigiría datos de ajuste separados y otra confirmación independiente.

---

## 6. Pruebas ya realizadas que no deben repetirse como evidencia nueva

| Elemento | Regla de no repetición | Trazabilidad |
|---|---|---|
| Semántica de velocity y paridad batch↔serving | No repetir la medición controlada; solo se revisaría si se reconstruyen perfiles, lo cual es una tarea de despliegue distinta | `estado_cierre.md` §2 [C-038] |
| Selección y confirmación de Platt / umbral congelado | No recalibrar ni reajustar; `val_confirm` no se usa para seleccionar | `RM-04/umbral_congelado.json` `fd28a938…`, `decision_rule.json` [C-040, C-041] |
| Medición de latencia con `s08_e18_lab/0.1.0` | No repetir la misma ruta aislada con los mismos artefactos; no reutilizarla como medición del servicio productivo | `RM-20/medicion_s08/` [C-042] |
| Carga integrada C-082 / C-043 de `3.0.0` | No repetirla ni atribuirla a `s08@e18`; cubre solo release medido, un nodo y 240 solicitudes por nivel | `estado_cierre.md` §C-043 [C-082, C-043] |
| Intentos fallidos de RM-20 por URL relativa y `rm20_latency.json` con 100 errores | Conservar como fallidos y excluir; no repetirlos ni contarlos como resultados válidos | `RM-20/medicion_s08/incidencias_s08.json`; `estado_cierre.md` §4 |
| Test sellado | No abrir ni evaluar | `evaluated: false` en todos los artefactos citados |

---

## 7. Registro de ejecución de este archivo

- No se envió tráfico de carga, no se inició servidor productivo ni se llamó al endpoint integrado.
- No se modificaron `fraud_detection_ml/src/inference/service.py`, `app.py`, `configs/thresholds.json`, `configs/risk_fusion.yaml`, perfiles ni artefactos de `3.0.0`.
- No se reentrenó ni recalibró `s08@e18`, Platt ni umbral alguno; no se usó `val_confirm` para selección.
- No se editaron `zerofraude-informes/fuentes/`, notas ni informe.
- Los cambios preexistentes del árbol de trabajo se dejaron intactos.
- Congelación del SLO (esta tarea): se crearon `slo_congelado.json` y `slo_congelado.md` con estado `PROPUESTO`, responsable Producto y fecha 29-11-2026; se actualizaron §3, §4.1, §5 y este registro. No se envió carga, no se fijaron los campos `[[FALTA: …]]` con mediciones previas y no se emitió «cumple SLO».
- Registro de bloqueo de esta tarea: `evidence/produccion/integracion_bloqueo.md`. La integración de `s08@e18` en `FraudDetectionService`/`app.py` no se inició porque el Prompt 1 dejó la paridad `BLOQUEADO`/pendiente (`paridad/contrato_y_diferencias.md`, §4–§7) y el Prompt 2 dejó `BLOQUEADO_DECISION_PRODUCTO` con cambio de política `NO AUTORIZADO`. No se creó manifiesto de serving, no se copiaron artefactos, no se ejecutaron pruebas dirigidas, no se entrenó ni recalibró y no se declaró listo para piloto ni operación general.
- Siguiente acción única global: resolver las dos condiciones previas a cualquier integración —cerrar la verificación de paridad del Prompt 1 con `PARIDAD VERIFICADA` y obtener la respuesta A o B de `D-POL-01` en la ficha C-040, sin inventar aprobación—. La autorización de integración `D-PROM-01` se registra después como decisión separada.
- Decisión del autor (esta tarea): creada `evidence/produccion/decision_candidato.md` con la opción A —`s08@e18` como candidato al piloto e integración de su contrato de 19 features, IF y meta-modelo—, responsable académico y fecha 29-11-2026. Actualizada la fila `D-PROM-01` de §3. No se integró ni ejecutó nada: no se tocó código de serving, modelo, umbrales, calibrador ni acciones; C-040 sigue sin respuesta y la paridad sigue `BLOQUEADO`. El responsable nominal queda como `[[FALTA: nombre del autor]]`.
- Acción específica de esta puerta: Producto debe aprobar o corregir `SLO-PILOTO-S08-2026-11-29` en `D-SLO-01`, incluyendo carga, concurrencia, entorno y deadline; hasta entonces solo se admite benchmark diagnóstico.
- RM-30 (tarea anterior): se comprobaron las cuatro puertas; al fallar paridad, integración y decisión de política, **no se ejecutó la prueba**. Se creó `evidence/produccion/RM-30/` con `metodo.md`, `resultados.json`, `hashes.json` y los directorios `crudos/` y `logs/` vacíos con su `README.md`. `requests_sent=0`, métricas `null`, sin declaración de cumplimiento y sin evaluación de calidad predictiva. Estado asignado: `DIAGNÓSTICO SIN SLO APROBADO` sin corrida (§5.1).
- Validación predictiva (esta tarea): se comprobó la existencia del conjunto confirmatorio y no se encontró. Se creó `evidence/produccion/validacion_predictiva/` con `bloqueo_input_externo.md`, `criterios.json` y `hashes.json`; estado `BLOQUEADO_INPUT_EXTERNO` (§5.2). No se abrió el test sellado, no se usó `val_confirm` para ajustar, no se simuló tráfico etiquetado y no se recalibraron umbrales. Los hashes de modelo, calibrador y bandas se congelaron antes de leer etiquetas externas.
