# Estado de cierre de C-038 a C-045 — ZeroFraudE

**Fecha:** 29 de noviembre de 2026.
**Alcance del archivo:** estado común de los ocho pendientes de re-medición. No sustituye a las notas ni al informe; estos siguen sin editar en esta tarea.
**Fuente de verdad:** repositorio y artefactos existentes, no el historial del chat.
**Regla:** una corrida, nota o JSON existente no cierra por sí sola; se compara su alcance con el criterio de cierre. Las corridas fallidas se conservan, se etiquetan como fallidas y no se usan como resultado.

---

## 0. Preflight del entorno (ejecutado)

| Comprobación | Resultado |
|---|---|
| Intérprete del laboratorio | `fraud_detection_ml\venv\Scripts\python.exe`, Python 3.14.3 |
| LightGBM en ese intérprete | **4.7.0**, disponible (`...\venv\Lib\site-packages\lightgbm\__init__.py`) |
| `python` global del sistema | `C:\Users\CRIST\AppData\Local\Python\pythoncore-3.14-64\python.exe`, 3.14.3, **sin LightGBM** (`ModuleNotFoundError`) |
| Consecuencia | El bloqueo «lightgbm no instalado en este entorno» de las notas 11–18 corresponde al intérprete global, no al del laboratorio. Quedan reabiertas las mediciones que dependían de él. No se reinvestigan causas ya documentadas; se reabre solo por cambio de entorno. |

El entorno registrado en `lab_runs/s08_meta_logistic_oof__63aa74ef74ed/run.json` ya declaraba `lightgbm 4.7.0` y `scikit-learn 1.9.0`, coherente con el preflight.

## 1. Clasificación resumida

| ID | Clasificación | Brecha que impide cerrar |
|---|---|---|
| C-038 | PARCIAL | Falta el modelo re-entrenado con semántica de velocity unificada |
| C-039 | BLOQUEADO_INPUT_EXTERNO | No existen F-01, F-04 ni F-05 (datos de negocio) |
| C-040 | PARCIAL | Medición en laboratorio sobre `e18`, no en release remediado sobre `s08@e18` |
| C-041 | **CERRADO** | Ninguna para el criterio declarado |
| C-042 | PARCIAL | Solo `e18` sobre artefactos 3.0.0; sin cascada `s08@e18` |
| C-043 | PARCIAL | Solo servicio ML aislado a concurrencia 1; sin release integrado post-remediación |
| C-044 | **CERRADO** | Ninguna para el criterio declarado (V2 de la ablación es otra tarjeta) |
| C-045 | BLOQUEADO_INPUT_EXTERNO | No hay datos operativos con etiquetas maduras ni cobertura conocida |

---

## 2. Detalle por pendiente

### C-038 — Paridad de semántica de velocity

- **Criterio:** re-entrenar con la regla `timestamp < t` en batch y serving y medir PR-AUC y coste en `val_select` (ajuste) y `val_confirm` (confirmación única), comparando contra e18 actual.
- **Evidencia exacta:** `zerofraude-informes/notas/11_diagnostico_paridad_velocity_entrenamiento_serving.md` (§2.2 bug, §3 paridad medida, §4 semántica unificada, §5.2 `[[FALTA]]`); `zerofraude-informes/notas/paridad_velocity_comparison.csv`; artefacto base `lab_runs/e18_conf_full_hygiene__96463c5d184b/`.
- **Hash/versión:** dataset `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2`; config base `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c`; semilla 42; git `3654cb001a030754b8759e2d604e08243aa3d666`.
- **Alcance medido:** 7.659 filas de val comparadas; `tx_count_5min` y `tx_count_1h` con 0 diferencias; `tx_count_24h` con 617 diferencias (8,06 %) por anti-leakage, no por bug; 12 filas duplicadas en train y 8 en val. e18 actual: PR-AUC 0,8515, coste supuesto $3.195 en `val_confirm`.
- **Brecha restante:** no existe modelo re-entrenado con la semántica unificada ni JSON que compare PR-AUC/coste antes y después. El bloqueo documentado por LightGBM ya no aplica al intérprete del laboratorio.
- **Siguiente acción única:** ejecutar el re-entrenamiento con `timestamp < t` en ambos caminos en el venv del laboratorio y publicar el JSON de comparación sobre `val_select`/`val_confirm`.

### C-039 — Costes derivados de medición

- **Criterio:** valores y ranking reales sobre `val_confirm` con una función de coste medida, en lugar del supuesto $5/$150.
- **Evidencia exacta:** `zerofraude-informes/fuentes/cost_and_risk_policy_audit.md` (§1.1 origen en primer commit `ecf2588`, §1.3 media real $233,26, §3.7 cinco funciones → cinco rankings, §6 F-01/F-04/F-05); `zerofraude-informes/notas/14_costes_medidos_supuestos_sensibilidad.md` (§4 y §6).
- **Hash/versión:** dataset canónico `c031d4b8…`; análisis sobre `val_select` (4.595) y `val_confirm` (3.064); sin artefacto de coste real versionado.
- **Alcance medido:** montos del dataset medidos; $5/$150 declarados no validados; sensibilidad calculada (márgenes $0–$360, por debajo de la semianchura $419 del IC jackknife).
- **Brecha restante:** no hay tiempo de revisión por alerta (F-01), distribución de chargebacks (F-04) ni valor de la transacción legítima y abandono (F-05). Sin esos datos el ranking no es defendible; forzarlo sería inventar evidencia.
- **Siguiente acción única:** solicitar al negocio F-01, F-04 y F-05 y, con esos valores, recalcular umbral y ranking en `val_select`/`val_confirm`.

### C-040 — Punto de operación bajo regla única

- **Criterio:** punto de operación y coste finales bajo una sola regla de decisión, sobre el release remediado y el candidato canónico.
- **Evidencia exacta:** `lab_runs/rm04_decision_rule/rm04_decision_rule.json` (estado `ejecutado_laboratorio`, base `e18`, umbral 0,1393 en `val_select`, `val_confirm` TP 139/FP 130/FN 17/TN 2.778, coste $3.200); `zerofraude-informes/notas/15_regla_score_banda_accion_candidato_final.md` (§3–§4: umbral 0,4802, TP 141/FP 145/FN 15/TN 2.763, coste $2.975, disonancia con banda HIGH ≥0,25).
- **Hash/versión:** `rm04`: config `96463c5d…`, semilla 42, git `3654cb001a…`, dataset `c031d4b8…`. Candidato: config `bc3b7c0c…`.
- **Alcance medido:** laboratorio, sobre `e18`; el punto de `s08@e18` se derivó de artefactos persistidos, no de una medición dediada del release remediado. Regla operativa real: alerta desde score 0,25.
- **Brecha restante:** no existe JSON de medición del punto de operación del candidato `s08@e18` en el release remediado con la regla única alineada.
- **Siguiente acción única:** medir y publicar el punto de operación de `s08@e18` bajo la regla única en el release remediado, con umbral fijado solo en `val_select`.

### C-041 — Brier/ECE del `s08` final tras Platt

- **Criterio:** ajustar Platt exclusivamente en `val_select` del candidato final `s08@e18` (19 features) y evaluar Brier/ECE en `val_confirm`, sin usar el test.
- **Evidencia exacta:** medición ejecutada `evidence/finalizacion/medicion_C041_platt_s08_e18.json`, calculada desde `lab_runs/s08_meta_logistic_oof__63aa74ef74ed/predictions_val.csv`. El método se identificó reproduciendo `lab_runs/s08_meta_logistic_oof__aacc31fd66ba/rm05_platt.json`: `LogisticRegression(C=1.0)` sobre score crudo; «before» coincide exacto y «after» difiere 2,3e−7 en Brier por tolerancia del solver.
- **Hash/versión:** dataset `c031d4b8…`; config candidato `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`; semilla 42; git `3654cb0…`; Python 3.14.3 / scikit-learn 1.9.0 del venv. SHA-256 del JSON de medición: `494671f51822558691369fbde8b3d7cec61cfddd21fd0bb8932bfbb66199cb5d`.
- **Alcance medido:** `val_select` 4.595 filas / 226 fraudes; `val_confirm` 3.064 / 156. Brier 0,042935624679956444 → 0,02390566059000845; ECE 0,054433687575846545 → 0,016014060556363924. Platt a=5,3678543658746705, b=−5,303467052034632. PR-AUC 0,8525123091244563 y ROC-AUC 0,9761467040524814 invariantes. Test sin usar; umbral no reajustado mirando `val_confirm`.
- **Brecha restante:** ninguna para este criterio. La medición es diagnóstica: no implica que el servicio aplique Platt (decisión de arquitectura separada).
- **Siguiente acción única:** usar estos valores en la nota de calibración cuando se autorice editar notas, citando el JSON ejecutado.

### C-042 — Latencia de la cascada completa

- **Criterio:** p50/p95 del camino completo de `s08@e18` (features, base, IF, meta-modelo, política, HTTP) sobre el release remediado, con calentamiento y concurrencias declaradas.
- **Evidencia exacta:** `lab_runs/rm18_rm20_latency/rm18_rm20_summary.json` (artefactos 3.0.0, `e18`, 480 solicitudes, calentamiento 20 excluido, concurrencia 1, 0 errores: endpoint p50 86,661 ms / p95 125,5015 ms; IF en cascada 36,8015 ms; `risk_fusion` 0,0287 ms). `evidence/ml/rm20_latency.json` conservado como **fallido** (100 errores), excluido. Nota 16 §6 declara la falta.
- **Hash/versión:** artefactos `3.0.0` (digest `af180ebed6f2ba2435a5ec99407df55d1d02bc0f4db527f91ca40f5550a51484` en los guard); dataset `c031d4b8…`; semilla 42. `artifacts/3.0.0` tiene 25 features y `thresholds.json` v3.1.1, no el vector de 19 del candidato.
- **Alcance medido:** solo `e18` sobre artefactos 3.0.0 a concurrencia 1; sin medición del paso de meta-modelo ni de la cascada de dos etapas.
- **Brecha restante:** no existe medición de latencia para `s08@e18` ni para el release remediado. El bloqueo por LightGBM ya no aplica al intérprete del laboratorio.
- **Siguiente acción única:** ejecutar la prueba de carga de la cascada `s08@e18` en el venv del laboratorio y publicar un JSON de p50/p95 con desglose y corridas fallidas etiquetadas.

### C-043 — Capacidad del release integrado

- **Criterio:** decisiones/s del release integrado (backend + ML) tras desacoplar el trabajo bloqueante, con varios niveles de concurrencia.
- **Evidencia exacta:** `lab_runs/rm21_after/rm21_before.json` (7,9687 dec/s) y `rm21_after.json` (9,3901 dec/s; concurrencia 1, 480 solicitudes, 0 errores) — servicio ML aislado. `evidence/release_unico/rendimiento_00_metodo.json` y `rendimiento_01_resultados.json` — release 3.0.0 integrado, 240 solicitudes por nivel, 0 errores: 14,20 / 20,11 / 20,754 dec/s a concurrencias 1/5/10; p50 67,776 / 238,501 / 463,607 ms; p95 88,881 / 322,144 / 686,057 ms.
- **Hash/versión:** commit del release único `ca7c897a1efaf33684d0ad10f00f09ed2ce96619`; dataset `c031d4b8…`; modelo `3.0.0`; 15 migraciones Flyway con `ddl-auto=validate`. Las mediciones RM-21 no registran hash explícito del código modificado.
- **Alcance medido:** ML aislado a concurrencia 1 antes/después; release 3.0.0 integrado a 1/5/10. Ninguna de las dos es una medición post-remediación de C-043 sobre el release integrado.
- **Brecha restante:** falta la medición integrada posterior al desacoplamiento con el mismo hash de código y artefactos, en varios niveles de concurrencia.
- **Siguiente acción única:** medir el release integrado post-remediación a concurrencias 1/5/10 y publicar el JSON con solicitudes declaradas/completadas, errores y p50/p95.

### C-044 — Efecto de `is_cold_start` en el base

- **Criterio:** re-entrenar con `is_cold_start` en el vector y medir PR-AUC y coste de `e18'` en `val_confirm`, publicando JSON.
- **Evidencia exacta:** `lab_runs/e18_prime_rm14__bad94bbcea76/rm14_e18prime.json` — estado `completado`, fecha 2026-11-15, PR-AUC 0,8384, coste supuesto $3.400, precisión 0,2517, recall 0,9487, FPR 0,1513, TP 148/FP 440/FN 8, Brier 0,0331, umbral 0,1460 en `val_select`.
- **Hash/versión:** run `e18_prime_rm14__bad94bbcea76`; config `bad94bbcea762d8cca48dafe4d6e41a1bd6d5599d0709743daaa081a3078cc1b`; semilla 42; git `c4fe202803d975b06721b04df11ef3fc486339c4`; dataset `c031d4b8…`; 16 features; test sellado sin usar.
- **Alcance medido:** laboratorio sobre `val_confirm` (3.064 / 156). Efecto combinado V1→V3: PR-AUC −0,0131, coste +$205.
- **Brecha restante:** ninguna para el criterio de C-044. La variante V2 de la ablación de la nota 12 (sin velocidad y sin cold start) no existe; eso pertenece a la descomposición A+B, no al criterio de cierre de esta tarjeta.
- **Siguiente acción única:** citar el artefacto `rm14_e18prime.json` en la nota de RM-14 cuando se autorice editar notas, sin re-medir.

### C-045 — Referencias operativas

- **Criterio:** valores de referencia de drift, prevalencia, ratio FP y cold start en operación, con periodo, denominadores y cobertura conocidos.
- **Evidencia exacta:** `zerofraude-informes/notas/18_referencias_operativas_drift_prevalencia_fp_cold_start.md` (§1: no hay tráfico operativo, `fraud_analyses` sin columna de etiqueta confirmada, `/metrics` con 4 contadores y 5 percentiles; §5: trece `[[FALTA]]`). Auditoría #6 AR-10.
- **Hash/versión:** sin artefacto operativo versionado; el lote sintético `c031d4b8…` y la traza `evidence/release_unico/` están explícitamente excluidos como sustituto.
- **Alcance medido:** instrumentación en código (18 campos en `fraud_analyses`, `AlertService.reviewAlert`, `StatisticsController`, `/metrics`) sin filas reales de operación.
- **Brecha restante:** no hay etiquetas maduras, cobertura de revisión, denominadores reales ni serie operativa. Es un dato externo que el repositorio no puede generar; instrumentar código no sustituye a recoger datos.
- **Siguiente acción única:** instrumentar drift, prevalencia, ratio FP y cold start en `/metrics` y recoger una ventana operativa de 30 días con etiquetas maduradas a 7 días antes de publicar referencias.

---

## 3. Corridas fallidas conservadas

| Artefacto | Estado | Uso |
|---|---|---|
| `evidence/ml/rm20_latency.json` | Fallida: 100 errores | Excluida de C-042; no se usa para afirmar latencia |
| `python` global sin LightGBM | Fallida: `ModuleNotFoundError` | Excluida como intérprete de laboratorio; no invalida las mediciones del venv |

## 4. Estado de edición

- No se han modificado notas ni informe en esta tarea.
- No se han modificado archivos de `zerofraude-informes/fuentes/`.
- No se han reajustado umbrales mirando `val_confirm`; no se ha usado el test sellado.
- Artefactos creados: `evidence/finalizacion/estado_cierre.md`, `evidence/finalizacion/manifiesto_candidato.md`, `evidence/finalizacion/medicion_C041_platt_s08_e18.json`.
