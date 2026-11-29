# Nota 14 — Costes de revisión, FP, FN, impactos y recuperaciones: medidos vs. supuestos

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Buscar evidencia verificable en el repositorio para (i) coste de revisión por alerta, (ii) coste de una operación legítima bloqueada, (iii) impacto de un fraude omitido y (iv) recuperaciones; separar costes medidos de supuestos y análisis de sensibilidad; no llamar "coste real" al monto de una transacción salvo que exista una regla de negocio que lo justifique; si faltan fuentes, devolver la lista concreta de datos que debe aportar el negocio y dejar `[[FALTA: ...]]`; no forzar un ranking final.  
**Regla de trabajo:** solo lectura sobre `zerofraude-informes/fuentes/` (sin modificar), `zerofraude-informes/notas/`, `fraud_detection_ml/` y `docs/`. No se usa el test para ajustar ni escoger. No se inventan datos.

---

## 0. Regla de imparcialidad aplicada

No se asume que $5 y $150 sean costes reales, ni que la política de decisión sea la adecuada. Cada afirmación lleva la medición o el archivo que la sostiene; donde no existe evidencia, se dice `NO VERIFICABLE` en lugar de estimar (fuente: `zerofraude-informes/fuentes/cost_and_risk_policy_audit.md`, §0 y regla de imparcialidad).

---

## 1. Costes medidos (evidencia verificable en el repositorio)

### 1.1 Montos de transacción (dataset canónico, 51.058 filas; hash `c031d4b8…`)

| Magnitud | Valor medido | Fuente |
|---|---|---|
| Monto medio del fraude (dataset, 2.808 frauds) | $233,26 | `fuentes/cost_and_risk_policy_audit.md`, §1.3 (tabla §1.3) |
| Monto medio del fraude (`val_confirm`, 156 frauds) | $248,39 | idem |
| Mediana del fraude | $100,00 | idem |
| p25 / p75 / p95 del fraude | $50,00 / $222,72 / $903,66 | idem |
| Mínimo / máximo del fraude | $2,18 / $5.689,70 | idem |
| Fracción de frauds con monto > $150 | 36,04 % (dataset) / 42,31 % (`val_confirm`) | idem |
| Daño por fraude omitido (rango en `val_confirm`) | $4,85 a $2.409,20 (factor 496) | idem, §4.5 |
| Monto medio del fraude en segmento cold | $203,00 | idem, §5.7 |
| Monto medio del fraude en segmento no-cold | $266,23 | idem, §5.7 |
| Venta legítima expuesta en punto de operación de `e18` (129 FP) | $20.989,07 (media $162,70 cada una) | idem, §1.4 |
| Fraude detectado (no omitido) en `e18` | $37.362,14 | idem, §5.5 (tabla) |
| Fraude no detectado en `e18` (17 FN) | $1.387,21 (media $81,60) | idem, §1.5 |

**Veredicto:** estos montos son **medidos** sobre el dataset canónico y sobre `val_confirm`. Son datos reales del generador sintético, no supuestos.

### 1.2 Volumen de alertas y ocupación de bandas (`val_confirm`, 10 días, 3.064 filas)

| Candidato | Alertas (10 días) | Alertas/día | % tráfico en MEDIUM | FP en MEDIUM | FP/día en MEDIUM |
|---|---|---|---|---|---|
| `e01` (baseline) | 510 | 17,0 | 3,17 % | 85 | 8,5 |
| `e18` | 268 | 20,8 | 12,66 % | 374 | 37,4 |
| `s06@e18` | 361 | 22,1 | 35,44 % | 1.065 | 106,5 |
| `s08@e18` | 286 | 34,0 | 9,37 % | 281 | 28,1 |

Fuente: `fuentes/cost_and_risk_policy_audit.md`, §3.2 (tabla) y §5.3 (tabla MEDIUM).

### 1.3 Costo de revisión del analista (modelo de coste declarado, no medido)

La función de coste del repositorio usa un valor constante de $5 por FP como "tiempo de revisión de una alerta falsa" (`ml_pipeline_design.md:744`) o "costo de bloquear una transacción legítima" (`configs/pipeline.yaml:78`). No existe medición de tiempo de revisión por alerta en el repositorio.

**Veredicto:** el $5/FP es un **supuesto declarado sin fuente** (véase §2.1). No hay dato verificable de minutos por alerta ni de costo horario del analista.

---

## 2. Supuestos (no verificados o contradichos)

### 2.1 Supuesto declarado: FP=$5, FN=$150 (relación 30:1)

| Elemento | Estado | Evidencia |
|---|---|---|
| Origen | Constantes fijadas en el primer commit `ecf2588` (2026-09-05), sin derivación documentada | `fuentes/cost_and_risk_policy_audit.md`, §1.1 |
| Presencia en el código | 12 lugares (`configs/pipeline.yaml`, `ml_pipeline_design.md`, `src/evaluation/metrics.py`, `src/experiment_lab/*`, `experiments/lab_configs/*`, `artifacts/{1.0.0..3.0.0}/metrics.json`, `configs/thresholds.json`) | idem, §1.1 |
| Semántica FP | Contradicción: "procesamiento manual de una alerta falsa" vs "costo de bloquear una transacción legítima" | idem, §1.4 |
| Semántica FN | Claim "monto promedio de transacción fraudulenta" — **falso** (media real $233,26, +55,5 %) | idem, §1.3 |
| Validación con el negocio | **Ausente**: no existe nota de decisión, ADR, estudio de negocio, ticket ni análisis que las origine | idem, §1.1 |

**Veredicto:** **supuesto no validado**. No es un coste real. No se debe llamar "coste real" a $5 ni a $150.

### 2.2 Recuperaciones (recovery)

El repositorio contiene un módulo `src/experiment_lab/cost_analysis.py` con pruebas unitarias que modelan recuperaciones:

| Parámetro | Valor en pruebas | Estado |
|---|---|---|
| `fraud_recovery_rate` | 0,0 / 0,3 / 0,5 (en pruebas unitarias sintéticas) | **no_calibrado_ilustrativo** (véase `test_experiment_lab_cost_analysis.py` y `scenarios.yaml` cargado en tests) |
| `fraud_loss_rate` | 1,0 (en pruebas) | idem |
| `cost_alert_investigation` | 25,0 (en pruebas) | idem |
| Escenarios YAML cargados en tests | `legacy` (FP=5/FN=150), `proposal_literal`, `proposal_corrected` | `validation_status: no_calibrado_ilustrativo` |

**Veredicto:** no existe medición de recuperación real sobre `val_confirm` ni sobre el dataset. Los valores de `fraud_recovery_rate` en el código son **ilustrativos y no calibrados** (`no_calibrado_ilustrativo`). `[[FALTA: tasa de recuperación real de fraudes detectados]]`.

### 2.3 Capacidad de revisión

| Concepto | Estado | Evidencia |
|---|---|---|
| SLA, número de analistas, cola máxima, objetivo de volumen | **Ausente** | `fuentes/cost_and_risk_policy_audit.md`, §B-10 (NO VERIFICABLE) |
| Coste marginal de la alerta k | **NO VERIFICABLE** | idem, §B-11 |
| Horas de analista/día (estimado a 5 min/alerta) | 1,4–2,8 h/día (e01–s08) sobre `val_confirm` | idem, §4.6 (estimación a 5 min/alerta, no medido) |

**Veredicto:** `[[FALTA: capacidad del equipo de revisión (analistas, horas, SLA, backlog máximo)]]`.

---

## 3. Análisis de sensibilidad (ya medido en el repositorio)

El repositorio contiene un análisis de sensibilidad completo sobre `val_select` (selección de umbral) y `val_confirm` (evaluación), sin tocar el test. Se reproduce a continuación con sus etiquetas de supuesto.

### 3.1 Escenarios de costo plano (FP variable, FN=$150)

Todos los umbrales se seleccionan en `val_select` y se evalúan en `val_confirm` (una sola lectura). Conteo verificado contra `predictions_val.csv`.

| Escenario | Ganador | `e01` | `e18` | `s06@e18` | `s08@e18` | Margen 1–2 | Umbral teórico `t*` |
|---|---|---|---|---|---|---|---|
| FP=$5, FN=$150 (declarado) | `s08` | $4.560 | $3.195 | $3.195 | **$2.975** | $220 (7,4 %) | 0,0323 |
| FP=$10, FN=$150 | `s08` | $4.950 | $4.120 | $3.790 | **$3.770** | $20 (0,5 %) | 0,0625 |
| FP=$20, FN=$150 | empate `e18`/`s08` | $6.470 | **$5.010** | $5.190 | **$5.010** | $0 (0,0 %) | 0,1176 |
| FP=$30, FN=$150 | `s08` | $6.960 | $5.640 | $5.640 | **$5.280** | $360 (6,8 %) | 0,1667 |

Fuente: `fuentes/cost_and_risk_policy_audit.md`, §3.2–3.6.

**Lectura:** el ganador **cambia** según el supuesto de coste. `s08` gana 3 de 4 escenarios, `e18` gana 1 (empate), `s06` ninguno. Los márgenes ($0 a $360) son menores que la semianchura del IC jackknife por usuario del Δcoste entre `e18` y `s08` ($419), por lo que **ningún escenario resuelve una diferencia estadística entre candidatos**.

### 3.2 What-if: coste por monto (cinco funciones de costo)

| Escenario de costo | `e18` | `s06@e18` | `s08@e18` | `e01` | Ganador |
|---|---|---|---|---|---|
| W0 declarado (FP=5, FN=150) | $3.195 | $3.195 | **$2.975** | $4.560 | `s08` |
| W1 FN proporcional al monto, FP=$5 | **$2.032** | $2.098 | $2.064 | $2.832 | `e18` ($31) |
| W2 FP y FN proporcionales al monto (semántica de bloqueo) | $8.768 | **$6.043** | $9.085 | $10.148 | `s06` ($2.725) |
| W3 FN con media observada ($248,39), FP=$5 | $4.868 | $4.572 | **$4.417** | $6.431 | `s08` ($155) |
| W4 FN proporcional al monto, FP=$30 | **$3.896** | **$3.896** | $4.284 | $4.994 | `e18`=`s06` |

Fuente: `fuentes/cost_and_risk_policy_audit.md`, §3.7.

**Lectura:** el mismo conjunto de predicciones produce **cinco rankings distintos** según cómo se valoren el FP y el FN. No existe un ranking final defendible sin definir primero la función de costo.

### 3.3 Coste por monto vs. declarado (infravaloración)

| Candidato | Coste declarado (5/150) | Coste por monto | Factor de infravaloración |
|---|---|---|---|
| `e01` (baseline) | $4.560 | $49.886,89 | 10,9× |
| `e18` | $3.195 | $22.376,28 | 7,0× |
| `s06@e18` | $3.195 | $27.575,93 | 8,6× |
| `s08@e18` | $2.975 | $23.578,42 | 7,9× |

Fuente: `fuentes/cost_and_risk_policy_audit.md`, §1.5.

**Detalle `e18`:** fraude no detectado = $1.387,21 (17 casos, media $81,60), no $2.550; venta legítima expuesta = $20.989,07, no $645. El objetivo económico actual subestima el daño entre 7,0 y 10,9 veces.

---

## 4. Brecha: lista concreta de datos que debe aportar el negocio

Sin estos datos no se puede elegir entre `e18`, `s06@e18` y `s08@e18` de forma económicamente defendible, porque el criterio que los separa (relación FP/FN y ponderación por monto) es exactamente el que no está establecido.

| # | Información necesaria | Por qué decide | Cómo obtenerla | Estado en el repositorio |
|---|---|---|---|---|
| F-01 | Tiempo real de revisión por alerta (minutos) y costo horario del analista | Convierte $5 en un hecho o en un error; determina la relación FP/FN | Medición de 2 semanas sobre la cola real de alertas | `[[FALTA: no hay medición de tiempo de revisión por alerta]]` |
| F-02 | Semántica de MEDIUM (¿autenticación adicional? ¿qué mecanismo?) y su costo unitario y tasa de abandono | La banda más poblada (3,2 %–35,4 % del tráfico) no tiene acción ni precio | Decisión de producto + medición de tasa de abandono | `[[FALTA: MEDIUM no implementada, coste 0 por construcción]]` |
| F-03 | Semántica de CRITICAL (¿bloqueo? ¿escalado? ¿contracargo?) y su costo | Hoy CRITICAL se implementa como HIGH y cuesta lo mismo ($5) | Decisión de producto + legal | `[[FALTA: CRITICAL no tiene acción distinta de HIGH]]` |
| F-04 | Distribución real de montos de fraude (chargebacks) | Convierte el FN en costo esperado en vez de constante $150 | Extracción del histórico de chargebacks | `[[FALTA: solo montos del dataset sintético, no chargebacks reales]]` |
| F-05 | Valor de la transacción legítima en riesgo y abandono por fricción (churn, pérdida de venta, CLV) | Es el costo que el modelo actual no cuenta y que domina la exposición ($20.989 por 10 días en `e18`) | Producto/CRM: tasa de conversión con y sin bloqueo | `[[FALTA: ausente]]` |
| F-06 | Capacidad del equipo de revisión (analistas, horas, SLA, backlog máximo, coste marginal de la alerta k) | Convierte la regla miope en decisión con restricción de presupuesto | Definición del equipo de operaciones | `[[FALTA: ausente]]` |
| F-07 | Volumen objetivo de transacciones y mezcla por segmento/franja horaria | Verifica constancia de costos y dimensiona la carga | Producto | `[[FALTA: ausente]]` |
| F-08 | Pérdida realmente evitada por la detección (y no solo la detectada) | Hoy nada previene: sin acción de bloqueo, el FN no se materializa | Definir producto de prevención (F-03) y medir | `[[FALTA: ausente]]` |

**Nota:** no hace falta ninguna de estas para volver a medir los modelos — pero sin al menos F-01, F-04 y F-05 no se puede elegir económicamente entre los tres candidatos.

---

## 5. Resumen: medido vs. supuesto

| Concepto | ¿Medido? | ¿Supuesto? | Valor | Fuente |
|---|---|---|---|---|
| Monto medio del fraude (dataset) | SÍ | — | $233,26 | `fuentes/cost_and_risk_policy_audit.md` §1.3 |
| Monto medio del fraude (val_confirm) | SÍ | — | $248,39 | idem |
| Rango de daño por fraude omitido | SÍ | — | $4,85 – $2.409,20 | idem §4.5 |
| Venta legítima expuesta (e18, 129 FP) | SÍ | — | $20.989,07 | idem §1.4 |
| FP=$5 (coste de revisión / bloqueo) | — | SÍ (declarado, no validado) | $5,00 | `configs/pipeline.yaml:78` |
| FN=$150 (coste de fraude omitido) | — | SÍ (declarado, contradicho como monto promedio) | $150,00 | `configs/pipeline.yaml:79` |
| Tasa de recuperación de fraude | — | SÍ (ilustrativa, no calibrada) | 0,0 / 0,3 / 0,5 en pruebas | `test_experiment_lab_cost_analysis.py` |
| Capacidad de revisión | — | SÍ (ausente) | — | `[[FALTA]]` |
| Ranking final entre candidatos | — | — | No defendible | depende del supuesto de coste |

---

## 6. Conclusión (sin ranking final)

1. **No existe coste real verificado** de revisión por alerta, de operación legítima bloqueada, de fraude omitido ni de recuperación en el repositorio. Los únicos valores monetarios verificables son los montos de transacción del dataset sintético (medidos) y los supuestos declarados $5/$150 (no validados).
2. **El análisis de sensibilidad ya existe en el repositorio** y demuestra que el ranking entre `e18`, `s06@e18` y `s08@e18` es una función de los supuestos de costo, no de los modelos. Cinco funciones de costo producen cinco rankings distintos.
3. **No se debe forzar un ranking final.** La elección entre candidatos depende de datos de negocio que el negocio debe aportar (F-01, F-04, F-05 como mínimo).
4. **No se debe llamar "coste real" al monto de una transacción** salvo que exista una regla de negocio que justifique que el monto iguale el daño (actualmente no existe: el sistema detecta y revisa, pero no previene ni bloquea).

**Trazabilidad:** C-039 (RM-03, costes derivados de medición — pendiente), C-061 (NO USAR: "Costes $5/$150 validados"), C-040 (RM-04, punto de operación bajo regla única — parcial), B-01/B-02/B-13 (supuestos no demostrados, `fuentes/cost_and_risk_policy_audit.md` §2).
