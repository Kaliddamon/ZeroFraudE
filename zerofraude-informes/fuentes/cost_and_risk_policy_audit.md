# Auditoría del objetivo económico y de la política de riesgo de ZeroFraudE

**Tipo de documento:** auditoría independiente del objetivo de optimización
(función de coste) y de la política de decisión por bandas de riesgo.
**Objeto:** el laboratorio de `fraud_detection_ml` y su servicio de inferencia,
con foco en los candidatos `e18`, `s06@e18`, `s08@e18` y el baseline `e01`.
**Informe de origen:** `docs/ml/experimentos-arquitectura-v32.md` (§2.4 y §13.5).
**Auditorías previas relacionadas:** `docs/ml/independent_architecture_audit.md`,
`docs/ml/feature_engineering_and_leakage_audit.md`,
`docs/ml/statistical_validation_audit.md`,
`docs/ml/model_architecture_critical_comparison.md`.
**Fecha:** 2026-11-12.

> **Convención de importes.** Los dólares siguen la convención del informe
> original: el punto separa los miles ($3.195 = 3.195 USD; $0.005 = 5 céntimos).
>
> **Regla de imparcialidad aplicada.** No se asume que $5 y $150 sean los costos
> reales, ni que la política de decisión sea la adecuada. Cada afirmación
> lleva la medición o el archivo que la sostiene; donde no existe evidencia, se
> dice NO VERIFICABLE en lugar de estimar.

---

## 0. Método, alcance y autolimitaciones

### 0.1 Qué se hizo

1. **Trazabilidad literal de los costos**: lectura de `configs/pipeline.yaml`,
   `ml_pipeline_design.md`, `src/evaluation/metrics.py`,
   `src/experiment_lab/config.py`, `src/experiment_lab/metrics.py`,
   `src/experiment_lab/reporting.py`, `src/experiment_lab/fusion.py`,
   `experiments/lab_configs/baseline.yaml`, `configs/thresholds.json`,
   ADR-001 y ADR-002, e historial de Git de las constantes.
2. **Medición de los montos**: distribución de `amount` de los 2.808 frauds y de
   las 48.250 transacciones legítimas del dataset, y de los 156 frauds de
   `val_confirm`, con desglose por segmento (`is_cold_start`, hora del día).
3. **Semántica de las acciones**: lectura de `src/risk/fusion.py`,
   `src/inference/service.py`, `src/inference/app.py` y del backend Spring Boot
   (`AlertService`, `AlertDecision`, `AlertStatus`, `TransactionService`,
   migraciones SQL) para establecer qué acción realiza cada banda de riesgo.
4. **Umbral teórico vs empírico**: cálculo de `t* = C_FP/(C_FP+C_FN)` para
   cuatro relaciones de costo, medición de la calibración de los cuatro
   candidatos (Brier, ECE, pendiente e intercepto logísticos, fiabilidad por
   10 bins) y de la tasa real de fraude en la banda estrecha que rodea `t*`.
5. **Sensibilidad**: recomputación de los cuatro escenarios de costo sobre los
   barridos de umbral **ya persistidos** (`threshold_analysis.csv` de
   `val_select` y `threshold_analysis_confirm.csv` de `val_confirm`), con
   verificación exacta de los conteos contra `predictions_val.csv`.
6. **What-if de costo por monto**: cinco funciones de costo alternativas
   (plana declarada, FN proporcional al monto, FP y FN proporcionales al monto,
   FN con la media observada, FN por monto con FP=$30), cada una con selección
   de umbral en `val_select` y evaluación en `val_confirm`.
7. **Política de bandas y capacidad**: ocupación de las bandas LOW/MEDIUM/
   HIGH/CRITICAL, volumen de alertas que realmente llegarían al equipo de
   revisión, desglose por segmento y escalado de volumen.

### 0.2 Qué NO se hizo (restricciones respetadas)

| Restricción | Cumplimiento |
|---|---|
| No modificar `thresholds.json` | El archivo no fue abierto en modo escritura ni modificado. Los umbrales de banda se leen de él. |
| No alterar ADR-002 | El documento no fue modificado. Se cita y se audita. |
| No usar el test | Todo el análisis se limita a `val_select` (4.595 filas) y `val_confirm` (3.064 filas). 0 filas de test leídas. |
| No ejecutar modificaciones | No se entrenó, no se calibró, no se reentrenó y no se volvió a ejecutar ningún modelo. Los scripts son de solo lectura sobre artefactos persistidos. |
| No tocar el repositorio | Único archivo creado: este documento. Scripts en `C:\Users\CRIST\AppData\Local\Temp\opencode\`. |

### 0.3 Reproducibilidad

| Script | Objeto | Salida |
|---|---|---|
| `cr1_cost_audit.py` | Montos, costo por monto, umbral teórico, calibración, sensibilidad por escenario, bandas, capacidad por segmento | `cr1_results.json` |
| `cr2_amount_weighted.py` | Sensibilidad exacta, what-if de costo por monto, desglose por segmento, costo por banda, coherencia con el informe | `cr2_results.json` |
| `cr3_capacity.py` | Volumen por banda, escalado de volumen, separación banda/umbral de coste | `cr3_results.json` |

### 0.4 Clasificaciones

- **VERIFICADO** — código y medición coinciden; el dato es reproducible.
- **PARCIALMENTE VERIFICADO** — el mecanismo existe; la magnitud no se acota con
  los artefactos disponibles.
- **NO VERIFICABLE** — requiere una medición o un dato que no existe en el
  repositorio.
- **CONTRADICHO** — la afirmación auditada se opone al código o a los datos.

### 0.5 Mapa de las diez preguntas del encargo

| # | Pregunta | Sección | Veredicto en una línea |
|---|---|---|---|
| 1 | ¿Cómo se originaron $5 y $150? | §1.1–1.2 | Constantes fijadas en el primer commit, sin derivación documentada. |
| 2 | ¿Existe documentación que las respalde? | §1.2 | Solo una etiqueta («ejemplo con datos reales») y una definición de trabajo; el propio informe v32 las declara «no validadas». |
| 3 | ¿El FN debe depender del monto? | §1.3, §1.5, §3.4, §4.5 | Sí, y no solo depende del monto: varía **8×** dentro de la partición de confirmación. |
| 4 | ¿El FP equivale solo a revisar una alerta? | §1.4, §5.5 | Contradicción documental: dos semánticas distintas ($5 vs $20.989 de venta expuesta). |
| 5 | ¿Se contabiliza abandono y rechazo? | §5.2, §5.5 | No: no existe ninguna acción que rechace, y no hay dato de abandono en el repositorio. |
| 6 | ¿Se consideran costos de autenticación adicional? | §5.3 | No: MEDIUM no está implementada y su costo es 0 por construcción. |
| 7 | ¿Alerta falsa ≠ transacción rechazada? | §5.2, §5.4 | Confirmed: son cosas distintas y el sistema solo implementa la primera. |
| 8 | ¿Costos constantes entre segmentos? | §5.7 | No: el monto medio del fraude y la exposición cambian por segmento; el modelo no lo refleja. |
| 9 | ¿Cómo cambia la decisión al aumentar el volumen? | §5.1, §6 | El umbral no cambia; la capacidad de revisión sí, de forma lineal. |
| 10 | ¿Efecto de la capacidad limitada de revisión? | §4.6, §5.1, §6 | No está modelada en ningún sitio y no hay dato de capacidad en el repositorio. |

---

## 1. A. Validez del objetivo económico

### 1.1 Trazabilidad literal de las constantes

`$5` y `$150` están escritos como literales en **doce** lugares del código y la
configuración, con **un solo origen semántico**:

| Ubicación | Valor | Comentario o docstring |
|---|---|---|
| `configs/pipeline.yaml:78-79` | `cost_fp: 5.0` / `cost_fn: 150.0` | «Costo de **bloquear** una transacción legítima ($)» / «Costo promedio de un fraude no detectado ($)» |
| `ml_pipeline_design.md:744-745` | `$5` / `$150` | «**procesamiento manual de una alerta falsa**» / «**monto promedio de transacción fraudulenta**» |
| `src/evaluation/metrics.py:43-44, 107-108` | 5.0 / 150.0 | «Costo de un falso positivo (**bloquear transacción legítima**)» |
| `src/experiment_lab/config.py:110-111` | 5.0 / 150.0 | (sin comentario) |
| `src/experiment_lab/metrics.py:75-76, 141-142, 292-293, 322-323` | 5.0 / 150.0 | (sin comentario) |
| `src/experiment_lab/reporting.py:56-57, 127-128` | 5.0 / 150.0 | (sin comentario) |
| `experiments/lab_configs/baseline.yaml:55-56` | 5.0 / 150.0 | (sin comentario) |
| `artifacts/{1.0.0,1.1.0,2.0.0,3.0.0}/metrics.json` | 5.0 / 150.0 | (serializado en cada artefacto) |
| `configs/thresholds.json:9` | «Costes: FP=5, FN=150» | única mención en la configuración operativa |

**Historial Git (VERIFICADO).** `git log -S "cost_fn: 150"` devuelve un único
commit: `ecf2588 «Primer commit»` (2026-09-05). `git log -S "cost_fn"` añade
`5666971 «feat(ml): mejora de señales auxiliares y ajuste de umbrales de riesgo
v3.1.1»», que **serializa** las constantes en los `metrics.json` de los
artefactos y, al mismo tiempo, **sustituye en `train.py` la selección del
umbral por minimización de coste por el umbral fijo `critical`**
(`train.py:283-298`). **Las constantes nunca se derivaron, nunca se calibraron
y nunca se cambiaron.** No existe en el repositorio ninguna nota de decisión,
ADR, estudio de negocio, ticket ni análisis que las originen.

### 1.2 Lo que dice la documentación (y lo que no dice)

La **única** justificación escrita es `ml_pipeline_design.md:738-748`:

```
### Evaluación basada en costos

Cost_total = (FP_count * cost_FP) + (FN_count * cost_FN)

Ejemplo con datos reales:
  cost_FP = $5      (procesamiento manual de una alerta falsa)
  cost_FN = $150    (monto promedio de transacción fraudulenta)

Threshold óptimo: el que minimiza Cost_total en el Validation set.
```

Dos observaciones:

1. La fórmula es la correcta **para el modelo de decisión que el repositorio
   implementa**: un umbral binario, costos lineales por conteo, decisión
   independiente por transacción y sin restricción de capacidad. El problema no
   es la fórmula: es que **los dos valores que la alimentan no están
   justificados** y que la fórmula **no representa el problema real** (§1.5).
2. La sección se titula «Ejemplo con datos reales», pero no adjunta datos, no
   cita su fuente y no es reproducible. El propio informe v32 lo asume
   explícitamente (§2.4: «FP=$5 y FN=$150 son **costos declarados, no
   validados**»), y su §13.5 lo repite como limitación. **La auditoría confirma
   que esa autolimitación era correcta y que su impacto es mayor de lo que el
   informe sugiere**: no solo la magnitud de los costos, sino el **orden** entre
   los tres candidatos depende de ellos (§3).

### 1.3 El claim «monto promedio de transacción fraudulenta» es falso

**VERIFICADO / CONTRADICHO.** El documento de diseño afirma que $150 es el
**monto promedio** de una transacción fraudulenta. Medido sobre el dataset
completo (`data/raw/synthetic_transactions.csv`, 51.058 transacciones):

| Magnitud | Valor medido | Claim ($150) | Error |
|---|---|---|---|
| Monto medio del fraude (dataset, 2.808 frauds) | **$233,26** | $150 | **+$83,26 (+55,5 %)** |
| Monto medio del fraude (`val_confirm`, 156 frauds) | **$248,39** | $150 | **+$98,39 (+65,6 %)** |
| Mediana del fraude | $100,00 | $150 | −$50 (−33,3 %) |
| p25 / p75 / p95 del fraude | $50,00 / $222,72 / $903,66 | — | — |
| Mínimo / máximo del fraude | $2,18 / $5.689,70 | — | — |
| Fracción de frauds con monto **> $150** | 36,04 % (dataset) / 42,31 % (`val_confirm`) | — | — |

El claim no se cumple en ninguna dirección estable: **$150 no es ni la media
(+55,5 %), ni la mediana (−33,3 %)**. Es una constante que, además, **destruye
la información de dispersión**: el daño real de un fraude omitido va de $2,18 a
$5.689,70 — un factor **2.600** — y el p95 es $903,66. Un modelo de decisión
que asigna el mismo costo a un fraude de $5 que a uno de $900 **no está
optimizando el daño**, está optimizando un promedio ficticio.

### 1.4 La semántica del FP está en contradicción entre documentos

**VERIFICADO.** Los dos documentos que describen el costo del falso positivo
no coinciden:

| Documento | Semántica declarada del costo FP | Implicación |
|---|---|---|
| `ml_pipeline_design.md:744` | «procesamiento manual de una **alerta falsa**» | $5 = **tiempo de revisión** de una alerta |
| `configs/pipeline.yaml:78` | «Costo de **bloquear** una transacción **legítima**» | $5 = **pérdida de negocio** por un bloqueo |
| `src/evaluation/metrics.py:54-55` | «Costo de un falso positivo (**bloquear transacción legítima**)» | igual que el anterior |

Son dos costos económicamente distintos, con magnitudes que difieren en un
orden de magnitud. **La decisión de qué significan se tomó en la
implementación, no en la documentación**: el sistema **no bloquea nada**
(§5.2), de modo que el comportamiento real corresponde a la primera lectura
(revisión) y la segunda lectura —la que está en el archivo de configuración que
lee el trainer— es la que se ha propagado al modelo de decisión.

Y la magnitud de la segunda lectura, medida: en el punto de operación de `e18`,
los 129 falsos positivos son transacciones legítimas por **$20.989,07** de
facturación (media $162,70 cada una). El modelo de coste las valora a
**$645** en total: **3,1 % de su propio valor**, y **32,5 veces menos** que el
dinero que la decisión pone en riesgo.

### 1.5 Magnitud del error: entre siete y once veces

**VERIFICADO.** Sustituyendo el coste plano por el coste **por monto**
(`FP` = monto de la transacción legítima bloqueada; `FN` = monto del fraude no
detectado), en `val_confirm` y en el punto de operación de cada candidato:

| Candidato | Coste declarado (5/150) | Coste por monto | Factor de infravaloración |
|---|---|---|---|
| `e01` (baseline) | $4.560 | **$49.886,89** | **10,9×** |
| `e18` | $3.195 | **$22.376,28** | **7,0×** |
| `s06@e18` | $3.195 | **$27.575,93** | **8,6×** |
| `s08@e18` | $2.975 | **$23.578,42** | **7,9×** |

El detalle del caso `e18`: el fraude no detectado vale **$1.387,21** (17 casos,
media $81,60), no $2.550; la venta legítima expuesta vale **$20.989,07**, no
$645. **El objetivo económico actual está mal calibrado en un factor de siete,
y en la dirección que más afecta es la del falso positivo.**

### 1.6 Qué sí mide bien el objetivo actual

En rigor, el objetivo plano **sí** es correcto para una pregunta específica:

> «¿Cuántas transacciones debo marcar para minimizar `5·FP + 150·FN` en esta
> partición?»

Para esa pregunta, la aritmética del laboratorio es exacta: los cuatro costos
publicados se reproducen sin desviación (e01 $4.560, e18 $3.195, s06 $3.195,
s08 $2.975 — verificado contra `predictions_val.csv` y `metrics.json`).

Y la selección por `val_select` es **metodológicamente legítima**: el umbral se
elige en una partición distinta de la de evaluación y la Inferencia estadística
(auditoría #3) yauditó que los seis intervalos pareados de coste incluyen el
cero. El problema no es el procedimiento: es el **objetivo**.

### 1.7 Veredicto de validez

**El objetivo económico es válido como función de comparación bajo un supuesto
explícito, e inválido como representación del problema de negocio.**

- Como **función de comparación**: es válida, reproducible y está implementada
  de forma consistente en las 34 corridas (mismo `EvaluationConfig`).
- Como **representación del daño**: subestima el daño entre 7 y 11 veces,
  confunde «revisar una alerta» con «perder una venta», y aplana la dispersión
  de montos que es la característica más informada del dataset.
- Como **base de una decisión de producción**: no está respaldada por ninguna
  evidencia en el repositorio, y §3 muestra que **el orden entre los tres
  candidatos depende de ella**.

---

## 2. B. Supuestos no demostrados

| Id | Supuesto | Clasificación | Evidencia |
|---|---|---|---|
| B-01 | El costo de un falso positivo es $5 | **NO VERIFICABLE** | No hay ninguna medición de tiempo de revisión por alerta en el repositorio. $5 implica 10 min a $30/h, 5 min a $60/h o 2,5 min a $120/h: tres órdenes de magnitud de productividad razonable. |
| B-02 | El costo de un falso negativo es $150 | **CONTRADICHO** como «monto promedio» (+55,5 %) / **NO VERIFICABLE** como constante | §1.3. |
| B-03 | El costo no depende del monto de la transacción | **CONTRADICHO** | El daño por fraude omitido va de $2,18 a $2.409,20 dentro de `val_confirm` (factor 496). |
| B-04 | El costo es el mismo en todos los segmentos | **CONTRADICHO** | §5.7: monto medio del fraude $203,00 en cold frente a $266,23 en no-cold; 66,5 % del coste de `e18` está en el 31,5 % del tráfico. |
| B-05 | El costo de un FP es solo el costo de revisar | **CONTRADICHO** | §1.4: la venta legítima expuesta es 32,5× el costo declarado por FP. |
| B-06 | Se contabiliza el abandono de clientes | **NO VERIFICABLE / AUSENTE** | No hay ningún dato de abandono, churn ni valor de vida de cliente en el repositorio; el modelo no lo contempla. |
| B-07 | Se contabiliza el rechazo de transacciones legítimas | **NO VERIFICABLE / AUSENTE** | El sistema no rechaza nada (§5.2): no hay ni transacción rechazada ni venta perdida que contabilizar. |
| B-08 | Se consideran los costos de autenticación adicional | **CONTRADICHO** | MEDIUM no está implementada (0 coincidencias de los términos `otp`, `challenge`, `3ds`, `step-up` o `mfa` en el backend) y su coste es 0 por construcción en la función de coste. |
| B-09 | Una alerta falsa y una transacción rechazada son el mismo evento | **CONTRADICHO** | La decisión del analista (`FRAUD_CONFIRMED` / `FALSE_POSITIVE` / `REQUIRES_FOLLOWUP`) no altera el estado de la transacción: no hay rechazo, ni reembolso, ni contracargo. |
| B-10 | La capacidad de revisión es ilimitada | **NO VERIFICABLE** | No hay SLA, ni número de analistas, ni cola máxima, ni objetivo de volumen en el repositorio. |
| B-11 | El coste marginal de cada alerta adicional es constante | **NO VERIFICABLE** | Con una cola de revisión, el coste marginal de la alerta *k* no es el de la alerta 1. |
| B-12 | Las decisiones son independientes entre transacciones | **PARCIALMENTE VERIFICADO** | En el segmento nocturno, `e18` marca 92 de 105 filas (FPR 0,48) con precision 0,87: los errores se concentran, no se dispersan. |
| B-13 | El FN se materializa como pérdida de $150 | **NO VERIFICABLE / AUSENTE** | Nada en el sistema previene el fraude: se detecta y se revisa, pero no se bloquea (§5.2). Los $150 son una pérdida hipotética que el producto no materializa. |
| B-14 | La relación de costos es estable en el tiempo | **NO VERIFICABLE** | No hay serie histórica de costos; además el §6 de la auditoría #4 documenta que la base de usuarios y la composición del tráfico cambian mes a mes. |

---

## 3. C. Sensibilidad ante cambios de costos

### 3.1 Método

**Sin modificar modelos.** Para cada relación de costo:

1. Se recorre el barrido de umbral **persistido** de `val_select`
   (`threshold_analysis.csv`, una fila por score distinto con sus conteos
   `tp/fp/fn/tn`) y se elige el umbral que minimiza el coste **con la nueva
   relación**.
2. Ese umbral se aplica a `val_confirm` y los conteos se **recomputan de
   forma exacta** desde `predictions_val.csv` (no se aproximan por la fila
   más cercana del barrido).
3. Se comparan los cuatro candidatos.

Los costos declarados se reproducen exactamente (e01 $4.560, e18 $3.195,
s06 $3.195, s08 $2.975): la auditoría verifica que el pipeline de sensibilidad
reproduce la decisión publicada antes de usarlo para otros fines.

### 3.2 Escenario FP = $5, FN = $150 (el declarado)

| Candidato | Umbral (`val_select`) | TP | FP | FN | Precision | Recall | FPR | Alertas | Coste |
|---|---|---|---|---|---|---|---|---|---|
| `s08@e18` | 0,480189 | 141 | 145 | 15 | 0,4930 | 0,9038 | 0,0499 | 286 | **$2.975** |
| `e18` | 0,141314 | 139 | 129 | 17 | 0,5187 | 0,8910 | 0,0444 | 268 | $3.195 |
| `s06@e18` | 0,163778 | 142 | 219 | 14 | 0,3934 | 0,9103 | 0,0753 | 361 | $3.195 |
| `e01` (baseline) | 0,014504 | 138 | 372 | 18 | 0,2706 | 0,8846 | 0,1279 | 510 | $4.560 |

Ganador: `s08`, con un margen de **$220** (7,4 %).

### 3.3 Escenario FP = $10, FN = $150

| Candidato | Umbral | TP | FP | FN | Precision | Recall | FPR | Alertas | Coste |
|---|---|---|---|---|---|---|---|---|---|
| `s08@e18` | 0,716340 | 138 | 107 | 18 | 0,5633 | 0,8846 | 0,0368 | 245 | **$3.770** |
| `s06@e18` | 0,195500 | 140 | 139 | 16 | 0,5018 | 0,8974 | 0,0478 | 279 | $3.790 |
| `e18` | 0,163778 | 136 | 112 | 20 | 0,5484 | 0,8718 | 0,0385 | 248 | $4.120 |
| `e01` | 0,035198 | 134 | 165 | 22 | 0,4482 | 0,8590 | 0,0567 | 299 | $4.950 |

Ganador: `s08`, con un margen de **$20** (0,5 %). Nótese que `s08` y `s06`
quedan separados por 20 dólares sobre 3.770: indistinguibles.

### 3.4 Escenario FP = $20, FN = $150

| Candidato | Umbral | TP | FP | FN | Precision | Recall | FPR | Alertas | Coste |
|---|---|---|---|---|---|---|---|---|---|
| `e18` | 0,341620 | 131 | 63 | 25 | 0,6753 | 0,8397 | 0,0217 | 194 | **$5.010** |
| `s08@e18` | 0,816097 | 135 | 93 | 21 | 0,5921 | 0,8654 | 0,0320 | 228 | **$5.010** |
| `s06@e18` | 0,257424 | 133 | 87 | 23 | 0,6045 | 0,8526 | 0,0299 | 220 | $5.190 |
| `e01` | 0,184023 | 121 | 61 | 35 | 0,6648 | 0,7756 | 0,0210 | 182 | $6.470 |

**Empate exacto** entre `e18` y `s08` ($5.010). En este escenario `s08` **pierde
el recall** (0,8654 → 0,8397) y `e18` lo recupera: la ventaja de `s08` es
precisamente la que se disuelve cuando el FP se encarece.

### 3.5 Escenario FP = $30, FN = $150

| Candidato | Umbral | TP | FP | FN | Precision | Recall | FPR | Alertas | Coste |
|---|---|---|---|---|---|---|---|---|---|
| `s08@e18` | 0,967827 | 133 | 61 | 23 | 0,6856 | 0,8526 | 0,0210 | 194 | **$5.280** |
| `e18` | 0,341620 | 131 | 63 | 25 | 0,6753 | 0,8397 | 0,0217 | 194 | $5.640 |
| `s06@e18` | 0,319937 | 132 | 68 | 24 | 0,6600 | 0,8462 | 0,0234 | 200 | $5.640 |
| `e01` | 0,305804 | 118 | 42 | 38 | 0,7375 | 0,7564 | 0,0144 | 160 | $6.960 |

Ganador: `s08`, con un margen de **$360** (6,8 %). Obsérvese que `s08` necesita
un umbral de **0,9678** para ganar: se coloca en el extremo absoluto de su
distribución de scores.

### 3.6 Tabla resumen de los cuatro escenarios

| Escenario | `t*` teórico | Ganador | Margen 1–2 | Margen en fracción del coste | Umbral de `e18` | Umbral de `s08` |
|---|---|---|---|---|---|---|
| FP=5, FN=150 | 0,0323 | `s08` | $220 | 7,4 % | 0,1413 | 0,4802 |
| FP=10, FN=150 | 0,0625 | `s08` | $20 | 0,5 % | 0,1638 | 0,7163 |
| FP=20, FN=150 | 0,1176 | **empate `e18`/`s08`** | $0 | 0,0 % | 0,3416 | 0,8161 |
| FP=30, FN=150 | 0,1667 | `s08` | $360 | 6,8 % | 0,3416 | 0,9678 |

Dos observaciones que condicionan toda la lectura de esta tabla:

1. **El ganador cambia.** `s08` gana tres escenarios, `e18` uno (empate) y
   `s06` ninguno. El orden completo también cambia: `s06` es tercero con
   FP=$5, segundo con FP=$10, tercero con FP=$20 y FP=$30.
2. **Los márgenes son menores que la resolución de la partición.** La
   auditoría estadística #3 estableció que el intervalo jackknife por usuario
   del Δcoste entre `e18` y `s08` es **[−$199; +$639]**, es decir una
   semianchura de **$419**. Los márgenes observados son de **$0 a $360**, es
   decir entre **0,00 y 0,86 veces** esa semianchura. **Ninguno de los cuatro
   escenarios resuelve una diferencia entre candidatos.**
3. **Los umbrales se mueven mucho**: el de `e18` va de 0,1413 a 0,3416 (×2,4) y
   el de `s08` de 0,4802 a 0,9678 (×2,0). Cualquier umbral fijo es válido
   **solo** para una relación de costos.

### 3.7 What-if: qué pasa si el costo refleja el monto

Cinco funciones de costo (el escenario declarado `W0` más cuatro what-if), cada
una con selección de umbral en `val_select` y evaluación en `val_confirm`:

| Escenario de costo | `e18` | `s06@e18` | `s08@e18` | `e01` | Ganador |
|---|---|---|---|---|---|
| W0 declarado (FP=5, FN=150) | $3.195 | $3.195 | **$2.975** | $4.560 | `s08` |
| W1 FN proporcional al monto, FP=$5 | **$2.032** | $2.098 | $2.064 | $2.832 | `e18` (margen $31) |
| W2 FP y FN proporcionales al monto (semántica de bloqueo) | $8.768 | **$6.043** | $9.085 | $10.148 | `s06` (margen $2.725) |
| W3 FN con la media observada ($248,39), FP=$5 | $4.868 | $4.572 | **$4.417** | $6.431 | `s08` (margen $155) |
| W4 FN proporcional al monto, FP=$30 | **$3.896** | **$3.896** | $4.284 | $4.994 | `e18`=`s06` |

**El orden de los candidatos es una función de los supuestos de costo, no de
los modelos.** El mismo conjunto de predicciones produce **cinco rankings
distintos** según cómo se valoren el FP y el FN.

Dos consecuencias de fondo:

- **W1 y W4** dicen que, cuando el FN se valora por su monto y el FP sigue
  siendo barato, **el candidato con menos falsos positivos gana** (`e18`), que
  es exactamente lo que anticipa §2.4 del informe v32 («el modelo de mayor
  precisión —no el de mayor recall— es el correcto»), pero nunca se midió.
- **W2** (semántica de bloqueo: perder una venta legítima cuesta su importe)
  **invierte el régimen completo**: el punto de operación óptimo se vuelve
  extremadamente conservador (para `e18`, 4 FP y 59 FN de 156: solo se
  bloquean las 4 transacciones legítimas más baratas) y la recall de
  producción cae al 62 %. En ese régimen, `s06` gana por $2.725, y el
  «mejor modelo» pasa a ser el que coloca en lo alto de su ranking las
  transacciones legítimas de **menor importe**.

### 3.8 Qué es robusto y qué no

| Afirmación | ¿Robusta a los 4 escenarios de costo plano y a los 4 what-if por monto? |
|---|---|
| `e18`, `s06` y `s08` son preferibles al baseline `e01` | **Sí** — `e01` es el último en los 8 escenarios evaluados. |
| `s08` es el más barato | **No** — gana 3 de 4 escenarios de costo plano con márgenes de $0–$360 y pierde bajo costo por monto (W1, W2, W4). |
| `e18` es el más barato | **No** — gana 1 de 4 (empate) y W1/W4. |
| `s06` es el más barato | **No** — gana W2, que es la semántica más discutible (bloqueo). |
| El baseline `e01` puede desplegarse | **No** — es el peor en los 8 escenarios. |
| El coste absoluto de la decisión | **No** — depende del 7×–11× (§1.5). |
| El **número de alertas** que recibe el equipo de revisión | **Sí, de forma estable**: 268–361 alertas por 10 días para los tres candidatos (87,5–117,8 por 1.000 transacciones). |

---

## 4. D. Relación entre probabilidades y decisiones

### 4.1 El umbral teórico

Con dos acciones (alertar / no alertar), costos constantes y una probabilidad
**calibrada** `p`, la regla óptima es:

```
alertar  ⇔  p > C_FP / (C_FP + C_FN)
```

| Escenario | `t*` = C_FP/(C_FP+C_FN) |
|---|---|
| FP=$5, FN=$150 | 0,0323 |
| FP=$10, FN=$150 | 0,0625 |
| FP=$20, FN=$150 | 0,1176 |
| FP=$30, FN=$150 | 0,1667 |

### 4.2 Condiciones de aplicabilidad

La regla `t = C_FP/(C_FP+C_FN)` es válida **directamente** solo si se cumplen
seis condiciones:

| # | Condición | Estado en ZeroFraudE |
|---|---|---|
| C1 | El score es una **probabilidad calibrada** en el régimen de despliegue | **ROTA** (§4.3) |
| C2 | El costo depende **solo de la decisión**, no de la transacción | **ROTA** (§4.5) |
| C3 | **No hay restricción de capacidad** (o el costo marginal de cada alerta es constante) | **ROTA / NO VERIFICABLE** (§4.6) |
| C4 | Las decisiones son **independientes** entre transacciones | **PARCIALMENTE ROTA** (§4.7) |
| C5 | El **prior** de calibración coincide con el de despliegue | **PARCIALMENTE ROTA** (auditoría #4 §6: KS D = 0,7846 entre OOF y servicio) |
| C6 | El costo de la **no intervención** es el que se modela | **ROTA**: en el sistema actual nada previene el fraude (§4.8) |

### 4.3 C1 rota: el score no es una probabilidad

**VERIFICADO.** Calibración en `val_confirm` (3.064 filas, 156 frauds):

| Candidato | Brier | ECE (10 bins) | Pendiente | Intercepto | Media predicho | Tasa real | Sesgo |
|---|---|---|---|---|---|---|---|
| `e01` | **0,01898** | **0,00987** | 0,7662 | −0,6361 | 0,0536 | 0,0509 | +0,0027 |
| `e18` | 0,02012 | 0,02786 | 0,9279 | −1,4106 | 0,0788 | 0,0509 | **+0,0279** |
| `s06@e18` | 0,02276 | 0,05657 | **1,3061** | −1,3906 | 0,1063 | 0,0509 | **+0,0554** |
| `s08@e18` | **0,04294** | 0,05443 | **0,3388** | −3,1270 | 0,1053 | 0,0509 | **+0,0544** |

La prueba directa —la tasa real de fraude en la banda estrecha que rodea
`t* = 0,0323` (scores entre 0,0258 y 0,0403):

| Candidato | n en la banda | Tasa real de fraude | Probabilidad nominal | Veredicto |
|---|---|---|---|---|
| `e01` | 63 | **3,17 %** | 3,23 % | Coincide (caso límite) |
| `e18` | 409 | **1,47 %** | 3,23 % | El score **duplica** la probabilidad |
| `s06@e18` | 253 | **0,40 %** | 3,23 % | El score la **multiplica por 8** |
| `s08@e18` | 102 | 3,92 % | 3,23 % | Cercano en esa banda, pero pendiente global 0,339 |

El sesgo sistemático es en la dirección peligrosa: **todos los candidatos
sobrestiman la probabilidad en media**, y el exceso crece con la complejidad
del modelo:

| Candidato | Media predicho | Tasa real | Exceso |
|---|---|---|---|
| `e01` | 0,0536 | 0,0509 | +5,3 % |
| `e18` | 0,0788 | 0,0509 | **+54,8 %** |
| `s06@e18` | 0,1063 | 0,0509 | **+108,8 %** |
| `s08@e18` | 0,1053 | 0,0509 | **+106,9 %** |

Esto no es un defecto de calibración aislado, sino una consecuencia de haber
entrenado con `scale_pos_weight` (16,755 en `e18`; `sqrt` en producción) y,
en `s08`, de `class_weight="balanced"`: **el modelo está entrenado para
ordenar, no para estimar**.

### 4.4 Qué pasa si se aplica `t*` tal cual

**VERIFICADO.** Aplicando `t*` directamente a los scores nominales, con
FN=$150:

| Candidato | Escenario | Alertas | Precision | FPR | Coste | Coste a su umbral propio |
|---|---|---|---|---|---|---|
| `e01` | FP=$5 | 310 | **0,4355** | 0,0602 | **$4.025** | $4.560 (510 alertas) |
| `e18` | FP=$5 | **980** | 0,1541 | **0,2851** | $4.895 | $3.195 (268 alertas) |
| `s06@e18` | FP=$5 | **1.503** | 0,1025 | **0,4639** | $7.045 | $3.195 (361 alertas) |
| `s08@e18` | FP=$5 | 733 | 0,2046 | 0,2005 | $3.815 | $2.975 (286 alertas) |

El resultado es **asimétrico y revelador**: la regla teórica **mejora** a `e01`
(−$535 y 200 alertas menos) y **empeora** a `e18` (+$1.700, 3,7 veces más
alertas) y muy especialmente a `s06` (+$3.850, 4,2 veces más alertas, con el
**46 % de las transacciones legítimas** marcadas). La misma regla teórica
produce efectos opuestos según lo bien que esté calibrado el score. **Aplicar
`t*` no es una decisión neutral: es una transferencia de la carga de
calibración al modelo, y con `s06` esa carga no se soporta.**

### 4.5 C2 rota: el costo depende del monto

El daño por fraude omitido en `val_confirm` va de **$4,85** a **$2.409,20**
(factor 496), con media $248,39 y p95 $1.029,06. Un umbral que trate todos los
fraudes igual no está optimizando el daño esperado: **está optimizando un
contador**.

El impacto medido se traduce en un cambio de ranking (§3.7): con FN
proporcional al monto (W1), el ganador pasa de `s08` a `e18`; con FP también
proporcional (W2), a `s06`.

### 4.6 C3 rota: capacidad de revisión

La regla `t*` es **miope**: maximiza el beneficio esperado de cada fila
aisladamente, ignorando el presupuesto de revisión. Con una capacidad finita,
el problema correcto no es «alerta si p > t*», sino «¿cuántas alertas caben en
la cola y cuáles debo elegir?».

Medido (política de bandas, `val_confirm`, 10 días, 306,4 transacciones/día):

| Candidato | Alertas/día | Horas de analista/día a 5 min por alerta | Coste de revisión/día a $5 | a $30 |
|---|---|---|---|---|
| `e01` | 17,0 | 1,4 | $85 | $510 |
| `e18` | 20,8 | 1,7 | $104 | $624 |
| `s06@e18` | 22,1 | 1,8 | $110,50 | $663 |
| `s08@e18` | 34,0 | 2,8 | $170 | $1.020 |

A 30.640 transacciones/día (×100), `e18` genera **2.080 alertas/día = 173,3
horas de analista/día** (≈ 22 personas a 8 h); `s08` genera 3.400 alertas/día =
283,3 horas/día. A 306.400 transacciones/día, `s08` exige **2.833 horas de
analista al día**. **El umbral no cambia con el volumen; la carga sí, de forma
estrictamente lineal.** Y el modelo de coste no lo registra: para el
laboratorio, 3.400 alertas/día cuestan $17.000, igual que 17 alertas/día cuestan
$85.

### 4.7 C4: independencia de las decisiones

En el segmento nocturno (`is_night = 1`, hora ≥ 22 o ≤ 5), `e18` marca **92 de
105 filas** (FPR 0,48) con precisión 0,87 y **cero fraudes perdidos**. El
segmento diurno (2.959 filas) concentra el 100 % del fraude omitido ($1.387,21)
y el 97 % de la venta legítima expuesta. Las decisiones **no se distribuyen de
forma uniforme**: se agrupan, lo que hace que la revisión manual de un tramo
de la cola tenga un valor muy distinto al de otro.

### 4.8 C6 rota: la no intervención no tiene el costo modelado

El sistema **detecta y revisa, pero no previene**: la decisión del analista no
altera el destino de la transacción (§5.2 y §5.4). Por tanto, el `$150` de
false negative es una **pérdida hipotética** que el producto no materializa, y
el `$5` de false positive es un **coste real de tiempo de analista**. La
función de coste, tal como está escrita, compara dos magnitudes de naturaleza
distinta: una real y otra no implementada.

### 4.9 Teórico vs empírico, lado a lado

| Candidato | `t*` (FP=5) | Umbral empírico | Factor | `t*` aplica bien al score? |
|---|---|---|---|---|
| `e01` | 0,0323 | 0,014504 | **0,45×** | Casi sí: la tasa real en la banda (3,17 %) coincide con el nominal (3,23 %) |
| `e18` | 0,0323 | 0,141314 | **4,37×** | No: la banda real es 1,47 % |
| `s06@e18` | 0,0323 | 0,163778 | **5,07×** | No: la banda real es 0,40 % |
| `s08@e18` | 0,0323 | 0,480189 | **14,87×** | Parcialmente: banda 3,92 %, pero pendiente global 0,339 |

La tabla explica por qué los umbrales empíricos son tan altos: **el score
nominal no es una probabilidad**, de modo que el umbral que minimiza el coste
no puede ser el umbral teórico. Por eso el laboratorio minimiza el coste
empíricamente (que es lo correcto) y no aplica `t*` (que sería incorrecto).

### 4.10 Veredicto

**La regla `t = C_FP/(C_FP+C_FN)` no es aplicable directamente en ZeroFraudE,
y su no aplicabilidad es demostrable con datos, no con argumentos:

1. **C1 está rota y es la causa principal**: los cuatro scores sobrestiman la
   probabilidad (pendientes 0,77–1,31 en tres de ellos y **0,339** en `s08`);
   aplicar `t*` a `s06` multiplica por 4,2 las alertas y por 2,2 el coste.
2. **C2 está rota**: el daño real de un fraude omitido varía en un factor 496
   dentro de la propia partición.
3. **C3 está rota y no es parametrizable**: no hay dato de capacidad, y el
   escalado es lineal.
4. **C4 y C5 están parcialmente rotas**: los errores se agrupan por franja
   horaria y el score se ajustó en un régimen de distribución distinto al de
   servicio (auditoría #4 §6).
5. **C6 está rota**: el sistema no materializa ni el costo del FN ni el del FP
   de forma simétrica.

El umbral que el laboratorio usa (minimización empírica del coste en
`val_select`) **es el procedimiento correcto**; lo que no está justificado es
el **número que se minimiza**.

---

## 5. E. Limitaciones de la política actual

### 5.1 Las bandas y el umbral de coste son disjuntos

**VERIFICADO.** La política operativa (`configs/thresholds.json`, ADR-002)
clasifica en LOW/MEDIUM/HIGH/CRITICAL con cortes 0,05 / 0,25 / 0,50. El
backend **solo genera alerta para HIGH y CRITICAL**
(`AlertService.java:70`: `if (analysis.getRiskLevel() != RiskLevel.HIGH &&
analysis.getRiskLevel() != RiskLevel.CRITICAL) { return; }`).

| Candidato | Umbral de coste | Banda en que cae | ¿Genera alerta con la política actual? | Alertas a su umbral de coste | Alertas con la política de bandas | Fraudes a su umbral | Fraudes con la política |
|---|---|---|---|---|---|---|---|
| `e01` | 0,014504 | LOW | **No** | 510 | 170 | 138 | 120 |
| `e18` | 0,141314 | MEDIUM | **No** | 268 | 208 | 139 | 133 |
| `s06@e18` | 0,163778 | MEDIUM | **No** | 361 | 221 | 142 | 133 |
| `s08@e18` | 0,480189 | HIGH | Sí | 286 | 340 | 141 | 142 |

**Hallazgo de primer orden: el punto de operación que minimiza el coste
declarado de `e01`, `e18` y `s06` no genera ni una sola alerta en la
arquitectura de producción actual.** El sistema no está operando donde la
optimización dice que debería; está operando donde dice la taxonomía de
bandas, que es una taxonomía **de niveles de riesgo**, no de coste.

Y hay una segunda disonancia, en el otro sentido: **el pipeline de producción
tampoco minimiza el coste.** `train.py` evalúa con los umbrales operativos
fijos (`medium`, `high`, `critical` de `configs/thresholds.json`, líneas
283-298) y ya no invoca `find_optimal_threshold` —la importación de la línea 53
está **muerta**—, mientras que la cabecera del archivo sigue anunciando el
paso 9 como «Threshold tuning (minimización de costo en Validation)». Es
decir: **el laboratorio optimiza el coste y la producción aplica una
taxonomía de riesgo**, sobre el mismo score y con reglas de decisión
distintas. El laboratorio y el sistema desplegado no toman la misma decisión
sobre la misma distribución.

Y el coste de la política de bandas es **distinto** del coste de la política
óptima: $3.825 frente a $3.195 para `e18` (+$630); $3.090 frente a $2.975
para `s08` (+$115); $5.650 frente a $4.560 para `e01` (+$1.090). Para `s06`,
$3.890 frente a $3.195 (+$695).

### 5.2 Solo dos de las cuatro bandas tienen una acción implementada

| Banda | Acción declarada en el encargo | ¿Implementada? | Evidencia |
|---|---|---|---|
| LOW | aprobación | **Sí** | No se genera alerta; la transacción se marca `ANALYZED` |
| MEDIUM | autenticación adicional | **No** | 0 coincidencias de `otp\|challenge\|3ds\|step-up\|mfa\|resend` en el backend; el único consumidor de MEDIUM es `StatisticsService` (conteo) |
| HIGH | revisión manual | **Sí** | `AlertService` crea la alerta; `PATCH /api/v1/alerts/{id}/review` con decisión de analista |
| CRITICAL | intervención más restrictiva | **No** | La alerta CRITICAL se revisa **exactamente igual** que una HIGH: el mismo flujo, el mismo costo de $5, sin ninguna acción adicional |

**La taxonomía de cuatro bandas tiene dos acciones realizadas.** HIGH y
CRITICAL comparten acción y precio; MEDIUM no tiene acción; LOW es la ausencia
de acción. En consecuencia:

- El coste de CRITICAL es **idéntico** al de HIGH ($5) pese a que ADR-002 le
  asigna el significado operativo más estricto.
- El coste de MEDIUM es **cero** pese a que el encargo le asigna autenticación
  adicional.

### 5.3 MEDIUM: sin implementación y sin precio

**VERIFICADO.** Volumen de la banda MEDIUM en `val_confirm` (10 días):

| Candidato | Transacciones MEDIUM | % del tráfico | Falsos positivos | Falsos positivos/día |
|---|---|---|---|---|
| `s06@e18` | **1.086** | **35,44 %** | **1.065** | **106,5** |
| `e18` | 388 | 12,66 % | 374 | 37,4 |
| `s08@e18` | 287 | 9,37 % | 281 | 28,1 |
| `e01` | 97 | 3,17 % | 85 | 8,5 |

Adoptar «MEDIUM = autenticación adicional» tal como está planteada exigiría
sostener un flujo de autenticación en entre el **3,2 % y el 35,4 %** del
tráfico, con una tasa de falsos positivos de hasta 106,5 por día en `s06`,
**sin que su coste esté en la función de objetivo** y **sin una sola línea de
código que lo implemente**.
El paso 3-D Secure, el SMS/OTP o la verificación biométrica tienen costes
unitarios distintos de $0 y, sobre todo, una **tasa de abandono** que es
precisamente el tipo de efecto que §B-06 declara ausente.

### 5.4 CRITICAL se implementa como HIGH: la decisión del analista no cambia nada

**VERIFICADO.** El ciclo de revisión (backend):

1. `AlertService` crea la alerta (solo HIGH/CRITICAL) con estado `OPEN`.
2. Un analista la revisa: `PATCH /api/v1/alerts/{id}/review` con decisión
   `FRAUD_CONFIRMED` / `FALSE_POSITIVE` / `REQUIRES_FOLLOWUP`, notas, marca
   `REVIEWED` y registra `reviewedBy`.
3. **La decisión no altera la transacción.** Los estados de transacción
   presentes en el código son `PENDING`, `PENDING_ANALYSIS`, `ANALYZED`,
   `PROCESSING` y `FAILED`: no existe rechazo, reembolso, contracargo ni
   bloqueo. `reviewAlert` únicamente actualiza la alerta y escribe un log.

Consecuencias directas:

- **Un falso positivo no puede costar una venta**, porque nada bloquea. El
  $5 es, hoy, el único costo realmente materializado del FP.
- **Un falso negativo no puede costar $150**, porque nada previene. El $150 es
  una pérdida hipotética que la arquitectura actual no materializa.
- **Confirmar un fraude tampoco tiene efecto**: el sistema no escala, no
  bloquea al usuario, no revoca el medio de pago ni inicia el contracargo. El
  falso negativo que más caro es el que el sistema **no puede evitar**.

### 5.5 Lo que la función de coste no cuenta

| Concepto | ¿En la función de coste? | ¿Existe en el sistema? | Exposición medida (`e18`, 10 días) |
|---|---|---|---|
| Tiempo de revisión del analista | Sí, como $5/FP (constante sin fuente) | Sí (cola de alertas) | 268 alertas / 26,8 por día |
| Venta legítima en riesgo si se bloquea | **No** | No (nada bloquea) | **$20.989,07** |
| Abandono / churn del cliente | **No** | No | No medible con los datos del repo |
| Autenticación adicional (MEDIUM) | **No** (coste 0) | No | 388 transacciones / 374 FP |
| Intervención restrictiva (CRITICAL) | **No** (coste = $5, igual que HIGH) | No | 174 transacciones / 48 FP |
| Cargo por contracargo y pérdida del fraude | **No** (y no se materializa) | No | $37.362,14 de fraude detectado frente a $1.387,21 no detectado |
| Escalada de alerta por anomalía (`anomaly_alert`) | **No** | Calculada y expuesta, **sin destino**: el backend solo mira `riskLevel` | ADR-001 ya medía 13,2 % de FP en esta señal |

### 5.6 La banda LOW concentra el fraude que nadie ve

**VERIFICADO.** Transacciones en la banda LOW que son fraude:

| Candidato | LOW | % del tráfico | Fraudes en LOW | % del fraude total sin cubrir |
|---|---|---|---|---|
| `e01` | 2.797 | 91,29 % | **24** | 15,4 % |
| `e18` | 2.468 | 80,55 % | **9** | 5,8 % |
| `s06@e18` | 1.757 | 57,34 % | **2** | 1,3 % |
| `s08@e18` | 2.437 | 79,54 % | **8** | 5,1 % |

En la política vigente, entre el 1,3 % y el 15,4 % del fraude **cae en la banda
que no genera ninguna acción** y no aparece en ninguna cola de revisión. Para
`e01` —el baseline de producción— son 24 de 156.

### 5.7 Los costos no son constantes entre segmentos

**VERIFICADO.** El modelo aplica $150 a cualquier fraude y $5 a cualquier
alerta, sin importar el segmento. Medido en `val_confirm`:

| Segmento | Filas | Fraudes | Tasa de fraude | Monto medio del fraude | Monto medio del legítimo |
|---|---|---|---|---|---|
| cold (964 filas) | 31,46 % | 44 | 0,0456 | **$203,00** | $55,76 |
| no-cold (2.100) | 68,54 % | 112 | 0,0533 | **$266,23** | $56,94 |
| noche (`is_night=1`) | 105 | 80 | 0,7619 | — | — |
| día | 2.959 | 76 | 0,0257 | — | — |

Reparto del coste de `e18` en su punto de operación:

| Segmento | Coste plano (5/150) | % del total | Coste por monto | % del total |
|---|---|---|---|---|
| cold | $2.125 | **66,5 %** | $15.707,38 | **70,2 %** |
| no-cold | $1.070 | 33,5 % | $6.668,90 | 29,8 % |
| noche | $60 | — | $662,31 | — |
| día | $3.135 | — | $21.713,97 | — |

El peso del cold en el coste es el mismo con coste plano y con coste por monto
(66,5 % frente a 70,2 %), de modo que **el aplanamiento de montos no es lo que
distorsiona la lectura del segmento**: lo que la distorsiona es que el coste
sea idéntico para un fraude de $203 y uno de $266, y para 12 falsos positivos
en una transacción de $10 y 12 en una de $900.

Y hay un efecto que el modelo plano **no puede ver**: el segmento nocturno tiene
**FPR 0,48** y 92 alertas sobre 105 transacciones, pero solo $1.526,75 de venta
legítima total. Su coste por monto es $662,31 frente a $21.713,97 del día. **Es
un segmento donde el modelo es preciso en apariencia y caro en apariencia
— pero trivial en exposición real.** Un modelo de coste por monto lo detectaría;
uno plano no.

### 5.8 Una señal de escalada que no está ni en la política ni en el coste

`anomaly_alert` (umbral 0,70) se calcula en el motor de riesgo, se expone en
el DTO de la API (`anomaly_alert`) y **el backend no la usa**: la generación de
alertas depende solo de `riskLevel`. ADR-001 ya documentaba que esta señal
produce 13,2 % de falsos positivos en test. Es, hoy, una señal **sin destino
operativo y sin precio**, que ningún modelo de coste contabiliza.

---

## 6. F. Información necesaria para tomar decisiones reales

Ordenada por relación coste/beneficio. Los cinco primeros puntos son
**mediciones de negocio** y no requieren reentrenar nada.

| # | Información necesaria | Por qué decide | Cómo obtenerla | Coste |
|---|---|---|---|---|
| F-01 | **Tiempo real de revisión por alerta** (minutos) y costo horario del analista | Convierte $5 en un hecho o en un error; determina por sí sola la relación FP/FN | Medición de 2 semanas sobre la cola real de alertas | Bajo |
| F-02 | **Semántica acordada de MEDIUM** (¿autenticación adicional? ¿qué mecanismo?) y su costo unitario y tasa de abandono | Hoy la banda más poblada (3,2 %–35,4 % del tráfico según el candidato) no tiene acción ni precio | Decisión de producto + medición de la tasa de abandono | Bajo (decisión) |
| F-03 | **Semántica acordada de CRITICAL** (¿bloqueo? ¿escalado? ¿contracargo?) y su costo | Hoy CRITICAL se implementa como HIGH y cuesta lo mismo | Decisión de producto + legal | Bajo (decisión) |
| F-04 | **Distribución real de montos de fraude** (chargebacks) | Convierte el FN en un costo esperado en vez de una constante; el claim «$150 = monto promedio» ya está desmentido por los datos | Extracción del histórico de chargebacks | Bajo |
| F-05 | **Valor de la transacción legítima en riesgo** y **abandono por fricción** (churn, pérdida de venta, valor de vida del cliente) | Es el costo que el modelo actual no cuenta y que domina la exposición ($20.989 por 10 días en `e18`) | Producto/CRM: tasa de conversión con y sin bloqueo | Medio |
| F-06 | **Capacidad del equipo de revisión**: analistas, horas, SLA, backlog máximo tolerable, coste marginal de la alerta *k* | Convierte la regla miope `t*` en una decisión con restricción de presupuesto | Definición del equipo de operaciones | Bajo |
| F-07 | **Volumen objetivo de transacciones** y su mezcla por segmento y franja horaria | Verifica la constancia de los costos (B-04) y dimensiona la carga (§4.6) | Producto | Bajo |
| F-08 | **Pérdida realmente evitada** por la detección (y no solo la detectada) | Hoy nada previene: sin acción de bloqueo, el FN no se materializa | Definir el producto de prevención (F-03) y medir | Medio |
| F-09 | **Decisión sobre qué es el score**: ¿probabilidad calibrada o solo orden? | Determina si `t*` es aplicable (§4) y si `s08` puede operarse (pendiente 0,339) | Decisión de diseño | Bajo |
| F-10 | **Serie histórica de la relación de costos** (o al menos de su volatilidad) | Un umbral fijo solo vale para un régimen de costos (§3.6) | Finanzas | Medio |

**No hace falta ninguna de estas para volver a medir los modelos** — pero sin
al menos F-01, F-04 y F-05 **no se puede elegir entre `e18`, `s06` y `s08` de
forma económicamente defendible**, porque el criterio que las separa (la relación
FP/FN y la ponderación por monto) es exactamente el que no está establecido.

---

## 7. Conclusión

### 7.1 ¿Es la selección actual económicamente justificable?

**No.** Lo que está justificado es una afirmación mucho más estrecha, y hay que
decirla con precisión:

> **La selección actual (`e18`, `s06@e18`, `s08@e18` sobre `e01`) está
> justificada únicamente bajo los costos declarados —FP=$5 y FN=$150 planos— y
> únicamente dentro de la partición de confirmación existente; y, dentro de ese
> supuesto, la elección entre los tres candidatos tampoco es separable
> estadísticamente.**

### 7.2 Por qué «solo bajo los costos declarados» es una restricción fuerte

1. **El ganador depende del supuesto.** En los cuatro escenarios de la §3.6 el
   ganador alterna (`s08` tres veces, `e18` una vez, un empate) y en los cuatro
   what-if de la §3.7 el ganador es otro (`e18` en W1 y W4, `s06` en W2, `s08`
   en W3). **El orden entre los tres candidatos es un artefacto de la función
   de coste, no una propiedad de los modelos.**
2. **La magnitud de todos los resultados depende del supuesto**: el coste real
   por monto es entre 7,0 y 10,9 veces el publicado.
3. **El supuesto está mal fundado en su propia definición**: el documento que
   lo origina afirma que $150 es el monto promedio del fraude, y el monto
   promedio medido es $233,26 (+55,5 %). No es una aproximación: es una
   contradicción con la definición.
4. **La semántica del FP es contradictoria entre documentos** ($5 = tiempo de
   revisión vs $5 = venta legítima bloqueada) y la implementación resuelve la
   ambigüedad en la dirección **menos costosa** para el negocio.

### 7.3 Lo que sí sobrevive a todos los escenarios

| Afirmación | Base |
|---|---|
| Los tres candidatos superan al baseline `e01` en coste | 8 de 8 escenarios (4 de costo plano + 4 de costo por monto); `e01` es siempre el último |
| El volumen de alertas es estable entre candidatos | 268–361 por 10 días (87,5–117,8 por 1.000 transacciones) |
| El umbral óptimo es muy sensible a la relación de costos | `e18`: 0,1413 → 0,3416; `s08`: 0,4802 → 0,9678 |
| La política de bandas vigente no es la política de coste | Los umbrales de coste de `e01`, `e18` y `s06` caen en LOW/MEDIUM: **no generan alerta alguna**; y la producción no minimiza el coste (`train.py` evalúa en las bandas) |
| El sistema actual no previene, detecta | La decisión del analista no altera la transacción; no hay rechazo ni contracargo |

### 7.4 Lo que ninguna evidencia disponible puede sostener

- Que `s08` sea «el más barato»: gana 3 de 4 escenarios con márgenes de $0 a
  $360 (0,00–0,86 veces la semianchura del IC jackknife de $419) y **pierde**
  bajo costo por monto (W1, W2, W4).
- Que `e18` sea «el más simple y por tanto el mejor»: la simplicidad es
  real, pero no es un criterio económico, y `e18` pierde en 3 de 4 escenarios.
- Que `s06` sea «equivalente en coste»: su igualdad con `e18` es **por
  construcción** (+90 FP y +3 TP = 30 FP por fraude = la razón de indiferencia
  $150/$5), y con la constante correcta (0,15) su coste baja a $2.925.
- Que el sistema actual reduzca pérdidas: **no previene**, y el $150 del falso
  negativo no lo materializa nadie.

### 7.5 Recomendación

1. **No cambiar de modelo por razones de coste.** La evidencia no sostiene un
   cambio: el orden entre `e18`, `s06` y `s08` es ruido estadístico bajo
   cualquier relación de costos plausible. La decisión de arquitectura debe
   tomarse por criterios **no económicos** (complejidad, trazabilidad,
   acoplamiento con el OOF), como ya concluyeron las auditorías #3 y #4.
2. **Medir F-01, F-04 y F-05 antes que cualquier otra cosa.** Son
   mediciones de negocio de bajo coste que sustituyen tres constantes
   inventadas por datos, y su efecto sobre la decisión es mayor que el de
   cualquier mejora de modelo: pueden invertir el orden entre los tres
   candidatos.
3. **Decidir explícitamente qué hace MEDIUM y qué hace CRITICAL** (F-02,
   F-03). Hoy la política tiene cuatro bandas y dos acciones, y el modelo de
   coste solo conoce una de ellas.
4. **Si se decide operar con el modelo actual, alinear la política operativa
   con la de coste**: el punto de operación de coste de `e18` y `s06` no
   produce ninguna alerta bajo las bandas vigentes, y la de `s08` produce 340
   en lugar de 286. Cualquiera de las dos cosas —cambiar las bandas o cambiar
   el umbral— es una decisión explícita de política, no un subproducto de la
   optimización. Hay que decidir además qué regla gobierna `train.py`: hoy
   evalúa en las bandas, el laboratorio optimiza en coste y la cabecera del
   archivo describe una tercera cosa.
5. **No aplicar `t = C_FP/(C_FP+C_FN)` a ningún score sin calibrar** (§4.4):
   con `s06` multiplica por 4,2 las alertas y por 2,2 el coste.
6. **Registrar el supuesto de costos como supuesto explícito y versionado**
   junto a cada resultado económico, no como una constante enterrada en seis
   archivos de código.

---

## Anexo A — Índice de hallazgos

| Id | Hallazgo | Clasificación | Confianza |
|---|---|---|---|
| CR-01 | `$5` y `$150` aparecen como literales en doce ubicaciones y nacen en el **primer commit** del repositorio (`ecf2588`); nunca se derivaron ni se cambiaron | VERIFICADO | Alta |
| CR-02 | No existe en el repositorio ninguna justificación de los costos (ni ADR, ni estudio, ni ticket); el único texto es «Ejemplo con datos reales» en `ml_pipeline_design.md:743` | VERIFICADO | Alta |
| CR-03 | El claim «$150 = monto promedio de transacción fraudulenta» es **falso**: el monto medio medido es $233,26 (+55,5 %) y la mediana $100,00 (−33,3 %) | CONTRADICHO | Alta |
| CR-04 | Solo el 36,0 % de los frauds supera los $150; el daño real varía en un factor 2.600 dentro del dataset | VERIFICADO | Alta |
| CR-05 | La semántica del FP es contradictoria: «procesamiento manual de una alerta falsa» (diseño) vs «bloquear una transacción legítima» (configuración y docstrings) | CONTRADICHO | Alta |
| CR-06 | El coste por monto de la decisión de `e18` en `val_confirm` es **7,0×** el declarado ($22.376 frente a $3.195); entre 7,0× y 10,9× para los cuatro candidatos | VERIFICADO | Alta |
| CR-07 | El ganador por coste **cambia** entre los cuatro escenarios de sensibilidad (`s08` 3, `e18` 1, un empate) y en los cinco what-if por monto | VERIFICADO | Alta |
| CR-08 | Los márgenes entre candidatos ($0–$360) son **menores que la resolución** de la partición (semianchura del IC jackknife = $419) | VERIFICADO | Alta |
| CR-09 | El baseline `e01` es el último en los 8 escenarios evaluados | VERIFICADO | Alta |
| CR-10 | Los umbrales óptimos se mueven con la relación de costos (`e18` ×2,4; `s08` ×2,0) | VERIFICADO | Alta |
| CR-11 | Los scores **no son probabilidades**: en la banda de `t*=0,0323` la tasa real es 1,47 % (`e18`), 0,40 % (`s06`), 3,17 % (`e01`), 3,92 % (`s08`) | VERIFICADO | Alta |
| CR-12 | Aplicar `t*` sin recalibrar mejora a `e01` (−$535) y empeora a `e18` (+$1.700) y `s06` (+$3.850, 46 % de FPR) | VERIFICADO | Alta |
| CR-13 | `s08` tiene la peor calibración (pendiente 0,3388; Brier 0,04294) y es el único cuyo umbral de coste es compatible con `critical = 0,50` | VERIFICADO | Alta |
| CR-14 | El punto de operación de coste de `e01`, `e18` y `s06` **no genera ninguna alerta** bajo la política de bandas vigente (`AlertService` solo alerta en HIGH/CRITICAL) | VERIFICADO | Alta |
| CR-15 | Solo dos de las cuatro bandas tienen acción implementada: MEDIUM no tiene ninguna (0 coincidencias de `otp\|challenge\|3ds\|step-up\|mfa`) y CRITICAL comparte acción y precio con HIGH | VERIFICADO | Alta |
| CR-16 | La decisión del analista (`FRAUD_CONFIRMED` / `FALSE_POSITIVE` / `REQUIRES_FOLLOWUP`) **no altera la transacción**: no hay rechazo, reembolso ni contracargo | VERIFICADO | Alta |
| CR-17 | En consecuencia, el FP solo puede costar tiempo de analista y el FN no puede costar $150: la función de coste compara dos magnitudes de naturaleza distinta | VERIFICADO | Alta |
| CR-18 | El segmento cold concentra el 66,5 % del coste plano y el 70,2 % del coste por monto de `e18` | VERIFICADO | Alta |
| CR-19 | El monto medio del fraude difiere por segmento ($203,00 cold frente a $266,23 no-cold) y la banda nocturna concentra el 76 % del fraude con FPR 0,48 | VERIFICADO | Alta |
| CR-20 | Entre el 1,3 % y el 15,4 % del fraude cae en la banda LOW, que no genera ninguna acción | VERIFICADO | Alta |
| CR-21 | La carga de revisión escala linealmente con el volumen: 20,8 alertas/día (`e18`) → 2.080/día a 30.640 tx/día (173,3 h de analista/día a 5 min por alerta) | VERIFICADO | Alta |
| CR-22 | `anomaly_alert` se calcula y se expone en la API pero **no genera alertas** en el backend: es una señal sin destino ni precio (ADR-001 ya medía 13,2 % de FP) | VERIFICADO | Alta |
| CR-23 | La política de bandas cuesta más que la política de coste: +$630 (`e18`), +$695 (`s06`), +$115 (`s08`), +$1.090 (`e01`) por 10 días | VERIFICADO | Alta |
| CR-24 | El coste marginal de cada alerta y la capacidad del equipo de revisión no están modelados en ningún punto del repositorio | NO VERIFICABLE | — |
| CR-25 | El abandono de clientes, la pérdida de venta y el valor de vida del cliente no existen como dato ni como término en ningún modelo | NO VERIFICABLE | — |
| CR-26 | No hay dato de volumen objetivo ni de SLA de revisión en el repositorio | NO VERIFICABLE | — |
| CR-27 | La variabilidad de la relación de costos en el tiempo no está acotada para ningún escenario | NO VERIFICABLE | — |
| CR-28 | El pipeline de producción **no minimiza el coste**: `train.py` evalúa con los umbrales de banda fijos y `find_optimal_threshold` está importado pero sin usarse (línea 53), mientras la cabecera del archivo sigue anunciando el paso 9 como «minimización de costo en Validation» | VERIFICADO | Alta |

## Anexo B — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| Test set utilizado | **No.** 0 filas de test leídas. Todo el análisis se limita a `val_select` y `val_confirm`. |
| Modelos entrenados o reentrenados | **Ninguno.** Solo lecturas de `predictions_val.csv`, `threshold_analysis*.csv`, `metrics.json` y del dataset. |
| Umbrales modificados | **Ninguno.** Los umbrales se leen de `metrics.json` y `thresholds.json`; los de los escenarios se **derivan** en memoria para medir, sin escribir nada. |
| Calibración aplicada | **Ninguna.** No se ajustó ni se aplicó ninguna Platt ni isotonica. |
| `configs/thresholds.json` modificado | **No.** |
| ADR-002 modificado | **No.** |
| Cifras del informe v32 alteradas | **Ninguna.** Los cuatro costes publicados se reproducen exactamente ($4.560 / $3.195 / $3.195 / $2.975). |
| Archivos del repositorio modificados | **Solo este documento.** Scripts en `%TEMP%\opencode\`. |
| Informes auditados modificados | Ninguno (`experimentos-arquitectura-v32.md`, `statistical_validation_audit.md`, `model_architecture_critical_comparison.md` intactos). |
