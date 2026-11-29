# Nota 15 — Regla única de score → banda → acción (candidato final s08@e18)

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Definir una sola regla desde score hasta banda y acción usando el candidato final y los costes respaldados; seleccionar el umbral únicamente en `val_select`, congelarlo y reportar el punto de operación en `val_confirm` (TP/FP/FN/TN, alertas, precisión, recall, FPR, coste); mostrar por separado cualquier escenario con costes supuestos; no presentar la regla como operativa si no coincide con las bandas y acciones del sistema.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. No se re-entrena (lightgbm no instalado; test sellado, no usar para ajustar ni escoger). No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Candidato final y costes respaldados

### 1.1 Candidato final

| Campo | Valor |
|---|---|
| Candidato | `s08@e18`: meta-modelo logístico con OOF temporal sobre base `e18` (arquitectura de higiene completa con `is_cold_start`, sin target encodings, sin velocidad muerta de serving) |
| Decisión editorial | `[AUTOR-DEC-B]` arquitectura final `s08@e18` (notas/22, C-034); `[AUTOR-DEC-A]` `is_cold_start` entra al vector (notas/21 RM-14) |
| Run de laboratorio | `s08_meta_logistic_oof__63aa74ef74ed` |
| Config hash | `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` |
| Base | `e18_conf_full_hygiene__96463c5d184b` (config hash `96463c5d184b…`) |
| Git sha | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Semilla | 42 |
| Dataset | `data/raw/synthetic_transactions.csv` (hash `c031d4b8…`, 51.058 filas, canónico) |
| Partición de ajuste (umbral) | `val_select`: 4.595 filas, 226 fraudes |
| Partición de confirmación | `val_confirm`: 3.064 filas, 156 fraudes (una sola lectura) |
| Test sellado | Sí (`test_status: sealed`, `evaluated: false`), no usado |
| Artefacto | `fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/` |

### 1.2 Costes: ¿qué está respaldado y qué no?

| Concepto | ¿Medido/verificado? | Valor | Observación |
|---|---|---|---|
| Monto medio del fraude (dataset) | SÍ | $233,26 | `fuentes/cost_and_risk_policy_audit.md` §1.3 |
| Monto medio del fraude (`val_confirm`) | SÍ | $248,39 | idem |
| Rango de daño por fraude omitido | SÍ | $4,85 – $2.409,20 | idem §4.5 |
| Venta legítima expuesta (e18, 129 FP) | SÍ | $20.989,07 | idem §1.4 |
| Coste de revisión por alerta | NO | — | No existe medición de tiempo de revisión por alerta (`[[FALTA: F-01]]`) |
| Coste de operación legítima bloqueada | NO | — | El sistema no bloquea nada (§5.2 de la auditoría de costes) |
| Impacto de fraude omitido (pérdida real) | NO | — | Nada previene el fraude; el $150 es hipotético (`[[FALTA: F-08]]`) |
| Recuperaciones | NO | — | `fraud_recovery_rate` solo en pruebas sintéticas (`no_calibrado_ilustrativo`) (`[[FALTA]]`) |
| Coste de decisión FP=$5 / FN=$150 | NO (supuesto) | $5,00 / $150,00 | Constantes del primer commit `ecf2588` (2026-09-05), sin derivación documentada; declaradas "no validadas" en el informe v32 §2.4 |

**Veredicto:** no existe ningún coste de decisión respaldado por evidencia de negocio. Los únicos valores monetarios verificables son montos de transacción del dataset. Por tanto, cualquier coste de decisión reportado a continuación está **etiquetado explícitamente como supuesto** (FP=$5, FN=$150, no validado).

---

## 2. Reglas de decisión del sistema (configs/thresholds.json v3.1.1)

| Banda | Intervalo de score | ¿Genera alerta en la implementación actual? | Acción implementada |
|---|---|---|---|
| LOW | score < 0,05 | No | Sin alerta; transacción marcada `ANALYZED` |
| MEDIUM | 0,05 ≤ score < 0,25 | **No** | 0 coincidencias de `otp`/`challenge`/`3ds`/`step-up`/`mfa` en el backend; solo conteo en `StatisticsService` |
| HIGH | 0,25 ≤ score < 0,50 | **Sí** | `AlertService` crea la alerta; `PATCH /api/v1/alerts/{id}/review` |
| CRITICAL | score ≥ 0,50 | **Sí** | Se revisa **exactamente igual** que HIGH (mismo flujo, mismo coste de $5) |

**Umbral efectivo de alerta del sistema:** score ≥ 0,25 (cualquier transacción en HIGH o CRITICAL genera alerta).  
**Origen:** `configs/thresholds.json` (critical=0,50, high=0,25, medium=0,05) y `AlertService.java:70` (solo HIGH y CRITICAL alertan).

---

## 3. Regla única propuesta (laboratorio) y su congelación

### 3.1 Selección del umbral exclusivamente en val_select

Para `s08@e18`, el umbral que minimiza el coste declarado (FP=$5 / FN=$150, supuesto) en `val_select` es:

| Campo | Valor |
|---|---|
| Umbral seleccionado en `val_select` | **0,48018852661657657** (≈ 0,4802) |
| Métrica de selección | Mínimo de coste declarado (supuesto) |
| Partición usada para seleccionar | `val_select` únicamente (4.595 filas, 226 fraudes) |
| ¿Influyó `val_confirm` en la selección? | **No** (única lectura de confirmación) |
| ¿Se reajustó mirando `val_confirm`? | **No** (`umbral_no_reajustado_mirando_val_confirm: true`) |
| ¿Se usó el test? | **No** (sellado) |

**Congelación:** el umbral 0,4802 se congela tras la selección en `val_select` y se aplica una sola vez en `val_confirm`.

### 3.2 Mapeo a bandas del sistema

| Score | Banda del sistema | ¿Alerta del sistema? | ¿Coincide con la regla de laboratorio (umbral 0,4802)? |
|---|---|---|---|
| < 0,05 | LOW | No | No alerta (coincide) |
| 0,05 – 0,25 | MEDIUM | No | No alerta (coincide) |
| 0,25 – 0,4802 | HIGH | **Sí** | **No coincide**: el sistema alertaría, la regla de laboratorio no |
| 0,4802 – 0,50 | HIGH | **Sí** | Sí (coincide) |
| ≥ 0,50 | CRITICAL | **Sí** | Sí (coincide) |

**Dissonancia:** el umbral de coste-óptimo del laboratorio (0,4802) está dentro de la banda HIGH, por lo que las transacciones con score en [0,4802, 0,50) coinciden. Pero las transacciones con score en [0,25, 0,4802) están en HIGH y el sistema **sí las alertaría**, mientras que la regla de laboratorio con umbral 0,4802 **no las alertaría**. Por tanto, la regla de laboratorio **no es idéntica** a la regla operativa del sistema (que alerta todo score ≥ 0,25).

---

## 4. Punto de operación en `val_confirm` (regla de laboratorio, umbral congelado 0,4802)

Aplicando el umbral 0,4802 (seleccionado en `val_select`, congelado) sobre `val_confirm` (3.064 filas, 156 fraudes), una sola lectura:

| Métrica | Valor |
|---|---|
| Umbral aplicado | 0,4802 |
| n (muestras) | 3.064 |
| n_fraud | 156 |
| TP | 141 |
| FP | 145 |
| FN | 15 |
| TN | 2.763 |
| Alertas (TP + FP) | 286 |
| Precisión | 0,4930 |
| Recall | 0,9038 |
| FPR | 0,0499 |
| F1 | 0,6380 |
| ROC-AUC | 0,9761 |
| PR-AUC | 0,8525 |
| Brier | 0,0429 |
| **Coste total (supuesto FP=$5 / FN=$150)** | **$2.975** |
| Coste por 1.000 | $970,95 |

**Etiqueta de coste:** este coste se calcula con el supuesto declarado FP=$5, FN=$150 (relación 30:1), **no validado** y no respaldado por evidencia de negocio. No es un coste real.

### 4.1 Comparativa con el umbral de banda del sistema (0,25)

El sistema alertaría todo score ≥ 0,25. Con el umbral de banda (0,25), el punto de operación de `s08@e18` en `val_confirm` tendría más alertas que las 286 reportadas con umbral 0,4802. El conteo exacto de TP/FP/FN/TN con umbral 0,25 no está disponible en los artefactos persistidos para este run:

| Métrica | Umbral de laboratorio 0,4802 | Umbral de banda del sistema 0,25 |
|---|---|---|
| TP | 141 | `[[FALTA: no disponible en artefactos persistidos]]` |
| FP | 145 | `[[FALTA: no disponible en artefactos persistidos]]` |
| FN | 15 | `[[FALTA: no disponible en artefactos persistidos]]` |
| TN | 2.763 | `[[FALTA: no disponible en artefactos persistidos]]` |
| Alertas | 286 | `[[FALTA: no disponible en artefactos persistidos]]` |
| Coste (supuesto) | $2.975 | `[[FALTA: no disponible en artefactos persistidos]]` |

---

## 5. Escenario con costes supuestos (por separado)

El único escenario de coste disponible en el repositorio usa los supuestos no validados FP=$5 / FN=$150:

| Escenario | Supuesto de coste | Umbral (val_select) | TP | FP | FN | TN | Precisión | Recall | FPR | Alertas | Coste |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Declarado (laboratorio) | FP=$5, FN=$150 | 0,4802 | 141 | 145 | 15 | 2.763 | 0,4930 | 0,9038 | 0,0499 | 286 | $2.975 |

**Advertencia:** este coste es un escenario con costes supuestos. No hay evidencias que respalden $5 como coste de revisión ni $150 como coste de fraude omitido. Con cualquier otro supuesto de coste, el punto de operación óptimo y el ranking entre candidatos cambian (véase nota 14, §3: cinco funciones de costo producen cinco rankings distintos).

---

## 6. Veredicto de operatividad

| Pregunta | Respuesta |
|---|---|
| ¿El umbral 0,4802 está en una banda que genera alerta? | **Sí**, cae en HIGH (0,25–0,50) |
| ¿La regla de laboratorio es idéntica a la regla operativa del sistema? | **No**. El sistema alerta todo score ≥ 0,25; la regla de laboratorio alerta solo score ≥ 0,4802. Hay 0,23 de margen (0,4802 − 0,25) en el que el sistema alertaría y la regla de laboratorio no. |
| ¿Se puede presentar la regla como operativa? | **No** tal cual. La regla del sistema (bandas 0,05/0,25/0,50, alerta en HIGH+CRITICAL) es la que está implementada en producción. El umbral 0,4802 es un punto de operación de laboratorio seleccionado en `val_select`, no una regla implementada en el servicio de inferencia. |
| ¿Qué se necesita para hacerla operativa? | Alinear `configs/thresholds.json` y `AlertService` con un umbral de decisión único, o aceptar que el laboratorio y la producción toman decisiones distintas sobre el mismo score (disonancia documentada en `fuentes/cost_and_risk_policy_audit.md` §5.1 y C-063). |

---

## 7. Conclusión

- **Candidato final:** `s08@e18` (meta-modelo logístico OOF sobre `e18`).
- **Umbral seleccionado exclusivamente en `val_select`:** 0,4802 (congelado, no reajustado mirando `val_confirm`, test no usado).
- **Punto de operación en `val_confirm` (umbral 0,4802):** TP=141, FP=145, FN=15, TN=2.763, alertas=286, precisión=0,4930, recall=0,9038, FPR=0,0499, coste=$2.975 (supuesto FP=$5/FN=$150, no validado).
- **Coincidencia con bandas del sistema:** el umbral 0,4802 cae en HIGH (alerta), pero el sistema alertaría también score ∈ [0,25, 0,4802). La regla de laboratorio **no es operativa** sin alinear `configs/thresholds.json` y `AlertService`.
- **Costes:** todos los costes reportados usan supuestos no validados. No hay coste de decisión respaldado en el repositorio.

**Trazabilidad:** C-034 (arquitectura final `s08@e18`), C-064 (s08 compatible con umbral de producción 0,50; umbral 0,4802; a 0,50, 281 alertas y $2.950), C-063 (el servicio no implementa la decisión del laboratorio; el umbral coste-óptimo cae en MEDIUM para e18 y no genera alertas con critical=0,50), C-041 (Brier/ECE Platt diagnóstico), C-039/RM-03 (costes no validados).
