# Estado de preparación para integración, piloto y operación — ZeroFraudE

**Fecha:** 29 de noviembre de 2026.
**Pregunta que responde este archivo:** ¿qué versión concreta tiene evidencia suficiente para pasar a integración técnica, piloto controlado u operación general?
**Regla de lectura:** se mantienen tres planos separados: (1) medición aislada de laboratorio de `s08@e18`, (2) release `3.0.0`, (3) servicio productivo. Una cifra de un plano no se traslada a otro.
**Estado global:** `SIN DECISIÓN OPERATIVA`. No se declara listo para piloto ni para operación general. No se ha ejecutado prueba de carga ni tráfico de benchmark; la integración técnica en `serving` está registrada en §2 y no se reentrenó ni recalibró nada. La revisión `[PERF-REV-01]` (§10) solo cargó procesos aislados con copias temporales para verificar activación y reversión. El SLO del piloto está congelado como `PROPUESTO` (`SLO-PILOTO-S08-2026-11-29`, §4.1); no equivale a aprobación de `D-SLO-01`. **RM-30:** `BLOQUEADO` (reevaluación del 29-11-2026, §5.1): no se envió tráfico porque RM-30 no está `PREPARADO` y falta la decisión operativa sobre perfiles/reversión. Estado histórico `DIAGNÓSTICO SIN SLO APROBADO` sin corrida. **Validación predictiva de producción:** `BLOQUEADO_INPUT_EXTERNO` (`VAL-PROD-S08-2026-11-29`, §5.2; RM-31); no hay conjunto etiquetado externo, no hay fuentes nuevas desde el corte `VERIF-OPER-UNICA-20261129` y no se han leído etiquetas nuevas. **C-040/RM-04:** `BLOQUEADO_DECISION_PRODUCTO` (§11). No hay decisión escrita posterior con responsable, fecha, opción A/B, acciones por banda y alcance operativo; la integración de `s08@e18` conserva Platt desactivado y no autoriza el calibrador, el umbral de laboratorio ni alertas MEDIUM. **RM-32:** `NO LISTO` (indicadores dirigidos, §12): `26` indicadores pre-registrados (`11 OK`, `6 NO LISTO`, `7 PENDIENTE`, `2 BLOQUEADO_INPUT_EXTERNO`). La reversión, el fail-safe de hash/variante, el readiness y la trazabilidad pasan, pero hay defectos en la ruta de error, ausencia de timeout/admisión, superficie ML sin control de acceso, sin retención y logs de `current` con datos de petición. No se envió carga, no se emitió juicio de SLO ni de calidad predictiva.

| Puerta | Estado inicial |
|---|---|
| `INTEGRACIÓN TÉCNICA` | `INTEGRADO EN SERVICIO (NO PILOTO)` verificado en §§2 y 8; el estado anterior `BLOQUEADO_DEPENDENCIA_RUNTIME`/`INTEGRADO_EN_LAB` quedó obsoleto. Falta aprobación operativa `D-PROM-01` y cierre de `D-REL-01`; RM-32 confirma el build exacto sin habilitar piloto [C-042, C-045]. |
| `PILOTO CONTROLADO` | No iniciada: integración técnica verificada, pero sin SLO aprobado, sin aprobación operativa del plan de reversión y sin decisión de política resuelta [C-040, C-042, D-REL-01]. |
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
| HEAD actual / HEAD de la medición | `0e1c44d007eb71d55affe229f3eefa9dd7d6670b` / `3fa583fd535b0ac10b7a715576670ff5b2d07bb0` | `git rev-parse HEAD` local; `RM-20/medicion_s08/metodo_s08.json`; §13 |

---

## 2. Estado inicial por dimensión

Cada fila declara criterio, alcance, limitación y una única acción siguiente. Ninguna de esas acciones se ejecutó al redactar este archivo.

| Dimensión | Estado | Ruta / versión o hash | Criterio que falta o se cumplió | Alcance y limitación | Siguiente acción única |
|---|---|---|---|---|---|
| Identidad del candidato | Identidad fijada; sin promoción productiva | `manifiesto_candidato.md`; `s08_e18_lab_0.1.0/manifest.json` `27512071…` [C-042] | Servir el run exacto con manifiesto verificado | Laboratorio con 19 features; no equivale a release desplegado | Mantener la identidad congelada en cualquier cambio posterior |
| Integración en el camino productivo | `INTEGRADO EN SERVICIO (NO PILOTO)` | `evidence/produccion/integracion_s08/resultado_integracion_paridad.json` `4d21a1d0…`; `candidate_s08.py` `f0f0dbb4…`; `service.py` `301dd111…`; `app.py` `8b11ef5f…` | `FraudDetectionService`/`app.py` cargan el manifiesto congelado por variante explícita `s08@e18`; hash incorrecto o variante desconocida fallan sin fallback | El candidato se carga solo por selección explícita (`MODEL_VARIANT=s08@e18`, default seguro `current`); Platt y regla de laboratorio permanecen inactivos; la política servida (pesos, bandas, umbrales, acciones) no cambia | Obtener respuesta A/B de C-040 y aprobación operativa `D-PROM-01` de Producto/Riesgo antes de cualquier piloto |
| Paridad y shift | `PARIDAD VERIFICADA` en servicio real integrado; `SHIFT_OOF_SERVING_GRAVE` histórico sigue abierto como impedimento de promoción separado | `evidence/produccion/integracion_s08/resultado_integracion_paridad.json` `4d21a1d0…`; verificación única posterior con `verificar_integracion_s08.py` `0998ffff…` | Igualdad de cómputo entre ruta aislada y servicio real integrado con tolerancias congeladas | 240/240 fixtures: `base_feature_order` y `meta_input_order` exactos; `fraud_probability`, `anomaly_score`, `behavioral_deviation`, `meta_score` e `is_cold_start` con error máximo 0 dentro de `1e-12` directo y `5e-5` HTTP (header meta); no se ejecutó carga ni se abrió test/val_confirm | Medir el shift pareado después de esta integración, con criterio congelado antes de mirar `val_confirm` |
| Calibración Platt | Medición diagnóstica cerrada; promoción `NO` | `RM-05/platt_s08_e18.joblib` `7952b11e…`; `estado_cierre.md` §C-041 | Validar shift y decidir si `runtime` aplica el calibrador | Brier `0,042936→0,023906`, ECE `0,054434→0,016014`, PR-AUC invariante `0,852512`; cargado en laboratorio pero `enabled=false`; 91,35 % de scores calibrados en `[0,0,1)` | Esperar la respuesta A/B de C-040; solo con A, promover el artefacto ya medido sin recalibrar |
| Política de decisión | `BLOQUEADO_DECISION_PRODUCTO` | `RM-04/decision_producto_pendiente.md` `e1d53b4a…`; `decision_rule.json` `c3562adb…` (§11) | Una respuesta A o B con responsable real, fecha, acciones por banda y alcance de autorización | Serving clasifica `risk_score` crudo con v3.1.1 y alerta solo HIGH/CRITICAL; regla calibrada `≥0,06146311185902115` cae en MEDIUM y no está desplegada; `s08@e18` integrado con Platt y `meta_score` fuera de la decisión; no hay bloqueo automático | Emitir la respuesta única A o B de la ficha C-040; la opción A exige aprobación expresa de MEDIUM, cola, contrato/versionado, supervisión humana, responsable operativo y validación de costes por Finanzas; la opción B debe declarar evaluación técnica con score crudo y sin despliegue del calibrador/umbral |
| Perfiles y velocity | Paridad de semántica cerrada; persistencia de `3.0.0` pendiente, no bloqueante para `s08@e18` | `estado_cierre.md` §2.5; `artifacts/3.0.0/behavior_profiles.pkl` `6cacf472…`; `perfiles_reversion/matriz_perfiles_reversion.md` `[PERF-REV-01]` | Reconstruir perfiles con `velocity_*` para sustituir el fallback en `3.0.0`; no trasladar el cambio al candidato sin nuevo hash y paridad | Registro histórico: 4.994 de 4.995 perfiles servidos caen en `recent_*`; lectura actual del archivo versionado: 4.995 con `recent_*` y 1 con un evento `velocity_*`. `s08@e18` usa el historial congelado del artefacto candidato, no `artifacts/3.0.0` ni `recent_*` (§10) | Reconstruir los perfiles de `3.0.0` fuera de la ruta de petición como cambio versionado; no reutilizarlos en `s08@e18` sin verificación acotada |
| Latencia de `s08@e18` | **Medición cerrada en runtime aislado; integración verificada, medición del servicio productivo no ejecutada (`BLOQUEADO`)** [C-042, RM-30] | `RM-20/medicion_s08/resultado_medicion_s08.md` `238e4146…`; `resultados_s08.json` `deedf343…` | Definir y aprobar un SLO antes de emitir juicio de aceptabilidad | p50 ≈ `4,7–4,8 s` a concurrencia 1; p95 c10 `54.033,807 ms` (Platt off) y `56.828,972 ms` (Platt on); 14 `ReadTimeout` de cliente a 60 s; sin etiquetas y sin SLO aprobado | No repetir la corrida aislada; aprobar primero el presupuesto de latencia y el pico de tráfico |
| Carga y capacidad | Cerrado solo para release `3.0.0` / C-082 | `estado_cierre.md` §C-043; `arquitectura.tex` líneas 105–111 | Medir capacidad del candidato integrado bajo tráfico declarado | Un nodo, 240 solicitudes por nivel; p50 `67,776 / 238,501 / 463,607 ms` a concurrencia `1/5/10` y 0 errores; pertenecen a `3.0.0`, no a `s08@e18`; no estiman carga sostenida | Diseñar el piloto con pico real declarado, sin reutilizar C-082 como sustituto |
| Observabilidad y línea base | Instrumentación parcial; `baseline BLOQUEADO_INPUT_EXTERNO` | `RM-22-25/instrumentacion_y_baseline.md`; `ficha_unica_insumo_operativo.md` `26b22c72…` [C-045] | Periodo, denominadores, cobertura y etiquetas maduras representativas | Agregados LIVE verificados en código; cobertura de features y etiqueta madura no calculables; tasas sin denominador se devuelven nulas, nunca cero | Entregar la ficha única de insumo operativo de RM-22-25 |
| Costes de negocio | `BLOQUEADO_INPUT_EXTERNO` | `RM-03/inputs_negocio_requeridos.md` `9de87540…`; `estado_cierre.md` §3 [C-039] | Paquete `RM-03-DATOS-01` aceptado según AC-01…AC-11 | `FP=USD~5 / FN=USD~150` son supuestos; no hay coste horario, tiempo de revisión, pérdidas netas ni acciones ejecutadas por banda | Recibir el paquete único `RM-03-DATOS-01` completo |
| Reversibilidad y salud del release | Prueba dirigida superada; diseño operativo pendiente de aprobación | `zerofraude-informes/fuentes/production_readiness_audit.md` `3c0c6a0e…`, §F.1 ítems 2–9; `perfiles_reversion/procedimiento_activacion_reversion.md` `[PERF-REV-01]` | Separar estado de versión y disponer de rollback sin arrastrar estado | `behavior_profiles.pkl` comparte directorio y versión con el modelo; escritura in situ sin lock; no hay verificación de digest en `load()`. Se verificó reversión por configuración en copias temporales y procesos separados; sin conmutación en caliente ni réplicas reales (§10) | Aprobar el esquema de versión/estado y ejecutar la reversión solo con autorización operativa |

---

## 3. Decisiones pendientes

No hay decisión operativa tomada por este trabajo. Las decisiones del autor ya registradas no se cuentan aquí.

| ID | Decisión pendiente | Responsable | Estado |
|---|---|---|---|
| `D-POL-01` | Responder A o B a la ficha C-040, con acciones aprobadas por banda y alcance de autorización | Producto y Riesgo; Finanzas si se evalúa A | `BLOQUEADO_DECISION_PRODUCTO`; búsqueda documental del 29-11-2026 sin decisión posterior válida. La decisión académica del autor y la integración de `s08@e18` no cuentan como respuesta operativa (§11) |
| `D-PROM-01` | Autorizar la integración técnica de `s08@e18` con Platt desactivado y contrato actual sin modificar | Para la autorización operativa: Producto/Riesgo con Ingeniería (pendiente). La decisión académica corresponde al autor del proyecto | **Opción A del autor registrada** el 29-11-2026 en `evidence/produccion/decision_candidato.md`: candidato para el piloto y autorización para integrar el contrato de 19 features, IF y meta-modelo. No equivale a aprobación de Producto/Riesgo ni a uso con transacciones reales; no resuelve C-040 ni autoriza Platt, umbral de laboratorio ni alertas MEDIUM (§11). La integración técnica posterior quedó registrada con paridad verificada en §2 y §8 |
| `D-SLO-01` | Declarar presupuesto p50/p95 y pico de tráfico real | Producto | `PROPUESTO` congelado en `slo_congelado.json` / `slo_congelado.md` (`SLO-PILOTO-S08-2026-11-29`, 29-11-2026); **aprobación pendiente**, ver §4.1 |
| `D-ENV-01` | Proveedor/entorno, volumen y origen de tráfico autorizado para piloto | Producto/Ingeniería | Pendiente (`DEPLOYMENT.md` §9, SHA-256 `ba484c4b…`) |
| `D-CAL-01` | Promover o no Platt a `runtime` y validar shift OOF↔serving | Producto/Riesgo + Ingeniería | Subordinada a `D-POL-01` [C-041] |
| `D-PERF-01` | Reconstruir perfiles con `velocity_*` | Ingeniería/Data | Pendiente para release `3.0.0` [C-038]; no bloqueante para la ruta integrada `s08@e18` según `[PERF-REV-01]` (§10) |
| `D-DAT-01` | Entregar y aceptar `RM-03-DATOS-01` | Operaciones, Finanzas, Riesgo, Producto, Data Engineering | Pendiente [C-039] |
| `D-BASE-01` | Aprobar fuente, periodo, cobertura y reglas de maduración de la línea base | Data Engineering/Operaciones con Producto/Riesgo y Finanzas | Pendiente [C-045]; bloquea también la validación predictiva, ver §5.2 |
| `D-REL-01` | Aprobar el diseño de reversión y separación estado/versión | Ingeniería/Riesgo | Pendiente (auditoría §F.1); procedimiento verificado en copias temporales por `[PERF-REV-01]`, sin aprobación operativa (§10) |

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

**Estado RM-30 vigente:** `BLOQUEADO` (**sin corrida**). Resultado de la reevaluación del 29-11-2026: RM-30 no tiene el estado `BENCHMARK PREPARADO` y falta la decisión operativa sobre perfiles y reversión. No se declara `CUMPLE` ni `NO CUMPLE`; no se emite juicio de calidad predictiva. Estado histórico: `DIAGNÓSTICO SIN SLO APROBADO` sin medición.

**Comprobación de puertas del 29-11-2026:** paridad de cómputo vigente, manifiesto coincidente con el servicio, delimitación de Platt apagado sin cambio de acciones (C-040 sigue `BLOQUEADO_DECISION_PRODUCTO`) y SLO congelado `PROPUESTO`. Falta la decisión sobre perfiles y reversión: `D-PERF-01` y `D-REL-01` permanecen pendientes (§2, §3 y §10). `[PERF-REV-01]` aporta una verificación dirigida `OK` 12/12 en copias temporales, pero no es aprobación operativa. Conforme a la regla de parada se mantiene `BENCHMARK BLOQUEADO — PREPARACIÓN DETENIDA` en `evidence/produccion/RM-30/bloqueo_preparacion.md`, con su reevaluación en §5. **No se asigna `BENCHMARK PREPARADO`** y no se envió carga ni en modo diagnóstico.

| Puerta exigida | Resultado vigente | Evidencia |
|---|---|---|
| RM-30 `PREPARADO` | **NO**: `BENCHMARK BLOQUEADO — PREPARACIÓN DETENIDA` | `RM-30/bloqueo_preparacion.md` §2 y §5 |
| Paridad verificada y vigente | **SÍ para cómputo y contrato**: 34/35 hashes coinciden; el único desajuste es el documento de solicitud C-040, actualizado después del cierre sin cambiar código, artefacto ni política | §8; `integracion_s08/resultado_integracion_paridad.json`; `RM-30/crudos/verificacion_puertas_2026-11-29.json` |
| Candidato exacto integrado; manifiesto coincide con el servicio | **SÍ**: `manifest.json` `27512071…`, `policy.json` `68680c92…`, `candidate_s08.py` `f0f0dbb4…`, `service.py` `301dd111…`, `app.py` `8b11ef5f…`; selección explícita `MODEL_VARIANT=s08@e18`, `current` por omisión | §2 y §8; `RM-30/bloqueo_preparacion.md` §5 |
| Política aplicada corresponde a la autorización vigente | **SÍ por delimitación**: `BLOQUEADO_DECISION_PRODUCTO`, cambio `NO AUTORIZADO`; Platt y regla de laboratorio fuera de `serving`; score crudo v3.1.1 y alertas solo HIGH/CRITICAL | §11; `RM-04/ficha_decision_C040.md`; `manifest.json`; `policy.json` |
| SLO congelado | **`PROPUESTO`**, no aprobado | `slo_congelado.json` / `.md` §4.1 |
| Decisión sobre perfiles y reversión | **NO**: `D-PERF-01` y `D-REL-01` pendientes; verificación técnica dirigida sin aprobación operativa | §3, §10; `perfiles_reversion/decision_tecnica_perfiles_reversion.md` |

No se construyó imagen, no se inició servidor, no se hizo warmup, no se enviaron solicitudes, no hubo reintentos ni cambio de hardware; no se usó la ruta aislada de RM-20 ni el release `3.0.0` como sustituto. El protocolo, los contadores en cero, los campos de métrica en `null` y los hashes siguen en `evidence/produccion/RM-30/`; el crudo y el log de la comprobación de puertas son `crudos/verificacion_puertas_2026-11-29.json` y `logs/verificacion_puertas_2026-11-29.log` y su copia versionable `.txt`. Si en el futuro se ejecuta con SLO todavía `PROPUESTO`, toda salida debe etiquetarse como diagnóstico; si el SLO se aprueba, el protocolo completo se aplica sin cambiar criterios y una optimización crea nueva versión/hash.

### 5.2. Validación predictiva de producción — sin conjunto confirmatorio

**Estado:** `BLOQUEADO_INPUT_EXTERNO` (`VAL-PROD-S08-2026-11-29`). No se declara `APROBADO` ni `FALLIDO`: no hay medición confirmatoria que sostenga cualquiera de los dos juicios.

No existe evidencia de un conjunto etiquetado independiente, representativo y temporalmente posterior con etiquetas maduras y procedencia verificable. Los únicos datos disponibles son el dataset sintético canónico (`c031d4b8…`), sus particiones `val_select`/`val_confirm` y fixtures sin etiquetas. La ficha única `FICHA-C045-OPERATIVO-UNICO` sigue `SIN DATOS`: fuente, periodo, denominador, cobertura, definición de fraude, regla de maduración, exclusiones, prevalencia y hash permanecen `[[FALTA: …]]`, `null` o `NO_CALCULABLE`. La búsqueda operativa ya estaba cerrada (`verificacion_unica_fuentes_operativas.md`, `VERIF-OPER-UNICA-20261129`) y no se relanzó: solo se comprobó si había fuentes nuevas desde el corte `2026-11-29T22:18:47Z`. Aparecieron ocho archivos de datos posteriores, todos artefactos de paridad, integración, SLO, perfiles/reversión y RM-30 del propio proyecto; `evidence/finalizacion/RM-03/datos_negocio/` sigue sin existir. La integración técnica del candidato exacto existe y la paridad de cómputo sigue vigente (§§2 y 8), pero RM-30 está `BLOQUEADO` y no hay SLO aprobado ni autorización operativa (§5.1), por lo que no hay piloto al que atribuir la validación.

Se congelaron antes de cualquier lectura de etiquetas: candidato `s08@e18`, Platt de `RM-05`, umbral `0,06146311185902115`, bandas 0,05/0,25/0,50 y decisión de política pendiente. Los hashes están en `evidence/produccion/validacion_predictiva/hashes.json` y se verificaron de nuevo en `evidence/produccion/RM-31/hashes.json` (17 documentos y 6 componentes del manifiesto, todos coincidentes); los criterios y el paquete mínimo están en `criterios.json` y `bloqueo_input_externo.md`. No se abrió el test sellado, no se releýó `val_confirm` para ajustar, no se simuló tráfico etiquetado, no se presentó el dataset sintético como validación real y no se recalibró ni movió umbral alguno. No se reportan PR-AUC, precisión, recall, FPR, matriz de confusión, Brier, ECE, cobertura, segmentos ni intervalos: no hay conjunto ni etiquetas leídas.

RM-31 conserva el método, el crudo de la comprobación de fuentes, los hashes, el resumen y la solicitud concreta a Data/Operaciones con periodo, denominadores, cobertura de revisión, definición/madurez de etiqueta, campos requeridos, segmentos y criterios a fijar antes de leer etiquetas. No se copiaron datos personales ni filas transaccionales; `RM-31/datos_permitidos/` contiene solo la regla de exclusión de datos sensibles. Siguiente acción única: Data/Operaciones entrega el paquete mínimo versionado con responsable real, fecha y hash; después se fijan criterios de aceptación antes de leer etiquetas y se evalúa una sola vez. Cualquier recalibración exigiría datos de ajuste separados y otra confirmación independiente.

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
- Siguiente acción única global: obtener la respuesta A o B de `D-POL-01` (C-040) y la aprobación operativa de `D-PROM-01` por Producto/Riesgo, sin inventar aprobadores. Con paridad verificada en servicio real integrado, cualquier paso siguiente debe mantener Platt desactivado, no cambiar bandas/acciones y no ejecutar carga sin SLO aprobado.
- Decisión del autor (esta tarea): creada `evidence/produccion/decision_candidato.md` con la opción A —`s08@e18` como candidato al piloto e integración de su contrato de 19 features, IF y meta-modelo—, responsable académico y fecha 29-11-2026. Actualizada la fila `D-PROM-01` de §3. No se integró ni ejecutó nada: no se tocó código de serving, modelo, umbrales, calibrador ni acciones; C-040 sigue sin respuesta y la paridad sigue `BLOQUEADO`. El responsable nominal queda como `[[FALTA: nombre del autor]]`.
- Integración y verificación posterior (esta tarea): `FraudDetectionService`/`app.py` cargan el candidato congelado por variante explícita `s08@e18`, con `candidate_s08.py` validando hashes y contrato. `resultado_integracion_paridad.json` (`4d21a1d0…`) registra `PARIDAD VERIFICADA`: 240/240 fixtures sin etiquetas, error máximo 0 en directo (`1e-12`) y `5e-5` HTTP; meta-score solo en cabecera HTTP, no en el cuerpo JSON; política servida invariante; hash incorrecto y variante desconocida rechazados; reinicio coherente. No se entrenó, no se recalibró, no se cambió Platt/umbrales/bandas/acciones, no se usó test/val_confirm y no se ejecutó carga. Estado: no listo para piloto ni producción.
- Acción específica de esta puerta: Producto debe aprobar o corregir `SLO-PILOTO-S08-2026-11-29` en `D-SLO-01`, incluyendo carga, concurrencia, entorno y deadline; hasta entonces solo se admite benchmark diagnóstico.
- RM-30 (tarea anterior): se comprobaron las cuatro puertas; al fallar paridad, integración y decisión de política, **no se ejecutó la prueba**. Se creó `evidence/produccion/RM-30/` con `metodo.md`, `resultados.json`, `hashes.json` y los directorios `crudos/` y `logs/` vacíos con su `README.md`. `requests_sent=0`, métricas `null`, sin declaración de cumplimiento y sin evaluación de calidad predictiva. Estado asignado: `DIAGNÓSTICO SIN SLO APROBADO` sin corrida (§5.1).
- Validación predictiva (esta tarea): se comprobó la existencia del conjunto confirmatorio y no se encontró. Se creó `evidence/produccion/validacion_predictiva/` con `bloqueo_input_externo.md`, `criterios.json` y `hashes.json`; estado `BLOQUEADO_INPUT_EXTERNO` (§5.2). No se abrió el test sellado, no se usó `val_confirm` para ajustar, no se simuló tráfico etiquetado y no se recalibraron umbrales. Los hashes de modelo, calibrador y bandas se congelaron antes de leer etiquetas externas.
- Revisión acotada posterior de fuentes operativas (tarea actual): no llegaron datos nuevos y verificables para coste y tiempo de revisión, pérdidas netas y recuperaciones, bloqueos legítimos, volumen y denominadores, etiquetas maduras y cobertura de revisión, ni acciones por banda y capacidad de cola. `datos_negocio/` sigue sin existir y las plantillas conservan sus hashes. C-039 y C-045 permanecen `BLOQUEADO_INPUT_EXTERNO` con el detalle en `verificacion_unica_fuentes_operativas.md` §§7–8. No se repitió la búsqueda única, no se calculó coste ni capacidad, no se cambió política ni umbral y no se editó el artículo ni el código de serving. [C-039] [C-045]
- Comprobación de puertas para RM-30 (tarea anterior): se verificaron las cinco condiciones exigidas. Las cuatro primeras están cerradas (§8 y §4.1); la quinta falta porque `D-PERF-01` y `D-REL-01` siguen pendientes y no hay decisión registrada de perfiles ni de reversión. Se creó `evidence/produccion/RM-30/bloqueo_preparacion.md` con el estado `BENCHMARK BLOQUEADO — PREPARACIÓN DETENIDA`; no se preparó el benchmark, no se actualizó el estado común a `BENCHMARK PREPARADO`, no se inició servidor ni se envió tráfico, y no se modificaron candidato, Platt, bandas, acciones ni features.
- Perfiles y reversión `[PERF-REV-01]` (tarea anterior): se comprobó que C-038 no aplica a la ruta integrada `s08@e18` y se ejecutó una verificación dirigida sin benchmark ni tráfico de carga. Se creó `evidence/produccion/perfiles_reversion/` con matriz, decisión técnica, procedimiento, verificador, resultado y hashes; se actualizaron §§2–3 y esta sección. `D-PERF-01` queda pendiente para `3.0.0` y `D-REL-01` pendiente de aprobación operativa; no se modificaron artefactos versionados ni se declaró listo para piloto.
- Decisión de política C-040/RM-04 (tarea anterior): se buscó una decisión escrita posterior en `evidence/**`, `zerofraude-informes/**` e historial `git log --all`. Solo se localizó la decisión académica del autor `evidence/produccion/decision_candidato.md`, que declara expresamente que no responde A/B a C-040 y no es aprobación operativa. Se conserva `BLOQUEADO_DECISION_PRODUCTO`. Se actualizó la ficha única `RM-04/decision_producto_pendiente.md` (SHA-256 `e1d53b4ac982268a465332f0cd7cbb7e4ba132006d54307eaee513ca4f2411ec`) con la solicitud única A/B, los requisitos de la opción A y la condición de evaluación técnica de la opción B; se actualizaron §§2–3 y se añadió §11. No se ejecutaron pruebas ni benchmark; los hashes de umbrales, `risk_fusion.yaml`, calibrador, `service.py` y `app.py` se mantienen iguales.
- Reevaluación de RM-30 (tarea anterior): se leyeron las puertas con HEAD `43a10b7e1b8af96be1e7d463318e330b30cb1bbf`, sin build, imagen, servidor, warmup ni solicitudes. RM-30 no está `PREPARADO`; paridad de cómputo vigente (34/35 hashes, único desajuste documental de la ficha C-040) y manifiesto coincidente con `service.py`/`app.py`/`candidate_s08.py`. SLO `PROPUESTO`; C-040 sin respuesta y sin Platt ni regla de laboratorio; `D-PERF-01`/`D-REL-01` pendientes. Se actualizó el estado RM-30 a `BLOQUEADO`, se registró el crudo y el log de la comprobación en `RM-30/crudos/` y `RM-30/logs/`, y se actualizaron `RM-30/metodo.md`, `RM-30/resultados.json` y `RM-30/bloqueo_preparacion.md` §5. No se emitió `CUMPLE`/`NO CUMPLE`, no se declaró calidad predictiva ni disposición para piloto u operación general, y no se creó commit para no mezclar los cambios preexistentes del árbol.
- RM-31 (tarea actual): se leyó el estado común y solo se comprobó si existían fuentes nuevas desde el corte `2026-11-29T22:18:47Z` de `VERIF-OPER-UNICA-20261129`; no se relanzó la búsqueda histórica. No hay conjunto real, posterior, representativo ni con etiquetas maduras. Los ocho archivos de datos posteriores al corte son artefactos del propio proyecto y `datos_negocio/` sigue sin existir. Se creó `evidence/produccion/RM-31/` con `metodo.md`, `resumen.json`, `hashes.json`, `solicitud_datos_operativos.md` y `datos_permitidos/README.md`. Se verificaron 17 documentos y 6 componentes del manifiesto antes de cualquier lectura de etiquetas; no se abrió el test sellado, no se releýó `val_confirm`, no se recalibró ni se movió umbral, no se copiaron datos personales y no se calculó métrica alguna. Estado registrado: `BLOQUEADO_INPUT_EXTERNO`. Se actualizó §5.2; no se creó commit.
- RM-32 (tarea actual): se pre-registraron 26 indicadores con fórmula, ventana, umbral, dueño y acción en `evidence/produccion/RM-32/matriz_indicadores.json` antes de ejecutar nada. Se ejecutaron ocho escenarios dirigidos con `TestClient` y copias temporales, sin servidor, carga, red externa ni lectura de etiquetas. Resultado global `NO LISTO`: reversión, fail-safe, readiness, denominadores, política inactiva, ausencia de cambio automático de umbrales y trazabilidad verificados; `I05`, `I07`, `I08`, `I18`, `I19` e `I20` `NO LISTO`, siete `PENDIENTE` y dos `BLOQUEADO_INPUT_EXTERNO` por umbrales o dueños no aprobados. Se detectó que `app.py` (`logger.error`, líneas 316–325) usa `extra={"message": ...}` y colisiona con `LogRecord.message`, por lo que la excepción de logging sustituye al `ErrorOutput`. No se modificó código de serving, artefactos, umbrales ni política; no se emitió «cumple SLO» ni juicio de calidad predictiva; no se creó commit. Detalle en §12 y en `RM-32/metodo.md`.

---

## 8. Verificación acotada de vigencia de la paridad

| Fecha | Estado | Verificación acotada | Resultado | Alcance |
|---|---|---|---|---|
| 29-11-2026 | `PARIDAD VIGENTE` | 35/35 hashes registrados en `resultado_integracion_paridad.json` (`4d21a1d0b55a8b86832cc3cd0122bd09887087326c1ac421af67dff1bbd6f998`) coinciden con los archivos actuales: cargador `candidate_s08.py` `f0f0dbb4…`, `service.py` `301dd111…`, `app.py` `8b11ef5f…`, `manifest.json` y artefactos `27512071…`; verificador `0998ffffe134…`. La ruta `FraudDetectionService`/`app.py` selecciona `s08@e18` de forma explícita y mantiene `current` como default; variante desconocida o hash incorrecto fallan sin fallback. | Resumen del artefacto sin filas individuales: `PARIDAD VERIFICADA`, `motivos_bloqueo=[]`, `fixtures=240/240`, todas las comparaciones directas, cabeceras y serialización HTTP en `OK`, `politica_servida_invariante=true`, `meta_score` solo en cabecera. No se reejecutó la integración ni la comparación de 240 fixtures. | No se detectaron cambios posteriores que afecten contrato, cálculo de features, scores, política, cabeceras ni serialización. No se declaró listo para piloto. |

Notas de esta verificación:
- Solo se calcularon hashes SHA-256 y se inspeccionó el código; no se inició servidor, no se enviaron solicitudes, no se abrió el test sellado ni se releýó `val_confirm`, no se recalibró ni se ejecutó carga.
- La correspondencia archivo↔resultado queda probada por las rutas y hashes declarados en el propio JSON y en `verificar_integracion_s08.py`. La reproducibilidad desde un clon limpio queda limitada: `src/inference/candidate_s08.py`, `evidence/produccion/integracion_s08/` y `evidence/finalizacion/RM-04/decision_producto_pendiente.md` están sin versionar en el árbol de trabajo; los artefactos del candidato y `service.py`/`app.py` sí están versionados (estos dos últimos con modificaciones de la integración ya registradas). No se hizo commit para no incluir cambios preexistentes ajenos.
- La cifra `35/35` corresponde al momento de esa verificación. La reevaluación de RM-30 del 29-11-2026 (§5.1) encontró 34/35: el único desajuste es `evidence/finalizacion/RM-04/decision_producto_pendiente.md`, actualizado por el registro de decisión C-040 (`e1d53b4a…`) sin cambio de código, artefacto, umbral ni política. La vigencia del cómputo y del manifiesto no se vio afectada; el detalle está en `RM-30/crudos/verificacion_puertas_2026-11-29.json`.

---

## 9. SLO del piloto — copia consolidada `slo_piloto`

| Fecha | Puerta previa | Estado del SLO | Archivos | Alcance |
|---|---|---|---|---|
| 29-11-2026 | `PARIDAD VIGENTE` verificado en §8 antes de fijar el SLO | `PROPUESTO`, no aprobado; prohibido afirmar «cumple SLO» | `evidence/produccion/slo_piloto.json` SHA-256 `1e8e42e8da77072a2ca042b24d5d2ca482e3d2eb9c7a85266ce05bd5d13eb3c4`; `slo_piloto.md` SHA-256 `3f20ac321a86bf399db8e0ea4253b99ff98ba6cfe1bdfc730c1fc7193f374f37` | Umbrales p95 `≤ 1.000 ms`, p99 `≤ 2.000 ms`, errores+timeouts `≤ 0,5 %`, 30 min a carga prevista y prueba separada a `2×`, sin pérdida silenciosa ni crecimiento de cola, sin agotamiento de memoria/CPU |

- Una sola búsqueda en el repositorio encontró requisitos **citados pero no aprobados** (`REQ-25MS`, `REQ-50MS`, E-13, `DEPLOYMENT.md` §9.2 y §9.6, `C-042`); no hay SLO aprobado, objetivo de disponibilidad aprobado ni volumen autorizado. Los valores se registran como **`PROPUESTA TÉCNICA DEL PROYECTO`**, no como requisito aprobado ni dato del anteproyecto, y no sustituyen a los citados.
- Se congeló: inicio/fin de la ventana y de la latencia en el socket con `monotonic_ns()`; componentes incluidos (features y velocity, perfiles, base, IF, meta, regla, persistencia, serialización y escritura local; tránsito de red excluido); calentamiento, errores, timeouts, reintentos y entradas inválidas; carga `λ`, concurrencia, hardware e instancias; percentiles `nearest-rank` sobre todas las solicitudes admitidas; condición de interrupción normal y anticipada; responsable Producto (`[[FALTA: nombre del responsable de Producto]]`), estado y fecha.
- La alternativa asíncrona queda definida pero **no adoptada**: SLO separado de aceptación (`202`) y de finalización del análisis, sin mezclar sus latencias; requiere decisión de `D-POL-01`.
- Estos archivos consolidan **sin modificarlos** los criterios ya congelados en `slo_congelado.json`/`.md` con el mismo ID `SLO-PILOTO-S08-2026-11-29` y la misma fecha: **no se crea un segundo SLO ni se cambian límites**. Cualquier cambio exige nueva versión, identificador, fecha y responsable.
- No se ejecutó benchmark, no se inició servidor, no se envió tráfico, no se rellenaron los campos `[[FALTA: …]]` con mediciones previas, no se editó el artículo ni las fuentes, y no se declaró listo para piloto. La aprobación sigue pendiente en `D-SLO-01`.

---

## 10. Perfiles `velocity_*` y reversión de `s08@e18` — `[PERF-REV-01]`

**Fecha:** 29 de noviembre de 2026.
**Pregunta respondida:** ¿afectan los pendientes de C-038 y la reversión a la ruta integrada `s08@e18`?
**Resultado:** `VERIFICACION DIRIGIDA OK` (12/12 comprobaciones); sin decisión operativa nueva. `D-PERF-01` sigue pendiente para `3.0.0`; `D-REL-01` sigue pendiente de aprobación. No se ejecutó benchmark ni carga.

| Aspecto | Conclusión acotada | Evidencia |
|---|---|---|
| 19 features del candidato | `tx_count_24h`, `unique_merchants_24h` y `unique_countries_24h` derivan de velocity, pero salen de `artifacts/s08_e18_lab_0.1.0/train_velocity_history.csv` (30.379 filas); las otras 16 no usan perfiles de `3.0.0` | `perfiles_reversion/matriz_perfiles_reversion.md`; `feature_config.json`; `src/experiment_lab/features.py` |
| Perfil persistido, cold start y fallback | Sin lectura de `velocity_timestamps`/`recent_*` de `3.0.0` en `_predict_candidate`. Sobre los 240 fixtures: 207 perfiles persistidos, 32 cold-start con perfil, 1 usuario ausente y 239 casos con fallback `recent_*` más 1 sin perfil en `3.0.0`; 79 cold-start según el candidato | `resultado_activacion_reversion.json` → `estatico.valores_fixtures` y `estatico.perfiles` |
| Cobertura de paridad | 240/240 fixtures sin etiquetas, tolerancias `1e-12` directa y `5e-5` HTTP; diferencia máxima 0 en la comparación `lab ↔ servicio`, política invariante | `integracion_s08/resultado_integracion_paridad.json`; §8 de este archivo |
| Selección y reversión | `current` es default; `MODEL_VARIANT=s08@e18` es explícito. Fallo de hash/variante: `/health` degradado y `/predict` `503`, sin fallback automático. Reversión: fijar `current`/`3.0.0` y reiniciar; verificada en proceso separado con contrato 25 y sin cabecera meta | `perfiles_reversion/procedimiento_activacion_reversion.md`; `resultado_activacion_reversion.json` → `escenarios` |
| Cambio de perfiles | Si altera una feature usada por el candidato: nuevo hash/versión y paridad acotada antes de carga; tolerancias sin ampliar | `perfiles_reversion/decision_tecnica_perfiles_reversion.md` §2 |

Los archivos nuevos están en `evidence/produccion/perfiles_reversion/`: `README.md`, matriz, decisión, procedimiento, verificador, resultado y `hashes.json`. Los hashes de los archivos vigilados antes y después de la verificación coinciden; los cambios preexistentes del árbol de trabajo se dejaron intactos. No se abrió el test sellado, no se usó `val_confirm`, no se reentrenó, recalibró ni cambió modelo, features, perfil, umbral o política. No se declara piloto, SLO ni operación general.

---

## 11. C-040/RM-04 — búsqueda de decisión posterior y solicitud única

**Fecha:** 29 de noviembre de 2026.
**Estado:** `BLOQUEADO_DECISION_PRODUCTO`. No existe decisión aplicada ni aprobación operativa de Platt, del umbral de laboratorio o de alertas MEDIUM.
**Ficha única:** `evidence/finalizacion/RM-04/decision_producto_pendiente.md`, SHA-256 `e1d53b4ac982268a465332f0cd7cbb7e4ba132006d54307eaee513ca4f2411ec`. No se abre una segunda solicitud.

| Campo de una decisión válida | Comprobación |
|---|---|
| Responsable real y autoridad declarada | `[[FALTA: nombre/rol y autoridad]]`. El autor del proyecto solo registró una decisión académica con nombre personal `[[FALTA: nombre del autor]]`; no es Producto, Riesgo ni Finanzas. |
| Fecha de la decisión | `[[FALTA: fecha y registro de aprobación]]`. La fecha de los documentos es de emisión o comprobación, no de decisión. |
| Opción elegida | `[[FALTA: A o B]]`. La "opción A" de `decision_candidato.md` es la selección de candidato y no la opción A de C-040. |
| Acciones aprobadas por banda | `[[FALTA: LOW / MEDIUM / HIGH / CRITICAL]]`. Las acciones actuales son política vigente conservada, no aprobación nueva. |
| Alcance de la autorización | `[[FALTA: laboratorio / piloto / operación]]`. Sin aprobación de transacciones reales. |

La solicitud única exige una sola opción. Si se elige A, se requieren aprobación expresa de alertas MEDIUM, efectos en la cola, contrato y versionado, supervisión humana, responsable operativo y validación de costes por Finanzas antes de afirmar rentabilidad o conveniencia económica. Si se elige B, la respuesta debe declarar que la medición con `s08@e18` continúa como **evaluación técnica** con score crudo y acciones actuales, y que el calibrador y el umbral `0,06146311185902115` no se despliegan. No se aceptan combinaciones ni una tercera configuración.

La integración de `s08@e18` no modifica este estado: `calibrator_loaded_by_service=false`, `decision_rule_implemented_in_service=false`, `meta_score_usa_en_decision=false`, `policy_active_in_contract=false` y `politica_servida_invariante=true`. En esta revisión no se ejecutaron pruebas ni benchmark y no se editaron umbrales, calibrador ni acciones.

---

## 12. RM-32 — indicadores dirigidos de preparación sobre el build integrado exacto

**Fecha:** 29 de noviembre de 2026. **ID:** `RM-32`. **HEAD:** `43a10b7e1b8af96be1e7d463318e330b30cb1bbf`.
**Pregunta respondida:** ¿qué indicadores dirigidos de preparación operativa se verifican en el build integrado `s08@e18` sin carga sostenida ni acciones externas?
**Resultado global:** `NO LISTO`. No cambian `BLOQUEADO` (RM-30), `BLOQUEADO_INPUT_EXTERNO` (RM-31/validación predictiva) ni `SIN DECISIÓN OPERATIVA`.

| Dimensión | Resultado | Evidencia y límite |
|---|---|---|
| Identidad del build | `OK` | Manifiesto `27512071…`, versión `s08_e18_lab/0.1.0`, contrato 19, `/ready` 200, cabeceras `X-Model-Variant`, `X-Feature-Contract` y `X-S08-Meta-Score`; selección explícita y `current` por omisión. Dueño nominal `[[FALTA: …]]`. |
| Fail-safe y reversión | `OK` | Hash alterado y variante desconocida: `/health` sin modelo, `load_error` visible y `/predict` 503 sin fallback. `MODEL_VARIANT=current` en proceso separado: contrato 25, `/predict` 200 y sin cabecera meta. Sin conmutación en caliente; hashes vigilados sin cambio. |
| Observabilidad básica | `OK`/`PENDIENTE` | Identidad de denominadores verificada en ocho escenarios; latencia p50/p95 sobre ventana 1000 solo en humo de dos peticiones. Sin SLO aprobado (`PROPUESTO`), sin juicio de cumplimiento; tasa de errores, disponibilidad y cold start quedan `PENDIENTE`. |
| Datos operativos y etiquetas | `BLOQUEADO_INPUT_EXTERNO` | Cobertura LIVE y cobertura de score por versión requieren tráfico real y periodo aprobado. `NO_DECISION` no se imputa a negativo; `matureLabelCount=null` y cobertura de features `NO_CALCULABLE`. No se leyó ni imputó etiqueta. |
| Seguridad, retención y privacidad | `NO LISTO` | Backend autenticado salvo rutas declaradas; servicio ML sin autenticación propia y CORS `*`: `I18`. Sin retención configurada: `I19`. `current` escribe `user_id` y `amount` en `prediction_started`; la ruta candidata no los escribe: `I20`. |
| Timeout, saturación y ruta de error | `NO LISTO` | `app.py` no tiene guard de timeout ni control de admisión; `TimeoutError` inyectado se sirve como 500. `logger.error` con `extra={"message": ...}` colisiona con `LogRecord.message` y rompe la respuesta de error. Backend configura connect 2000 ms/read 5000 ms, pero no equivale a presupuesto aprobado del servicio ML. |
| Deriva y procedimiento | `OK`/`PENDIENTE` | Cero cambios automáticos de umbrales; hashes de `thresholds.json`, `risk_fusion.yaml` y política invariantes; drift y cobertura sin valores inventados. Límites de alerta, dueño de deriva y responsable operativo nominal siguen `[[FALTA: …]]`. |

La matriz completa, los comandos, los ocho crudos de escenario, la bitácora versionable y los SHA-256 están en `evidence/produccion/RM-32/`. La primera ejecución del verificador terminó con error en el escenario de dependencia caída; el incidente y el ajuste subsecuente para capturar la respuesta HTTP están documentados en `RM-32/logs/incidente_logging_2026-11-29.txt` y `RM-32/metodo.md` §3. El criterio pre-registrado no se relajó: el ajuste añadió una comprobación más estricta y no cambió umbrales ni dueños. Ningún resultado de RM-32 habilita piloto, SLO, C-040, `D-REL-01` u operación general.

---

## 13. Reconstrucción desde clon limpio — `REPRO-S08-E18-LIMPIO-2026-11-29`

**Fecha de la ejecución válida:** 30 de noviembre de 2026 (UTC). **HEAD verificado:** `0e1c44d007eb71d55affe229f3eefa9dd7d6670b`. **Resultado:** `PASS`, 52/52 comprobaciones.

| Dimensión | Resultado | Evidencia y límite |
|---|---|---|
| Línea base | `FALLA CORREGIDA` | Un clon de `43a10b7e1b8af96be1e7d463318e330b30cb1bbf` no contenía la selección de variante ni el cargador; cf. `reproducibilidad/01_linea_base_HEAD_sin_versionar.txt`. |
| Empaquetado versionado | `OK` | Se versionaron `candidate_s08.py`, `service.py`, `app.py`, `ops.py`, `src/experiment_lab/`, el lockfile exacto, el manifiesto de serving y `.gitattributes`; los bytes congelados de 10 artefactos se restauraron en el índice sin cambiar los archivos de trabajo. |
| Hashes e identidad | `OK` | `manifest.json` `27512071…`, 15/15 hashes de artefactos y 80/80 hashes del manifiesto de serving; run, `config_hash`, base y contrato 19/4 idénticos a §1. |
| Entorno aislado | `OK` | Python `3.14.3`, 24 dependencias fijadas en `fraud_detection_ml/requirements.s08-e18.lock.txt`; sin `venv`, `__pycache__` ni copias locales en el clon. |
| Arranque y reinicio | `OK` | `MODEL_VARIANT=s08@e18`, `MODEL_VERSION=s08_e18_lab_0.1.0`: `/health` `healthy`, `/ready` y `/model-info` 200, `model_variant=s08@e18`, `model_version=s08_e18_lab/0.1.0`, `artifacts.status=verified`, bandas `0,05/0,25/0,50` v3.1.1 y calibrador `false`. Tras reiniciar, las tres solicitudes sintéticas repiten la misma señal y cabeceras. |
| Alcance | `ACOTADO` | Tres solicitudes sintéticas en `127.0.0.1` con token de servicio sintético; sin datos reales, etiquetas, recalibración ni carga sostenida. El código `1` de salida de `uvicorn` al recibir `terminate()` en Windows se registra en la bitácora y no indica fallo de carga. |

Comandos, salidas y resultados: `evidence/produccion/reproducibilidad/02_instalacion_limpia_20261130T012835Z.log`, `03_instalacion_limpia_20261130T012835Z.json` y bitácoras `servicio_arranque_*`/`servicio_reinicio_*`; las tres ejecuciones anteriores quedan como registro de las correcciones de empaquetado. El verificador reproducible es `fraud_detection_ml/scripts/verificar_instalacion_limpia.py` y el contrato de archivos es `evidence/produccion/reproducibilidad/manifiesto_servicio_s08_e18.json`.

**Efecto sobre el estado global:** ninguno. No se cambiaron datos, modelo, umbrales, pesos, calibrador ni política; no se abrió `val_confirm`; no se emitió juicio de SLO ni de calidad predictiva. `SIN DECISIÓN OPERATIVA`, `D-PROM-01`, `D-POL-01`, `D-SLO-01`, `D-REL-01`, RM-30, RM-31, RM-32 y C-040 permanecen en su estado registrado. Esta sección acredita solo reproducibilidad técnica de empaquetado.
