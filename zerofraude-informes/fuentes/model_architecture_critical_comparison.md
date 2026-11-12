# Comparación crítica de arquitecturas candidatas — e18 vs s08@e18 vs s06@e18

**Tipo de documento:** auditoría comparativa independiente de tres arquitecturas
candidatas, con perfil de arquitectura de ML en sistemas antifraude de producción.
**Objeto:** `e18_conf_full_hygiene`, `s08_meta_logistic_oof` sobre `e18` y
`s06_fusion_cold_start_weights` sobre `e18`, dentro de
`fraud_detection_ml/experiments/lab_runs/`.
**Informe de origen:** `docs/ml/experimentos-arquitectura-v32.md`.
**Fecha:** 2026-11-12.

> **Alcance.** Este documento **no** revalida la aritmética del informe (ya
> verificada en `docs/ml/independent_architecture_audit.md`, ~700 celdas, 0
> diferencias) ni repite la inferencia estadística
> (`docs/ml/statistical_validation_audit.md`). Aquí se audita **la arquitectura**:
> qué problema resuelve cada candidata, qué información incorpora, qué
> dependencias introduce, qué se duplica, cómo se comporta fuera del punto de
> operación medido, cuánto cuesta operarla y cómo puede degradarse.
>
> **Regla de impartialidad aplicada.** Ninguna arquitectura recibe una
> calificación subjetiva: cada celda de la matriz de decisión cita la medición
> que la sostiene. Cuando no existe medición, la celda dice NO VERIFICABLE.

---

## 0. Método, alcance y autolimitaciones

### 0.1 Qué se hizo

1. Lectura íntegra de `src/experiment_lab/fusion.py` (898 líneas), `oof.py`,
   `features.py`, `src/risk/fusion.py`, `src/inference/service.py`,
   `src/anomaly/isolation_forest.py`, `src/explainability/shap_explainer.py`,
   `configs/risk_fusion.yaml`, `configs/thresholds.json` y
   `docs/decisiones/adr-001-risk-fusion-v311.md`.
2. Reconstrucción del comportamiento de las tres arquitecturas sobre las
   predicciones y señales ya persistidas (`predictions_val.csv`,
   `signals_val.csv`, `oof_predictions.csv`, `meta_model.joblib`).
3. Medición del **solapamiento de información** entre `fraud_probability`,
   `anomaly_score` y `behavioral_deviation`, y del **aporte incremental** de
   cada señal auxiliar por encima de la probabilidad del modelo base
   (logística ajustada en `val_select`, evaluada en `val_confirm`).
4. Rejilla de sensibilidad del peso `w_anomaly_cold` de `s06` (0,00 a 0,60)
   con selección de umbral en `val_select` y evaluación en `val_confirm`.
5. Verificación de la **detección incremental** (unidireccional) contra los
   artefactos, con el desglose completo (añadidos **y** perdidos).
6. **Identidad de ranking**: Kendall/Spearman entre los tres scores y solape de
   los conjuntos de alertas.
7. **Shift OOF ↔ serving**: distribuciones comparadas (logit del score base,
   `anomaly_score`, `behavioral_deviation`, proporción de cold start), test KS,
   coeficientes y contribuciones del meta-modelo, y sonda reproducible del
   propio meta-modelo (mismo código, OOF cacheado, sin reentrenar el modelo base).
8. **Calibración**: fiabilidad por 10 bins, ECE, pendiente e intercepto de
   calibración logística, y **diagnóstico de viabilidad** de una corrección de
   Platt ajustada **solo en `val_select`** (no se aplica a ningún modelo).
9. **Rangos de recall**, **capacidad de revisión igualada** con errores estándar
   binomiales y bootstrap pareado, y **compatibilidad con la política de
   umbrales vigente** (ADR-002, `critical = 0.50`).

### 0.2 Qué NO se hizo (restricciones respetadas)

| Restricción | Cumplimiento |
|---|---|
| No usar el test set | El marco se construyó sobre `val_select` / `val_confirm` y sobre señales persistidas de esas particiones. 0 filas de test leídas. |
| No reentrenar modelos | No se entrenó ningún modelo base. El único ajuste nuevo es una logística de 4 variables sobre el OOF **cacheado**, replicando el código de `fit_meta_model`, como sonda de diagnóstico. |
| No recalibrar modelos | El ajuste de Platt se calculó **como diagnóstico de viabilidad** y **no se aplica** a ningún modelo publicado ni se propone adoptar sin P-05/P-08. Ningún score del informe cambia. |
| No modificar umbrales | Todos los umbrales se leen de `metrics.json`; la rejilla de `s06` calcula umbrales **derivados** por la misma regla `select_threshold` en `val_select`, sin escribir nada. |
| No inventar cifras | Todas las cifras proceden de los artefactos del repositorio o de recálculos sobre ellos. |
| No modificar el repositorio | Solo se crea este documento. Scripts en `C:\Users\CRIST\AppData\Local\Temp\opencode\`. |

### 0.3 Reproducibilidad

| Script | Objeto | Salida |
|---|---|---|
| `ac1_architecture.py` | Anatomía, solapamiento de señales, rejilla de pesos de s06, verificación incremental, ranking, meta-modelo, shift OOF, cold, por día | `ac1_results.json` |
| `ac1b_alignment.py` | Alineamiento de artefactos, colinealidad cold/behavioral, rango de aplicación, mecanismo de s06, acuerdo de ranking | `ac1b_results.json` |
| `ac2_calibration_ranges.py` | Calibración, viabilidad de Platt, rangos de recall, capacidad de revisión, política de umbrales, verificación de cifras del informe | `ac2_results.json` |

### 0.4 Clasificaciones

- **VERIFICADO** — código y medición coinciden; el dato es reproducible.
- **PARCIALMENTE VERIFICADO** — el mecanismo existe; la magnitud no se acota con
  los artefactos disponibles.
- **NO VERIFICABLE** — requiere una medición o un experimento no realizado.
- **CONTRADICHO** — la afirmación auditada se opone al código o a los datos.

---

## 1. Anatomía de las tres arquitecturas

### 1.1 Qué resuelve e18

**VERIFICADO.**

`e18_conf_full_hygiene` es un único LightGBM supervisado con 19 features
(`run.json:features.feature_list`): `amount_log`, `hour_sin`, `hour_cos`,
`day_of_week`, `is_weekend`, `is_night`, `user_avg_amount_30d`,
`user_std_amount_30d`, `amount_z_score`, `amount_ratio_to_avg`, `is_new_device`,
`is_new_country`, `is_new_merchant`, `user_tx_count_30d`, `days_since_last_tx`,
`tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h`, `is_cold_start`.
Excluye 7 columnas de las que usa el baseline (`tx_count_5min`, `tx_count_1h`,
`amount_sum_1h`, `is_duplicate_candidate`, `country_encoded`,
`merchant_target_enc`, `device_target_enc`). Reweighting `scale_pos_weight=auto`
→ 16,755 con 1.711 positivos y 28.668 negativos; 239 iteraciones efectivas.

**Problema que resuelve:** eliminar la dependencia de los *target encodings* de
alta cardinalidad (que en el baseline eran la segunda feature por ganancia) y de
las features de *velocity* no reproducibles en serving, sin perder capacidad de
detección. Es una arquitectura de **una sola etapa** y **un solo artefacto de
modelo**.

### 1.2 Qué resuelve s06@e18

**VERIFICADO.**

`s06_fusion_cold_start_weights` es `e18` más una regla de reescorado
condicional:

```
score = 0.70 * fraud_probability + 0.30 * anomaly_score   si is_cold_start == 1
score = fraud_probability                                  en caso contrario
```

`fusion.py:84-96` (`cold_aware`) y `fusion.py:206-211` (definición de la
arquitectura). El umbral operativo se elige en `val_select`: 0,163778.

**Problema que dice resolver:** «Los pesos de cold start de producción (0.70/0.30)
¿mejoran a los usuarios nuevos?» (`fusion.py:209`).

**Lo que la implementación hace realmente, medido:**
- Con el **mismo** umbral que `e18` (0,141314), `s06` cambia **271 alertas dentro
  del segmento cold** y **0 fuera** de él. Es decir, `s06` **no toca el score**
  de las 2.100 filas no-cold (`max_abs_diff` = 0,0 en el score recomputado contra
  el almacenado).
- Pero su **umbral global** sube de 0,141314 a 0,163778, y eso cambia el punto
  de operación de **todas** las filas: en el segmento no-cold, `s06` deja de
  marcar 1 fraude y elimina 9 falsos positivos (TP 107→106, FP 64→55).
- Resultado neto en `val_confirm`: `e18` 268 alertas (139 TP / 129 FP, $3.195);
  `s06` **361 alertas** (142 TP / 219 FP, $3.195).

**Observación estructural de primer orden:** `s06` **no** es «`e18` con más
detección en cold start». Es «`e18` con el segmento cold reordenado y el punto
de operación global desplazado». Y el desplazamiento es exactamente
indiferente en coste: **+90 FP y +3 TP**, es decir **90/3 = 30 FP por fraude
extraído**, que es precisamente la relación de indiferencia del modelo de
coste declarado ($150/$5 = 30). El «mismo coste» de `s06` no es un resultado:
es una consecuencia aritmética de moverse por la curva de coste constante.

### 1.3 Qué resuelve s08@e18

**VERIFICADO.**

`s08_meta_logistic_oof` es `e18` más un **meta-modelo logístico** de cuatro
variables (`fusion.py:119-144`, `meta_features`):

```
logit(fraud_probability), anomaly_score, behavioral_deviation, is_cold_start
```

El meta-modelo se ajusta sobre **23.820 predicciones OOF temporales** del
`train` (14.292 para el ajuste inicial + 9.528 de confirmación interna), y
**se reajusta sobre todo el OOF** (`fusion.py:515`, `refit_on_all_oof: True`).
Es una arquitectura de **dos etapas** en cascada.

**Problema que dice resolver:** «Un meta-modelo logístico con OOF temporal
aprende una fusión mejor que los pesos fijos?» (`fusion.py:222`).

**Identidad de la arquitectura (medida):**

| Característica | Valor medido |
|---|---|
| Intercepto | −1,154504 |
| Coeficiente `logit(fraud_probability)` | **1,116670** |
| Coeficiente `anomaly_score` | 0,396095 |
| Coeficiente `behavioral_deviation` | 1,159694 |
| Coeficiente `is_cold_start` | **1,844480** |
| Cuota de la decisión (contribución absoluta media) | score base **55,8 %**, cold **27,0 %**, behavioral **14,1 %**, anomaly **3,0 %** |
| `class_weight` | `balanced` (desplaza sistemáticamente la probabilidad) |
| Estandarizador | ajustado sobre el OOF: media del logit −2,4200, sd 0,4397 |

**El hallazgo central de esta sección:** el meta-modelo **no** es «`e18` con un
ajuste fino». La feature con **mayor coeficiente** no es la probabilidad del
modelo base, sino el **indicador de cold start** (1,844), seguido del
`behavioral_deviation` (1,160). `s08` es, en su essentials, «`e18` reescalado
con un desplazamiento hacia el segmento cold y hacia la anomalía».

### 1.4 Tabla de anatomía

| | e18 | s06@e18 | s08@e18 |
|---|---|---|---|
| Etapas de scoring | 1 | 1 (+ regla de pesos) | **2** (modelo → meta-modelo) |
| Señales de entrada | 19 features del modelo | 19 + `anomaly_score` + `is_cold_start` | 19 + `anomaly_score` + `behavioral_deviation` + `is_cold_start` |
| Artefactos de modelo nuevos | 0 | 0 (el IF **ya existe** en producción) | **1** (`meta_model.joblib`: scaler + logística) |
| Estado auxiliar | Perfil de usuario (30 días) | Perfil + IF | Perfil + IF + OOF regenerable |
| Umbral operativo | 0,141314 | 0,163778 | 0,480189 |
| Particiones tocadas | train / val | train / val | train (OOF) / val |
| Ajustes en `val_select` | umbral | **ninguno** (peso fijo) | **ninguno** (meta-modelo en OOF) |
| Reproducibilidad desde artefactos | Completa | Requiere refijar el IF (no persistido en el estudio) | Requiere refijar el IF **y** regenerar el OOF |

---

## 2. Qué información incorpora cada candidata y qué se duplica

### 2.1 Capacidad discriminante de cada señal por separado (`val_confirm`)

| Señal | ROC-AUC | PR-AUC |
|---|---|---|
| `fraud_probability` (modelo base) | 0,9726 | **0,8515** |
| `anomaly_score` (Isolation Forest) | 0,8465 | 0,5461 |
| `behavioral_deviation` (profiler) | 0,7096 | 0,4274 |

### 2.2 Correlación entre señales (`val_select` / `val_confirm`)

| Par | Pearson | Spearman (`val_select`) |
|---|---|---|
| `anomaly_score` × `fraud_probability` | 0,4106 / 0,4310 | **0,0788** |
| `behavioral_deviation` × `fraud_probability` | 0,2073 / 0,2570 | **0,0314** |
| `anomaly_score` × `behavioral_deviation` | 0,3084 / 0,4376 | 0,2506 |

**Dato con consecuencias para ADR-001:** ADR-001 rechaza sumar `anomaly_score` al
score «por doble contabilización, correlación 0,458». Mi medición da **0,431**
en Pearson, pero **0,079 en Spearman**: la correlación declarada es real en
magnitud pero la produce una minoría de puntos extremos; **en términos de
ranking las dos señales son casi ortogonales**. Eso no invalida ADR-001 (que
también se apoyaba en la degradación observada al mezclar), pero matiza su
justificación: el problema de mezclar no era la correlación de rangos, sino
que `anomaly_score` introduce ruido en el ranking.

### 2.3 Aporte incremental real de cada señal auxiliar

Logística ajustada **en `val_select`** y evaluada **en `val_confirm`**:

| Modelo | PR-AUC (`val_confirm`) | Log-loss (`val_confirm`) |
|---|---|---|
| Solo `fraud_probability` | 0,8515 | **0,18267** |
| `+ anomaly_score` | 0,8525 | 0,18395 |
| `+ behavioral_deviation` | 0,8461 | 0,18532 |
| `+ ambas` | 0,8455 | 0,19045 |

**VERIFICADO.** Ninguna señal auxiliar aporta información útil por encima de
`fraud_probability`: `+anomaly` deja el PR-AUC en +0,0010 (dentro del intervalo
de la comparación pareada de la auditoría estadística) y **empeora** el log-loss;
`+behavioral` **degrada** PR-AUC y log-loss; las dos juntas degradan ambas
métricas. Esto **corrobora de forma independiente la decisión de ADR-001** de
no incluir `behavioral_deviation` en el score (que lo declaraba «inútil solo,
ROC-AUC=0.5000, sin valor predictivo incremental»).

**Consecuencia para la arquitectura:** `s06` y `s08` no incorporan información
nueva; incorporan **una segunda lectura de señales que ya están disponibles y
que el modelo base ya consume** (`is_cold_start` es una de las 19 features de
`e18`).

### 2.4 Colinealidad entre `is_cold_start` y `behavioral_deviation`

**VERIFICADO.** `behavioral_deviation` vale **exactamente 0** en las 964 filas
cold de `val_confirm` (y solo en 4 filas no-cold): el 31,6 % de las filas con
`behavioral_deviation = 0` **es** el segmento cold. Y ese 0 **no es una
medición**: el profiler lo **impone** (`profiler.py:245-251`, «no hay historial
real del usuario, por lo que no existe desviación comportamental medible:
forzar a 0.0»). Las dos variables que el meta-modelo aprende con los
coeficientes más altos (1,160 y 1,844) son, por construcción, casi la misma
partición: el meta-modelo no puede distinguir «usuario con poco historial» de
«desviación conductual nula», y reparte entre ambas el mismo peso.

---

## 3. Comportamiento por rango de recall

### 3.1 Rango operativo retrospectivo (`val_confirm`, máximo por recall mínimo)

Reproducción exacta de la tabla §6.1 del informe (0 diferencias en las 9
celdas verificadas):

| ID | P @recall≥0,70 | P @recall≥0,80 | P @recall≥0,90 | Alertas @0,90 | Coste @0,90 |
|---|---|---|---|---|---|
| `e01` | 0,8209 | 0,6250 | 0,2366 | 596 | $4.525 |
| `e18` | 0,8271 | **0,7440** | 0,4505 | 313 | $3.110 |
| `s06@e18` | **0,8615** | 0,7310 | 0,4623 | 305 | $3.070 |
| `s08@e18` | 0,8088 | 0,7039 | **0,5018** | **281** | **$2.950** |

### 3.2 El punto alcanzable sin mirar la partición de confirmación

| ID | Umbral de `val_select` | Precision | Recall | Alertas | Coste |
|---|---|---|---|---|---|
| `e01` | 0,014504 | 0,2706 | 0,8846 | 510 | $4.560 |
| `e18` | 0,141314 | **0,5187** | 0,8910 | 268 | $3.195 |
| `s06@e18` | 0,163778 | 0,3934 | 0,9103 | 361 | $3.195 |
| `s08@e18` | 0,480189 | 0,4930 | 0,9038 | 286 | $2.975 |

**Hallazgo (VERIFICADO):** la tabla retrospectiva del informe **premia a `s06` y
penaliza a `e18`** respecto de lo que cada uno puede entregar realmente:

- `e18`: el punto alcanzable (precision 0,5187, $3.195) **supera** al punto
  retrospectivo (0,4505, $3.110). La tabla §6.1 subrepresenta a `e18`.
- `s06@e18`: el punto alcanzable (0,3934, $3.195) es **claramente peor** que el
  retrospectivo (0,4623, $3.070). La tabla §6.1 **sobrerepresenta** a `s06`.
- `s08@e18`: el punto alcanzable (0,4930, $2.975) es casi idéntico al
  retrospectivo (0,5018, $2.950). Es el único de los tres cuya tabla
  retrospectiva no engaña.

Es decir: **el «rango operativo» publicado no es una propiedad de la
arquitectura, es una propiedad del procedimiento de lectura.** Y el sesgo del
procedimiento tiene signo distinto según el modelo, lo que invalida la
comparación de esa columna entre candidatos.

### 3.3 ¿En qué rango son realmente distintas?

En el rango **conservador** (recall ≥ 0,70), el mejor coste lo tiene `s06`
($6.690, 130 alertas) frente a `e18` ($7.015, 133) — diferencia de $325 sobre
$7.000, es decir **4,6 %**, y con 3 alertas de diferencia. En el rango **alto**
(recall ≥ 0,90), `s08` domina en coste ($2.950 vs $3.070 y $3.110) y en alertas
(281 vs 305 y 313). En el rango **medio** (≥ 0,80) `s08` tiene el coste más bajo
($4.765) pero la precision más baja (0,7039 frente a 0,7440 y 0,7310) y más
alertas (179 frente a 168 y 171); `e18` y `s06` quedan empatados en coste
($4.865 y $4.880) con mayor precision.

**Ninguno de estos contrastes sobrevive a la corrección por dependencia**
(auditoría estadística, D-14: los 6 intervalos pareados incluyen el cero), y
todos están calculados sobre una maximización retrospectiva.

---

## 4. Capacidad de revisión igualada

### 4.1 Métricas (`val_confirm`)

| ID | P@100 | R@100 | P@250 | R@250 | P@500 | R@500 |
|---|---|---|---|---|---|---|
| `e01` | 0,94 | 0,6026 | 0,524 | 0,8397 | 0,276 | 0,8846 |
| `e18` | 0,96 | 0,6154 | 0,544 | 0,8718 | 0,292 | 0,9359 |
| `s06@e18` | **0,99** | **0,6346** | 0,548 | 0,8782 | 0,290 | 0,9295 |
| `s08@e18` | 0,95 | 0,6090 | **0,556** | **0,8910** | 0,292 | 0,9359 |

### 4.2 Tamaño del efecto frente a su propia incertidumbre

Error estándar binomial de la precision a K = 250: **≈ 0,0315** para las cuatro.
La diferencia máxima entre candidatos a K = 250 es 0,556 − 0,544 = **0,012**,
es decir **0,4 desviaciones estándar**.

Bootstrap pareado de las diferencias (400 remuestreos, misma muestra):

| Contraste | Δprecision@K | IC 95 % | Proporción de replicados a favor |
|---|---|---|---|
| `s08` − `e18` (K=250) | +0,0064 | [0,000; +0,020] | 0,7025 |
| `s06` − `e18` (K=250) | +0,0018 | [−0,012; +0,016] | 0,4500 |
| `s08` − `s06` (K=250) | +0,0046 | [−0,008; +0,020] | 0,6625 |
| `s08` − `e18` (K=100) | −0,0032 | [−0,030; +0,020] | 0,1075 |
| `s06` − `e18` (K=100) | +0,0274 | [0,000; +0,070] | 0,8675 |

**VERIFICADO.** La afirmación del informe §6.2 — «con la misma capacidad de
revisión captura más frauds que el baseline (0,865)» — equivale a **139 frente a
136 frauds de 156**: tres transacciones. Ningún contraste de capacidad de
revisión resuelve. El único efecto con una dirección consistente es `s06` a
K = 100 (99 frente a 96 de 100), que es el punto de corte más pequeño y, por
consiguiente, el más volátil.

---

## 5. Calibración

### 5.1 Diagnóstico en `val_confirm`

| ID | Brier | ECE (10 bins) | Media predicho | Tasa real | Sesgo | Pendiente de calibración |
|---|---|---|---|---|---|---|
| `e01` | **0,01898** | **0,00987** | 0,0536 | 0,0509 | +0,0027 | 0,7662 |
| `e18` | 0,02012 | 0,02786 | 0,0788 | 0,0509 | +0,0279 | 0,9279 |
| `s06@e18` | 0,02276 | 0,05657 | 0,1063 | 0,0509 | +0,0554 | 1,3061 |
| `s08@e18` | **0,04294** | 0,05443 | 0,1053 | 0,0509 | +0,0544 | **0,3388** |

**`s08` es la única con una calibración severamente rota**: pendiente 0,339
(ideal 1,0). En su bin más alto (probabilidad predicha ≈ 0,99) la tasa real de
fraude es **0,632**; en el bin de predicho ≈ 0,85 la tasa real es **0,056**. Es
un score que, para un valor de 0,99, acierta el 64 % de las veces.

Causa estructural identificada: `class_weight="balanced"` (desplaza el prior
hacia la clase minoritaria) **más** un estandarizador ajustado en un régimen de
score muy distinto del de servicio (§6).

### 5.2 ¿Se puede recalibrar `s08` sin reutilizar indebidamente `val_confirm`?

**Sí. VERIFICADO, y es viable con coste cero para el ranking.**

Diagnóstico: ajuste de Platt **sobre `val_select`** (partición legítima para
ajustar), aplicado después a `val_confirm`:

| Modelo | Brier antes | Brier después | ECE antes | ECE después | PR-AUC antes | PR-AUC después |
|---|---|---|---|---|---|---|
| `s08@e18` | 0,04294 | **0,01704** | 0,05443 | **0,00707** | 0,85251 | **0,85251** |
| `e18` | 0,02012 | 0,01666 | 0,02786 | 0,00635 | 0,85152 | 0,85152 |

Dos consecuencias:
1. **La transformación es monótona y no altera el PR-AUC ni el orden**: la
   calibración es un problema **separable** del problema de ranking. La
   «debilidad de calibración de `s08`» que el informe §8 señala como su «punto
   débil» **no es un disqualificador** y no invalida sus métricas de ranking.
2. **La miscalibración de `s08` es estable y diagnosticable sin `val_confirm`**:
   la pendiente ajustada en `val_select` (0,333) coincide casi exactamente con la
   pendiente medida en `val_confirm` (0,339). Es una propiedad del modelo
   (`class_weight="balanced"` + extrapolación), no un artefacto de la partición.

**No se propone adoptarla aquí** (haría falta P-05 y P-08 antes de tocar un
modelo), pero la pregunta del encargo tiene respuesta afirmativa y medible.

---

## 6. Shift entre el OOF de entrenamiento y el servicio

**Es el hallazgo más importante de esta auditoría para `s08`.**

### 6.1 Distribuciones comparadas

| Magnitud | OOF (train) | `val_confirm` | KS D |
|---|---|---|---|
| `logit` del score base — media | −2,4200 | −4,0113 | **0,7846** |
| `logit` del score base — sd | 0,4397 | 2,6694 | |
| `logit` del score base — p95 | −1,3935 | +0,4523 | |
| `anomaly_score` | — | — | 0,2128 |
| `behavioral_deviation` | — | — | **0,5002** |
| Proporción de cold start | **81,54 %** | **31,46 %** | — |
| PR-AUC del modelo base | **0,5632** (fold 1: 0,6013; fold 2: 0,6562) | **0,8515** | — |

El contraste `val_select` → `val_confirm` es pequeño (KS D = 0,062): el
problema no es la partición, es el **salto OOF → validación**.

Consecuencias cuantificadas:
- **84,86 %** de las filas de `val_confirm` quedan **fuera del rango** del logit
  del score observado en el OOF.
- **64,43 %** quedan a más de 3 desviaciones estándar (en unidades OOF).
- La mediana del `z` es **−3,496**: el meta-modelo opera, para la fila típica,
  en territorio de extrapolación.
- El meta-modelo se ajustó con un modelo base de PR-AUC **0,5632** y se aplica a
  uno de **0,8515**.

### 6.2 Sonda reproducible del propio meta-modelo

Replicando `fit_meta_model` con el OOF cacheado (sin reentrenar el modelo base):

| | OOF-confirm (9.528 filas) | `val_confirm` (3.064) |
|---|---|---|
| PR-AUC | 0,6844 | **0,8537** |
| Brier | 0,11372 | 0,04642 |
| Media predicha | 0,2707 | 0,1067 |
| Tasa de fraude real | 0,0553 | 0,0509 |

La sonda reproduce exactamente el `pr_auc = 0,68443` registrado en
`meta_model.json` (`oof_confirm_metrics_at_primary`), lo que valida el método.
El salto de 0,6844 a 0,8537 **no es una mejora del meta-modelo**: es el cambio
de régimen del score base.

### 6.3 La asociación cold start **se invirtió** entre entrenamiento y servicio

| Periodo | Tasa de fraude cold | Tasa de fraude no-cold | Lift cold | PR-AUC base dentro de cold |
|---|---|---|---|---|
| OOF (train) | 0,0556 | 0,0510 | **1,0912** | **0,5028** |
| `val_confirm` | 0,0456 | 0,0533 | **0,8558** | 0,6420 |

El meta-modelo aprende, de un periodo en el que cold era **9 % más riesgoso**,
un coeficiente de **+1,844** — el mayor de los cuatro — para el indicador de
cold start. Ese indicador **significa lo contrario** en la ventana de
confirmación: cold es **14 % más seguro**. El modelo learned aplica, en el
servicio, un desplazamiento de riesgo hacia el segmento que en el periodo de
entrenamiento era efectivamente más peligroso y en el periodo de servicio es
menos peligroso.

La causa del coeficiente es identificable: en el OOF, el modelo base es
**prácticamente inútil dentro del segmento cold** (PR-AUC 0,5028 frente a
0,8159 fuera). El meta-modelo learned compensa esa debilidad con las señales
auxiliares; al aplicarse al modelo full-fit (PR-AUC 0,6420 dentro de cold, muy
superior al 0,5028 del OOF), la compensación deja de ser necesaria y pasa a ser
un sesgo.

### 6.4 Consecuencia sobre la identidad de la arquitectura

| Contraste | Spearman | Kendall τ-b | Solape de alertas (Jaccard) |
|---|---|---|---|
| `e18` vs `s08@e18` | 0,9512 | **0,8277** | 0,878 (259 comunes, 9 solo-e18, 27 solo-s08) |
| `e18` vs `s06@e18` | 0,7559 | **0,6890** | 0,695 (258 comunes, 10 solo-e18, 103 solo-s06) |

`s08` es, en el 87,8 % de los casos, **el mismo conjunto de alertas** que `e18`.
`s06` es el que más reordena. Y el informe §7 califica a `s08` como «la mejor
arquitectura de fusión» por un improvement de **+1 TP y +16 FP** sobre `e18`
(141/145 frente a 139/129).

---

## 7. Impacto sobre el servicio de inferencia

### 7.1 Qué hace hoy el servicio (`src/inference/service.py`)

El pipeline de producción **ya calcula las tres señales**:

1. Paso 1: `behavioral_deviation` e `is_cold_start` (profiler con estado).
2. Paso 7: `anomaly_score` (Isolation Forest) — **con fallback**:
   si el detector no está cargado, `anomaly_score = 0.0`.
3. Paso 8: `RiskFusionEngine.evaluate(...)` → `risk_score`, `risk_level` y
   `anomaly_alert` (señal de escalada **separada**).

**Consecuencia directa y favorable:** `s06` **no requiere ninguna señal nueva**
ni ningún modelo nuevo en serving; el Isolation Forest ya se ejecuta en cada
predicción de producción. `s06` es, en términos de inferencia, **un cambio de
pesos** — exactamente lo que ADR-001 describe como «modificable sin reentrenar».

### 7.2 Impacto por arquitectura

| | e18 | s06@e18 | s08@e18 |
|---|---|---|---|
| Modelos evaluados por transacción | 1 | **1** (el IF ya se evalúa) | **2** (modelo + meta-modelo) |
| Evaluaciones nuevas en serving | 0 | **0** | 1 (logística de 4 variables) |
| Estado adicional | ninguno | ninguno | ninguno en línea (el OOF es offline) |
| Cambio en el contrato de features | 25 → 19 columnas | idem | idem |
| Umbral operativo vs política vigente | 0,1413 (lejos de 0,50) | 0,1638 (lejos de 0,50) | **0,4802 (a 0,0198 de 0,50)** |
| Alertas si se adopta el umbral 0,50 | 174 (+94) | 175 (+186) | **281 (+5)** |
| Coste si se adopta el umbral 0,50 | $4.740 (+$1.545) | $4.590 (+$1.395) | **$2.950 (−$25)** |

**Hallazgo operativo no recogido por el informe:** `s08` es la **única** de las
tres cuyo umbral de coste es compatible con la política vigente
(`critical = 0,50`, ADR-002). Adoptar 0,50 con `s08` deja el resultado
prácticamente intacto (5 alertas de diferencia, $25 de coste), mientras que con
`e18` o `s06` obligaría a **re-tunear los umbrales de producción** y cambiaría
el volumen de alertas en un 35 %–69 %. El informe §6.3 no incluye ninguna de
las tres candidatas en su tabla de umbral fijo, y su §13.5 se limita a
constatar que el umbral de producción no se ha re-tunear.

### 7.3 Trazabilidad y explicabilidad

`src/explainability/shap_explainer.py` envuelve **el modelo de fraude**
(`FraudExplainer(model=self._fraud_model, ...)`). Con `s08`, el score que
decide **no** es el del modelo de fraude, sino el del meta-modelo: **la
explicación SHAP describiría un modelo que no es el que decide**. Con `s06` la
explicación sigue siendo directamente interpretable como
«modelo base + offset de anomalía en cold start». Con `e18` la trazabilidad es
íntegra.

---

## 8. Complejidad de versionado

### 8.1 Inventario de artefactos

| Artefacto | e18 | s06@e18 | s08@e18 |
|---|---|---|---|
| `model.joblib` (fraud) | sí | sí | sí |
| `encoder.joblib` + `imputer.joblib` + `feature_config.json` | sí | sí | sí |
| `behavior_profiles.pkl` (estado del profiler) | sí | sí | sí |
| `anomaly_model.joblib` (Isolation Forest) | no (ya en producción) | **reutiliza el de producción** | **reutiliza el de producción** |
| `meta_model.joblib` (scaler + logística) | no | no | **sí, nuevo** |
| OOF regenerable (23.820 filas) | no | no | **sí, artefacto derivado** |

### 8.2 La cadena de dependencias de `s08`

El meta-modelo no es un artefacto aislado: es una función de
(1) la configuración y la semilla del modelo base, (2) el corte por bloques del
OOF, (3) el **ajuste del Isolation Forest** y (4) el estado congelado del
profiler. Refitearlo exige regenerar el OOF; regenerar el OOF exige reentrenar
los modelos base de los folds; y el estandarizador del meta-modelo hereda la
media y la sd del logit del score en ese OOF (media −2,4200, sd 0,4397). **Un
cambio en cualquier eslabón invalida el meta-modelo sin que ningún test de
regresión del repositorio lo detecte.**

### 8.3 Acoplamiento sutil de `anomaly_score`

`anomaly_score` se normaliza con el **rango de score del propio conjunto de
entrenamiento** del detector (`isolation_forest.py:127-143`): es una magnitud
**relativa al detector que la produce**. El detector que usa el laboratorio **no
está persistido** en el directorio del estudio de fusión (`fusion_studies/…`
contiene solo `incremental_gain.json`, `meta_model.json`, `meta_model.joblib`,
`oof_predictions.csv`, `signals_val.csv`, `study_summary.json`); se reentrena
en cada ejecución (`random_state=42`, por lo que es determinista *si* se
reproduce exactamente el mismo conjunto de entrenamiento y el mismo orden de
features). Consecuencia: **los artefactos de la fusión no son autosuficientes**
y el coeficiente 0,396 de `anomaly_score` en el meta-modelo y el peso 0,30 de
`s06` están atados a **una normalización relativa** que cambia si cambia el
artefacto del IF. Con `s08` ese acoplamiento es multiplicativo: un cambio de
escala en `anomaly_score` afecta al meta-modelo **y** al estandarizador que se
ajustó con esa escala.

---

## 9. Qué ocurre si falta una señal auxiliar

### 9.1 Comportamiento del código del laboratorio

| | Señal requerida | Comportamiento si falta |
|---|---|---|
| `e18` | ninguna | — |
| `s06@e18` | `anomaly_score` | **KeyError** en `fusion.cold_aware` (columna inexistente). Sin ruta de degradación. |
| `s08@e18` | `anomaly_score`, `behavioral_deviation`, `is_cold_start` | **LabError** en `fusion.meta_features`. Sin ruta de degradación. |

### 9.2 Contraste con el patrón de producción

El servicio de producción **ya tiene un patrón de degradación explícito**: si el
Isolation Forest no está disponible, `anomaly_score = 0.0`
(`service.py:255-256`). Ese patrón **no se traslada** a `s06` ni a `s08`:

- En `s06`, una anomalía ausente equivale a `0.7 × p` en el segmento cold: un
  **cambio sistemático del score** (una escala de riesgo 30 % menor en cold)
 applied en silencio a un 31,5 % del tráfico, sin señal visible en la alerta.
- En `s08`, la ausencia de `behavioral_deviation` o de `anomaly_score` no tiene
  definición: habría que decidir qué score emitir, y cada decisión (0, la media
  histórica, el valor del OOF) cambia el resultado.

**Hallazgo:** `s08` **hereda una dependencia de servicio con estado**
(`behavioral_deviation` requiere el historial del usuario en el profiler) y la
convierte en **condición necesaria** del scoring, no en información opcional.
`e18` no tiene ninguna dependencia auxiliar. `s06` tiene una dependencia que el
servicio ya resuelve.

---

## 10. Cold start

### 10.1 Qué es «cold» en este laboratorio

`is_cold_start` = 1 si el usuario tiene **menos de 5 transacciones** en el
perfil congelado al final de `train_fit` (`features.py:242-249`,
`behavioral/profiler.py:227`, `COLD_START_MIN_TX = 5`). No es «recién
registrado»: es «poco historial».

**Quiénes son los usuarios cold de `val_confirm` (medido):** las 964 filas cold
proceden de **738 usuarios distintos**, cuya primera transacción es de
**enero–marzo de 2023** (no son usuarios recién llegados a la ventana de
confirmación): tienen 5–9 transacciones legítimas en todo el dataset, pero menos
de 5 en el estado congelado del profiler al corte de entrenamiento. El segmento
cold es, por tanto, **una minoría selectiva de la población existente con poco
historial**, no una población de usuarios nuevos.

**Y para los usuarios cold el profiler fuerza a cero los valores medidos**
(`profiler.py:245-251`): `behavioral_deviation = 0.0`, `is_new_device = 0.0`,
`is_new_country = 0.0`, `is_new_merchant = 0.0`. Es decir, `behavioral_deviation`
no es una medición en el segmento cold: es una **constante impuesta**. De ahí
la dependencia estructural de §2.4.

### 10.2 Perfil de riesgo del segmento cold en `val_confirm`

| | Segmento cold (964 filas) | Segmento no-cold (2.100 filas) |
|---|---|---|
| Filas | 31,46 % | 68,54 % |
| Fraudes | 44 (28,2 % del total) | 112 (71,8 %) |
| Tasa de fraude | **0,0456** | **0,0533** |
| Lift cold | **0,8558** | — |
| PR-AUC de `e18` dentro del segmento | 0,6420 | 0,9400 |
| Recall de `e18` dentro del segmento | 0,7273 | 0,9554 |
| Coste de `e18` dentro del segmento | **$2.125 (66,5 % del coste total)** | $1.070 |
| Precision de `e18` dentro del segmento | 0,3299 | 0,6257 |

**Dato decisivo: el segmento cold concentra el 66,5 % del coste de `e18`, pero
tiene una tasa de fraude más baja que el resto (lift 0,856).** El cold start es,
en esta partición, el lugar donde el modelo es **peor** (PR-AUC 0,64 frente a
0,94; precision 0,33 frente a 0,63), no donde el fraude se concentra.

### 10.3 ¿Qué hace `s06` con ese segmento?

- En el segmento cold: `s06` sube el recall de `e18` de 0,7273 a 0,8182 (+4
  frauds) pero **duplica** los falsos positivos (65 → 164) y **divide por dos**
  la precision (0,3299 → 0,1800). El PR-AUC del segmento **baja**:
  0,6420 → 0,6393.
- En el segmento no-cold: el score no cambia; lo que cambia es el umbral global.

### 10.4 ¿Qué hace `s08` con ese segmento?

- Recall de 0,7727 (frente a 0,7273 de `e18`), precision 0,2833, PR-AUC 0,6418
  (prácticamente igual que `e18`), coste $1.930 (frente a $2.125).
- Pero el mecanismo es el coeficiente **+1,844**, aprendido en un periodo donde
  cold era más riesgoso (§6.3), y aplicado donde cold es más seguro.

### 10.5 Perspectiva temporal del segmento cold

La renovación de la base de usuarios (usuarios cuya **primera transacción** cae
en cada mes, sobre las 4.999 del dataset):

| Mes | Filas | Usuarios nuevos | % de filas de usuarios nuevos |
|---|---|---|---|
| 2023-01 | 10.439 | **4.348** | 41,65 % |
| 2023-02 | 9.612 | 548 | 5,70 % |
| 2023-03 | 10.549 | 87 | 0,82 % |
| 2023-04 | 10.253 | 15 | 0,15 % |
| 2023-05 | 10.205 | **1** | 0,01 % |

**La base de usuarios se agota**: en enero nacen 4.348 usuarios y en mayo, uno.
El indicador `is_cold_start` depende del **caudal de usuarios con poco
historial**, y ese caudal **cae dos órdenes de magnitud** entre el periodo de
entrenamiento y el de servicio (y en el OOF, el 81,5 % de las filas son cold
porque el estado expanding-window es siempre pobre en historial).

Consecuencia arquitectónica: **el peso del cold start dentro del score es una
magnitud que se autodestruye con el uso**. En `s08` es el 27 % de la decisión; en
`s06` es el 30 % del score de un segmento que se encoge; en `e18` es una de 19
features. Un componente que depende de la mezcla de la población es un
componente que se autodesvalida justo cuando el sistema acumula historia — y el
meta-modelo de `s08` es el único que lo ha convertido en un término
dominante del score (coeficiente 1,844).

---

## 11. Riesgo de degradación temporal

| | e18 | s06@e18 | s08@e18 |
|---|---|---|---|
| Dependencia de la distribución de entrada | Modelo + features del usuario | Modelo + features + `anomaly_score` normalizado + `is_cold_start` | Modelo + features + 3 señales + **distribución del OOF** |
| Acoplamiento con el OOF | ninguno | ninguno | **total** (scaler + coeficientes) |
| Acoplamiento con el Isolation Forest | ninguno | fuerte (peso 0,30 sobre una escala relativa) | fuerte (coef 0,396 + escala) |
| Número de cortes temporales evaluados | 1 (10 días de confirmación) | 1 | 1 |
| Comportamiento diario en `val_confirm` | PR-AUC 0,693–0,992; coste $35–$1.285 | PR-AUC 0,713–1,000; coste $45–$1.135 | PR-AUC 0,681–0,992; coste $40–$1.285 |
| Días en que el coste es menor que el de `e18` | — | **2 de 10** | **7 de 10** |
| Fragilidad ante el maduramiento de la base de usuarios | baja | **media-alta** (el segmento cold se encoge y cambia de perfil) | **alta** (coeficiente aprendido sobre una población de cold muy distinta) |
| Fragilidad ante el recambio del IF | nula | **media** (escala relativa) | **media-alta** |

**Verificación día a día** (`val_confirm`, 10 días): `s08` y `e18` son casi
indistinguibles (PR-AUC diaria con diferencias ≤ 0,05; coste de `s08` menor en
7 de 10 días, mayor en 3). `s06` tiene coste **mayor** que `e18` en 8 de 10
días, y su diferencia diaria de PR-AUC es mayor y de signo variable.

---

## 12. Verificaciones específicas del encargo

### 12.1 ¿Los resultados incrementales de `s08` están correctamente calculados?

**Parcialmente. VERIFICADO.** La aritmética es correcta; la **presentación es
unilateral y mezcla bases**.

Reproducción exacta de `incremental_gain.json` (base `e18`): `s08` añadidos
2 TP / 25 FP, coste de lo añadido −$175. `s06`: 4 TP / 99 FP, −$105. `e01`:
base 138 TP / 372 FP / 18 FN / $4.560. Todos coinciden al decimal.

El desglose completo, que el informe no publica:

| Contraste | Añadidos (TP/FP) | **Perdidos (TP/FP)** | **TP neto** | Coste de lo añadido | **Δcoste real** |
|---|---|---|---|---|---|
| `e01` → `e18` | 7 / 20 | **6 / 263** | **+1** | −$950 | **−$1.365** |
| `e18` → `s08@e18` | 2 / 25 | 0 / 9 | +2 | −$175 | **−$220** |
| `e18` → `s06@e18` | 4 / 99 | 1 / 9 | +3 | −$105 | **$0** |

Dos consecuencias:

1. **La columna «Fraudes perdidos vs baseline» del §7 del informe no es lo que
   su nombre indica.** En `program.py:562` ese valor es `missed_tp`, es decir
   **los fraudes que el propio candidato deja pasar**, no los fraudes que el
   baseline capturaba y el candidato pierde. Para `e18` el valor 17 es su propio
   FN, no una pérdida frente al baseline.
2. **La tabla §7 mezcla dos bases**: las filas de los experimentos supervisados
   salen de `program.incremental_detection` (base = `e01`) y las filas
   `s06@e18` / `s08@e18` salen de los estudios de fusión con base `e18`, todo
   bajo el encabezado «Detección incremental respecto al baseline». La fila de
   `e18` (7/20 frente a `e01`) convive con las de `s06@e18` y `s08@e18`
   (4/99 y 2/25 frente a `e18`) sin que se indique el cambio de referencia.

**El argumento del §7 — «el punto de equilibrio son 30 FP por fraude añadido» —
se apoya solo en una de las dos mitades del conteo.** Con el desglose completo, `e18` no
«añade 7 frauds con 20 FP»: **pierde 6 de los 138 frauds de `e01`** a cambio de
capturar 7, es decir, un neto de **+1 fraude a cambio de 243 falsos positivos
eliminados**. La ventaja de `e18` sobre `e01` es, esencialmente, una reducción
de falsos positivos (372 → 129), no un rescate de fraudes. Y `s06` **no** aporta
ninguna mejora de coste: su Δcoste real es **$0**.

### 12.2 ¿Los pesos de `s06` tienen una justificación independiente?

**No. CONTRADICHO.** Tres hechos medidos:

1. **No se ajustan.** `w_anomaly_cold: 0.30` es una constante literal en
   `fusion.py:208`; el `tuning_trace` de `s06` está **vacío** y sus `params` no
   incluyen `val_select_cost` (a diferencia de `s03`, `s04` y `s05`, que sí
   registran el coste de `val_select` en la rejilla).
2. **No coinciden con la política de producción vigente.** La etiqueta del
   código dice «production cold-start policy: 0.70/0.30/0.00» y eso reproduce
   los **valores por defecto de la clase** `RiskFusionEngine`
   (`src/risk/fusion.py:48-50`), **no** la configuración que el servicio carga
   de verdad: `configs/risk_fusion.yaml` fija `cold_start_weights:
   fraud_probability 0.85, anomaly_score 0.15, behavioral_deviation 0.00`, y
   ADR-001 §5 lo ratifica. **`s06` no evaluó la política de producción: evaluó
   una constante obsoleta.**
3. **El valor de producción es mejor que el publicado.** Rejilla sobre
   `val_confirm` (umbral derivado con la misma regla `select_threshold` en
   `val_select`):

| `w_anomaly_cold` | Coste `val_select` | Coste `val_confirm` | PR-AUC | Recall | FPR |
|---|---|---|---|---|---|
| 0,00 (= `e18`) | $4.990 | $3.195 | 0,8515 | 0,8910 | 0,0444 |
| 0,05 | $4.925 | $3.160 | 0,8563 | 0,8910 | 0,0420 |
| 0,10 | $4.930 | $3.315 | 0,8576 | 0,8846 | 0,0423 |
| **0,15 (= producción)** | $4.850 | **$2.925** | 0,8584 | 0,9103 | 0,0567 |
| 0,20 | **$4.710** | $3.015 | 0,8584 | 0,9038 | 0,0526 |
| 0,25 | $4.795 | $3.100 | **0,8591** | 0,9167 | 0,0791 |
| **0,30 (= publicado)** | $4.720 | $3.195 | 0,8588 | 0,9103 | 0,0753 |
| 0,40 | $5.215 | $3.240 | 0,8571 | 0,8910 | 0,0475 |
| 0,60 | $5.135 | $3.880 | 0,8487 | 0,8718 | 0,0605 |

   El óptimo en `val_select` es 0,20 ($4.710); el óptimo en `val_confirm` es
   **0,15** ($2.925) — **que es exactamente el valor de producción**; el valor
   publicado, 0,30, **no es óptimo en ninguna de las dos particiones** y tiene
   el **segundo peor FPR** de la rejilla (0,0753). El rango completo mueve el
   coste en `val_confirm` entre $2.925 y $3.880 (un 32 %) y el PR-AUC entre
   0,8487 y 0,8591: **la arquitectura `s06` es más sensible a su constante que
   a la calidad del modelo base**.

### 12.3 ¿Existen comparaciones pareadas directas entre candidatos?

**No en el laboratorio; sí en esta auditoría.** El laboratorio solo implementa
contrastes contra el baseline (`program.py:684-704` y `733-764`); no existe
ninguna función que compare dos candidatos. Las comparaciones pareadas las
realicé aquí, y su resultado es el que decide la cuestión central:

| Contraste | ΔPR-AUC | IC 95 % (filas) | IC 95 % (jackknife por usuario) | Δcoste | IC 95 % (jackknife) |
|---|---|---|---|---|---|
| `e18` → `s08@e18` | +0,0010 | [−0,0047; +0,0058] | [−0,0082; +0,0102] | +$220 | [−$199; +$639] |
| `e18` → `s06@e18` | +0,0072 | [−0,0027; +0,0172] | [−0,0040; +0,0185] | $0 | [−$785; +$785] |
| `s08@e18` → `s06@e18` | +0,0062 | [−0,0037; +0,0161] | [−0,0077; +0,0202] | −$220 | [−$738; +$298] |

**Ninguno de los seis intervalos excluye el cero.** Las tres candidatas son
estadísticamente equivalentes en esta partición.

### 12.4 ¿El meta-modelo tiene diferencias de distribución entre OOF y serving?

**Sí, y son graves. VERIFICADO** — véase §6: KS D = 0,7846 en el logit del score
base, 84,9 % de las filas de servicio fuera del rango del OOF, 64,4 % a más de
3 sd, proporción de cold 81,5 % → 31,5 %, PR-AUC del modelo base 0,5632 → 0,8515,
y **la asociación de riesgo del segmento cold invertida** (lift 1,091 → 0,856)
mientras el indicador de cold es la feature de **mayor coeficiente** del
meta-modelo.

### 12.5 ¿La calibración de `s08` puede resolverse sin reutilizar indebidamente `val_confirm`?

**Sí. VERIFICADO** — véase §5.2: Platt ajustado en `val_select` lleva el Brier de
0,04294 a 0,01704 y el ECE de 0,05443 a 0,00707 **sin alterar el PR-AUC ni el
ranking** (transformación monótona), y la pendiente medida en `val_select`
(0,333) predice la de `val_confirm` (0,339). La corrección es, por tanto,
diagnosticable y validable sin tocar la partición de confirmación.

---

## 13. Matriz de decisión

Cada celda cita la medición que la sostiene. Donde no hay medición, se dice.

| Criterio | e18 | s06@e18 | s08@e18 |
|---|---|---|---|
| **Calidad predictiva (PR-AUC, `val_confirm`)** | 0,8515 | **0,8588** (+0,0072; pareado: IC incluye 0) | 0,8525 (+0,0010; pareado: IC incluye 0) |
| **Control de falsos positivos** | **FPR 0,0444, 129 FP, 268 alertas** | FPR 0,0753 (+70 % rel.), 219 FP, **361 alertas (+35 %)** | FPR 0,0499, 145 FP, 286 alertas (+7 %) |
| **Capacidad de detección** | recall 0,8910 (17 FN) | **recall 0,9103** (14 FN) | recall 0,9038 (15 FN) |
| **Calibración** | Brier 0,02012, ECE 0,0279, pendiente 0,928 | Brier 0,02276, ECE 0,0566, pendiente 1,306 | **Brier 0,04294**, ECE 0,0544, **pendiente 0,339** (corregible en `val_select` sin alterar el ranking: Brier → 0,01704) |
| **Complejidad** | 1 etapa, 1 modelo, sin pesos | 1 etapa, **0 modelos nuevos**, 1 regla de pesos | **2 etapas, 1 modelo nuevo**, OOF de 23.820 filas, 4 variables, scaler acoplado al OOF |
| **Latencia** | 1 evaluación | **1 evaluación** (el IF ya se evalúa en producción) | 2 evaluaciones (la 2.ª es una logística de 4 variables) — **NO VERIFICABLE en latencia real**: no hay ninguna medición registrada en el repositorio (la API expone p50/p95 en `src/inference/app.py`, pero no hay datos persistidos) |
| **Consistencia temporal** | 10/10 días con signo estable frente a `e01` | coste **mayor** que `e18` en 8 de 10 días | coste menor que `e18` en 7 de 10 días; PR-AUC diaria casi idéntica a `e18` |
| **Mantenibilidad** | contrato de 19 features; 25 → 19 columnas **no servible** con el pipeline actual (auditoría #2) | además: dependencia del IF y de una constante **desalineada de la configuración vigente** | además: 5 artefactos encadenados, refit del meta-modelo exige regenerar el OOF, acoplamiento con la distribución del OOF |
| **Trazabilidad** | SHAP sobre el modelo que decide | SHAP sobre el modelo que decide + offset interpretable | **SHAP describe el modelo base, no el meta-modelo que decide** |
| **Riesgo de producción** | señal auxiliar: ninguna; política de umbrales incompatible (0,1413 vs 0,50 → +$1.545) | dependencia del IF con **sin fallback** en el código del laboratorio; política de umbrales incompatible (+$1.395) | dependencia de dos señales auxiliares **sin fallback**; asociación de cold **invertida** respecto al entrenamiento; 84,9 % de las filas fuera del rango de ajuste; política de umbrales **compatible** (−$25) |

---

## 14. Conclusión

### A. ¿Qué arquitectura tiene mejores métricas observadas?

**Ninguna de forma significativa; por descriptors brutos, `s06@e18` en PR-AUC y
recall, `s08@e18` en coste y en el rango de recall alto, `e18` en falsos
positivos.**

Los tres resultados observados:

- PR-AUC: `s06` 0,8588 > `s08` 0,8525 > `e18` 0,8515. La separación `s06`−`e18`
  (+0,0072) **no es estadísticamente separable** (IC pareado por jackknife:
  [−0,0040; +0,0185]) y es **menor que el propio §13.3 del informe** («las
  diferencias de PR-AUC menores que 0,01 no son distinguibles»).
- Coste: `s08` $2.975 < `e18` = `s06` $3.195. La separación `s08`−`e18` (−$220)
  **no es separable** (IC jackknife: [−$199; +$639]).
- Falsos positivos: `e18` 129 < `s08` 145 < `s06` 219.

**Advertencia sobre el criterio de coste:** `s06` iguala a `e18` **por
construcción aritmética** (+90 FP por +3 TP = 30 FP/fraude = la relación de
indiferencia $150/$5), y `s08` solo lo mejora en $220 (un 6,9 % del coste de
`e18`). Con la relación de coste sin validar que el propio informe declara
(§2.4), **la diferencia de $220 es indistinguible del ruido de la suposición**.

### B. ¿Qué arquitectura presenta mejor simplicidad operativa?

**`e18`, sin discusión, y `s06` es casi tan simple como `e18`.**

- `e18`: una etapa, un modelo, cero artefactos nuevos, cero reglas, cero pesos
  que mantener, SHAP coherente con la decisión.
- `s06`: una etapa, **cero modelos nuevos** (el Isolation Forest ya se evalúa en
  cada predicción de producción), una regla de pesas, SHAP coherente. Su coste
  operativo añadido es **casi nulo**; su coste de gobernanza es la constante
  (hoy desalineada de la configuración vigente).
- `s08`: dos etapas, un artefacto nuevo, OOF regenerable, estandarizador acoplado
  al OOF, dos señales auxiliares sin fallback, y una explicación SHAP que no
  describe la decisión.

### C. ¿Qué arquitectura ofrece mejor equilibrio?

**`e18`**, con una salvedad: su umbral operativo (0,1413) es incompatible con
la política de umbrales vigente (ADR-002, `critical = 0,50`) y adoptarla exige
re-tunear los umbrales de producción (+94 alertas, +$1.545 de coste respecto a
su propio punto óptimo).

`e18` domina en falsos positivos (−70 % de FPR frente a `s06`), en coste
emparejado (con `s06`), en calibración (Brier 0,0201 frente a 0,0228 y 0,0429),
en trazabilidad y en simplicidad, y no pierde de forma separable en PR-AUC
(+0,0072 frente a `s06`, dentro del ruido) ni en recall (−0,019 frente a
`s06`, tres frauds de 156). `s08` le gana en **una sola** dimensión de forma
reproducible: la compatibilidad del umbral con la política vigente (0,4802 frente
a 0,50), y en el coste de $220 que no es separable.

Matiz importante: `s08` es la única cuyo problema de calibración **tiene
solución limpia y barata** (Platt en `val_select`: Brier 0,0429 → 0,0170, sin
tocar el ranking) y la única compatible con la política de umbrales. Si el
criterio de decisión de la organización es «minimizar el cambio operativo y
mantener la política vigente», `s08` es defendible **siempre que** se acepten
sus dos costes: dos etapas y una explícitación del acoplamiento con el OOF.

### D. ¿Qué arquitectura necesita más investigación?

**`s08@e18`, con bastante diferencia.**

Preguntas que solo `s08` plantea y que hoy no tienen respuesta:

1. **El acoplamiento con el OOF** (KS D = 0,7846; 84,9 % de las filas fuera de
   rango; asociación de cold invertida). ¿El meta-modelo mantiene su
   comportamiento cuando el score base mejora (es decir, cuando el producto
   mejore)? Hoy solo se ha medido en dos regímenes y el meta-modelo se ajustó en
   el peor de ellos.
2. **La calibración antes que la decisión**: pendiente 0,339 medida; corrección
   viable pero no validada en servicio.
3. **El comportamiento con una base de usuarios madura**: la feature de mayor
   coeficiente se refiere a un segmento alimentado por usuarios con poco
   historial, y ese caudal cae de 4.348 usuarios nuevos en enero a **1** en
   mayo.
4. **La degradación de la explicabilidad**: la trazabilidad de la decisión
   cambia de naturaleza.

`s06` necesita mucha menos investigación: una decisión de un parámetro (el
peso, hoy desalineado de la configuración) y la verificación de que el punto
frío aporta algo. `e18` necesita, sobre todo, resolver el desajuste del contrato
de features (25 → 19 columnas) y el re-tunear de umbrales.

### E. ¿Es posible tomar una decisión definitiva o falta evidencia?

**Falta evidencia para una decisión definitiva sobre el rendimiento, y no falta
evidencia para decidir sobre la arquitectura.**

Lo que la evidencia disponible **sí** permite decidir:

1. **No hay una ganadora universal.** Ninguna de las tres es superior a las
   otras en todas las dimensiones, y las tres son estadísticamente
   indistinguibles en las métricas de ranking y coste (6 de 6 intervalos
   pareados incluyen el cero, con bootstrap por filas y con jackknife por
   usuario).
2. **El criterio de decisión debe ser explícito y no estadístico.** La
   diferencia de rendimiento entre las tres es menor que la incertidumbre de la
   partición (156 frauds, 10 días). Elegir por PR-AUC —como hace el §10 del
   informe— es elegir por ruido. Elegir exige declarar el criterio: volumen de
   alertas, compatibilidad con la política de umbrales, número de etapas,
   trazabilidad de la decisión.
3. **Hay tres acciones previas, todas de coste cero o bajo, que pueden cambiar
   el orden:**
   - **Reevaluar `s06` con el peso de producción (0,15)**: coste $2.925 en
     `val_confirm` frente a $3.195 publicado — es decir, la constante obsoleta
     está **empeorando** el resultado que se quiere defender. Es además la
     corrección de una etiqueta falsa en el código.
   - **Sustituir la tabla de rango operativo retrospectivo por el punto de
     operación alcanzable**: hoy premia a `s06` y penaliza a `e18`.
   - **Recalibrar `s08` en `val_select`**: elimina su único defecto duro
     (Brier 0,0429) sin tocar el ranking.
4. **La decisión de arquitectura puede tomarse ya, con el criterio explícito.**
   Con la evidencia actual, la recomendación defendible es:
   - **`e18` como arquitectura de referencia**, con la condición de re-tunear
     umbrales y resolver el contrato de features;
   - **`s08@e18` como candidato preferente si y solo si** el criterio de
     decisión prioriza la compatibilidad con la política de umbrales vigente y
     se acepta el coste de dos etapas, **siempre que** se resuelvan antes
     (a) la calibración y (b) una re-verificación del meta-modelo en un régimen
     de score comparable al de servicio;
   - **`s06@e18` no debe promoverse** con los números publicados: su
     constante de pesos no es la de producción, su ventaja de coste es nula por
     construcción, y su FPR es un 70 % mayor.

**Y lo que sigue faltando, en orden de relación coste/beneficio:**
- P-01…P-03 de `docs/ml/statistical_validation_audit.md` (corregir el marco de
  inferencia, sin reentrenar).
- P-05 (5 semillas para los cuatro artefactos): hoy **toda** la comparación
  descansa en una sola semilla de entrenamiento, y esa incertidumbre no está
  acotada para ninguna de las tres.
- P-08 (2 cortes temporales adicionales): el comportamiento temporal de `s06` y
  `s08` **nunca se ha observado fuera de 10 días**.
- P-07 (el test, una sola vez, sobre una arquitectura preespecificada): es el
  único paso que convertiría «candidato prometedor» en «candidato validado».

---

## Anexo A — Índice de hallazgos

| Id | Hallazgo | Clasificación | Confianza |
|---|---|---|---|
| A-01 | `s06` no modifica el score fuera del segmento cold (diff 0,0) pero su umbral global (0,1413→0,1638) desplaza el punto de operación de todas las filas | VERIFICADO | Alta |
| A-02 | `s06` alcanza el coste de `e18` **por construcción**: +90 FP y +3 TP = 30 FP/fraude = la razón de indiferencia $150/$5 | VERIFICADO | Alta |
| A-03 | `s06` opera con +35 % de alertas y +70 % de FPR relativo frente a `e18` | VERIFICADO | Alta |
| A-04 | El meta-modelo de `s08` tiene como feature de **mayor coeficiente** `is_cold_start` (1,844), no el score base (1,117); el cold aporta el 27 % de la decisión | VERIFICADO | Alta |
| A-05 | Ninguna señal auxiliar aporta información por encima de `fraud_probability`: `+anomaly` +0,0010 de PR-AUC y **peor** log-loss; `+behavioral` **degrada** ambas métricas | VERIFICADO | Alta |
| A-06 | `behavioral_deviation = 0` es, en `val_confirm`, la partición cold (964 filas) y el valor es **forzado por el profiler**, no medido → `is_cold_start` y `behavioral_deviation` son casi colineales en el meta-modelo | VERIFICADO | Alta |
| A-07 | Los pesos 0,70/0,30 de `s06` **no son los de producción** (0,85/0,15 en `configs/risk_fusion.yaml` y ADR-001 §5); la etiqueta del código reproduce los defaults de la clase | CONTRADICHO | Alta |
| A-08 | 0,30 no es el óptimo de la rejilla ni en `val_select` (0,20) ni en `val_confirm` (0,15); el valor de producción (0,15) da el mejor coste de `val_confirm` ($2.925) | VERIFICADO | Alta |
| A-09 | La detección incremental del informe es unidireccional: `e18` frente a `e01` gana **+1 TP neto** (pierde 6 de 138), no +7 | VERIFICADO | Alta |
| A-10 | La columna «Fraudes perdidos vs baseline» es el FN del propio candidato (`program.py:562`), y la tabla §7 mezcla base `e01` y base `e18` | VERIFICADO | Alta |
| A-11 | Shift OOF↔servicio en `s08`: KS D = 0,7846 en el logit del score, 84,9 % de las filas de servicio fuera del rango del OOF, 64,4 % a más de 3 sd | VERIFICADO | Alta |
| A-12 | La asociación de cold se invierte entre entrenamiento (lift 1,091) y confirmación (lift 0,856) siendo `is_cold_start` la feature de mayor coeficiente | VERIFICADO | Alta |
| A-13 | `s08` es calibrativamente el peor (pendiente 0,339; en el bin de predicho 0,99 la tasa real es 0,632) | VERIFICADO | Alta |
| A-14 | La calibración de `s08` **es corregible sin `val_confirm`**: Platt en `val_select` lleva Brier 0,0429→0,0170 y ECE 0,0544→0,0071 sin alterar el ranking | VERIFICADO | Alta |
| A-15 | `s08` es la única candidata compatible con la política de umbrales vigente (0,4802 frente a 0,50; 5 alertas de diferencia; −$25) | VERIFICADO | Alta |
| A-16 | `s08` comparte el 87,8 % de sus alertas con `e18` (Jaccard 0,878; Kendall τ 0,828); `s06` solo el 69,5 % | VERIFICADO | Alta |
| A-17 | El rango operativo publicado premia a `s06` (0,4623 retrospectivo frente a 0,3934 alcanzable) y penaliza a `e18` (0,4505 frente a 0,5187) | VERIFICADO | Alta |
| A-18 | El segmento cold concentra el 66,5 % del coste de `e18` pero tiene tasa de fraude **inferior** (lift 0,856) | VERIFICADO | Alta |
| A-19 | El laboratorio no implementa degradación ante señal auxiliar ausente (KeyError / LabError), frente al fallback a 0,0 del servicio de producción | VERIFICADO | Alta |
| A-20 | El SHAP de producción explica el modelo base; con `s08` no explica la decisión | VERIFICADO | Alta |
| A-21 | `anomaly_score` se normaliza con el rango del detector que la produce → acoplamiento de escala con el IF, tanto en `s06` (peso 0,30) como en `s08` (coef 0,396 + scaler) | VERIFICADO | Alta |
| A-22 | El detector de anomalías no se persiste en el directorio del estudio de fusión: los artefactos de `s06`/`s08` no son autosuficientes | VERIFICADO | Alta |
| A-23 | El peso de `s06` es tan sensible a su constante (coste $2.925–$3.880 en `val_confirm`) como la diferencia entre las tres candidatas ($220) | VERIFICADO | Alta |
| A-24 | La base de usuarios se agota: 4.348 usuarios nuevos en enero y **1** en mayo (4.999 en total); el indicador de cold start pierde peso con el uso | VERIFICADO | Alta |
| A-25 | No existe ninguna medición de latencia en el repositorio | NO VERIFICABLE | — |
| A-26 | La variabilidad de semilla de entrenamiento no está acotada para ninguna de las tres | NO VERIFICABLE | — |

## Anexo B — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| Test set utilizado | **No.** 0 filas de test leídas. |
| Modelos base reentrenados | **Ninguno.** El único ajuste es una logística de 4 variables sobre el OOF cacheado (sonda de diagnóstico). |
| Umbrales modificados | **Ninguno.** Los umbrales operativos se leen de `metrics.json`; la rejilla de `s06` calcula umbrales derivados en `val_select` sin escribir nada. |
| Recalibración aplicada | **Ninguna.** El ajuste de Platt es diagnóstico de viabilidad y no se aplica ni se adopta. |
| Métricas del informe alteradas | **Ninguna.** Las 9 cifras verificadas de §6.1 y §6.2 se reproducen exactamente. |
| Archivos del repositorio modificados | **Solo este documento.** Scripts en `%TEMP%\opencode\`. |
| Informe auditado | `docs/ml/experimentos-arquitectura-v32.md` **no** ha sido modificado. |
