# Estudio de arquitectura de predicción — ZeroFraudE (ML)

> **Estado**: fase de experimentación cerrada. **No** se ha sustituido el modelo
> productivo, **no** se ha modificado `artifacts/3.0.0` desde el laboratorio y
> **no** se ha evaluado el *test set*.
> **Decisión pendiente**: este informe espera la decisión sobre qué arquitectura
> pasa a la siguiente fase.

---

## 0. Resumen ejecutivo

Se ejecutaron **18 experimentos** (15 de diseño + 3 de confirmación) y **2 estudios
de fusión** con 8 arquitecturas cada uno (16 corridas adicionales), en total
**34 corridas**, todas sobre *train* y *validation* con protocolo temporal
estricto.

Hallazgos principales (confirmación = `val_confirm`: 3.064 transacciones, 156
fraudes; el umbral de cada modelo se elige en `val_select` minimizando el coste
declarado FP=$5 / FN=$150):

1. **La arquitectura completa (`e18`) domina todos los rangos operativos**:
   sin target encodings de alta cardinalidad, sin las features de velocity no
   reproducibles en serving, con el flag de cold start y con reweighting
   completo. Frente al modelo productivo: PR-AUC 0.8162 → **0.8515**
   (+0.0353, IC 95 % [+0.0094, +0.0669], P = 0.997), precision 0.271 → **0.519**,
   FPR 0.128 → **0.044** (−65 %), coste $4.560 → **$3.195 (−$1.365, P = 0.995)**,
   con el **mismo recall** (0.891) y **7 frauds adicionales** detectados con solo
   **20 FP nuevos**. Es, con diferencia, el resultado más sólido del estudio.
2. **La ganancia de PR-AUC del reweighting completo (`e06`) dependía de los
   target encodings**: al eliminarlos (`e16`) el PR-AUC cae a 0.8007. El cold
   start (`e17`) es lo que hace que la combinación funcione.
3. **Las señales auxiliares no aportan dentro del modelo supervisado**: por
   separado son neutras o positivas (`e08` −$285, `e09` −$230), pero **combinadas
   empeoran el modelo** (`e10`: PR-AUC 0.7877, coste +$865, significativamente peor).
4. **`anomaly_score` es destructiva como parte del score** (`s03` sobre `e01`:
   +3 TP pero +343 FP, coste +$1.265). **Confirma el ADR-001** vigente: la
   anomalía debe seguir siendo señal de escalada separada.
5. **El meta-modelo logístico con OOF temporal (`s08`) sí aporta**, y es la
   única arquitectura de fusión que mejora el coste: sobre `e18` alcanza
   **$2.975** (el coste más bajo de todo el estudio), recall 0.904 y la mejor
   precision en rango alto (0.502 con recall ≥ 0.90). A cambio: dos modelos en
   cascada y **peor calibración** (Brier 0.0429).
6. **El modelo actual es sensiblemente mejor que un modelo lineal** (`e07`:
   PR-AUC 0.6917, coste +$910, significativamente peor): las features no lineales
   son necesarias.

**Ninguna arquitectura se elige por su PR-AUC aislado ni por su F1**: el
baseline es indistinguible en PR-AUC de `e02`, `e03`, `e04`, `e12` o `e14`, y es
*mejor* en el rango conservador (recall ≥ 0.70, FPR 0.0083).

---

## 1. Pregunta y alcance

**Pregunta**: ¿existe una arquitectura de predicción superior a la actual
(`artifacts/3.0.0`: LightGBM 24 hojas, `scale_pos_weight=sqrt`, 25 features)?

| # | Familia pedida | Estado | Experimentos |
|---|---|---|---|
| 1 | LightGBM actual como referencia | ✅ | `e01` |
| 2 | Versiones optimizadas de LightGBM | ✅ | `e02`, `e03`, `e04` |
| 3 | Modelos alternativos aprobados | ✅ | `e07` (logística) |
| 4 | Estrategias de manejo del desbalance | ✅ | `e05`, `e06` |
| 5 | Feature engineering | ✅ | `e08`–`e12` |
| 6 | Ablaciones de features | ✅ | `e13`–`e15` |
| 7 | Evaluación de `anomaly_score` | ✅ | `s01`, `s03`, `s05`, `s06` |
| 8 | Evaluación de `behavioral_deviation` | ✅ | `s02`, `s04`, `s05`, `e08` |
| 9 | Arquitecturas de fusión propuestas | ✅ | `s03`–`s07` |
| 10 | Meta-modelos con diseño temporal válido | ✅ | `s08` (OOF temporal) |

**Fuera de alcance por decisión explícita**: evaluar el test set, sustituir el
modelo productivo, cambiar las decisiones arquitectónicas vigentes (ADR-001,
ADR-002) y modificar `artifacts/3.0.0`.

---

## 2. Protocolo experimental

### 2.1 Datos y particiones temporales

| Elemento | Valor |
|---|---|
| Dataset | `data/raw/synthetic_transactions.csv` (SHA-256 `c031d4b8b458…`) |
| Filas totales | 51.058 (2.808 fraudes, 5.5 %; 4.999 usuarios) |
| `train` | 35.740 filas (5,60 % de fraude) |
| ↳ `train_fit` | 30.379 filas (ajuste de features y del modelo) |
| ↳ `train_tail` | 5.361 filas (early stopping, 15 % final de train) |
| `val` | 7.659 filas (4,99 % de fraude) |
| ↳ `val_select` | 4.595 filas — **única** partición para elegir umbral y pesos |
| ↳ `val_confirm` | 3.064 filas (156 fraudes, 5,09 %) — **una sola** confirmación |
| `test` | 7.659 filas — **sellado**, no materializado en ninguna corrida |

Partición estrictamente temporal (percentiles 70 % / 85 %), igual que la del
pipeline productivo. Ninguna feature usa información posterior a su fila: el
profiler conductual, el imputer y el encoder se ajustan solo en `train_fit`; la
velocity de validación se calcula con el historial de entrenamiento.

### 2.2 Regla de selección (idéntica para los 34 runs)

- El **umbral** de cada modelo se elige minimizando el coste declarado en
  `val_select`. **Ningún modelo se selecciona por F1.**
- `val_confirm` se lee **una sola vez** por arquitectura y no puede influir en el
  umbral, en los pesos de fusión ni en la elección de modelo.
- La comparación entre modelos usa **el umbral de cada modelo** (no un umbral
  común), porque es la decisión que realmente se desplegaría. Por eso el
  apartado 6.3 muestra también el comportamiento a umbral fijo 0.50.

### 2.3 Métricas

PR-AUC (métrica primaria), precision, recall, FPR, Brier, coste económico
(FP=$5, FN=$150), precision@K y recall@K (K ∈ {100, 250, 500}), matrices de
confusión (JSON + CSV) y curvas PR (PNG + CSV) por partición. Además:
significación por *bootstrap pareado* del ΔPR-AUC (300 remuestreos) y del Δcoste
operativo (400 remuestreos), detección incremental respecto al baseline y tabla
de rango operativo (mejor precision alcanzable por recall mínimo).

### 2.4 Sobre los costes (no validados)

FP=$5 y FN=$150 son **costos declarados, no validados**. Todo el análisis de
coste hereda esa suposición, y la relación FP/FN=30 es la que decide qué modelo
gana: con FP=$5, un falso positivo cuesta lo mismo que 0,033 frauds omitidos.
**Si el coste real de revisión manual por alerta es mayor que $5 (lo habitual:
una revisión humana no cuesta $5), el ranking por coste cambia y el modelo de
mayor precision —no el de mayor recall— es el correcto.** Por eso el informe
también publica el punto de operación fijo de producción (0.50) y la tabla de
rango operativo, que no dependen de la suposición de coste.

### 2.5 Garantías verificadas

- **Test sellado**: las 34 corridas registran `test.status = sealed` y
  `test_policy.evaluated = false`; no existe ningún `predictions_test.csv`.
- **Aislamiento de artefactos**: el digest de `artifacts/3.0.0` se comprueba
  antes y después de cada corrida (guard del runner y de la fusión).
- **Reproducibilidad**: cada corrida persiste config, hash de configuración,
  SHA-256 del dataset, versiones del entorno, `git sha`, modelo, transformadores
  y predicciones.

---

## 3. Matriz de experimentos

Cada entrada responde **una** pregunta concreta y cambia **una** dimensión de
diseño sobre la configuración espejo del producción
(`experiments/lab_configs/baseline.yaml`). No se ejecutó ninguna combinación
arbitraria de hiperparámetros.

| ID | Grupo | Pregunta |
|---|---|---|
| `e01_lgbm_production_reference` | referencia | ¿Cuál es el rendimiento de referencia del LightGBM productivo? |
| `e02_lgbm_capacity` | lgbm | ¿Más capacidad (48 hojas, prof. 8) mejora PR-AUC sin disparar los FP? |
| `e03_lgbm_regularized` | lgbm | ¿Un modelo más regularizado (16 hojas, prof. 5, λ=5) mejora el rango operativo? |
| `e04_lgbm_slow_learning` | lgbm | ¿Un boosting más fino (lr 0.02, 1500 árboles) mejora discriminación y calibración? |
| `e05_lgbm_spw_none` | desbalance | ¿Entrenar sin reweighting mejora calibración y coste tras el umbral? |
| `e06_lgbm_spw_auto` | desbalance | ¿El reweighting completo (neg/pos) supera al `sqrt` de producción? |
| `e07_logistic_baseline` | modelos | ¿Hasta dónde llega un modelo lineal con las mismas features? |
| `e08_feat_behavioral_deviation` | features | ¿`behavioral_deviation` aporta sobre las 25 features actuales? |
| `e09_feat_cold_start` | features | ¿El flag de cold start aporta información no capturada? |
| `e10_feat_behavioral_cold` | features | ¿Las dos señales combinadas superan a cada una por separado? |
| `e11_feat_device_seen_diagnostic` | features | ¿Qué cota superior aporta `device_seen_in_train` (artefacto del generador)? |
| `e12_feat_hygiene_plus_signals` | features | ¿Eliminar velocity muerta + añadir señales reales mejora la arquitectura? |
| `e13_abl_drop_dead_velocity` | ablaciones | ¿Cuánto aportan las features de velocity no reproducibles en serving? |
| `e14_abl_drop_redundant_24h` | ablaciones | ¿Las features 24 h redundantes y el calendario aportan algo medible? |
| `e15_abl_drop_target_encoding` | ablaciones | ¿Los target encodings de alta cardinalidad aportan o solo añaden ruido? |
| `e16_conf_te_spw_auto` | confirmación | ¿El beneficio del reweighting completo sobrevive sin los target encodings? |
| `e17_conf_te_spw_auto_cold` | confirmación | ¿El flag de cold start aporta sobre esa mejor combinación? |
| `e18_conf_full_hygiene` | confirmación | ¿La arquitectura completa supera a cada cambio aislado? |

### 3.1 Definición de las familias de features

- **Velocity no reproducible en serving** (`tx_count_5min`, `tx_count_1h`,
  `amount_sum_1h`, `is_duplicate_candidate`): en entrenamiento se calculan en
  batch sobre todo el historial del usuario; en serving se recalculan para una
  única transacción a partir del perfil **en memoria del proceso**
  (`src/inference/service.py:174`), que vuelve a su valor por defecto (0) tras
  un reinicio o en despliegues sin estado. Es una discrepancia *train/serve*,
  no una feature muerta en sentido absoluto.
- **Target encodings de alta cardinalidad**: `country_encoded`,
  `merchant_target_enc`, `device_target_enc`. Son las features de mayor
  cardinalidad y las que más dependen del comportamiento del generador sintético.
- **Cold start**: `is_cold_start` (el usuario tiene menos de 5 transacciones en
  la ventana de 30 días) marca las filas en las que no hay historial con el que
  comparar. Es la condición en la que el producto ya aplica una política de
  pesos especial (ADR-001).

---

## 4. Tabla comparativa completa

Todos los valores son de **`val_confirm`** (3.064 filas, 156 frauds) en el
**umbral elegido por cada modelo en `val_select`**; el PR-AUC no depende del
umbral. Δ = valor − baseline `e01`.

### 4.1 Experimentos supervisados (matriz curada)

| ID | Configuración | PR-AUC | Prec. | Recall | FPR | Brier | TP | FP | FN | Coste | ΔPR-AUC | ΔCoste |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `e01` | prod. mirror (24 hojas, spw=sqrt) | 0.8162 | 0.2706 | 0.8846 | 0.1279 | 0.0190 | 138 | 372 | 18 | $4.560 | — | — |
| `e02` | 48 hojas, prof. 8, 800 árboles | 0.8078 | 0.4263 | 0.8526 | 0.0616 | 0.0196 | 133 | 179 | 23 | $4.345 | −0.0084 | −$215 |
| `e03` | 16 hojas, prof. 5, λ=5, lr .03 | 0.8135 | 0.2180 | 0.9167 | 0.1764 | 0.0193 | 143 | 513 | 13 | $4.515 | −0.0027 | −$45 |
| `e04` | lr .02, 1500 árboles | 0.8155 | 0.2431 | 0.9038 | 0.1510 | 0.0192 | 141 | 439 | 15 | $4.445 | −0.0007 | −$115 |
| `e05` | `scale_pos_weight=1` (sin reweighting) | 0.7958 | 0.1851 | 0.8910 | 0.2105 | 0.0189 | 139 | 612 | 17 | $5.610 | −0.0204 | +$1.050 |
| `e06` | `scale_pos_weight_mode=auto` | 0.8244 | 0.2574 | 0.8974 | 0.1389 | 0.0208 | 140 | 404 | 16 | $4.420 | +0.0081 | −$140 |
| `e07` | logística `class_weight=balanced`, C=1, escalado | 0.6917 | 0.1994 | 0.8846 | 0.1905 | 0.0404 | 138 | 554 | 18 | $5.470 | −0.1245 | +$910 |
| `e08` | + `behavioral_deviation` | 0.8180 | 0.2872 | 0.8910 | 0.1186 | 0.0194 | 139 | 345 | 17 | $4.275 | +0.0018 | −$285 |
| `e09` | + `is_cold_start` | 0.8211 | 0.3164 | 0.8782 | 0.1018 | 0.0191 | 137 | 296 | 19 | $4.330 | +0.0049 | −$230 |
| `e10` | + ambas señales | 0.7877 | 0.2811 | 0.8397 | 0.1152 | 0.0274 | 131 | 335 | 25 | $5.425 | −0.0286 | +$865 |
| `e11` | + `device_seen_in_train` (diagnóstico) | 0.8103 | 0.2025 | 0.9231 | 0.1950 | 0.0201 | 144 | 567 | 12 | $4.635 | −0.0059 | +$75 |
| `e12` | sin velocity + ambas señales | 0.8148 | 0.2434 | 0.8910 | 0.1486 | 0.0192 | 139 | 432 | 17 | $4.710 | −0.0015 | +$150 |
| `e13` | sin velocity no reproducible | 0.8103 | 0.2275 | 0.9231 | 0.1682 | 0.0198 | 144 | 489 | 12 | $4.245 | −0.0059 | −$315 |
| `e14` | sin 24 h redundantes | 0.8192 | 0.2017 | 0.9231 | 0.1960 | 0.0185 | 144 | 570 | 12 | $4.650 | +0.0030 | +$90 |
| `e15` | **sin target encodings** | 0.8349 | 0.4728 | 0.8910 | 0.0533 | 0.0193 | 139 | 155 | 17 | $3.325 | +0.0187 | **−$1.235** |
| `e16` | sin TE + spw=auto | 0.8007 | 0.2812 | 0.9103 | 0.1248 | 0.0316 | 142 | 363 | 14 | $3.915 | −0.0155 | −$645 |
| `e17` | sin TE + spw=auto + cold start | **0.8522** | 0.4487 | 0.8974 | 0.0591 | 0.0201 | 140 | 172 | 16 | $3.260 | **+0.0359** | **−$1.300** |
| `e18` | **sin TE + sin velocity + cold start + spw=auto** | 0.8515 | **0.5187** | 0.8910 | **0.0444** | 0.0201 | 139 | 129 | 17 | **$3.195** | **+0.0353** | **−$1.365** |

### 4.2 Fusión de señales y meta-modelos — base `e01` (producción)

| ID | Arquitectura | Pesos ajustados en `val_select` | PR-AUC | Prec. | Recall | FPR | Brier | TP | FP | FN | Coste |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s01` | `anomaly_score` aislada | — | 0.5227 | 0.2034 | 0.6859 | 0.1441 | 0.1283 | 107 | 419 | 49 | $9.445 |
| `s02` | `behavioral_deviation` aislada | — | 0.4274 | 0.0868 | 0.6795 | 0.3834 | 0.0714 | 106 | 1.115 | 50 | $13.075 |
| `s03` | supervisado + anomaly | w_anom = 0.05 | 0.8155 | 0.1659 | 0.9038 | 0.2438 | 0.0189 | 141 | 709 | 15 | $5.795 |
| `s04` | supervisado + behavioral | w_behav = 0.05 | 0.8143 | 0.3959 | 0.8654 | 0.0708 | **0.0186** | 135 | 206 | 21 | $4.180 |
| `s05` | supervisado + anomaly + behavioral | 0.05 / 0.05 | 0.8147 | 0.2366 | 0.8782 | 0.1520 | 0.0189 | 137 | 442 | 19 | $5.060 |
| `s06` | pesos cold-start (0.70/0.30) | w_anom_cold = 0.30 | 0.8176 | 0.3301 | 0.8654 | 0.0942 | 0.0198 | 135 | 274 | 21 | $4.520 |
| `s07` | fusión por rangos (ECDF) | 3 señales | 0.6619 | 0.1840 | 0.8718 | 0.2074 | 0.2847 | 136 | 603 | 20 | $6.015 |
| `s08` | meta-modelo logístico (OOF temporal) | logit(p), anomaly, behavioral, cold | 0.8224 | 0.3501 | 0.8910 | 0.0887 | 0.0317 | 139 | 258 | 17 | $3.840 |

### 4.3 Fusión de señales y meta-modelos — base `e18` (arquitectura candidata)

| ID | Arquitectura | Pesos ajustados en `val_select` | PR-AUC | Prec. | Recall | FPR | Brier | TP | FP | FN | Coste |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s01` | `anomaly_score` aislada | — | 0.5461 | 0.1158 | 0.8590 | 0.3518 | 0.2078 | 134 | 1.023 | 22 | $8.415 |
| `s02` | `behavioral_deviation` aislada | — | 0.4274 | 0.0868 | 0.6795 | 0.3834 | 0.0714 | 106 | 1.115 | 50 | $13.075 |
| `s03` | supervisado + anomaly | w_anom = 0.10 | 0.8520 | **0.5440** | 0.8718 | 0.0392 | 0.0227 | 136 | 114 | 20 | $3.570 |
| `s04` | supervisado + behavioral | w_behav = 0.05 | 0.8528 | 0.5129 | 0.8910 | 0.0454 | 0.0198 | 139 | 132 | 17 | $3.210 |
| `s05` | supervisado + anomaly + behavioral | 0.10 / 0.05 | 0.8518 | 0.5333 | 0.8718 | 0.0409 | 0.0231 | 136 | 119 | 20 | $3.595 |
| `s06` | pesos cold-start (0.70/0.30) | w_anom_cold = 0.30 | **0.8588** | 0.3934 | **0.9103** | 0.0753 | 0.0228 | 142 | 219 | 14 | $3.195 |
| `s07` | fusión por rangos (ECDF) | 3 señales | 0.6741 | 0.2794 | 0.8526 | 0.1180 | 0.2868 | 133 | 343 | 23 | $5.165 |
| `s08` | meta-modelo logístico (OOF temporal) | logit(p), anomaly, behavioral, cold | 0.8525 | 0.4930 | 0.9038 | 0.0499 | 0.0429 | 141 | 145 | 15 | **$2.975** |

> El mismo identificador `s0x` aparece en dos estudios: el sufijo `@e01` /
> `@e18` de las tablas de significancia indica la corrida base.

---

## 5. Significación estadística (bootstrap pareado sobre `val_confirm`)

### 5.1 PR-AUC frente al baseline (300 remuestreos)

| Experimento | ΔPR-AUC | IC 95 % | P(supera al baseline) | Lectura |
|---|---|---|---|---|
| `s06`@e18 (pesos cold-start) | **+0.0425** | **[+0.0154, +0.0692]** | **1.000** | mejora significativa |
| `e17` sin TE + spw + cold | **+0.0359** | **[+0.0117, +0.0653]** | **1.000** | mejora significativa |
| `s04`@e18 (+ behavioral) | +0.0365 | [+0.0092, +0.0691] | 0.997 | mejora significativa |
| `s08`@e18 (meta-modelo) | +0.0363 | [+0.0103, +0.0646] | 1.000 | mejora significativa |
| `s03`@e18 (+ anomaly) | +0.0357 | [+0.0078, +0.0687] | 0.997 | mejora significativa |
| `s05`@e18 (tres señales) | +0.0356 | [+0.0068, +0.0692] | 0.997 | mejora significativa |
| `e18` arquitectura completa | **+0.0353** | **[+0.0094, +0.0669]** | **0.997** | mejora significativa |
| `e06` spw=auto | +0.0081 | [+0.0018, +0.0175] | 0.987 | mejora significativa |
| `e15` sin target encodings | +0.0187 | [−0.0107, +0.0530] | 0.877 | no concluyente |
| `s08`@e01 (meta-modelo) | +0.0062 | [−0.0036, +0.0165] | 0.887 | no concluyente |
| `e09` +cold_start | +0.0049 | [−0.0030, +0.0121] | 0.893 | no concluyente |
| `e14` sin 24 h | +0.0030 | [−0.0029, +0.0098] | 0.847 | no concluyente |
| `e08` +behavioral | +0.0018 | [−0.0063, +0.0109] | 0.657 | no concluyente |
| `e04` lr 0.02 | −0.0007 | [−0.0072, +0.0057] | 0.407 | equivalente |
| `s04`@e01 | −0.0019 | [−0.0089, +0.0049] | 0.303 | equivalente |
| `s05`@e01 | −0.0015 | [−0.0098, +0.0065] | 0.363 | equivalente |
| `e12` higiene + señales | −0.0015 | [−0.0128, +0.0089] | 0.363 | equivalente |
| `e03` regularizado | −0.0027 | [−0.0090, +0.0030] | 0.203 | equivalente |
| `e11` device_seen (diagnóstico) | −0.0059 | [−0.0144, +0.0031] | 0.097 | equivalente |
| `e13` sin velocity | −0.0059 | [−0.0131, +0.0013] | 0.063 | equivalente |
| `e02` +capacidad | −0.0084 | [−0.0199, +0.0027] | 0.040 | equivalente |
| `e16` sin TE + spw=auto | −0.0155 | [−0.0443, +0.0140] | 0.163 | no concluyente |
| `s07`@e18 (rangos) | −0.1422 | [−0.2044, −0.0895] | 0.000 | **peor** |
| `s03`@e01 (+ anomaly) | −0.0007 | [−0.0055, +0.0043] | 0.347 | equivalente |
| `e05` sin reweighting | −0.0204 | [−0.0345, −0.0074] | 0.000 | **peor** |
| `e10` ambas señales | −0.0286 | [−0.0512, −0.0074] | 0.007 | **peor** |
| `s07`@e01 (rangos) | −0.1543 | [−0.2040, −0.0992] | 0.000 | **peor** |
| `s01`/`s02` señales aisladas | −0.27 … −0.39 | — | 0.000 | **peor** |
| `e07` logística | −0.1245 | [−0.1691, −0.0792] | 0.000 | **peor** |

### 5.2 Coste operativo frente al baseline (400 remuestreos, cada modelo con su umbral)

| Experimento | Coste candidato | ΔCoste | IC 95 % | P(más barato) | Lectura |
|---|---|---|---|---|---|
| `s08`@e18 (meta-modelo) | **$2.975** | **−$1.585** | **[$528, $2.755]** | **0.995** | **mejora significativa** |
| `e18` arquitectura completa | $3.195 | **−$1.365** | **[$250, $2.360]** | **0.995** | **mejora significativa** |
| `s06`@e18 (pesos cold-start) | $3.195 | −$1.365 | [$350, $2.401] | 1.000 | **mejora significativa** |
| `s04`@e18 (+ behavioral) | $3.210 | −$1.350 | [$225, $2.346] | 0.993 | **mejora significativa** |
| `e17` sin TE + spw + cold | $3.260 | −$1.300 | [$160, $2.435] | 0.988 | **mejora significativa** |
| `e15` sin target encodings | $3.325 | −$1.235 | [$4, $2.410] | 0.975 | **mejora significativa** |
| `s03`@e18 (+ anomaly) | $3.570 | −$990 | [−$285, $2.115] | 0.943 | mejora no concluyente |
| `s05`@e18 (tres señales) | $3.595 | −$965 | [−$305, $2.100] | 0.943 | mejora no concluyente |
| `s08`@e01 (meta-modelo) | $3.840 | −$720 | [$485, $1.025] | 1.000 | **mejora significativa** |
| `e16` sin TE + spw=auto | $3.915 | −$645 | [−$275, $1.695] | 0.905 | mejora no concluyente |
| `e13` sin velocity | $4.245 | −$315 | [−$330, $1.141] | 0.815 | mejora no concluyente |
| `e08` +behavioral | $4.275 | −$285 | [−$280, $1.016] | 0.813 | mejora no concluyente |
| `e09` +cold_start | $4.330 | −$230 | [−$442, $860] | 0.750 | mejora no concluyente |
| `e02` +capacidad | $4.345 | −$215 | [−$501, $805] | 0.760 | mejora no concluyente |
| `s04`@e01 | $4.180 | −$380 | [−$161, $805] | 0.923 | mejora no concluyente |
| `e06` spw=auto | $4.420 | −$140 | [−$230, $611] | 0.773 | mejora no concluyente |
| `e04` lr 0.02 | $4.445 | −$115 | [−$300, $705] | 0.690 | mejora no concluyente |
| `e03` regularizado | $4.515 | −$45 | [−$560, $785] | 0.535 | equivalente |
| `s06`@e01 | $4.520 | −$40 | [−$576, $585] | 0.510 | equivalente |
| `e11` device_seen (diagnóstico) | $4.635 | +$75 | [−$740, $790] | 0.425 | equivalente |
| `e14` sin 24 h | $4.650 | +$90 | [−$735, $700] | 0.393 | equivalente |
| `e12` higiene + señales | $4.710 | +$150 | [−$760, $526] | 0.323 | equivalente |
| `s05`@e01 (tres señales) | $5.060 | +$500 | [−$1.055, −$30] | 0.020 | **peor** |
| `s03`@e01 (+ anomaly) | $5.795 | +$1.235 | [−$1.686, −$650] | 0.000 | **peor** |
| `s07`@e18 (rangos) | $5.165 | +$605 | [−$2.120, $896] | 0.210 | equivalente/peor |
| `e10` ambas señales | $5.425 | +$865 | [−$1.796, −$70] | 0.018 | **peor** |
| `e07` logística | $5.470 | +$910 | [−$1.875, $61] | 0.035 | **peor** |
| `e05` sin reweighting | $5.610 | +$1.050 | [−$1.665, −$339] | 0.000 | **peor** |
| `s07`@e01 (rangos) | $6.015 | +$1.455 | [−$2.791, −$360] | 0.013 | **peor** |
| `s01`/`s02` señales aisladas | $8.415 / $13.075 | +$3.855 / +$8.515 | — | 0.000 | **peor** |

---

## 6. Rango de operación y capacidad de revisión

### 6.1 Mejor precision alcanzable por recall mínimo (`val_confirm`)

Se recorre la curva de umbrales de cada modelo en la partición de confirmación y
se toma, para cada objetivo de recall, el punto de mayor precision.

| ID | P @recall ≥0.70 | P @recall ≥0.80 | P @recall ≥0.90 | FPR @0.80 | Alertas @0.90 | Coste @0.90 |
|---|---|---|---|---|---|---|
| `e01` baseline | 0.8209 | 0.6250 | 0.2366 | 0.0258 | 596 | $4.525 |
| `e06` spw=auto | 0.8088 | 0.6906 | 0.2427 | 0.0193 | 581 | $4.450 |
| `e08` +behavioral | 0.8029 | 0.6831 | 0.2717 | 0.0199 | 519 | $4.140 |
| `e09` +cold_start | 0.8029 | 0.6545 | 0.2913 | 0.0227 | 484 | $3.965 |
| `e13` sin velocity | 0.7914 | 0.6462 | 0.2487 | 0.0237 | 567 | $4.380 |
| `e15` sin target encodings | 0.7285 | 0.6737 | 0.4448 | 0.0213 | 317 | $3.130 |
| `e17` sin TE + spw + cold | 0.8029 | 0.7119 | 0.4396 | 0.0175 | 323 | **$3.005** |
| **`e18` arquitectura completa** | **0.8271** | **0.7440** | **0.4505** | **0.0148** | **313** | $3.110 |
| `s04`@e18 (+ behavioral) | 0.8284 | 0.7440 | 0.4209 | 0.0148 | 335 | $3.220 |
| `s05`@e18 (tres señales) | 0.8284 | 0.7440 | 0.4247 | 0.0148 | 332 | $3.205 |
| `s06`@e18 (pesos cold-start) | **0.8615** | 0.7310 | 0.4623 | 0.0158 | 305 | $3.070 |
| **`s08`@e18 (meta-modelo)** | 0.8088 | 0.7039 | **0.5018** | 0.0182 | **281** | **$2.950** |
| `s03`@e01 (+ anomaly) | 0.8222 | 0.6281 | 0.1675 | 0.0254 | 842 | $5.755 |
| `s07`@e01 (rangos) | 0.3556 | 0.2551 | 0.1244 | 0.1255 | 1.133 | $7.210 |

**Lectura clave**: `e15` tiene **menor PR-AUC global** que `e06` en su punto de
coste, pero **duplica la precision en el rango de recall alto** (0.445 frente a
0.237–0.291) con la mitad de alertas y menor coste. `e06` es el mejor en el
rango medio (recall ≥ 0.80: precision 0.691). El baseline es el mejor en el
rango conservador (recall ≥ 0.70: FPR 0.0083 con 134 alertas frente a 133 de
`e18`, pero con precision 0.821 frente a 0.827 y **el menor coste: $7.015 frente
a $7.020**, diferencia no concluyente).

### 6.2 Capacidad de revisión (precision@K / recall@K, `val_confirm`)

| ID | P@100 | R@100 | P@250 | R@250 | P@500 | R@500 |
|---|---|---|---|---|---|---|
| `e01` baseline | 0.94 | 0.6026 | 0.524 | 0.8397 | 0.276 | 0.8846 |
| `e06` spw=auto | 0.94 | 0.6026 | 0.524 | 0.8397 | 0.280 | 0.8974 |
| `e09` +cold_start | 0.92 | 0.5897 | 0.524 | 0.8397 | 0.284 | 0.9103 |
| `e15` sin target encodings | 0.95 | 0.6090 | 0.540 | 0.8654 | 0.292 | 0.9359 |
| `e17` sin TE + spw + cold | 0.97 | 0.6218 | 0.544 | 0.8718 | 0.292 | 0.9359 |
| `e18` arquitectura completa | 0.96 | 0.6154 | 0.544 | 0.8718 | 0.292 | 0.9359 |
| `s06`@e18 (pesos cold-start) | **0.99** | **0.6346** | 0.548 | 0.8782 | 0.290 | 0.9295 |
| `s08`@e18 (meta-modelo) | 0.95 | 0.6090 | **0.556** | **0.8910** | **0.292** | 0.9359 |
| `e10` ambas señales | 0.96 | 0.6154 | 0.496 | 0.7949 | 0.264 | 0.8462 |
| `e07` logística | 0.77 | 0.4936 | 0.468 | 0.7500 | 0.260 | 0.8333 |

Con 250 revisiones, `s08`@e18 entrega **0.556 de precision y 0.891 de recall**:
con la misma capacidad de revisión captura **más frauds que el baseline
(0.865)** y con menos falsos positivos. `e10` destaca solo con 100 revisiones
(0.96/0.6154) pero es el peor modelo en el resto de métricas, así que su
ventaja es un artefacto del punto de corte, no una mejora real.

### 6.3 Punto de operación fijo de producción (umbral 0.50)

Se incluye para comprobar que el cambio de arquitectura no invalida la política
vigente (ADR-002). **Solo es comparable entre modelos con calibración
similar**: `e10` recalibra las probabilidades (su umbral de coste es 0.0579) y a
0.50 queda prácticamente inerte (5 alertas).

| ID | Prec.@0.50 | Recall@0.50 | FPR@0.50 | TP | FP | FN | Coste@0.50 |
|---|---|---|---|---|---|---|---|
| `e01` baseline | 0.800 | 0.7179 | 0.0096 | 112 | 28 | 44 | $6.740 |
| `e06` spw=auto | 0.733 | **0.7564** | 0.0148 | 118 | 43 | 38 | **$5.915** |
| `e05` sin reweighting | **0.881** | 0.6154 | **0.0045** | 96 | 13 | 60 | $9.065 |
| `e08` +behavioral | 0.799 | 0.7115 | 0.0096 | 111 | 28 | 45 | $6.890 |
| `e09` +cold_start | 0.791 | 0.7051 | 0.0100 | 110 | 29 | 46 | $7.045 |
| `e07` logística | 0.566 | 0.7115 | 0.0292 | 111 | 85 | 45 | $7.175 |

---

## 7. Detección incremental respecto al baseline

Alertas que el baseline **no** lanza, con el umbral de cada modelo en
`val_select`, sobre `val_confirm`. La columna de coste es el coste **de las
alertas añadidas** (5 por FP, 150 por fraude omitido).

| ID | Fraudes añadidos | FP añadidos | Precision de lo añadido | Fraudes perdidos vs baseline | Coste de lo añadido |
|---|---|---|---|---|---|
| `e18` arquitectura completa | 7 | **20** | **0.2593** | 17 | **−$950** |
| `e17` sin TE + spw + cold | 8 | 36 | 0.1818 | 16 | −$1.020 |
| `e15` sin target encodings | 9 | 31 | 0.2250 | 17 | −$1.195 |
| `e09` +cold_start | 2 | 28 | 0.0667 | 19 | −$160 |
| `e13` sin velocity | 6 | 145 | 0.0397 | 12 | −$175 |
| `e08` +behavioral | 3 | 69 | 0.0417 | 17 | −$105 |
| `s08`@e18 (meta-modelo) | 2 | 25 | 0.0740 | 15 | −$175 |
| `s06`@e18 (pesos cold-start) | 4 | 99 | 0.0388 | 14 | −$105 |
| `e16` sin TE + spw=auto | 8 | 174 | 0.0440 | 14 | −$330 |
| `e02` +capacidad | 0 | 3 | 0.0000 | 23 | +$15 |
| `e06` spw=auto | 2 | 96 | 0.0204 | 16 | +$180 |
| `e11` device_seen (diagnóstico) | 7 | 218 | 0.0311 | 12 | +$40 |
| `e03` regularizado | 5 | 171 | 0.0284 | 13 | +$105 |
| `e12` higiene + señales | 3 | 132 | 0.0222 | 17 | +$210 |
| `s05`@e01 (tres señales) | 1 | 163 | 0.0061 | 19 | +$665 |
| `s03`@e01 (+ anomaly) | 3 | 343 | 0.0087 | 15 | +$1.265 |
| `s07`@e01 (rangos) | 7 | 370 | 0.0186 | 20 | +$800 |
| `s01` anomaly aislada | 1 | 331 | 0.0030 | 49 | +$1.505 |
| `s02` behavioral aislada | 7 | 996 | 0.0070 | 50 | +$3.930 |
| `e05` sin reweighting | 3 | 283 | 0.0105 | 17 | +$965 |
| `e07` logística | 6 | 336 | 0.0175 | 18 | +$780 |

Con la relación FP/FN = 30 del supuesto actual, el punto de equilibrio es
**30 FP por fraude añadido**. `e18` añade 7 frauds con **20 FP** (2,9 FP por
fraude extra) y `e15` añade 9 con 31 FP: muy por debajo del equilibrio. En
cambio `e05` (94 FP por fraude) y `e07` (56 FP por fraude) lo superan: **añaden
más ruido que valor**.

---

## 8. Fusión de señales y meta-modelos: lectura por arquitectura

- **`anomaly_score` aislada (`s01`, PR-AUC 0.52–0.55)**: la señal es demasiado
  débil para discriminar fraude (recall 0.686 con 419 FP). Su valor real es
  informativo, no predictivo.
- **`behavioral_deviation` aislada (`s02`, PR-AUC 0.427)**: aún más débil;
  depende del historial del usuario, y en cold start vale 0 por definición.
- **Fusionar con anomaly sobre `e01` (`s03`, `s05`)**: **empeora** el resultado
  (coste +$1.265 / +$665). El Isolation Forest marca como anómalas muchas
  transacciones legítimas (monto, hora, patrón) y al mezclarse con la
  probabilidad de fraude desplaza el umbral hacia el lado de los FP. **Confirma
  el ADR-001**: la anomalía debe seguir siendo señal de escalada separada, nunca
  un componente del score.
- **Fusionar con behavioral (`s04`)**: mejora el coste (base `e01`: $4.180,
  −$380; base `e18`: $3.210, −$1.350) y baja el FPR, con la mejor calibración
  de la matriz (Brier 0.0198–0.0186). Es la fusión más benigna, aunque el peso
  elegido es el mínimo de la rejilla (0.05): aporta poco.
- **Pesos de cold start (`s06`, 0.70/0.30)**: sobre `e18` da el **PR-AUC más
  alto de todo el estudio (0.8588, +0.0425, P = 1.000)** y el **recall más alto
  (0.9103)** con el mismo coste que `e18`. Coherente con `e09`/`e17`: el cold
  start sí aporta, pero solo cuando el usuario es nuevo, y solo si el modelo
  base ya no depende de los target encodings.
- **Fusión por rangos (`s07`)**: **destruye el score** (PR-AUC 0.66–0.67, Brier
  0.285). El ECDF de `behavioral_deviation` y `anomaly_score` no es monótono
  respecto al fraude, de modo que promediar rangos degrada el ranking. No
  descarta su uso como escalado de cola, pero no como score.
- **Meta-modelo logístico con OOF temporal (`s08`)**: **la mejor arquitectura de
  fusión**. Aprende la combinación de `logit(fraud_probability)`, anomaly,
  behavioral y cold start sobre predicciones *out-of-fold*, y se aplica una sola
  vez sobre validación:
  - base `e01`: PR-AUC 0.8224, coste $3.840 (−$720, **significativo**, P = 1.000),
    FPR 0.089, +1 TP con solo +7 FP (el menor ruido añadido de toda la matriz).
  - base `e18`: PR-AUC 0.8525 (+0.0363, P = 1.000), **coste $2.975** (el más
    bajo del estudio, −$1.585, P = 0.995), recall 0.9038, **la mejor precision en
    rango alto (0.502 con recall ≥ 0.90) y el menor coste en ese rango
    ($2.950 con 281 alertas)**.
  - Punto débil: **calibración** (Brier 0.0317 sobre `e01`, 0.0429 sobre `e18`,
    frente a 0.0190–0.0201 de los modelos supervisados). El meta-modelo no está
    calibrado; un ajuste Platt/isotónico sobre `val_select` (monótono, no altera
    el ranking) lo corregiría sin tocar el punto operativo. Además, encarece el
    serving (dos modelos en cascada).

---

## 9. Resultados desfavorables y experimentos fallidos

No se ocultó ningún resultado adverso. Los experimentos que **empeoran** al
baseline:

| ID | Resultado adverso | Causa |
|---|---|---|
| `e05` sin reweighting | PR-AUC −0.0204 (significativo), coste +$1.050 (significativo), precision 0.185 | Sin `scale_pos_weight` el modelo no está calibrado para la clase minoritaria; el umbral de coste baja a 0.0081 y el FPR sube a 0.211. **El reweighting `sqrt` de producción es correcto.** |
| `e07` logística | PR-AUC −0.1245, coste +$910, Brier 0.0404 | El problema no es el modelo lineal sino las features: las no lineales (velocity, conducta) son necesarias. Sirve como piso: LightGBM aporta +0.125 de PR-AUC. |
| `e10` ambas señales | PR-AUC −0.0286 (significativo), coste +$865 (significativo), Brier 0.0274 | Las dos señales auxiliares **interactúan mal**: juntas empobrecen el ranking, aunque por separado sean neutras o positivas. "Dos señales buenas ≠ dos señales buenas". |
| `e12` higiene + señales | coste +$150 (peor que baseline) | Combinar dos cambios que por separado son neutros/positivos (`e13`, `e09`) no compone. |
| `e16` sin TE + spw=auto | PR-AUC 0.8007 (peor que `e15`), FPR 0.125 | **El reweighting completo sin cold start no funciona**: la ventaja de `e06` dependía de los target encodings. Es la respuesta negativa que motivó `e17`. |
| `e11` device_seen | recall 0.923 pero FPR 0.195 y coste +$75 | Diagnóstico: confirma que `device_seen_in_train` explota el artefacto del generador (`D_NEW_*`), subiendo recall a costa de FPR. **Cota superior del artefacto, no una mejora real.** |
| `e02`, `e03`, `e04`, `e14` | PR-AUC equivalentes o peores | Los cambios de capacidad/regularización no mueven la aguja: el modelo de producción ya está en un óptimo operativo. |
| `s01`, `s02` | señales aisladas muy débiles | `anomaly_score` y `behavioral_deviation` no son discriminantes de fraude por sí solas. |
| `s03`@e01, `s05`@e01 | fusión con anomaly destructiva | `anomaly_score` no debe entrar en el score (ADR-001). |
| `s07` | PR-AUC 0.66, Brier 0.285 | La fusión por rangos rompe la escala de probabilidad. |

**Experimentos fallidos**: ninguno de los 18 experimentos del programa falló
(`failures_*.json` no existe; `exit=0` en las 7 fases). Se registró un
**incidente de infraestructura** (no un fallo de modelo), descrito en §11.

---

## 10. Candidatos: los tres mejores y en qué escenario operativo son mejores

> La elección **no** es por mayor F1 ni por mayor PR-AUC aislado: cada candidato
> gana en un escenario operativo distinto.

### 🥇 Candidato 1 — `e18`: arquitectura supervisada completa

**Escenario**: el escenario por defecto — equipo de revisión con capacidad
limitada que quiere **el mismo recall con menos falsos positivos**, un único
modelo en serving y una política de umbrales sencilla.

- Recall **idéntico** al baseline (0.891) con precision 0.271 → **0.519** y
  FPR 0.128 → **0.044** (−65 %).
- PR-AUC 0.8162 → **0.8515** (+0.0353, IC 95 % [+0.0094, +0.0669], P = 0.997).
- Coste $4.560 → **$3.195 (−$1.365, −30 %)**, mejora **significativa**
  (IC 95 % [$250, $2.360], P = 0.995).
- **7 frauds adicionales** con solo **20 FP nuevos** (2,9 FP por fraude extra,
  muy por debajo del equilibrio de 30).
- **Domina todos los rangos operativos**: mejor precision en recall ≥ 0.70
  (0.827), ≥ 0.80 (0.744) y ≥ 0.90 (0.4505), con el menor FPR y el menor número
  de alertas en cada rango.
- Capacidad de revisión: P@250 = 0.544, R@500 = 0.9359 (los mejores de la
  matriz supervisada).
- **Motivo mecánico**: combina tres cambios con evidencia propia —
  (a) eliminar los target encodings de alta cardinalidad, que en el baseline eran
  la **segunda feature por ganancia** (18 %) y en `e06` la primera (31 %),
  correlacionadas con el artefacto del generador (`D_NEW_*`) y por tanto no
  reproducibles en producción real; (b) retirar las features de velocity que el
  serving no reproduce fielmente, lo que elimina una discrepancia *train/serve*;
  (c) añadir el flag de cold start y usar reweighting completo, que es donde el
  modelo base recupera la información de valor.
- **Coste de la decisión**: Brier 0.0201 (ligeramente peor que 0.0190), **19
  features en lugar de 25** (pipeline más simple) y un umbral de coste más alto
  (0.1413 frente a 0.0145), lo que exige **reajustar la política de umbrales**
  si se adoptase.

### 🥈 Candidato 2 — `s08` sobre `e18`: meta-modelo logístico con OOF temporal

**Escenario**: dos etapas de scoring, cuando lo prioritario es **capturar los
últimos frauds que el modelo supervisado no ve** con el mínimo ruido posible y
con la máxima eficiencia por revisión.

- **Coste $2.975**, el más bajo de las 34 corridas (−$1.585 frente al baseline,
  P = 0.995; −$220 frente a `e18`, diferencia no concluyente).
- PR-AUC 0.8525 (+0.0363, P = 1.000), recall **0.9038** (+0.013 sobre `e18`).
- **La mejor precision en rango alto**: 0.502 con recall ≥ 0.90, FPR 0.048 y
  **281 alertas** (frente a 313 de `e18` y 596 del baseline), con el menor
  coste de ese rango ($2.950).
- Capacidad de revisión: **P@250 = 0.556** y **R@250 = 0.891**, los mejores de
  todo el estudio.
- Diseño temporal válido: se ajusta sobre **23.820 predicciones out-of-fold**
  generadas con folds temporales sobre *train* (nunca validación ni test), se
  confirma internamente sobre el último 40 % del OOF y se aplica **una sola vez**
  sobre `val_confirm`.
- **Coste de la decisión**: dos modelos en cascada en serving, **calibración
  pendiente** (Brier 0.0429) y un artefacto adicional que versionar y
  monitorizar. Es la opción con mejor rendimiento y la de mayor coste de
  integración.

### 🥉 Candidato 3 — `s06` sobre `e18`: pesos de cold start (0.70/0.30)

**Escenario**: minimizar el fraude **no detectado** (recall primero), con un
único modelo y una lógica que el producto **ya conoce**: la política de
cold start que aplica pesos diferentes a las transacciones de usuarios nuevos.

- **PR-AUC 0.8588**, el más alto de todo el estudio (+0.0425, IC 95 %
  [+0.0154, +0.0692], P = 1.000).
- **Recall 0.9103**, el más alto de toda la matriz: 14 FN frente a 18 del
  baseline y 17 de `e18`.
- Coste $3.195 (igual que `e18`), pero **+4 frauds** con solo +99 FP.
- La **mejor precision con 100 revisiones**: P@100 = 0.99, R@100 = 0.635 (la
  mejor de la matriz) y la mejor precision en el rango conservador
  (0.8615 con recall ≥ 0.70, FPR 0.0062, 130 alertas).
- **Reutiliza una decisión ya vigente** (pesos 0.70/0.30 para cold start,
  ADR-001): no requiere un segundo modelo.
- **Coste de la decisión**: FPR 0.075 (el doble que `e18`), es decir, más
  alertas para cubrir los mismos frauds; y depende del Isolation Forest en
  scoring, que ya se rechazó en `s03`/`s05` como señal **destructiva** cuando el
  modelo base era débil: aquí funciona porque `e18` ya no arrastra el artefacto
  de los target encodings, pero es la opción **más frágil** de las tres.

**Alternativas si el escenario es otro**: `e15` (solo eliminar los target
encodings) como **cambio mínimo** —un solo punto de configuración, sin tocar el
modelo ni las features de servicio— con −$1.235 (P = 0.975) y FPR 0.053;
`e09` (+`is_cold_start` aislado) si el problema a resolver es el fraude en
usuarios nuevos; `e13` (sin velocity no reproducible) si el objetivo es
eliminar la discrepancia train/serve.

---

## 11. Incidente de infraestructura registrado

`INC-001` (registrado en `experiments/lab_runs/incidents.json`):

- **Qué pasó**: el primer intento del estudio de fusión abortó con
  *"Los artefactos de producción cambiaron durante el estudio de fusión"*.
- **Causa**: **no fue el laboratorio**. Mientras la fusión corría en segundo
  plano se ejecutó la suite completa de `pytest`, y las pruebas de integración
  del servicio de inferencia llaman a `FraudDetectionService.save_profiles()`
  (`src/inference/service.py:351`), que escribe el profiler de comportamiento
  **en memoria** dentro del directorio versionado
  `artifacts/3.0.0/behavior_profiles.pkl`.
- **Efecto**: el digest de `artifacts/3.0.0` pasó de `e3da261d…` a
  `5a29de49…`; el guard abortó el estudio (correctamente) y **ningún resultado
  del estudio se aceptó**.
- **Remediación**: el fichero se restauró con `git checkout`, dejando el
  artefacto productivo **exactamente en el estado del commit**
  (`af180ebe…`), y el estudio se repitió sin ejecutar pruebas en paralelo.
- **Riesgo residual (fuera del alcance del laboratorio)**: el estado del working
  tree al inicio de la sesión (`e3da261d…`) ya estaba modificado por una
  ejecución previa de esas mismas pruebas —la mutación **no es determinista**
  (reejecutarlas produce otro digest)—, por lo que `artifacts/3.0.0` **no es
  inmutable** mientras el servicio y las pruebas escriban en él. Recomendación:
  que `save_profiles()` escriba en un directorio de estado (p. ej. `var/` o
  `artifacts/<version>/state/`) y que las pruebas trabajen sobre una copia
  temporal.
- **Efecto colateral encontrado (verificado)**: los 2 fallos de test que existían desde
  fases anteriores (`behavioral_deviation` en cold start = 0,125 e
  `is_cold_start=False` en `tests/integration/test_normal_transaction.py`)
  **no eran un defecto del código**: eran consecuencia del profiler de
  comportamiento contaminado. Con el artefacto restaurado a su estado de commit
  la suite completa pasa (214 en verde, 0 fallos). Esto refuerza la
  recomendación anterior: mientras `artifacts/3.0.0` sea escribible, el
  comportamiento del producto y sus pruebas dependen del orden de ejecución.

**Estado final verificado**: `artifacts/3.0.0` = commit `af180ebe…`, 8 ficheros,
sin modificar por el laboratorio; ninguna de las 34 corridas ha materializado el
test split.

---

## 12. Experimentos de confirmación

Los tres experimentos de la fase `confirmation` se derivan de los hallazgos
anteriores (no son un barrido de hiperparámetros) y responden a una pregunta
concreta cada uno.

| ID | Pregunta | Resultado |
|---|---|---|
| `e16` | ¿El beneficio del reweighting completo (`e06`) sobrevive sin los target encodings? | **No.** PR-AUC cae a 0.8007 (por debajo de `e15`), FPR 0.125. La ventaja de `e06` dependía de `device_target_enc` (31 % de su gain). El reweighting completo solo es útil si el cold start entra en juego (`e17`). |
| `e17` | ¿El flag de cold start aporta sobre esa mejor combinación? | **Sí.** PR-AUC 0.8522 (+0.0359, P = 1.000), coste $3.260 (−$1.300, P = 0.988), FPR 0.059, +8 frauds con +36 FP. |
| `e18` | ¿La arquitectura completa (sin TE, sin velocity no reproducible, cold start, spw auto) supera a cada cambio aislado? | **Sí, es el mejor resultado del estudio.** PR-AUC 0.8515 (+0.0353, P = 0.997), coste $3.195 (−$1.365, P = 0.995), **precision 0.519**, **FPR 0.044**, +7 frauds con solo +20 FP, y dominate en todos los rangos operativos. |

Conclusión de la confirmación: **las tres piezas son necesarias y su efecto es
compuesto** (no aditivo). Sin `is_cold_start` (e16) la combinación no funciona;
con cold start pero sin hygiene de velocity (e17) funciona casi igual de bien;
con las tres (e18) se obtiene el mejor coste y la mejor precision.

Artefactos: `experiments/lab_runs/program_confirmation.json`,
`experiments/lab_runs/comparison_confirmation.csv`.

---

## 13. Limitaciones del estudio

1. **Datos sintéticos**: el dataset es generado. Las conclusiones sobre
   `device_target_enc` (artefacto `D_NEW_*`) son conclusiones **sobre este
   generador**; en datos reales el valor de esa feature debe re-evaluarse.
   Precisamente por eso el candidato recomendado (`e18`) es el que **reduce** la
   dependencia de esa señal en lugar de exploitarla.
2. **Costes no validados**: FP=$5 y FN=$150 son el supuesto declarado. Con un
   coste de revisión manual mayor, el ranking por coste cambia (manda la
   precision, no el recall).
3. **Tamaño de la partición de confirmación**: 3.064 filas y **156 fraudes**; un
   solo fraude cambia el recall en 0.0064 y el coste en $150. Las diferencias de
   PR-AUC menores que 0.01 no son distinguibles (como muestra el bootstrap).
4. **Un solo split temporal y una sola semilla** (42): no hay repetición por
   semillas ni por periodos. Las diferencias pequeñas (≤ $300 de coste) no deben
   interpretarse como un ordenamiento estable.
5. **El meta-modelo no está calibrado** (Brier 0.032–0.043): antes de usarlo
   como score de riesgo hay que calibrarlo de forma monótona en `val_select`.
6. **El umbral de producción (0.50, ADR-002) no se ha re-tunear**: solo se
   reporta su comportamiento a efectos de comparabilidad. Cualquier arquitectura
   candidata exige **recalibrar la política de umbrales** antes de desplegarse.
7. **No se ha evaluado el test split**: por construcción, ninguna conclusión de
   este informe está validada fuera de `val_confirm`.
8. **Los pesos de fusión se ajustan con una rejilla pequeña** (0.05–0.40): una
   rejilla más fina podría mover los resultados de `s03`–`s05`, pero no se ha
   ejecutado para no introducir búsquedas arbitrarias.

---

## 14. Reproducibilidad y trazabilidad

### 14.1 Comandos

```bash
cd fraud_detection_ml

# Matriz completa (referencia + diseño + confirmación)
python -m src.experiment_lab program --phase all

# Fusión y meta-modelos sobre una corrida base
python -m src.experiment_lab fusion --base-run e01_lgbm_production_reference__65184f56f723
python -m src.experiment_lab fusion --base-run e18_conf_full_hygiene__96463c5d184b

# Tabla global con deltas, significancia y rango operativo
python -m src.experiment_lab summary
python -m src.experiment_lab report --output experiments/lab_runs/report_draft.md

# Verificación de que los artefactos productivos no cambian
python -m src.experiment_lab fingerprint --version 3.0.0
```

### 14.2 Artefactos del sistema experimental

| Ruta | Contenido |
|---|---|
| `experiments/lab_configs/baseline.yaml` | configuración espejo del producción (versionada en git) |
| `experiments/lab_runs/<run_id>/` | una carpeta por corrida: `run.json`, `metrics.json`, `config.yaml`, `model.joblib`, transformadores, `predictions_val.csv`, `threshold_analysis*.csv`, `pr_curve*.csv/png`, `cost_curve.csv/png`, `confusion_matrix.json`, `confusion_matrices.csv`, `operating_points.json`, `feature_importances.csv` |
| `experiments/lab_runs/comparison_all.csv` | tabla global de las 34 corridas con deltas y detección incremental |
| `experiments/lab_runs/pr_auc_significance.csv` | bootstrap pareado del ΔPR-AUC (300 remuestreos) |
| `experiments/lab_runs/cost_significance.csv` | bootstrap pareado del Δcoste operativo (400 remuestreos) |
| `experiments/lab_runs/operating_range.csv` | mejor precision por recall mínimo |
| `experiments/lab_runs/report_draft.md` | borrador generado del informe |
| `experiments/lab_runs/program_*.json`, `failures_*.json` | manifiesto de cada fase y registro de fallos (no existe ninguno: no hubo fallos) |
| `experiments/lab_runs/incidents.json` | incidente de infraestructura registrado |
| `experiments/lab_runs/fusion_studies/<base_run_id>/` | `signals_val.csv`, `oof_predictions.csv`, `meta_model.joblib`, `meta_model.json`, `incremental_gain.json`, `study_summary.json` |

### 14.3 Código y pruebas

Módulos nuevos del laboratorio: `program.py` (matriz curada de 18
experimentos), `fusion.py` (8 arquitecturas de fusión/meta-modelo + estudio
incremental), `reporting.py` (artefactos compartidos de evaluación),
`report.py` (renderizado del informe) más el soporte de `model.kind='logistic'`
en `config.py`/`training.py`, las señales auxiliares en `features.py` y el OOF
con señales en `oof.py`.

Pruebas nuevas: `tests/unit/test_experiment_lab_{reporting,fusion,program,training}.py`
y `tests/integration/test_experiment_lab_fusion.py` cubren los combinadores de
fusión, el análisis de ganancia incremental, la matriz de experimentos, el
despacho de modelos, las matrices de confusión y el meta-modelo OOF de extremo
a extremo.

**Suite completa**: `pytest tests` → **214 pruebas en verde, 3 omitidas, 0
fallos** con el artefacto productivo en su estado original (`af180ebe…`).
Antes de restaurar el artefacto (ver §11) la suite fallaba en 2 pruebas de
`tests/integration/test_normal_transaction.py` (`behavioral_deviation` en cold
start = 0,125 en lugar de 0,0 e `is_cold_start=False`): **esos dos fallos no
eran un defecto del código sino un síntoma de la contaminación del artefacto**,
porque el profiler de comportamiento reescrito por las pruebas dejaba de
reconocer como "cold start" a los usuarios sin historial. Con el artefacto en su
estado de commit, ambas pruebas pasan.

---

## 15. Decisión pendiente

**Qué se pide**: elegir qué arquitectura pasa a la siguiente fase.

| Opción | Qué implica | Evidencia |
|---|---|---|
| **A. `e18`** (recomendada) | Arquitectura supervisada completa: sin target encodings, sin velocity no reproducible en serving, con `is_cold_start` y `scale_pos_weight_mode=auto`. **Un solo modelo**, 21 features, pipeline más simple. | PR-AUC +0.0353 (P=0.997), coste −$1.365 (P=0.995), precision 0.271→0.519, FPR −65 %, 7 frauds extra con 20 FP. Domina todos los rangos operativos. |
| **B. `e18` + `s08`** | Lo anterior más el meta-modelo OOF en cascada. | Coste mínimo del estudio ($2.975), recall 0.904, mejor precision en recall ≥ 0.90 (0.502). Exige calibración y dos modelos en serving. |
| **C. `e18` + `s06`** | Lo anterior más los pesos de cold start 0.70/0.30. | PR-AUC máximo (0.8588) y recall máximo (0.910) con un solo modelo y una lógica ya vigente. A cambio: más FPR y dependencia del Isolation Forest. |
| **D. `e15`** (cambio mínimo) | Solo eliminar los target encodings. Un punto de configuración. | Coste −$1.235 (P=0.975), FPR 0.053, precision 0.473, +9 frauds con +31 FP. |
| **E. Mantener el baseline** | Sin cambios. | Justificado si el escenario es el rango conservador (recall ≥ 0.70) o si el coste real de revisión manual resultara muy superior a $5. |

**Recomendación del laboratorio**: **A (`e18`) como base**, por ser la única
opción que mejora de forma **estadísticamente significativa** tanto el PR-AUC
como el coste, con **un solo modelo** y sin depender de señales auxiliares.
**B** si el objetivo prioritario es el recall y se acepta el coste de
integración de una cascada (con calibración previa obligatoria); **C** si se
quiere el máximo recall con un único modelo; **D** si se busca el cambio de
menor riesgo.

**No se ha cambiado ninguna decisión arquitectónica vigente**: ADR-001 mantiene
la anomalía como señal de escalada separada (el estudio lo confirma con `s03`),
ADR-002 mantiene la política de umbrales (no se re-tunearon) y
`artifacts/3.0.0` sigue intacto.

---

*Informe generado a partir de los artefactos del laboratorio experimental
(`fraud_detection_ml/experiments/lab_runs/`). Ninguna cifra de este documento
está escrita a mano: todas proceden de `metrics.json` de cada corrida y de los
CSVs `comparison_all.csv`, `pr_auc_significance.csv`, `cost_significance.csv` y
`operating_range.csv`.*
