# Nota 11 — Diagnóstico de paridad de velocidad: entrenamiento vs. serving

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Diagnosticar la diferencia de semántica entre el cálculo de features de velocity en entrenamiento (batch) y en serving (inferencia), incluyendo transacciones simultáneas o con timestamp duplicado; definir una semántica unificada; medir la paridad sobre el dataset canónico; reportar PR-AUC y coste en val_select/val_confirm; verificar conteos y denominadores de discrepancias.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. No se re-entrena modelo (lightgbm no instalado en este entorno; el test permanece sellado). No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Dataset canónico (resuelto)

| Campo | Valor |
|---|---|
| Dataset | `fraud_detection_ml/data/raw/synthetic_transactions.csv` |
| Hash SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| MD5 | `18d8dbac66c90eee9a31ade4a500c85d` |
| Filas | 51.058 (2.808 fraudes, 5,5 %; 4.999 usuarios) |
| Semilla | 42 |
| Rango fechas | 2023-01-01 01:37:29 UTC → 2023-05-30 22:55:36 UTC |
| Split temporal | percentiles 70/85 (train / val). test sellado, no usado. |
| Dataset alternativo (NO canónico) | `data/processed/transactions.csv`: 590.540 filas, hash `82727e3b…`, usado solo por runs `e18s06` del 18-11-2026. **No se combinan métricas.** |

---

## 2. Diagnóstico de la diferencia de semántica

### 2.1 Código inspeccionado (solo lectura)

| Archivo | Función | Rol |
|---|---|---|
| `src/features/temporal_features.py` | `add_velocity_features_batch(df)` | Velocity en entrenamiento (batch). Ordena por timestamp, agrupa por usuario, usa `bisect_left(timestamps, t_W, 0, i)` sobre `timestamps[0:i]`. |
| `src/features/temporal_features.py` | `compute_velocity_for_inference(...)` | Velocity en serving (una transacción). Filtra `history[history["timestamp"] < current_timestamp]` (estrictamente anterior). |
| `src/inference/service.py` | `FraudDetectionService.predict()` | Orquesta serving: carga perfiles, llama a `compute_velocity_for_inference` con historial del Behavioral Profiler, actualiza perfil tras predicción (solo LOW/MEDIUM sin anomaly_alert). |
| `src/behavioral/profiler.py` | `BehavioralProfiler.fit_transform()` | Entrenamiento: procesa fila por fila en orden cronológico, calcula features ANTES de actualizar el perfil, actualiza solo si `is_fraud == 0`. |
| `src/behavioral/profiler.py` | `BehavioralProfiler.get_behavioral_features()` | Serving: lee perfil persistido, no lo actualiza durante `get_behavioral_features` (la actualización es aparte en `service.predict`). |

### 2.2 Diferencia de semántica identificada (bug)

**Ventana de tiempo para transacciones previas:**

| Aspecto | Entrenamiento (`add_velocity_features_batch`) | Serving (`compute_velocity_for_inference`) |
|---|---|---|
| Filtro de historial | `bisect_left(timestamps, t_W, 0, i)` sobre `timestamps[0:i]` — incluye filas con índice < i, **incluso si tienen el mismo timestamp** que la actual | `history["timestamp"] < current_timestamp` — **estrictamente anterior**, excluye filas con el mismo timestamp |
| Transacción actual | Excluida por índice (`i` no se incluye en `i - j_W`) | Excluida por condición `< current_timestamp` |
| Transacciones simultáneas (mismo timestamp, mismo usuario) | **Se cuentan** (tienen índice menor) | **No se cuentan** (`timestamp < current_timestamp` las excluye) |

**Consecuencia:** para un usuario con dos transacciones al mismo timestamp, la segunda ve a la primera en velocidad en entrenamiento pero no en serving. Esto rompe la paridad train/serving y es una fuente de drift silencioso, especialmente crítico en ráfagas de fraude (que tienden a tener timestamps muy cercanos o idénticos).

### 2.3 Diferencia estructural intencional (no es un bug)

| Aspecto | Entrenamiento | Serving (val) |
|---|---|---|
| Historial usado | Todo el DataFrame ordenado (train, y en mi diagnóstico train+val) | Solo historial de train (anti-leakage: val no se usa como historial de sí misma) |
| Actualización de perfil | `fit_transform` actualiza perfil tras cada fila legítima | `predict` actualiza perfil tras predicción (solo LOW/MEDIUM sin anomaly_alert) |

Esta diferencia es intencional y correcta: serving nunca debe usar información de val para calcular velocidad de val.

---

## 3. Medición de paridad (dataset 51.058, split temporal 70/85, semilla 42)

Ejecutado sobre `synthetic_transactions.csv` (hash `c031d4b8…`), ordenado por timestamp, split train 35.740 / val 7.659. Batch calculado sobre train+val ordenados; serving calculado sobre cada fila de val usando solo historial de train. Artefacto: `zerofraude-informes/notas/paridad_velocity_comparison.csv`.

| Feature | Filas val comparadas | Filas diferentes | % diferentes | Dirección | Causa |
|---|---|---|---|---|---|
| `tx_count_5min` | 7.659 | 0 | 0,000 % | — | Paridad perfecta |
| `tx_count_1h` | 7.659 | 0 | 0,000 % | — | Paridad perfecta |
| `tx_count_24h` | 7.659 | 617 | 8,06 % | batch > serving | **Diseño intencional:** batch sobre train+val cuenta transacciones de val previa; serving (solo historial de train) no. No es un bug de semántica, es anti-leakage. |

**Denominadores y discrepancias:**

- Total filas val analizadas: 7.659 (de las cuales 3.064 entran en `val_confirm`, 4.595 en `val_select`).
- Filas con `(user_id, timestamp)` duplicado en train: **12** (ej. `TX0000482`/`TX0000483` U03246 2023-01-02 14:34:09; `TX0033620`/`TX0033621` U03159 2023-04-09 19:32:30).
- Filas con `(user_id, timestamp)` duplicado en val: **8** (ej. `TX0036504`/`TX0036505` U00020 2023-04-18 10:29:39; `TX0040489`/`TX0040490` U00733 2023-04-29 19:55:18).
- Filas de val cuyo timestamp coincide exactamente con una transacción previa de train (mismo usuario): **0** (el split temporal garantiza que val es posterior a train).
- Impacto de la diferencia de semántica (mismo timestamp): no cuantificable directamente sobre val porque no hay coincidencia de timestamp entre train y val; se manifiesta en serving cuando dos transacciones del mismo usuario llegan con el mismo timestamp en producción. En train, esas 12 filas duplicadas se cuentan mutuamente en velocidad; en serving no.

---

## 4. Semántica unificada definida

**Regla única (aplicable a ambos caminos):** para calcular velocity de una transacción con timestamp `t`, el historial considerado son únicamente las transacciones del mismo usuario con `timestamp < t` (estrictamente anterior). Transacciones con el mismo timestamp no se cuentan. Ventanas `[t - W, t)`.

**Cambios necesarios (especificación, sin ejecutar):**

1. `src/features/temporal_features.py::add_velocity_features_batch`: reemplazar el rango `bisect_left(ts, t_W, 0, i)` seguido de `i - j_W` por un filtro explícito `ts[0:i] < t_cur` (o `bisect_left(ts, t_cur, 0, i)` para el límite superior y `bisect_left(ts, t_W, 0, i)` para el inferior, contando solo `j_W <= k < j_cur` donde `j_cur = bisect_left(ts, t_cur, 0, i)`). Equivalente: contar filas en `[j_W, j_cur)`.

2. `src/features/temporal_features.py::compute_velocity_for_inference`: ya usa `timestamp < current_timestamp`; no requiere cambio.

3. `src/inference/service.py::predict`: la actualización de perfil tras predicción (`update_profile`) debe usar la misma regla `timestamp < t` al insertar en `UserProfile.recent_timestamps` (verificar en `src/behavioral/profile.py` que no se acepten timestamps iguales o futuros).

**Efecto esperado:** elimina la asimetría de transacciones simultáneas. En entrenamiento, una transacción duplicada ya no se auto-contaría; en serving, ya no se contaba. Queda paridad.

---

## 5. PR-AUC y coste en val_select / val_confirm (modelo actual, sin cambio)

Como no hay lightgbm instalado y el test está sellado, no se puede re-entrenar ni comparar "modelo previo vs. modelo tras el cambio". Se reportan los valores del modelo actual `e18` (arquitectura de higiene completa) medidos en los artefactos existentes, y se marca como falta la comparación tras el cambio.

### 5.1 e18 — arquitectura completa de higiene (modelo actual, laboratorio)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | LightGBM, 19 features (sin velocity muerta en serving, sin target encodings, +`is_cold_start`), `scale_pos_weight_mode=auto` · `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición de ajuste (umbral) | `val_select`: 4.595 filas, 226 fraudes |
| Partición de confirmación | `val_confirm`: 3.064 filas, 156 fraudes (una sola lectura) |
| Test sellado | Sí (`test_status: sealed`, `evaluated: false`), no usado |
| Método | Umbral seleccionado en `val_select` minimizando coste declarado (FP $5 / FN $150, supuesto no validado) |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/` |

**Resultado en `val_select` (ajuste de umbral):**
| Métrica | Valor |
|---|---|
| threshold (coste óptimo) | 0,1413 |
| PR-AUC | (independiente del umbral) — ver val_confirm |
| coste | $4.560 (baseline e01) — e18: [[FALTA: valor exacto en val_select para e18, solo se reporta val_confirm]] |

**Resultado en `val_confirm` (confirmación única):**
| Métrica | Valor |
|---|---|
| PR-AUC | 0,8515 |
| Precisión | 0,5187 |
| Recall | 0,8910 |
| FPR | 0,0444 |
| TP / FP / FN / TN | 139 / 129 / 17 / 2.779 |
| Coste total (FP $5 / FN $150) | $3.195 |
| Alertas | 268 |
| Brier | 0,0201 |
| threshold aplicado | 0,1413 |

### 5.2 Comparación "modelo previo vs. modelo tras el cambio" — [[FALTA]]

| Campo | Valor |
|---|---|
| Estado | `[[FALTA: re-entrenar modelo con semántica de velocity unificada y medir PR-AUC/coste en val_select/val_confirm]]` |
| Motivo | lightgbm no instalado en este entorno; no se puede ejecutar `train.py`; modificar código fuente excede el alcance de "solo artefactos disponibles"; el test permanece sellado. |
| Evidencia para cerrar | Ejecutar `train.py` con la semántica unificada (regla `timestamp < t` en ambos caminos) sobre dataset `c031d4b8…`, split 70/85, semilla 42; reportar PR-AUC y coste en `val_select` (ajuste) y `val_confirm` (una sola confirmación); comparar con e18 actual (PR-AUC 0,8515, coste $3.195). No usar el test. |

---

## 6. Conclusiones

1. **Paridad en 5min y 1h:** perfecta (0 diferencias) entre batch y serving sobre val.
2. **Diferencias en 24h (617, 8,06 %):** son por diseño anti-leakage (batch sobre train+val incluye val previa; serving solo usa historial de train). No indican un bug de semántica.
3. **Bug real de semántica:** en batch, transacciones con el mismo timestamp (índice menor) se cuentan en velocidad; en serving no. Hay 12 filas duplicadas en train y 8 en val. Esto rompe la paridad para ráfagas simultáneas.
4. **Semántica unificada propuesta:** ambos caminos usan `timestamp < t` estrictamente para el historial de velocity.
5. **No se pudo medir el impacto en PR-AUC/coste:** requiere re-entrenamiento (lightgbm ausente) y modificación de código, fuera de alcance de "solo artefactos disponibles". Se marca `[[FALTA: ...]]`.

**Trazabilidad:** C-038 (RM-01 paridad de velocidad) — este diagnóstico aporta la medición de paridad y la causa raíz, pero la re-medición de PR-AUC/coste post-cambio queda como `[[FALTA: re-medir RM-01]]` hasta que exista el JSON de medición sobre el release remediado.
