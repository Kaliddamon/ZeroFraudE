# Nota 18 — Referencias operativas: drift, prevalencia, ratio FP y cold start

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Buscar datos operativos con etiquetas maduras y cobertura conocida para establecer referencias de drift, prevalencia, ratio de falsos positivos y proporción de cold start; definir periodo, denominadores, cobertura de revisión y reglas de maduración de etiquetas. No usar traza E2E ni lote sintético como sustituto de línea base operativa. Si no existen datos, documentar la instrumentación y conservar el pendiente cuantitativo.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. No se inventan datos. No se usa traza E2E ni lote sintético como sustituto. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Veredicto: no existen datos operativos con etiquetas maduras

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| ¿Existen datos operativos reales (tráfico de producción) con etiquetas maduras? | **NO** | El repositorio contiene solo el dataset sintético `data/raw/synthetic_transactions.csv` (51.058 filas, hash `c031d4b8…`) y datos de laboratorio (`experiments/lab_runs/` sobre `val_select`/`val_confirm`). No hay tráfico operativo real persistido. |
| ¿Existe una tabla de etiquetas maduras (ground truth) en operación? | **NO** | `fraud_analyses` (migración V3 + V14) almacena resultados de análisis ML, pero **no tiene columna de etiqueta de fraude confirmada** (`is_fraud` / `fraud_confirmed`). La única "verdad" es la decisión del analista en `AlertService.reviewAlert` (FRAUD_CONFIRMED / FALSE_POSITIVE / REQUIRES_FOLLOWUP), que existe solo como código y como datos de prueba, no como datos operativos reales. |
| ¿Existe cobertura de revisión conocida en operación? | **NO** | El dashboard expone `analysisCoverage` pero no hay datos reales persistidos que la alimenten. |
| ¿Existen referencias de drift, prevalencia, ratio FP, cold start en operación? | **NO** | `/metrics` expone solo 4 contadores y 5 percentiles (requests, successful, error, unavailable; risk_level_counts; latencias p50/p95 ventana 1000). No hay drift, prevalencia, ratio FP ni cold start medidos en operación real. |

**Conclusión:** no existe ninguna línea base operativa con etiquetas maduras y cobertura conocida en el repositorio. El lote sintético (`synthetic_transactions.csv`) y la traza E2E (`evidence/release_unico/`, `evidence/e2e_v3_0_0_cierre/`) **no pueden usarse como sustituto** de una línea base operativa, tal como se acuerda en esta tarea.

---

## 2. Instrumentación existente (código, sin datos reales)

### 2.1 Tabla `fraud_analyses` (backend)

| Migración | Campos | Estado |
|---|---|---|
| V3 (`V3__create_fraud_analyses_table.sql`) | id, transaction_id, fraud_probability, anomaly_score, behavioral_deviation, risk_score, risk_level, explanations (JSONB), model_version, analyzed_at, analyzed_by_user_id | Existe, sin datos operativos |
| V14 (`V14__add_ml_metadata_to_fraud_analyses.sql`) | anomaly_alert, is_cold_start, model_contract_version, explanation_source | Existe, sin datos operativos |

**Total:** 18 campos por análisis. **Sin filas de operación real.** La tabla está vacía en producción.

### 2.2 Decisiones de analista (`AlertService`)

| Campo | Valores | Estado |
|---|---|---|
| `AlertDecision` | FRAUD_CONFIRMED, FALSE_POSITIVE, REQUIRES_FOLLOWUP | Existe en código; datos de prueba en `AlertServiceTest`; sin datos operativos reales |
| `AlertService.reviewAlert()` | Registra decisión + notas + reviewer | Existe en código; sin uso en operación real |

### 2.3 Dashboard de estadísticas (`StatisticsController`)

| Campo | Origen | Estado |
|---|---|---|
| `fraudConfirmed` | conteo de alertas con decisión FRAUD_CONFIRMED | Existe en código; sin datos reales |
| `fraudRate` | fraude confirmado / total analizado | Existe en código; sin datos reales |
| `alertRate` | alertas / total analizado | Existe en código; sin datos reales |
| `riskDistribution` | conteo por banda (LOW/MEDIUM/HIGH/CRITICAL) | Existe en código; sin datos reales |
| `analysisCoverage` | transacciones analizadas / total transacciones | Existe en código; sin datos reales |
| `openAlerts` | alertas con estado OPEN | Existe en código; sin datos reales |
| `period` (from/to) | ventana de consulta | Existe en código; sin datos reales |

### 2.4 Métricas del servicio ML (`/metrics`, `MetricsCollector`)

| Métrica | Valor | Estado |
|---|---|---|
| total_requests, successful_requests, error_requests, unavailable_requests | contadores | Existe en código; sin datos reales de operación sostenida |
| risk_level_counts (LOW/MEDIUM/HIGH/CRITICAL) | contadores | Existe en código; sin datos reales |
| latencias p50/p95 (ventana deslizante 1.000) | percentiles | Existe en código; sin datos reales de operación sostenida |
| cold start, drift, prevalencia, calibración | **ausentes** | `drift` aparece 1 vez en todo el código; `prevalencia` 0 veces |

**Veredicto de la auditoría #6 (notas/06, AR-10):** `/metrics` expone solo 4 contadores y 5 percentiles; sin cold start, drift, calibración, prevalencia ni salud de señales. Severidad: Crítica. ID RM: E-15..E-18, E-21.

---

## 3. Cinco huecos de medición declarados (notas/08 §1.4)

El roadmap de remediación declara explícitamente cinco huecos que **no están medidos** y no deben estimarse:

| # | Hueco | Relación con este requisito |
|---|---|---|
| 1 | Pico de transacciones/s | Needed para dimensionar carga y denominador de carga |
| 2 | Tiempo medio de revisión por alerta | = `cost_fp` (supuesto actual $5 no validado) |
| 3 | Distribución de montos de fraude confirmado | = `cost_fn` (supuesto actual $150 contradicho: media real $233,26 en dataset sintético) |
| 4 | Cobertura actual de etiquetado | Denominador para ratio FP y ratio de revisión |
| 5 | Distribución de transacciones por usuario en 24 h frente al tope de 200 entradas (PV-07) | Para cold start y velocidad |

**Estado de los huecos:** todos `[[FALTA: medición operativa]]`. Ninguno tiene datos en el repositorio.

---

## 4. Diseño de instrumentación requerida (documentación, no implementación)

Para establecer referencias operativas de drift, prevalencia, ratio FP y cold start, se requiere implementar lo siguiente. El diseño se documenta aquí; no se implementa código.

### 4.1 Periodo de referencia

| Elemento | Definición propuesta |
|---|---|
| Periodo de observación | Ventana móvil de 30 días corridos, rotativa, alineada al día natural UTC |
| Granularidad de agregación | Diaria (para series de tiempo) y por hora (para picos de carga) |
| Ventana de maduración de etiquetas | 7 días naturales desde el `analyzed_at` de la transacción (una etiqueta se considera "madura" cuando el analista ha emitido decisión FRAUD_CONFIRMED / FALSE_POSITIVE / REQUIRES_FOLLOWUP dentro de los 7 días posteriores al análisis) |
| Denominador de prevalencia | Total de transacciones analizadas en el periodo (`analyzedTransactions` del dashboard) |
| Denominador de ratio FP | Total de alertas revisadas (alertas con decisión de analista emitida) en el periodo |
| Denominador de cold start | Total de transacciones con `is_cold_start = true` en `fraud_analyses` en el periodo |

### 4.2 Cobertura de revisión

| Métrica | Fórmula | Denominador |
|---|---|---|
| Cobertura de análisis | transacciones analizadas / transacciones recibidas | total de transacciones recibidas en el periodo |
| Cobertura de revisión | alertas con decisión de analista / alertas generadas (HIGH + CRITICAL) | alertas generadas (HIGH + CRITICAL) en el periodo |
| Cobertura de etiquetado maduro | alertas con decisión emitida y madurada (≥7 días) / alertas generadas | alertas generadas en el periodo |

**Regla de denominación:** si el modelo no analiza una transacción, el FP no es 0, es desconocido. La cobertura debe reportarse junto con cualquier ratio FP.

### 4.3 Reglas de maduración de etiquetas

| Regla | Definición |
|---|---|
| Etiqueta madura | Una transacción analizada tiene etiqueta madura cuando `AlertService.reviewAlert()` ha sido invocada con una decisión (FRAUD_CONFIRMED / FALSE_POSITIVE / REQUIRES_FOLLOWUP) y han transcurrido ≥7 días naturales desde `analyzed_at` |
| Etiqueta pendiente | Transacción analizada sin decisión de analista, o con decisión pero <7 días desde `analyzed_at` |
| Etiqueta no disponible | Transacción no analizada (no existe fila en `fraud_analyses`) |
| Sesgo de selección | Las etiquetas solo existen para transacciones en banda HIGH/CRITICAL (las que generan alerta). LOW y MEDIUM no se revisan por defecto, por lo que sus etiquetas son censuradas. Esto sesga cualquier métrica de calibración y prevalencia calculada solo sobre etiquetas maduras. |

### 4.4 Referencias a establecer (una vez existan datos)

| Referencia | Definición | Fórmula | Datos requeridos |
|---|---|---|---|
| Prevalencia operativa | Fraude confirmado / transacciones analizadas | `fraudConfirmed / analyzedTransactions` (sobre etiquetas maduras) | `fraud_analyses` con decisión FRAUD_CONFIRMED, `analyzedTransactions` |
| Ratio de falsos positivos | FP / alertas revisadas | `decision=FALSE_POSITIVE / (decision=FRAUD_CONFIRMED + decision=FALSE_POSITIVE + decision=REQUIRES_FOLLOWUP)` | decisiones de analista en `AlertService.reviewAlert` |
| Proporción de cold start | Transacciones cold start / transacciones analizadas | `count(is_cold_start=true) / analyzedTransactions` | `fraud_analyses.is_cold_start` |
| Data drift | PSI por columna entre train y operación | PSI por feature entre distribución de entrenamiento y distribución operativa | `fraud_analyses` (score, features si se persisten) + dataset de entrenamiento |
| Concept drift | Cambio en la relación score→etiqueta | Comparación de calibración (Brier, ECE, pendiente) entre operación y `val_confirm` | `fraud_analyses.fraud_probability` + etiquetas maduras |
| Calibration drift | Cambio en Brier/ECE | Brier y ECE operativos vs. `val_confirm` | `fraud_analyses.fraud_probability` + etiquetas maduras |

---

## 5. Pendiente cuantitativo (conservado como [[FALTA: ...]])

| ID | Cuantía pendiente | Justificación |
|---|---|---|
| [[FALTA: periodo de referencia operativo]] | No hay periodo de operación real con datos persistidos | Solo existe dataset sintético y datos de laboratorio |
| [[FALTA: denominador de prevalencia]] | `analyzedTransactions` no tiene valores reales | `fraud_analyses` vacío en operación |
| [[FALTA: denominador de ratio FP]] | alertas revisadas no tiene valores reales | `AlertService.reviewAlert` sin uso en operación |
| [[FALTA: denominador de cold start]] | transacciones con `is_cold_start=true` no tiene valores reales | `fraud_analyses.is_cold_start` sin filas reales |
| [[FALTA: prevalencia operativa]] | No se puede calcular sin etiquetas maduras | La única "verdad" es la decisión del analista sesgada por HIGH/CRITICAL |
| [[FALTA: ratio FP operativa]] | No se puede calcular sin decisiones de analista reales | `AlertDecision` solo en código de prueba |
| [[FALTA: proporción de cold start operativa]] | No se puede calcular sin filas en `fraud_analyses` | Tabla vacía en operación |
| [[FALTA: drift (data/concept/calibration)]] | No hay distribución operativa para comparar con train | `/metrics` no expone distribución de scores ni features |
| [[FALTA: pico de transacciones/s]] | Uno de los 5 huecos declarados en notas/08 §1.4 | No medido |
| [[FALTA: tiempo medio de revisión por alerta]] | Uno de los 5 huecos declarados (= `cost_fp`) | No medido |
| [[FALTA: distribución de montos de fraude confirmado]] | Uno de los 5 huecos declarados (= `cost_fn`) | No medido; el claim "$150 = monto promedio" está contradicho (media real $233,26 en dataset sintético) |
| [[FALTA: cobertura actual de etiquetado]] | Uno de los 5 huecos declarados | No medido |
| [[FALTA: distribución de transacciones/usuario en 24 h vs. tope 200]] | Uno de los 5 huecos declarados (PV-07) | No medido |

---

## 6. Conclusión

No existen datos operativos con etiquetas maduras y cobertura conocida en el repositorio. El lote sintético y la traza E2E **no pueden usarse** como sustituto de una línea base operativa. La instrumentación existe como código (tabla `fraud_analyses` con 18 campos, `AlertService.reviewAlert`, dashboard `StatisticsController`, `/metrics` con 4 contadores y 5 percentiles), pero **no tiene datos reales de operación**.

Las cinco referencias requeridas (drift, prevalencia, ratio FP, cold start, más los 5 huecos de medición de notas/08) quedan como `[[FALTA: ...]]` hasta que se disponga de datos operativos reales con etiquetas maduras, periodo definido, denominadores conocidos, cobertura de revisión y reglas de maduración de etiquetas implementadas.

**Trazabilidad:** C-045 (RM-22/RM-24/RM-25, valores de referencia de drift, ratio FP y cold start en operación — pendiente), AR-10 (no existe observabilidad de degradación, notas/06), AR-11 (sin canal de etiquetas, notas/06), notas/08 §1.4 (5 huecos de medición), notas/14 §5 (F-01 a F-10, información necesaria para decisiones reales).
