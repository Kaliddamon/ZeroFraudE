# Estado de cierre de C-038 a C-045 — ZeroFraudE

**Fecha:** 29 de noviembre de 2026.
**Alcance del archivo:** registro común de C-038 a C-045 y base de consolidación de notas/informe ejecutada en Prompt 9.
**Fuente de verdad:** repositorio y artefactos existentes, no el historial del chat.
**Regla:** una corrida, nota o JSON existente no cierra por sí sola; se compara su alcance con el criterio de cierre. Las corridas fallidas se conservan, se etiquetan como fallidas y no se usan como resultado.
**Unidad de porcentaje:** toda discrepancia se expresa con numerador, denominador y unidad (`filas` = transacciones; `pares` = transacción × feature de velocity).
**Convención de cifras:** cada cifra publicada declara dataset, candidato, partición y etiqueta de coste. El dataset canónico es `fraud_detection_ml/data/raw/synthetic_transactions.csv` (SHA-256 `c031d4b8…`) cuando no se indique otro; la etiqueta de coste es `supuesto FP=USD~5 / FN=USD~150, no validado por C-039` o `no aplica` para mediciones sin importes. Ninguna cifra de latencia lleva etiqueta de coste.
**Estado terminal de la decisión C-040 (política de serving):** `decisión externa pendiente` (`BLOQUEADO_DECISION_PRODUCTO`). No existe decisión aplicada; el servicio no se ha modificado. Ficha única de solicitud: `evidence/finalizacion/RM-04/decision_producto_pendiente.md`. Complemento de registro del 29-11-2026: `evidence/finalizacion/RM-04/ficha_decision_C040.md`, que documenta la ausencia de decisión y marca `NO AUTORIZADO` el cambio de política, sin sustituir la ficha única ni abrir una tercera opción. Los demás estados blocked del archivo (C-039, C-042, C-045) son dependencias propias, no decisiones alternativas de C-040.

**Registro de integración del 29-11-2026:** `evidence/produccion/integracion_bloqueo.md`. La integración de `s08@e18` en `FraudDetectionService`/`app.py` no se inició: el Prompt 1 cerró la paridad como **`BLOQUEADO`** con cifras verificadas (`evidence/produccion/paridad/contrato_y_diferencias.md`, §4–§7; detalle en §2.6) y el Prompt 2 dejó `BLOQUEADO_DECISION_PRODUCTO` con cambio de política `NO AUTORIZADO`. No se creó manifiesto de serving, no se copiaron artefactos al producto, no se entrenó ni recalibró y no se declaró listo para piloto ni operación general. Sí se ejecutaron verificaciones acotadas de paridad y una suite de prueba nueva que no altera la política ni el servicio.

---

## 0. Preflight del entorno (ejecutado)

| Comprobación | Resultado |
|---|---|
| Intérprete del laboratorio | `fraud_detection_ml\venv\Scripts\python.exe`, Python 3.14.3 |
| LightGBM en ese intérprete | **4.7.0**, disponible (`...\venv\Lib\site-packages\lightgbm\__init__.py`) |
| Resto del entorno del venv | scikit-learn 1.9.0, pandas 3.0.5, numpy 2.5.2, joblib 1.5.3 |
| `python` global del sistema | `C:\Users\CRIST\AppData\Local\Python\pythoncore-3.14-64\python.exe`, 3.14.3, **sin metadatos de LightGBM** (`PackageNotFoundError`) |
| Consecuencia | El bloqueo «lightgbm no instalado en este entorno» de las notas 11–18 corresponde al intérprete global, no al del laboratorio. No se instalaron paquetes ni se cambiaron versiones. |

`requirements.txt` documenta `lightgbm>=4.3`; 4.7.0 es consistente con ese requisito. El entorno registrado en `lab_runs/s08_meta_logistic_oof__63aa74ef74ed/run.json` ya declaraba `lightgbm 4.7.0` y `scikit-learn 1.9.0`.

---

## 1. Clasificación resumida

| ID | Clasificación | Brecha que impide cerrar |
|---|---|---|
| C-038 | **CERRADO** | Ninguna para el criterio de medición controlada; reconstrucción de perfiles/fallback de serving pendiente si aún aplica al despliegue (§2.5). |
| C-039 | **BLOQUEADO_INPUT_EXTERNO** | Sin datos operativos nuevos en la búsqueda única del 29-11-2026; solicitud única `RM-03-DATOS-01` en `RM-03/inputs_negocio_requeridos.md` |
| C-040 | **MEDICIÓN CERRADA; `BLOQUEADO_DECISION_PRODUCTO`** | Decisión A/B pendiente de Producto/Riesgo (Finanzas para coste); ficha única emitida; política de serving sin cambiar |
| C-041 | **CERRADO** | Ninguna para el criterio declarado |
| C-042 | **CERRADO para medición técnica con `s08@e18` cargado en runtime aislado; `BLOQUEADO_DEPENDENCIA_RUNTIME` para el camino productivo** | Sin brecha para la medición aislada; integración en `FraudDetectionService`/`app.py` no realizada y sin SLO aprobado |
| C-043 | **CERRADO para release y alcance medidos** | C-082: backend+ML, release 3.0.0, 240 solicitudes a concurrencias 1/5/10; `s08@e18` no integrado |
| C-044 | **CERRADO** | Efecto incremental medido en factorial velocity 24 h × `is_cold_start`; coste sigue siendo supuesto |
| C-045 | **Instrumentación PARCIAL; baseline BLOQUEADO_INPUT_EXTERNO** | Agregados LIVE verificados en código; feature coverage y etiqueta madura no calculables; faltan tráfico y etiquetas operativas representativas |

---

## 2. C-038 / RM-01: cierre por medición controlada

### 2.1 Semántica fijada y cambios de código

Semántica única aplicada a batch, validación y serving `[RM-01]`:

- Ventanas `[t-5min, t)`, `[t-1h, t)` y `[t-24h, t)` del **mismo usuario**.
- Historial elegible: **todas** las transacciones observadas con `timestamp < t`, sin consultar etiquetas. Transacciones simultáneas y la transacción actual quedan excluidas.
- La transacción actual se inserta en el historial de velocity **después** de predecir.
- El control anti-envenenamiento se conserva en el **perfil agregado de desviación** (`fit_transform` solo `is_fraud == 0`; serving solo LOW/MEDIUM sin `anomaly_alert`). No se aplica a la ventana de velocity: contar solo transacciones retenidas por riesgo en serving habría generado una asimetría frente al batch.
- Los perfiles persistidos antes de RM-01 no tienen `velocity_*`; el servicio usa el `recent_*` documentado como fallback y no alcanza paridad completa hasta reconstruirlos.

Cambios mínimos conservados antes/después en `evidence/finalizacion/RM-01/` (SHA-256):

| Archivo | ANTES | DESPUÉS |
|---|---|---|
| `temporal_features.py` | `d24e7acc2818cb525a7f55a83930e1c4102cba8f02341ce06477adf7a20ec172` | `0a97243773fd1a727a7e0f10d786f0a688d33c38aa504fb1dd77c3933349cac4` |
| `profile.py` | `10588d6d2adfb61c73c442792feef7b950f230d203c0b70f8b8005eecb6879cb` | `e6e1381749cb5648e8d9809b947cde1431b0b820e7dd12eab5cc545c39f3eccb` |
| `profiler.py` | `fbf21ff71297f1fe6d3598945d53552cdf1452e497decdbd1c8689d27933600e` | `2f15265312d4527f6f2072333c40898d59158fd3937288698e9bb145ff9736b0` |
| `service.py` | `1dbe853e26d4790efcd9d88ad767f78856099265987190a2173544f1a839cfc7` | `a7cd7f60318ae1c009b0a80e8ed98d9a83a1502986c57fb0cae466fbf2411305` |
| `config_e18.yaml` | `a323396432db96711d98f27ee393dc0b6d57b13c706635c792b739b36a213c05` | sin cambio |

### 2.2 Protocolo controlado

- Dataset: `fraud_detection_ml/data/raw/synthetic_transactions.csv`, 51.058 filas, SHA-256 `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2`.
- Config: hash `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c`; semilla 42; LightGBM; early stopping en `train_tail`; 19 features; mismo hash y mismas particiones en las dos corridas: train 35.740, train_fit 30.379, train_tail 5.361, val 7.659, val_select 4.595, val_confirm 3.064.
- Único cambio: semántica de velocity. Umbral seleccionado solo en `val_select` (0,14131374318763146 → 0,126189754911694); `val_confirm` usado una sola vez como confirmación.
- Test: `sealed`, `evaluated: false`, n=7.659, n_fraud=423. No se leyó ni se generó `predictions_test.csv`.
- Coste: FP=$5 y FN=$150 se mantienen como **supuesto no validado** del experimento `[C-039]`, no como coste derivado de negocio.

### 2.3 Resultados

| Partición | Métrica | ANTES | DESPUÉS | Delta |
|---|---|---:|---:|---:|
| `val_select` (ajuste) | PR-AUC | 0,8149201478892633 | 0,817186399407468 | +0,0022662515 |
| `val_select` | Precisión | 0,44766146993318484 | 0,430406852248394 | −0,0172546177 |
| `val_select` | Recall | 0,8893805309734514 | 0,8893805309734514 | 0 |
| `val_select` | FPR | 0,05676356145571069 | 0,06088349736781872 | +0,0041199359 |
| `val_select` | Coste supuesto | $4.990 | $5.080 | +$90 |
| `val_confirm` (confirmación única) | PR-AUC | 0,8515156882446732 | 0,8567944508901735 | +0,0052787626 |
| `val_confirm` | Precisión | 0,5186567164179104 | 0,5053763440860215 | −0,0132803723 |
| `val_confirm` | Recall | 0,8910256410256411 | 0,9038461538461539 | +0,0128205128 |
| `val_confirm` | FPR | 0,04436038514442916 | 0,04745529573590096 | +0,0030949106 |
| `val_confirm` | Coste supuesto | $3.195 | $2.940 | −$255 |

Matrices de confusión (TP/FP/FN/TN) en `val_confirm`: 139/129/17/2779 antes → 141/138/15/2770 después. En `val_select`: 201/248/25/4121 → 201/266/25/4103. Brier en `val_confirm`: 0,020121752546187976 → 0,019720589481895524. La lista de 19 features es idéntica; las importancias no son idénticas, detalle en `comparacion_features.csv`. Artefacto completo: `evidence/finalizacion/RM-01/comparacion_controlada.json`.

### 2.4 Paridad y corrección de porcentajes

| Comparación | Numerador / denominador | Unidad | Resultado |
|---|---|---|---|
| Batch ANTES vs. DESPUÉS en train_fit | 5 / 30.379 | filas | 0,0165 % de filas |
| Batch ANTES vs. DESPUÉS en train_fit | 25 / 182.274 | pares (transacción, feature) | 0,0137 % de pares; las 5 filas están entre las 10 filas con timestamp duplicado, sin cambios fuera de ellas |
| Batch DESPUÉS vs. serving con velocity, train_fit | 0 / 30.379 y 0 / 182.274 | filas y pares | 0,0000 % |
| Batch DESPUÉS vs. serving en streaming, validación con historial `train_fit + val` previa | 0 / 7.659 y 0 / 45.954 | filas y pares | 0,0000 %; 616 filas tienen al menos una feature de velocity distinta de cero |
| Batch DESPUÉS vs. serving, validación oficial con historial solo `train_fit` | 0 / 7.659 | filas | 0,0000 %, pero las seis features valen 0 en las 7.659 filas por el hueco temporal de 16 días; no discrimina semántica |
| `recent_*` (anti-envenenado) vs. velocity completa, train_fit | 687 / 30.379 | filas | 2,2614 % de filas |
| `recent_*` vs. velocity completa, train_fit | 3.927 / 182.274 | pares | 2,1544 % de pares |

Corrección del diagnóstico previo `[RM-01]`: `rm01_summary.json` registró 2.344 pares discrepantes sobre 7.659 × 6 = 45.954 pares, es decir **5,10 % de pares**; su campo `porcentaje_filas_con_discrepancia: 7.94` es 608/7.659, es decir **7,94 % de filas con al menos una diferencia**, no el total de valores. La nota 11 registró 617/7.659 = 8,06 % de filas para `tx_count_24h` (batch train+val frente a historial train-only); en la corrida controlada son 616/7.659 = 8,0428 % de filas y 2.368/45.954 = 5,153 % de pares. Esas diferencias son el efecto anti-fuga del diseño, no una asimetría residual de semántica. Detalle en `paridad_velocity.json`.

### 2.5 Cierre y alcance

C-038 se cierra porque hay paridad verificada con historial no vacío y una comparación post-cambio reproducible con el mismo dataset, split, semilla y variables. No se reintentó otra semántica: la medición estándar y la verificación de streaming usan la misma regla. Trabajo de despliegue pendiente, fuera del criterio de medición: reconstruir los perfiles persistidos del release para que `velocity_*` sustituya al fallback `recent_*`. En la carga real de `artifacts/3.0.0` se observó `READY True`, `MODEL_VERSION 3.0.0`, `N_FEATURES 25`, longitud de `velocity_timestamps` = 0 y de `recent_timestamps` = 7 en el primer perfil.

**Comandos de verificación ejecutados y resultados:**

| Comando (desde la raíz salvo el último bloque) | Resultado |
|---|---|
| `fraud_detection_ml\venv\Scripts\python.exe -c "... run_experiment(load_config('.../RM-01/config_e18.yaml'), runs_root='.../lab_runs_antes', verbose=True)"` | Reproduce e18: `best_iteration=239`, umbral 0,14131374318763146, `val_confirm` coste $3.195 / 268 alertas |
| `fraud_detection_ml\venv\Scripts\python.exe -c "... run_experiment(load_config('.../RM-01/config_e18.yaml'), runs_root='.../lab_runs_despues', verbose=True)"` | `run_id e18_conf_full_hygiene__96463c5d184b`; umbral 0,126189754911694; `val_confirm` coste $2.940 |
| `fraud_detection_ml\venv\Scripts\python.exe evidence\finalizacion\RM-01\verificar_paridad.py` | `paridad_train: 0`, `paridad_validacion: 0`, `cambios_batch_train: 5`; verificación streaming 0/7.659 filas y 616 filas no nulas |
| `fraud_detection_ml\venv\Scripts\python.exe evidence\finalizacion\RM-01\comparar_corridas.py` | `val_confirm` PR-AUC 0,8515156882446732 → 0,8567944508901735; coste $3.195 → $2.940 |
| Desde `fraud_detection_ml`: `venv\Scripts\python.exe -m py_compile src/features/temporal_features.py src/behavioral/profile.py src/behavioral/profiler.py src/inference/service.py` | `PY_COMPILE_OK` |
| Desde `fraud_detection_ml`: `venv\Scripts\python.exe -m pytest tests/integration/test_train_serve_parity.py -q` | `4 passed, 1813 warnings in 7.79s` (suite existente; no se añadió ninguna) |
| Desde `fraud_detection_ml`: carga real con `FraudDetectionService.load(artifacts_dir='artifacts/3.0.0')` | `READY True`, `MODEL_VERSION 3.0.0`, `N_FEATURES 25`, `PROFILE_USERS 4995`, fallback legacy confirmado |

Se observó `LGBMDeprecationWarning: The argument 'eval_set' is deprecated...` en las dos corridas; no afectó a los resultados ni se cambió la versión de LightGBM.

---

## 3. Detalle de los pendientes restantes

### C-038 — Paridad de semántica de velocity

- **Criterio:** medir PR-AUC y coste con semántica de velocity igualada entre entrenamiento y serving y publicar el JSON de medición `[notas/21 RM-01]`.
- **Estado:** **CERRADO**. Criterio, evidencia, hashes, resultados y comandos en §2. La nota 11 y la nota 99 siguen sin editar; su texto anterior debe citarse junto a `comparacion_controlada.json`, no en lugar de él.

### C-039 — Costes derivados de medición

- **Estado:** **BLOQUEADO_INPUT_EXTERNO**. Tras el cierre anterior se ejecutó una sola pasada de búsqueda el 29-11-2026 (1.491 archivos elegibles) para comprobar si se habían añadido datos operativos. No se había añadido ninguno. No se repitió ni se repetirá la búsqueda.
- **Evidencia de la búsqueda única:** 4 coincidencias por nombre, todas de documentación/código (`adr-002-umbrales-operativos.md`, dos DTO de revisión y `alert-review.spec.ts`), y 25 archivos de texto con menciones conceptuales, todos en fuentes, notas, código de sensibilidad/pruebas, texto extraído del artículo o la propia plantilla. Ningún CSV/Parquet/JSON con registros operativos. No se localizó `cost_reassessment_e18s08/analysis.json`; sus escenarios son ilustrativos y quedan excluidos como datos de negocio. `zerofraude-informes/fuentes/cost_and_risk_policy_audit.md` (B-01, B-10, B-11, CR-24 a CR-27) y `zerofraude-informes/notas/14_costes_medidos_supuestos_sensibilidad.md` documentan la ausencia de F-01, F-04 y F-05. [C-039]
- **Alcance:** montos medidos solo en el dataset sintético; `$5`/`$150` son supuestos no validados. No se denominó «coste real» a importes sintéticos ni a parámetros ilustrativos. No se implementó función de coste económica, no se calculó ranking ni provisional, no se ajustó umbral alguno y el test permanece sellado. [C-039]
- **Solicitud única registrada:** `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md` contiene `RM-03-DATOS-01`: esquema exacto F-01…F-06, formatos, campos obligatorios, responsables por área (Operaciones, Finanzas, Riesgo, Producto y Data Engineering) y criterios de aceptación AC-01…AC-11. No se creó una nota paralela; no se editaron las notas 22/99 ni el artículo. [C-039]
- **Brecha:** falta el paquete operativo con periodo y moneda, coste horario y tiempo de revisión por alerta, decisiones maduras con denominador/cobertura, operaciones legítimas bloqueadas y consecuencia económica, pérdidas netas y recuperaciones, acciones ejecutadas por banda y capacidad de la cola. Operaciones aporta F-01/F-06; Finanzas certifica coste horario, F-04/F-05 y la regla neta; Riesgo aporta casos maduros; Producto/Riesgo determina acciones por banda; Data Engineering entrega extractos seudónimos y manifiesto. [C-039]
- **Siguiente acción única:** esperar el paquete único `RM-03-DATOS-01` completo y aceptado según AC-01…AC-11; solo después de esa entrega se acordará la función de coste, se seleccionará una vez en `val_select`, se confirmará una vez en `val_confirm` y se conservará el test sellado. [C-039]

### C-040 — Regla única score → banda → acción

- **Estado:** **medición de laboratorio cerrada; `BLOQUEADO_DECISION_PRODUCTO`**. Estado terminal: `decisión externa pendiente`. No se ha aplicado decisión ni modificado el servicio. El JSON no cambia configuración ni acciones del producto.
- **Ficha única:** `evidence/finalizacion/RM-04/decision_producto_pendiente.md`, para Producto y Riesgo, con Finanzas en la opción A. Presenta exactamente dos opciones: A (integrar el calibrador medido y alertar con score calibrado ≥0,06146311185902115, con la acción para MEDIUM sometida a aprobación) y B (conservar score crudo y alertas HIGH/CRITICAL; regla de laboratorio como diagnóstico). Solicita una sola respuesta A o B con la aprobación de acciones por banda. No se generaron versiones alternativas de la política.
- **Regla medida:** score crudo de `s08@e18` → calibrador Platt RM-05 congelado (`sigmoid(a·score+b)`) → banda de referencia 3.1.1 (LOW <0,05; MEDIUM [0,05,0,25); HIGH [0,25,0,50); CRITICAL ≥0,50) → alerta de laboratorio si score calibrado ≥0,06146311185902115. Ese umbral cae en MEDIUM. En serving la configuración actual opera sobre score crudo, alerta solo HIGH/CRITICAL, y no carga Platt.
- **Acciones documentadas del servicio:** LOW/MEDIUM no crean alerta; HIGH crea alerta para revisión; CRITICAL usa el mismo flujo de revisión que HIGH. No hay bloqueo automático ni se atribuye challenge/step-up a MEDIUM. Anomaly alert es una señal separada.
- **Selección congelada antes de confirmación:** threshold elegido una sola vez en `val_select` (4.595/226) al minimizar FP=$5/FN=$150; coste $4.935, supuesto no validado. El valor congelado quedó en `evidence/finalizacion/RM-04/umbral_congelado.json` antes de ejecutar el script que lee `val_confirm`.
- **Confirmación única:** `evidence/finalizacion/RM-04/decision_rule.json`. `val_confirm` (3.064/156): TP/FP/FN/TN 141/145/15/2.763; 286 alertas; precisión 0,4930; recall 0,9038; FPR 0,04986; PR-AUC 0,852512; Brier 0,023906; coste supuesto $2.975. Test sellado no usado. Métricas con score calibrado fijo; el umbral equivale por monotonicidad a 0,4801885266 en score crudo de este mismo run, sin mezclar corridas.
- **Diferencia operativa:** la regla de laboratorio alerta parte de MEDIUM; el servicio no alerta esa banda y además recibe score crudo. No se afirma equivalencia operativa.
- **Decisión única pendiente:** Producto y Riesgo, con Finanzas, deben responder A o B según la ficha única, con la aprobación de acciones por banda. Hasta esa decisión no se modifican umbrales ni acciones. El responsable, la fecha, la opción, las acciones aprobadas y el contrato/versionado (si A) quedan `[[FALTA: …]]` en la ficha; no se han recalibrado los parámetros ni releído `val_confirm` para seleccionar otra regla. [C-039]
- **Registro complementario del 29-11-2026:** `evidence/finalizacion/RM-04/ficha_decision_C040.md` registra que no hay responsable real, autoridad declarada, firma, fecha de decisión ni opción A o B con aprobación de acciones. Conserva `BLOQUEADO_DECISION_PRODUCTO` y marca el cambio de política como `NO AUTORIZADO`. LOW/MEDIUM sin alerta y HIGH/CRITICAL con revisión de analista se consignan como política vigente de score crudo y v3.1.1, **no** como aprobación nueva. Platt y la regla de laboratorio permanecen fuera de `serving`. Solo se permiten pruebas técnicas que no alteren la política vigente; no se autoriza promoción que dependa de Platt o de nuevas acciones. No se recalibró ni se reseleccionó umbral, no se ejecutaron pruebas y no se modificó el servicio [C-040].

### C-041 — Calibración Platt de `s08@e18`

- **Estado:** **CERRADO para medición diagnóstica del candidato exacto**; **promoción a runtime: NO**. No constituye promoción a producción y no se ha registrado cambio de estado por la decisión C-040, que sigue pendiente.
- **Candidato y protocolo:** `s08_meta_logistic_oof__63aa74ef74ed`, manifiesto canónico `s08@e18` con 19 features; config `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`; dataset SHA-256 `c031d4b8…`; Platt `LogisticRegression(C=1.0)` sobre score crudo, ajustado una sola vez con 4.595 filas de `val_select`. Parámetros fijados: a=5,3678543658746705, b=−5,303467052034632. Confirmación existente de 3.064 filas, 156 fraudes; test sellado no usado y umbral no reajustado.
- **Métricas existentes:** Brier 0,042935624679956444 → 0,02390566059000845; ECE 0,054433687575846545 → 0,016014060556363924 (10 bins de anchura igual en [0,1]); PR-AUC 0,8525123091244563 antes y después; ROC-AUC 0,9761467040524814 invariante.
- **Distribución y diagnóstico:** las distribuciones raw y calibrada por `val_select`/`val_confirm`, cuantiles e histogramas se registran en `evidence/finalizacion/RM-05/distribucion_scores.json`, desde las predicciones persistidas con hash verificado. En `val_confirm`, 2.799/3.064 scores calibrados (91,35 %) caen en [0,0,1); los bins [0,6,1] están vacíos y el máximo es 0,5161. La calibración comprime el rango hacia scores bajos; no se probaron calibradores sucesivos.
- **Persistencia:** `evidence/finalizacion/RM-05/platt_s08_e18.joblib`, SHA-256 `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb`. El servicio de contenedor incluye scikit-learn y joblib en `requirements.txt`; el artefacto se cargó en ese entorno de laboratorio y `predict_proba` reprodujo la transformación fijada. No hay evidencia de que el servicio real cargue/aplique este calibrador.
- **Hashes y evidencia:** medición `evidence/finalizacion/medicion_C041_platt_s08_e18.json` (actualizada con rutas de persistencia/distribución); predicciones base SHA-256 `295883458ae40183d9b388a00fc579bd74a92f6eed36c78a388dfeec70b175bb`. Script reproducible: `evidence/finalizacion/RM-05/persistir_platt_rm05.py`.
- **Condición de promoción pendiente:** validar el shift de score entre OOF y el camino real de serving y decidir/implementar si el runtime aplica Platt. La caída de ECE no resuelve por sí sola esa condición. La concentración del 91,35 % en [0, 0,1) es diagnóstica. No se ha promovido al runtime; solo se registraría promoción si se aprobara la opción A de C-040.

### C-042 — Latencia de la cascada final

- **Estado:** **CERRADO para la medición técnica con `s08@e18` cargado en un runtime aislado de laboratorio** (`INTEGRADO_EN_LAB`). No promueve el candidato, no evalúa calidad predictiva y no equivale a integración productiva. El camino de `FraudDetectionService`/`app.py` conserva el bloqueo exacto `BLOQUEADO_DEPENDENCIA_RUNTIME`.
- **Criterio cumplido:** ruta completa `POST /predict` → preparación de features → modelo base → Isolation Forest → meta-modelo → Platt opcional → política de referencia → serialización → HTTP, con manifiesto único `s08_e18_lab/0.1.0` SHA-256 `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8`. La carga se ejecutó en `servidor_s08_lab.py` con `lab_s08_runtime.py`; `app.py` no registra esta ruta y `production_policy_active=false`. El estimador meta exacto ya estaba persistido en `runs_root/fusion_studies/<base_run_id>/`; el preflight anterior `preflight_bloqueo.json` revisó solo la carpeta del run candidato (`runtime_loads_meta_model=false`, `candidate_run_dir_contains_persisted_meta_model=false`, `requests_sent=0`) y su `reason_to_stop` literal se conserva: «No ejecutar una carga sobre e18/3.0.0: no satisface el criterio s08@e18. Reanudar solo después de persistir e integrar el meta-modelo exacto y publicar manifiesto de hashes». Ese bloqueo sigue vigente para servir por `FraudDetectionService`.
- **Preflight:** `evidence/finalizacion/RM-20/medicion_s08/preflight_s08.json` registró `passed=true` y `benchmark_requests_sent=0` antes de autorizar la carga. Confirmó base `a0de9bb0643cf6f2009226d10dc7949c78a43d54541257d0fa89d92155afbd47`, IF `7a8e147e1cb12b5cc6069857d16390c46142b85aa498d46d223a0d4823c7a56c`, meta `cc4ddf44fdfaf88492b2d018e4aab6cc86ff56227a8af5f29282451bb9565915`, módulo `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c`, 19 features y 4 entradas del meta en orden, y versiones del entorno.
- **Diseño ejecutado:** 20 calentamientos excluidos y 240 solicitudes medidas por concurrencia 1/5/10, en dos configuraciones separadas sin cambiar parámetros: Platt desactivado y Platt activado. Un proceso de servidor por configuración, crudos y logs conservados. La corrida válida no requirió reintentos.
- **Resultados HTTP** (percentiles y máximo sobre respuestas `200`; timeouts contados aparte):

| Configuración | Conc. | p50 (ms) | p95 (ms) | máx. (ms) | Throughput (sol/s) | Errores | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Platt desactivado | 1 | 4.802,527 | 5.369,648 | 6.831,854 | 0,206 | 0 | 0 |
| Platt desactivado | 5 | 22.830,650 | 26.337,084 | 30.020,396 | 0,221 | 0 | 0 |
| Platt desactivado | 10 | 45.574,394 | 54.033,807 | 59.976,859 | 0,230 | 2 | 2 |
| Platt activado | 1 | 4.696,507 | 5.332,928 | 5.616,714 | 0,213 | 0 | 0 |
| Platt activado | 5 | 24.605,177 | 31.209,642 | 35.493,491 | 0,198 | 0 | 0 |
| Platt activado | 10 | 44.682,702 | 56.828,972 | 60.083,424 | 0,218 | 12 | 12 |

- **Desglose observado:** la mayor contribución al p50 provino de la preparación de features y sus señales auxiliares: 2.371,706/2.353,523 ms en concurrencia 1 y 17.154,588/16.392,118 ms en concurrencia 10 con Platt desactivado. El coste mediano de Platt fue 0,314/0,308/0,280 ms en concurrencias 1/5/10. Base, IF, meta-modelo, política, serialización, p95 y máximo por componente están en `resultados_s08.json`; el resumen validado está en `resultado_medicion_s08.md`.
- **Timeouts y límites:** los 14 timeouts son `ReadTimeout` del cliente a 60 s en concurrencia 10; no hubo otros errores HTTP. El máximo observado no caracteriza la cola por encima de 60 s. No hay SLO aprobado, por lo que no se declara aceptabilidad. La medición no estima capacidad de producción, no usa etiquetas y no reporta precisión ni PR-AUC. No se reutilizó la latencia de `e18`/3.0.0 ni la corrida RM-20 fallida.
- **Incidencias conservadas:** los fallos por URL relativa en `httpx` y la ejecución intermedia sin solicitudes HTTP quedan en `incidencias_s08.json`, `*_FALLIDO_URL.json` y sus logs. La reanudación única se ejecutó tras corregir y verificar la URL absoluta con una solicitud técnica fuera de los niveles medidos.
- **Evidencia de integración y medición:** `evidence/finalizacion/RM-20/integracion_s08/resultado_integracion_s08.md` (`INTEGRADO_EN_LAB`, `SHIFT_OOF_SERVING_GRAVE` como impedimento de promoción) y `evidence/finalizacion/RM-20/medicion_s08/` (`metodo_s08.json`, `manifest_s08.json`, `resultados_s08.json`, `crudos_s08.json`, `resultado_medicion_s08.md`). La ruta aislada reprodujo 240/240 filas de `val_select` contra `predictions_val.csv` (sin etiquetas; `max_abs_diff = 1.1102230246251565e-16`).
- **Pendiente externo, distinto del bloqueo de integración:** Producto/Riesgo debe decidir si integra Platt y la política productiva (C-040). Esa decisión no altera el cierre de la medición técnica ni el estado `BLOQUEADO_DEPENDENCIA_RUNTIME` del camino productivo.

### 2.6 Paridad de contrato entre la ruta aislada y `FraudDetectionService`/`app.py` (29-11-2026)

- **Cierre: `BLOQUEADO`.** No se alcanza `PARIDAD VERIFICADA`. Criterio y tolerancias se congelaron antes de comparar en `evidence/produccion/paridad/contrato_y_diferencias.md` §1; no se ajustaron después de ver los resultados. Tolerancias: exacta para nombres, orden, banderas, bandas y ventanas; `1e-12` en proceso; `5e-5` en señales ya serializadas.
- **Comandos y resultados:** desde la raíz, `fraud_detection_ml\venv\Scripts\python.exe evidence\produccion\paridad\verificar_paridad.py --out evidence\produccion\paridad\resultados_paridad.json` → `BLOQUEADO`; desde `fraud_detection_ml`, `venv\Scripts\python.exe -m pytest tests\integration\test_s08_paridad_contrato.py -q` → `7 passed`; desde la raíz, `fraud_detection_ml\venv\Scripts\python.exe evidence\produccion\paridad\generar_diff_estructurado.py --result ... --out ...` → 21 filas. No se ejecutaron benchmarks, no se entrenó, no se recalibró y no se leyó el test sellado ni `val_confirm` para ajustar.
- **Datos:** 240 fixtures de `evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json`, sin etiquetas. La ruta productiva se cargó desde una copia temporal de `artifacts/3.0.0`, sin tocar perfiles versionados. `resultados_paridad.json` (SHA-256 `8037bcf5cbc5d4c6d45dedc584b9367e1c09cb07bb0909d9a565f62517c55ea5`) contiene filas, hashes y comprobaciones.
- **Contrato:** laboratorio 19 features y 4 entradas del meta con manifiesto `s08_e18_lab/0.1.0`; servicio 25 features, sin `meta_model.joblib`, sin `meta_score` y sin registro de la ruta en `app.py`. Diferencias `serving_feature_count`, `serving_feature_order`, `app_route_not_registered`.
- **Salidas (numerador/denominador):** `fraud_probability` 236/240 filas fuera de tolerancia, máx. 0,9064390182170442; `anomaly_score` 240/240, máx. 0,4945301676945949; `behavioral_deviation` 163/240, máx. 0,4468; `meta_score` reconstruido 188/240, máx. 0,9995078172378361; `is_cold_start` 46/240; banda 49/240. No hay excepción justificable por redondeo a 4 decimales ni por serialización HTTP.
- **Comprobaciones sin diferencia observada:** el control con timestamps iguales y exclusión de la transacción actual coincide en inferencia y lote; el caso ausente da `is_cold_start=1` y desviación 0,0 en ambas rutas; tras reiniciar el proceso coinciden el hash del archivo de perfiles (`9d02aa9266459d0efec90122de09a1093b49d98ed82c44f85a9b30dec8c97ab0`) y el digest de valores (`8ac53060f59a06f6ad565e006b1467a5391de31fee0c9727a3cd079acd422a7b`). El servicio parte de 4.995 perfiles con `velocity_timestamps` vacío y fallback `recent_*`, distinto del historial congelado del laboratorio.
- **Hashes antes/después:** los 17 archivos y artefactos de `FROZEN_HASHES` no cambiaron antes ni después de la corrida (`hashes_congelados_antes: []`, `hashes_congelados_despues: []`). El hash de entrada de este registro era `ec3dd7131de2a277a2a35b5ccb27490697f4cac9e2888bdc70bdb996a746689c`; el hash posterior de este propio archivo no se consigna por autorreferencia. Hashes de los artefactos nuevos: `verificar_paridad.py` `539ff7af61cd9dfd9c3812f8647e365e612b6eb7a4bea1a5ffdb5c4d4c8e5566`, `generar_diff_estructurado.py` `aa1e90118432e452138f02ffa37091056adc8c34cefc7f420d7935397389e66d`, `diff_estructurado.csv` `269650eca70bca52c4df4d32be99a1a5c24c9373e3298f2c997d6428c2c0ede7`, `test_s08_paridad_contrato.py` `fca8d469679494e65b7ce5f35557e56eaea17b8e97761ee6eea4f6fbd7e32020`. El hash de `contrato_y_diferencias.md` se consigna en el registro de edición (§5).
- **Decisión necesaria:** no es una corrección determinista de serialización u orden. Requiere decidir `D-PROM-01` (servir el candidato exacto con su manifiesto, bundle, 19 features, IF y meta-modelo) y, para bandas, acciones o Platt, `D-POL-01`/`D-CAL-01`; C-040 permanece `BLOQUEADO_DECISION_PRODUCTO`. No se modificaron `service.py`, `app.py`, configuraciones, artefactos ni perfiles. El camino productivo conserva `BLOQUEADO_DEPENDENCIA_RUNTIME`.

### C-043 — Capacidad integrada backend + ML

- **Estado:** **CERRADO para el release y alcance medidos (3.0.0)**. Se reutiliza C-082; no se generó otra corrida.
- **Validación literal:** `evidence/release_unico/traza_00_manifiesto.json`, `rendimiento_00_metodo.json`, `rendimiento_01_resultados.json` y `rendimiento_02_crudos.json` comparten release `release_unico`, commit `ca7c897a1efaf33684d0ad10f00f09ed2ce96619`, dataset SHA-256 `c031d4b8…` e imágenes registradas. Método confirma misma huella entre traza y rendimiento, endpoint integrado `POST /api/v1/transactions`, base de datos limpia por nivel y 20 solicitudes de calentamiento excluidas.
- **Código del commit medido:** `app.py` blob SHA-256 `d05bf3ab21d224ccf9099932d8b08c8fb7290790e497a0088af5049ae8d3c24f`, con `run_in_executor`; `service.py` blob SHA-256 `847e675b3c3a26882857abafea671337b2a9a5cce4e2de9dac33dba19e8a151a`, con persistencia de perfiles fuera del hilo de petición mediante `atexit`.
- **Resultados (un nodo, prueba breve; 240 por nivel, 0 errores):** concurrencia 1: throughput 14,20 solicitudes/s, p50 67,776 ms, p95 88,881 ms, max 273,703 ms; concurrencia 5: 20,11/s, p50 238,501 ms, p95 322,144 ms, max 556,634 ms; concurrencia 10: 20,754/s, p50 463,607 ms, p95 686,057 ms, max 1.047,523 ms. El archivo de resultados no registra timeouts en campo independiente.
- **Límites:** release 3.0.0, un nodo, 240 solicitudes por nivel, una repetición breve; no estima capacidad sostenida de producción. No es una medición del candidato `s08@e18` servido.
- **Alcance de s08:** `s08@e18` no está integrado al runtime; no se volvió a medir 3.0.0 como sustituto. Dependencia exacta de integración registrada en C-042/RM-20. La nota 17 y la nota 99 deben actualizarse en la consolidación: sus afirmaciones de que no hay niveles de concurrencia o medición integrada son incorrectas para C-082; conservar el límite de release/alcance.
- **Verificación reproducible:** `evidence/finalizacion/RM-21/validar_c082.py` valida los manifiestos, el commit medido, código y niveles; resultado `evidence/finalizacion/RM-21/validacion_C082.json`.

### C-044 — Efecto incremental de `is_cold_start` en el base

- **Estado:** **CERRADO para la ablación factorial de laboratorio**. La comparación anterior e18→e18′ confundía `is_cold_start` con la retirada de tres features velocity de 24 h; ese resultado se conserva solo como comparación de variantes.
- **Diseño ejecutado:** cuatro brazos factoriales; solo varían la inclusión conjunta de `tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h` y la inclusión de `is_cold_start`. Dataset canónico SHA-256 `c031d4b8…`; seed 42; mismos split temporal, entrenamiento LightGBM, early stopping `train_tail`, configuración de hiperparámetros, preprocesado y evaluación. Umbral mínimo de coste elegido separadamente en `val_select`; cada brazo confirmado una vez en `val_confirm`. Test sellado sin evaluar. Coste FP=$5/FN=$150: supuesto, no validado por C-039.
- **Features exactas por brazo:** e18 (velocity sí, cold sí, 19): `amount_log`, `hour_sin`, `hour_cos`, `day_of_week`, `is_weekend`, `is_night`, `user_avg_amount_30d`, `user_std_amount_30d`, `amount_z_score`, `amount_ratio_to_avg`, `is_new_device`, `is_new_country`, `is_new_merchant`, `user_tx_count_30d`, `days_since_last_tx`, `tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h`, `is_cold_start`; velocity sí/cold no (18): mismas variables salvo `is_cold_start`; velocity no/cold sí (16): las 15 primeras de e18 más `is_cold_start`; velocity no/cold no (15): las 15 primeras de e18.
- **Resultado en `val_confirm` (n=3.064, 156 fraudes):** velocity sí/cold sí: PR-AUC 0,856794; Brier 0,019721; precision 0,5054; recall 0,9038; FPR 0,04746; TP/FP/FN/TN 141/138/15/2.770; coste supuesto $2.940; umbral 0,126190. Velocity sí/cold no: PR-AUC 0,814421; Brier 0,030809; precision 0,3216; recall 0,9359; FPR 0,10591; matriz 146/308/10/2.600; coste supuesto $3.040; umbral 0,171034. Velocity no/cold sí: PR-AUC 0,838401; Brier 0,033143; precision 0,2517; recall 0,9487; FPR 0,15131; matriz 148/440/8/2.468; coste supuesto $3.400; umbral 0,146013. Velocity no/cold no: PR-AUC 0,841877; Brier 0,032906; precision 0,3251; recall 0,9295; FPR 0,10351; matriz 145/301/11/2.607; coste supuesto $3.155; umbral 0,148994.
- **Efecto condicional de cold start:** con las tres velocity presentes, incluir cold start cambia PR-AUC +0,042373 y coste supuesto −$100; sin esas velocity, cambia PR-AUC −0,003476 y coste supuesto +$245. El efecto depende de la condición de velocity; no se interpreta como mejora universal ni se cambia automáticamente la arquitectura. La decisión editorial `s08@e18` permanece vigente.
- **Trazabilidad y reproducibilidad:** `evidence/finalizacion/RM-14/resumen_factorial.json` contiene features, hashes de config/run/código, versiones, particiones y métricas; `ablation_factorial.yaml` y `resumir_factorial.py` documentan diseño y reconstrucción. Runs válidos: `runs_validos/`. Una ejecución inicial con exclusiones base sobrescritas se conserva en `runs/` como inválida y no entra al resumen.
- **Brecha restante:** ninguna para identificar el efecto incremental factorial bajo estas condiciones sintéticas; validez de los costes para negocio sigue bloqueada por C-039.

### C-045 — Referencias operativas

- **Criterio:** establecer referencias operativas de drift, prevalencia, FPR y cold start con periodo, denominadores, madurez y cobertura conocidos.
- **Instrumentación: PARCIAL, código compilado y verificado.** `GET /api/v1/statistics/operational-observability` agrega solo registros LIVE, sin IDs/PII: transacciones recibidas/analizadas/no analizadas y su cobertura; cold start true/false/unknown con denominador conocido; histograma de score; bandas y versiones; disponibilidad de señales; decisiones/cobertura de revisión; cobertura de score por versión de modelo; y población candidata de etiqueta madura. Las tasas con denominador cero y las métricas no calculables se devuelven nulas. Cobertura de features y etiqueta madura no son calculables con el esquema/regla actuales: se exponen como `NO_CALCULABLE`/nulas, nunca como cero. Contrato, fórmulas, periodo y ausencias en `evidence/finalizacion/RM-22-25/instrumentacion_y_baseline.md`.
- **Validación:** `mvn -q -DskipTests compile` correcto; única prueba existente `StatisticsServiceTest#emptyPeriod_shouldReturnNullRates` en verde con `-Djacoco.skip=true` (JaCoCo 0.8.12 del entorno no instrumenta class-file major 70). No se añadió ninguna prueba. La compilación y la prueba acreditan código, no despliegue.
- **Baseline:** **`BLOQUEADO_INPUT_EXTERNO`**. Un único barrido desde el cierre `3fa583f` no encontró extracto operativo con origen, periodo, cobertura y etiquetas maduras; los endpoints locales no estaban alcanzables. El dataset sintético, las corridas de laboratorio y C-082/E2E no se usan como sustitutos. Prevalencia, FPR poblacional, madurez de etiquetas e índices de drift permanecen nulos/no calculados; las decisiones de alerta no representan muestra de población porque las alertas se limitan a bandas seleccionadas. No se reanudó la búsqueda.
- **Próximo insumo:** ficha única `evidence/finalizacion/RM-22-25/ficha_unica_insumo_operativo.md`, con fuente, periodo aprobado, denominadores, cobertura, reglas de maduración y responsables (Data Engineering/Operaciones entrega; Producto/Riesgo y Finanzas definen). Debe incluir labels maduros representativos (población no alertada o muestreo probabilístico) y baseline versionado de score/features. No se toma “7 días” de la nota 18 como regla acordada.

---

## 4. Corridas fallidas conservadas

| Artefacto | Estado | Uso |
|---|---|---|
| `evidence/evidence/ml/rm20_latency.json` (ruta verificada; el estado anterior decía `evidence/ml/rm20_latency.json`) | Fallida: 100 errores | Excluida de C-042; no se usa para afirmar latencia |
| `evidence/finalizacion/RM-20/medicion_s08/*_FALLIDO_URL.json` y `fallo_*` | Fallidas: URL relativa en `httpx`; cero solicitudes HTTP de benchmark | Conservadas; excluidas de las cifras de C-042 |
| `python` global sin metadatos de LightGBM | Fallida: `PackageNotFoundError` | Excluida como intérprete de laboratorio; no invalida las mediciones del venv |
| `evidence/finalizacion/RM-01/discrepancias_serving_antes.csv` | Sin filas por diseño | No es una corrida fallida: refleja 0 diferencias en la validación con historial solo `train_fit` (§2.4) |

---

## 5. Estado de edición

- Consolidación del 29-11-2026: se editaron `zerofraude-informes/notas/22_registro_afirmaciones.md`, `notas/99_pendientes_remediacion.md`, las secciones LaTeX que describen arquitectura, decisiones, política y alcance (`secciones/arquitectura.tex`, `decisiones.tex`, `politica.tex`, `06-alcance-y-trabajo-futuro.tex`), `informe/checklist_entrega_IEEE.md` y este archivo. No se tocó `main.tex` ni la clase/geometría IEEEtran.
- Verificación de rutas previa a la edición: se comprobó la existencia de los artefactos citados. Se corregieron tres rutas de `notas/99` (`rm19_if_cost.json`, `rm20_latency.json`, `rm21_capacity.json`) y una de este archivo (`rm20_latency.json`): los archivos están en `evidence/evidence/ml/`, no en `evidence/ml/`. No se inventó ningún artefacto ausente.
- Compilación final desde `zerofraude-informes/informe/`: `pdflatex main.tex` → `bibtex main` → `pdflatex main.tex` ×2. `pdfinfo main.pdf`: **6 páginas**, 612 × 792 pts (US Letter), 234.474 bytes, dentro del máximo; sin citas sin resolver. No hizo falta recortar contenido ni tocar el formato.
- No se han modificado archivos de `zerofraude-informes/fuentes/`.
- No se han reajustado umbrales mirando `val_confirm`; no se ha usado el test sellado; no se han repetido las mediciones C-038, C-043 ni C-044; no se ha vuelto a entrenar `s08@e18` ni a recalibrar Platt.
- No se instalaron paquetes ni se cambiaron versiones; la consolidación no añadió una suite de pruebas nueva. La verificación de paridad posterior añadió únicamente `fraud_detection_ml/tests/integration/test_s08_paridad_contrato.py` (7 pruebas acotadas, sin test sellado ni `val_confirm`).
- Código modificado en tareas anteriores para RM-01: `fraud_detection_ml/src/features/temporal_features.py`, `src/behavioral/profile.py`, `src/behavioral/profiler.py` y `src/inference/service.py`; copias y hashes antes/después en `evidence/finalizacion/RM-01/`.
- Artefactos de RM-01: `config_e18.yaml`, `verificar_paridad.py`, `comparar_corridas.py`, `paridad_velocity.json`, `comparacion_controlada.json`, `comparacion_features.csv`, `cambios_velocity_train.csv`, `discrepancias_serving_antes.csv`, `lab_runs_antes/` y `lab_runs_despues/`.
- C-045: agregado de observabilidad en `fraud-detection-backend/` (`OperationalObservabilityService`, DTO y repositorio), contrato en `evidence/finalizacion/RM-22-25/instrumentacion_y_baseline.md` y ficha única de insumo en `evidence/finalizacion/RM-22-25/ficha_unica_insumo_operativo.md`; los cambios ajenos preexistentes del backend no forman parte del alcance deliberado de esta consolidación.
- C-039: `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md` conserva la solicitud única `RM-03-DATOS-01`, la búsqueda única del 29-11-2026 y los criterios AC-01…AC-11; las notas 22/99 y el artículo se editaron solo para reflejar el bloqueo y su alcance.
- C-040: `evidence/finalizacion/RM-04/decision_producto_pendiente.md` conserva `BLOQUEADO_DECISION_PRODUCTO`; dos opciones (A/B) y solicitud de aprobación de acciones. No se integró el calibrador, no se cambiaron bandas ni acciones del servicio, no se recalibró Platt ni se releyeron etiquetas de `val_confirm` para elegir regla.
- C-040 (registro complementario de esta tarea): creada `evidence/finalizacion/RM-04/ficha_decision_C040.md` sin responsable, firma ni datos financieros inventados y sin declarar aprobación de negocio. No se ejecutaron pruebas ni se cambiaron score, bandas, umbrales, calibrador ni acciones; los cambios preexistentes del árbol se dejaron intactos y no se creó commit.
- C-042 / integración (registro de bloqueo): creada `evidence/produccion/integracion_bloqueo.md`; las dos condiciones de entrada fallaron (paridad del Prompt 1 sin `PARIDAD VERIFICADA` y decisión del Prompt 2 ausente), por lo que no se integró el candidato, no se creó manifiesto de serving, no se copiaron artefactos ni se ejecutaron pruebas. El camino productivo conserva `BLOQUEADO_DEPENDENCIA_RUNTIME` y no se declara puerta cerrada ni disposición para piloto u operación general.
- C-042: ruta aislada, preflight, método, resultados, crudos, logs e incidencias en `evidence/finalizacion/RM-20/medicion_s08/` e integración en `RM-20/integracion_s08/`; el bloqueo exacto del camino productivo se conserva en `RM-20/preflight_bloqueo.json` y `metodo_y_bloqueo.md`.
- Otros artefactos de esta carpeta, creados en tareas anteriores: `evidence/finalizacion/manifiesto_candidato.md` y `evidence/finalizacion/medicion_C041_platt_s08_e18.json`.
- Commit de la consolidación: únicamente los ocho archivos editados aquí; se excluyen cambios preexistentes y cualquier archivo de `zerofraude-informes/fuentes/`.
- Cierre de paridad del 29-11-2026 (§2.6): creados `evidence/produccion/paridad/contrato_y_diferencias.md` (SHA-256 final `ffaad1ef4ef5519403edf253197417466ac181cbe290a99de3e3df7a9f822853`), `verificar_paridad.py`, `generar_diff_estructurado.py`, `resultados_paridad.json`, `diff_estructurado.csv` y `fraud_detection_ml/tests/integration/test_s08_paridad_contrato.py`; actualizado este registro. No se editó el informe ni `zerofraude-informes/fuentes/`. Los cambios preexistentes del árbol quedaron fuera de la entrega.

