# Auditoría de feature engineering y data leakage — arquitectura e18 (ZeroFraudE)

**Tipo de documento:** auditoría independiente de variables, mecanismos de etiquetado y
contrato de features.
**Objeto auditado:** arquitectura `e18_conf_full_hygiene__96463c5d184b` (19 features,
LightGBM, `scale_pos_weight_mode=auto`) y, por contraste, el baseline `e01`, la
ablación `e13`, `e15`, `e16`, `e17` y los experimentos de imbalance `e05`/`e06`.
**Documento auditado:** `docs/ml/experimentos-arquitectura-v32.md`.
**Fecha:** 2026-11-12.
**Perfil:** investigador senior en Statistical Learning, Data Leakage, Feature
Engineering y validación de modelos antifraude.

---

## 0. Alcance, método y autolimitaciones

### 0.1 Qué se hizo

1. Lectura completa del generador (`data/generate_synthetic.py`), del pipeline de
   features productivo (`src/features/`, `src/behavioral/`, `src/preprocessing/`),
   del laboratorio (`src/experiment_lab/`) y del servicio de inferencia
   (`src/inference/service.py`).
2. Reconstrucción numérica de la semántica real de cada feature, ejecutando el
   código del repositorio en modo solo lectura sobre las particiones permitidas.
3. Medición de la capacidad discriminante individual de cada una de las 19 features
   de e18 sobre `val_confirm` con el bundle congelado del propio run.
4. Medición por segmento (cold start, franja horaria, entidades nuevas) de las
   métricas de e18 en el umbral que el propio run seleccionó.
5. Reconstrucción del contrato de inferencia y prueba de su ejecutabilidad.
6. Auditoría del reweighting: ranking, escala de probabilidades, calibración y
   desplazamiento de umbrales, comparando `e05` (sin reweighting), `e06`
   (`auto`), `e15` (`sqrt`), `e16` (`auto` sin TE), `e17` (`auto` + cold) y `e18`.

### 0.2 Qué NO se hizo (restricciones respetadas)

| Restricción | Cumplimiento |
|---|---|
| No cambiar ninguna feature | Ningún archivo del repositorio fue modificado. |
| No entrenar modelos | Solo se usaron artefactos congelados (`model.joblib`, `encoder.joblib`, `imputer.joblib`, `behavior_profiles.pkl`) y `predict_proba` sobre datos ya transformados. |
| No modificar el generador | Lectura y análisis únicamente. |
| No utilizar test | La partición sellada se **excluyó** de todos los cálculos: el marco de análisis se construyó con `build_lab_split` y se conservaron solo `train` + `val` (43.399 filas de 51.058). Ningún script leyó filas de test. |
| No inventar distribuciones ni resultados por segmento | Todos los números por segmento son mediciones sobre datos reales del repositorio. |
| Consultar artefactos antes de proponer nuevas investigaciones | Los artefactos de los 18 runs supervisados y de `artifacts/3.0.0` se inspeccionaron antes de formular cualquier experimento propuesto. |

### 0.3 Reproducibilidad

Los scripts de verificación se escribieron fuera del repositorio, en
`C:\Users\CRIST\AppData\Local\Temp\opencode\`:

| Script | Objeto | Salida |
|---|---|---|
| `fe_s1_generator.py` | Generación de etiquetas, firmas del generador, cold start, semánticas de velocity | `fe_s1_results.json` |
| `fe_s2_contract.py` | Contrato de features, discriminación por feature, impacto del forzaje cold start, contrato de serving | `fe_s2_results.json` |
| `fe_s3_te.py` | Target encodings: OOF vs full-fit, fuga in-sample, dirección temporal, discriminación | `fe_s3_te.json` |
| `fe_s4_spw.py` | `scale_pos_weight`: ranking, calibración, umbrales, segmentos de e18 | `fe_s4_spw.json` |
| `fe_s5_serving.py` | Semánticas de velocity y estado persistente en serving | `fe_s5_serving.json` |
| `fe_s6_cold.py` | Tres semánticas de `is_cold_start` y su deriva | `fe_s6_cold.json` |

**Control de fidelidad:** las puntuaciones de e18 recomputadas desde el bundle
congelado reproducen `predictions_val.csv` con desviación máxima
**1,11 × 10⁻¹⁶** (0 filas con diferencia > 1e-9). La reconstrucción de features de
este documento es, por tanto, exactamente la que el laboratorio usó.

### 0.4 Clasificaciones y nivel de confianza

- **VERIFICADO** — el código y la medición coinciden; el dato es reproducible.
- **PARCIALMENTE VERIFICADO** — el mecanismo existe pero la magnitud o el alcance no
  puede acotarse con los artefactos disponibles.
- **NO VERIFICABLE** — requiere un experimento no realizado.
- **CONTRADICHO** — la afirmación auditada se opone a lo que muestran el código o
  los datos.

La confianza (Alta/Media/Baja) se asigna según la calidad de la evidencia: código
más medición numérica = Alta; solo código o solo artefacto = Media; solo
inferencia = Baja.

---

## 1. Generación de etiquetas

### 1.1 Mecanismo real del generador

`data/generate_synthetic.py` no asigna la etiqueta a posteriori de observar las
variables: la **construye** junto con ellas. Para cada evento fraudulento elige un
patrón de entre seis con probabilidad uniforme (líneas 144-145) y, al elegirlo,
reescribe los campos de la transacción:

| Patrón | Efecto sobre los campos | Proxy observable en las features |
|---|---|---|
| `high_amount` | `amount = max(100, avg_usuario × U(5,20))` (152-155) | `amount_ratio_to_avg`, `amount_z_score`, `amount_log` |
| `unusual_time` | `hour = randint(1,5)` (157-160) | `is_night`, `hour_sin`, `hour_cos` |
| `unusual_location` | `country` fuera de los países típicos del usuario (162-166) | `is_new_country` |
| `new_device` | `device_id = f"D_NEW_{randint(100000,999999)}"` (168-170) | `is_new_device` |
| `velocity_burst` | 3-6 transacciones del mismo usuario en < 5 min (172-187) | `tx_count_5min`, `tx_count_1h`, `amount_sum_1h` |
| `mixed` | los cuatro primeros a la vez | combinación |

Los eventos `velocity_burst` **no emiten la transacción base**: emiten entre 3 y 6
filas fraudulentas. De ahí que el número de filas fraudulentas (2.808) sea mayor
que el número de eventos fraudulentos (1.750).

### 1.2 ¿Existe relación artificial entre la forma de etiquetar y las variables?

Sí, y es **estructural, no accidental**: la etiqueta es una función determinista de
un interruptor que el generador escribe en los mismos campos que el modelo lee.
Esto **no es leakage en sentido estricto** (ninguna feature se calcula a partir de
`is_fraud`; el target no se deriva de una feature), pero sí invalida la
interpretación de las métricas como medida de capacidad antifraude real.

**Medición 1.1 — Cobertura de firmas del generador** (43.399 filas de train+val,
2.385 fraudulentas, base 5,50 %):

| Firma | Filas fraudulentas | Filas legítimas | P(fraude \| firma) |
|---|---|---|---|
| `is_night` (hora 22-23 o 1-5) | 1.141 | 549 | 0,675 |
| Monto ≥ 5× la media legítima del usuario | 666 | 73 | 0,901 |
| País fuera de los países típicos | 489 | **0** | **1,000** |
| `device_id` con prefijo `D_NEW_` | 500 | **0** | **1,000** |
| Ráfaga (≥2 transacciones del usuario en 5 min) | 1.146 | 44 | 0,963 |

- Filas fraudulentas **con al menos una firma**: 2.372 / 2.385 = **99,46 %**.
- Filas fraudulentas **con cero firmas**: 13 (0,54 %).
- Filas legítimas con alguna firma: 665 / 41.014 = 1,62 %.

**Medición 1.2 — El hueco horario es determinista.** Ninguna transacción legítima
del dataset ocurre entre las 01:00 y las 05:59 (0 filas); 891 filas fraudulentas sí.
La causa está en `generate_synthetic.py:118-119`: la hora legítima se muestrea en
`randint(h_start, h_end+1) % 24` con `h_start ∈ [7,11]` y `h_end ∈ [18,23]`, y
`np.random.RandomState.randint` excluye el extremo superior, por lo que la hora
legítima queda en `[7,23]`. En consecuencia `is_night` no es "una señal de
madrugada": es un **indicador exacto del interruptor `unusual_time`** del
generador, con una probabilidad de falso positivo exactamente cero en este
dataset.

**Medición 1.3 — Casi la mitad del fraude es ráfaga.** 1.146 filas fraudulentas
(48,05 % de todo el fraude) pertenecen a una ráfaga. Sus rasgos son: merchant
aleatorio del pool global (99,0 % con merchant fuera del conjunto típico del
usuario), ratio de monto mediano 3,06 (legítimo: 0,97), y **cero** firma horaria
(0,8 % de país inusual, 0,0 % de device nuevo). Es decir: **el patrón de fraude
dominante del generador no es detectable ni por hora, ni por país, ni por
dispositivo**; solo lo detectan el monto y la velocidad.

**Medición 1.4 — `is_duplicate_candidate` es una feature muerta en el propio
generador.** 0 de 43.399 filas quedan marcadas, incluidas las 1.146 de ráfaga: la
comprobación exige coincidencia exacta de `(user_id, amount, merchant_id)` en < 60 s
(`transaction_features.py:63-70`), y tanto el importe legítimo (continuo) como el
de ráfaga (`max(50, N(3×avg, 50))`) hacen esa coincidencia prácticamente imposible.

### 1.3 Decisiones evaluadas

#### D-01 — El generador como fuente de la etiqueta

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** El generador elige un patrón de fraude y escribe en el
  mismo registro los campos que ese patrón define; la etiqueta se fija a 1 en
  ese mismo paso (`generate_synthetic.py:137-197`).
- **B. Qué evidencia existe.** Código de las líneas 144-197; Medición 1.1
  (99,46 % de las filas fraudulentas con firma identificable y 0 filas legítimas
  con firma de país o de dispositivo); Medición 1.2 (0 legítimas en horas 1-5).
- **C. Qué problema intenta resolver.** Generar un dataset sintético con señales
  de fraude plausibles y verificables, sin depender de un dataset público.
- **D. Qué limitación permanece.** El dataset **no contiene fraude "oscuro"**:
  el 0,54 % de filas sin firma es la única población con comportamiento no
  trivially separable, y las fronteras de clase son disjoints por construcción
  (no hay legitima con país inusual ni con device `D_NEW_*`). Cualquier métrica
  obtenida sobre él mide, en buena parte, el grado en que el modelo reproduce las
  reglas del generador.
- **E. Qué alternativa existe.** (i) Generar una variante del dataset con ruido
  en las etiquetas (fraude no observable) y medir el colapso esperado de PR-AUC;
  (ii) contrastar con un dataset real (IEEE-CIS / PaySim) ya ingerido por el
  propio pipeline (`src/preprocessing/kaggle_ingestion.py`); (iii) usar un
  subconjunto de las filas de `velocity_burst` como "fraude difícil" y reportar
  métricas por separado del resto.
- **F. Qué evidencia permitiría elegir entre ambas.** La diferencia de PR-AUC y
  coste entre e18 y e01 sobre el mismo dataset con las reglas de etiquetado
  perturbadas. Es el experimento descrito en P-01.

#### D-02 — `is_night` como feature temporal

**Clasificación:** VERIFICADO (que es útil en este dataset) / CONTRADICHO (que sea
información de riesgo) · **Confianza:** Alta

- **A. Qué se hizo.** Se conserva `is_night` junto con `hour_sin`/`hour_cos`.
- **B. Qué evidencia existe.** `transaction_features.py:56-59`; Medición 1.2.
  En `val_confirm`, `is_night` marca 105 filas de las cuales 80 son fraudulentas
  (P = 0,762 frente a una base de 0,051) y su PR-AUC individual es **0,4155**;
  `hour_cos` alcanza **0,3838** y `hour_sin` **0,1558**. Son las tres features más
  informativas de e18 después de las de monto.
- **C. Qué problema intenta resolver.** Capturar actividad atípica en horario
  inusual, un patrón clásico de antifraude.
- **D. Qué limitación permanece.** En este dataset la señal es *degenerada*: el
  soporte horario de la clase legítima (7-23) y el de la clase fraudulenta (1-5
  para el patrón `unusual_time`) **no se solapan**. La feature no discrimina
  "madrugada" sino "interruptor `unusual_time` encendido". En datos reales, el
  tráfico legítimo nocturno es abundante y la separación sería parcial, no total.
- **E. Qué alternativa existe.** Conservar `hour_of_day` como categórica
  (LightGBM lo trata nativamente) en lugar de la codificación cíclica, y medir
  el poder discriminante sobre un dataset con soporte horario legítimo completo.
- **F. Qué evidencia permitida elegir entre ambas.** PR-AUC y coste de
  `is_night`/`hour_cos`/`hour_of_day` sobre un dataset cuyo soporte horario
  legítimo cubra las 24 horas (P-01).

#### D-03 — `is_duplicate_candidate`

**Clasificación:** VERIFICADO (que es inerte) · **Confianza:** Alta

- **A. Qué se hizo.** Se calculó la feature, se mantuvo en `MODEL_FEATURES` y
  además se añadió en `e18` a la lista de exclusión.
- **B. Qué evidencia existe.** Medición 1.4: 0 filas marcadas de 43.399
  (0,00 %), incluidas todas las de ráfaga. `feature_importances.csv` de e01, e06
  y e18 le asignan **0,00 %** de gain. En e01 su valor en validación es
  constantes 0 y en e18 se excluye.
- **C. Qué problema intenta resolver.** Detectar cobros duplicados o reintentos
  de pasarela.
- **D. Qué limitación permanece.** La condición de coincidencia exacta de importe
  hace la feature insensible al phenomenon que dice detectar. Sobre datos con
  importes discretizados (o con una tolerancia relativa) sí podría activarse.
- **E. Qué alternativa existe.** (i) Mantenerla como invariante de control
  (asegurarse de que permanece a 0) en vez de como feature de modelo; (ii)
  Rediseñarla con coincidencia por usuario + merchant + ventana e importes dentro
  de un margen, y verificar su tasa de activación en datos reales.
- **F. Qué evidencia permitiría elegir entre ambas.** Tasa de activación y PR-AUC
  de la variante rediseñada sobre un dataset de producción anonimizado; en el
  dataset sintético la medición ya es concluyente (0 activaciones).

---

## 2. Target encodings

### 2.1 Mecanismo implementado

`src/preprocessing/encoder.py` compone dos estrategias:

| Columna | Estrategia | Implementación |
|---|---|---|
| `country` | `OrdinalEncoder` (`ORDINAL_COLS`, línea 149) | 20 categorías del generador; índice 0..19 **en orden alfabético** (`handle_unknown="use_encoded_value", unknown_value=-1`) |
| `merchant_id`, `device_id` | `TargetEncoderWithSmoothing` con smoothing 10 | `(n·media_cat + 10·media_global) / (n + 10)` (líneas 74-78) |

Ciclo de vida real:

1. **Ajuste**: `FraudEncoderTransformer.fit` (165-173) se ejecuta **solo** sobre
   `train_fit` (30.379 filas, 1.711 fraudulentas, media global 0,056322).
   Categorías: 500 merchants y 5.491 devices.
2. **Entrenamiento**: `fit_transform` (194-217) delega en
   `TargetEncoderWithSmoothing.fit_transform` (97-139), que recalcula los
   codificaciones **out-of-fold** con `StratifiedKFold(n_splits=5, shuffle=True,
   random_state=42)` (línea 108).
3. **Transformación de validación e inferencia**: `transform` (82-94) aplica el
   mapa **completo** (full-fit) calculado sobre todo `train_fit`.
4. **Categorías desconocidas**: se imputa la media global (líneas 89-93). En
   `val_confirm`, el 2,34 % de las filas tiene `device_id` desconocido (los
   `D_NEW_*`); el 0,00 % de merchants.

### 2.2 Hallazgos

#### D-04 — Desalineación entre la matriz de entrenamiento y la de validación

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** El modelo se entrena con codificaciones OOF y se evalúa
  (y se sirve) con codificaciones full-fit.
- **B. Qué evidencia existe.** Medición directa sobre las 30.379 filas de
  `train_fit` con el código del repositorio: **el 100,0 % de las filas cambia de
  valor** entre la ruta OOF (entrenamiento) y la ruta full-fit (validación /
  inferencia), tanto en `merchant_target_enc` como en `device_target_enc`;
  desviación máxima 0,0747 (merchant) y 0,2530 (device); desviación media 0,0098
  y 0,0107. Es decir, **la feature que el modelo aprende no es la misma feature
  que el modelo encuentra después**, en ninguna fila.
- **C. Qué problema intenta resolver.** El OOF existe para que la fila no
  reciba el efecto de su propia etiqueta; el diseño cumple ese objetivo pero
  rompe la continuidad entre entrenamiento y despliegue.
- **D. Qué limitación permanece.** El modelo se calibra sobre una distribución de
  codificaciones que nunca se repite fuera del conjunto de entrenamiento.
  Cuanto mayor es la dispersión del encoding, mayor el error de transferable.
- **E. Qué alternativa existe.** (i) Usar el mismo mapa full-fit en
  entrenamiento y en inferencia (aceptando el sesgo in-sample, que es
  cuantificable y además *constante* entre train y serving); (ii) OOF
  **forward-chaining** (fold temporal) y aplicar en inferencia un mapa
  re-estimado sobre todo el histórico; (iii) sin encoding: codificación por
  frecuencia con validation cruzada de *frecuencia*, no de etiqueta.
- **F. Qué evidencia permitida elegir entre ambas.** PR-AUC y coste de e01 con
  cada variante sobre `val_confirm` **y** sobre un conjunto de inferencia
  simulado (dispositivos y merchants nuevos). P-04.

#### D-05 — Fuga in-sample en categorías singleton y su caso particular `D_NEW_*`

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** El mapa full-fit se calcula con la etiqueta de cada fila
  incluida en la propia media de su categoría.
- **B. Qué evidencia existe.** Con smoothing 10 y media global 0,056322, una
  categoría con una única fila fraudulenta recibe `(1·1 + 10·0,056322)/11 =
  0,142111`, es decir **2,52× la media global**. En `train_fit` hay 369 filas con
  `device_id` de tipo `D_NEW_*`, el **100 % fraudulentas** y el **100 % categorías
  singleton**: su valor full-fit es 0,142111. En inferencia esas mismas
  transacciones (categoría desconocida) reciben **0,056322**, exactamente la media
  global. La auditoría de arquitectura anterior ya había medido la consecuencia
  (PR-AUC de `device_target_enc` restringido a dispositivos vistos = 0,0469, por
  debajo de la base 0,0552); esta auditoría cuantifica el mecanismo exacto.
- **C. Qué problema intenta resolver.** El smoothing existe para evitar que las
  categorías raras dominates; con `n = 1` el suavizado no llega a neutralizar el
  efecto de la etiqueta propia.
- **D. Qué limitación permanece.** Cualquier valor de codificación observado
  durante el entrenamiento que dependa de la etiqueta de la fila **no es
  reproducible en inferencia**, porque la fila que lo genera no existirá
  realmente como categoría conocida en producción.
- **E. Qué alternativa exists.** (i) Aplicar el OOF en la ruta de inferencia
  mediante un esquema de *target encoding cruzado* sobre el histórico
  disponible en serving; (ii) excluir del conjunto de entrenamiento las
  categorías con `n` por debajo de un mínimo; (iii) sustituir por codificación
  de frecuencia o por *hashing* con contador.
- **F. Qué evidencia permitirían elegir entre ambas.** Distribución de las
  categorías en producción (¿hay categorías singleton con fraude?) y PR-AUC del
  modelo con cada alternativa.

#### D-06 — Dirección temporal del OOF (KFold barajado sobre un dataset temporal)

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** `StratifiedKFold(shuffle=True)` reparte las filas de
  `train_fit` en folds aleatorios, ignorando el orden temporal.
- **B. Qué evidencia existe.** Medición sobre `device_id` en `train_fit`: de las
  29.217 filas cuya categoría aparece en el fold de entrenamiento, **23.725
  (81,20 %)** reciben una codificación cuyo soporte incluye transacciones
  **posteriores** a la fila; desplazamiento mediano 36,9 días y percentil 95 de
  77,1 días.
- **C. Qué problema intenta resolver.** El OOF es laProtection estándar frente
  al sobreajuste de codificación; no es un mecanismo temporal.
- **D. Qué limitación permanece.** En un dataset temporal, el OOF aleatorio
  introduce **información del futuro en las features de entrenamiento**, con la
  dirección opuesta a la que existe en serving (donde el mapa solo contiene
  pasado). El modelo aprende por tanto una relación que no es la de despliegue.
- **E. Qué alternativa existe.** `TimeSeriesSplit` / *forward chaining* para el
  OOF, de modo que el soporte de cada fila sea exclusivamente anterior.
- **F. Qué evidencia permitirían elegir entre ambas.** PR-AUC de e01 con OOF
  temporal frente a OOF barajado, y diferencia de estabilidad entre `val_select`
  y `val_confirm`.

#### D-07 — `country_encoded` como ordinal

**Clasificación:** VERIFICADO (que es una codificación arbitraria) · **Confianza:** Alta

- **A. Qué se hizo.** `country` se codifica con `OrdinalEncoder`; el índice es
  el orden alfabético de las 20 categorías (`AE`=0 … `ZA`=19) y LightGBM lo trata
  como numérico.
- **B. Qué evidencia existe.** `encoder.py:149-161`; categorías medidas:
  AE, AU, BR, CA, CN, CO, DE, ES, FR, GB, IN, IT, JP, KR, MX, NG, PH, RU, US, ZA.
  PR-AUC individual en `val_confirm` (e01): **0,0672** frente a una base de 0,0509.
  Peso en el gain de e06: **6,14 %**.
- **C. Qué problema intentar resolver. Dar una representación numérica a una
  variable categórica de baja cardinalidad sin aumentar la dimensionalidad.
- **D. Qué limitación permanece.** El orden alfabético no codifica ninguna
  relación de riesgo: el modelo puede aprender umbrales sobre "índices de
  países" que no corresponden a ninguna propiedad del país. Es una fuente de
  capacidad de ajuste sin información.
- **E. Qué alternativa existe.** Declarar `country` como categórica nativa de
  LightGBM (`categorical_feature`), que trata la feature por partición y no por
  orden; o usar *target encoding* con la misma disciplina temporal del OOF.
- **F. Qué evidencia permitida elegir entre ambas.** PR-AUC del modelo con
  `country` categórica nativa frente a ordinal, y número de categorías por hoja
  (parámetro `max_cat_to_onehot`).

#### D-08 — Capacidad discriminante real de los tres codificados

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Se comparó la capacidad discriminante individual de los
  tres codificados sobre `val_confirm` usando el bundle congelado de e01.
- **B. Qué evidencia existe.** PR-AUC (base 0,0509): `country_encoded` 0,0672;
  `device_target_enc` 0,0626; `merchant_target_enc` 0,0547. El peso en el gain
  del modelo e06: `device_target_enc` **30,91 %**, `country_encoded` 6,14 %,
  `merchant_target_enc` 1,58 %.
- **C. Qué problema intenta resolver.** Capturar el riesgo associated a la
  entidad (comercio, dispositivo, país) mediante su tasa de fraude histórica.
- **D. Qué limitación permanece.** Una feature que concentra el 31 % del gain del
  modelo y aporta 0,0626 de PR-AUC aislada está siendo usada como *interacción*
  o como estación de paso, no como detector; y su valor no es estable entre
  training e inferencia (D-04, D-05).
- **E. Qué alternativa exists.** (i) Sin codificados (e15/e18), que es la vía
  finalmente elegida; (ii) codificados con disciplina temporal y sin
  autorreferencia.
- **F. Qué evidencia permitido elegir entre ambas.** El propio laboratorio ya
  dispone del contraste: e15 (sin TE) PR-AUC 0,8349 frente a e01 0,8162 (+0,0187)
  y e18 0,8515. La evidencia que falta es la repetición del contraste sobre un
  dataset real.

---

## 3. Velocity

### 3.1 Cálculo en las cuatro rutas

| Ruta | Historial usado | Implementación |
|---|---|---|
| Entrenamiento (batch) | Todas las filas anteriores del usuario dentro de la partición | `temporal_features.py:37-103` |
| Validación en el laboratorio | **Solo `train_fit`** | `features.py:166` → `train.py:409-516` |
| Validación en producción | `train` completo | `train.py:126` |
| Inferencia (serving) | Perfil en memoria: `recent_timestamps/recent_amounts/recent_merchants/recent_countries` | `service.py:163-180` → `temporal_features.py:106-174` |

Las cuatro ventanas excluyen la transacción actual (`[t-W, t)`), lo cual es
correcto y consistente.

### 3.2 Hallazgos

#### D-09 — En el laboratorio, las features de velocity son **constantes cero** en toda la validación

**Clasificación:** CONTRADICHO (respecto de la premisa del informe) · **Confianza:** Alta

- **A. Qué se hizo.** Se reprodujo el cálculo exacto del laboratorio sobre las
  7.659 filas de `val`, con las dos historias posibles.
- **B. Qué evidencia existe.**
  - Con historia = `train_fit` (lo que hace el laboratorio): **el 0,00 % de las
    filas de validación tiene `tx_count_5min`, `tx_count_1h`, `amount_sum_1h`
    distintos de cero**, y `tx_count_24h`, `unique_merchants_24h` y
    `unique_countries_24h` tienen media 0,0000. PR-AUC individual de las seis =
    0,049876, es decir, **exactamente la tasa base**. Causa: `train_fit` termina
    el 2023-03-31T13:17 y `val` empieza el 2023-04-16T07:51 — **15,77 días de
    hueco**, superior a todas las ventanas.
  - Con historia = `train` completo (lo que hace producción): solo el **0,13 %**
    de las filas de validación tiene `tx_count_24h` ≠ 0; `tx_count_5min`,
    `tx_count_1h` y `amount_sum_1h` siguen siendo 0 en el 100 % de las filas.
    PR-AUC 0,049876.
  - Con semántica *online* (todo el historial previo, como en serving en vivo):
    `tx_count_5min` ≠ 0 en el **77,72 %** de las filas fraudulentas de ráfaga
    frente al **0,08 %** de las legítimas; PR-AUC individual **0,4012**
    (`tx_count_1h` 0,3803; `amount_sum_1h` 0,3922; `unique_merchants_24h` 0,2944).
  - En el propio entrenamiento (batch) `tx_count_5min` tiene PR-AUC **0,3526**.
- **C. Qué problema intenta resolver.** La higiene de features de e18 declara
  retirar las features de velocity "no reproducibles en serving" (informe §3.1 y
  §10) para eliminar una discrepancia train/serve.
- **D. Qué limitación permanece.** El laboratorio **no pudo medir** lo que
  eliminó: en validación esas variables eran constantes, de modo que cualquier
  comparación de e13 o e17 contra e18 medía el efecto de retirar una constante,
  no el efecto de retirar información. El efecto medido (e17→e18: PR-AUC
  0,8522→0,8515, coste $3.260→$3.195) es indistinguible del ruido de
  re-estructuración del ensemble (Spearman 0,9601 y **7,94 % de pares
  discordantes** entre las dos arquitecturas).
  Peor: e18 **conserva** `tx_count_24h`, `unique_merchants_24h` y
  `unique_countries_24h`, que en validación son igualmente constantes cero, y son
  la **tercera y cuarta feature por gain del modelo (9,89 % y 8,32 %)**. El
  modelo de e18 está entrenado para usar features que no existen en la evaluación
  ni en el despliegue.
- **E. Qué alternativa existe.** (i) Mantener las features y corregir el
  *harness* de evaluación para que la velocidad de validación se calcule con
  historia en línea (la que tendría el producto); (ii) mantenerlas y aceptar que
  en validación valen 0, documentando que el modelo solo las usa como
  interacciones de entrenamiento; (iii) eliminarlas **todas** (las seis) y
  aceptar la pérdida de la señal de ráfaga, que es el 48 % del fraude del
  generador.
- **F. Qué evidencia permitiría elegir entre ambas.** PR-AUC y coste de e17/e18
  con velocidad de validación recalculada en línea (P-02). La evidencia actual
  no discrimina entre las tres.

#### D-10 — La velocity **sí** es reconstruible en serving: el estado persiste

**Clasificación:** CONTRADICHO (respecto de la premisa del informe) · **Confianza:** Alta

- **A. Qué se hizo.** El informe afirma (§3.1) que las features de velocity
  "se recalculan [...] a partir del perfil **en memoria del proceso** [...],
  que vuelve a su valor por defecto (0) tras un reinicio o en despliegues sin
  estado".
- **B. Qué evidencia existe.**
  - `UserProfile` guarda `recent_amounts`, `recent_timestamps`,
    `recent_merchants`, `recent_countries` (`profile.py:51-56`), con las últimas
    200 transacciones (`_max_recent`, línea 62).
  - El perfil se **persiste** en disco: `BehavioralProfiler.save`
    (`profiler.py:301-310`) escribe `behavior_profiles.pkl`; el servicio lo
    **recarga** al arrancar (`service.py:79-92`), lo persiste cada 100
    predicciones (`service.py:310-313`) y en el `atexit` (`service.py:93`).
    El contraste `git diff` sobre `src/inference/service.py` muestra que la
    **versión commiteada (HEAD) ya cargaba el perfil de disco y calculaba la
    velocity desde `profile.recent_timestamps`**; la versión del working tree
    añade robustez (try/except, persistencia cada 100 predicciones y hook de
    `atexit`). La afirmación de este hallazgo no depende del working tree.
  - Medición sobre `artifacts/3.0.0/behavior_profiles.pkl`: **4.995 usuarios, el
    100 % con `recent_timestamps` no vacío**, media 7,16 transacciones recientes
    por usuario (máximo 19), 4.159 usuarios con ≥ 5.
  - La ruta de inferencia (`compute_velocity_for_inference`) opera exactamente
    sobre ese historial persistido: reconstruye las ventanas de 5 min, 1 h y 24 h
    tras cualquier reinicio. El residuo real no es la pérdida del estado
    inicial, sino la ventana de pérdida entre guardados: con persistencia cada
    100 predicciones, una caída abrupta pierde hasta 100 transacciones de
    historial de los usuarios activos.
- **C. Qué problema intenta resolver.** La persistencia del perfil evita perder
  el estado comportamental en reinicios y despliegues sin estado.
- **D. Qué limitación permanece.** Persisten **dos** discrepancias reales, que no
  son las del informe: (i) la regla de inclusión: en batch la velocidad cuenta
  **todas** las transacciones previas, mientras que en serving el perfil solo
  incorpora las aceptadas (`risk_level ∈ {LOW, MEDIUM}` y sin `anomaly_alert`,
  `service.py:295-305`), de modo que una ráfaga que el modelo marca como HIGH
  **no entra en el historial** y la siguiente transacción de esa ráfaga verá
  `tx_count_5min = 0`; (ii) el truncamiento a 200 transacciones recientes puede
  dejar incompleta la ventana de 24 h para usuarios de mucho volumen.
- **E. Qué alternativa existe.** (i) Alinear la regla de inclusión entre batch y
  serving (contar también las rechazadas en el histórico de velocity, con una
  cola separada del perfil conductual); (ii) mantener un buffer de velocity
  dedicado, independiente de la política de actualización del perfil.
- **F. Qué evidencia permitida elegir entre ambas.** Distribución de
  `tx_count_5min` en producción comparada con la calculada en batch sobre el
  mismo tráfico (logged features vs. features en línea). Es el experimento P-02.

#### D-11 — `is_duplicate_candidate` y el resto de la familia de velocity

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** e18 excluye `tx_count_5min`, `tx_count_1h`,
  `amount_sum_1h` e `is_duplicate_candidate`; conserva `tx_count_24h`,
  `unique_merchants_24h` y `unique_countries_24h`.
- **B. Qué evidencia existe.** `is_duplicate_candidate` no se activa nunca en este
  dataset (D-03). Las tres conservadas son constantes cero en validación
  (D-09) y suman el **18,21 %** del gain del modelo (9,89 % + 8,32 % + 0,02 %).
- **C. Qué problema intenta resolver.** La exclusión de cuatro features reduce
  la superficie de discrepancias; la conservación de tres no tiene justificación
  documentada que no sea la inercia de `MODEL_FEATURES`.
- **D. Qué limitación permanece.** El modelo reparte el 18 % de su gain sobre
  variables que valen cero en el conjunto donde se le evalúa y en el despliegue.
  Eso es capacidad de ajuste y no información, y expone al modelo a un
  cambio de distribución en cuanto la historiaVelocity deje de estar vacía.
- **E. Qué alternativa exists.** (i) Eliminar también las tres conservadas
  (e18 quedaría en 16 features) y medir; (ii) conservarlas y medir con
  historia en línea; (iii) conservarlas y aceptar el riesgo de deriva.
- **F. Qué evidencia permitirían elegir entre ambas.** Comparación de PR-AUC y
  coste de e18 (19 features) frente a e18' (16 features) y frente a e18 con
  velocidad en línea.

---

## 4. Cold start

### 4.1 Lo que dice el informe y lo que hace el código

El informe define `is_cold_start` como "el usuario tiene menos de 5 transacciones
en la ventana de 30 días" (§3.1). El código hace tres cosas distintas:

| Contexto | Regla implementada | Fuente |
|---|---|---|
| Entrenamiento (train) | `< 5` transacciones **legítimas** previas del usuario (contador **de por vida**, sin ventana) | `features.py:193-202` |
| Validación (laboratorio) | `< 5` transacciones legítimas en el perfil **congelado** de `train_fit` | `features.py:242-249` |
| Inferencia (serving) | `< 5` transacciones **aceptadas** en el perfil vivo (contador de por vida) | `profiler.py:227` |

El umbral es `BehavioralProfiler.COLD_START_MIN_TX = 5` (`profiler.py:44`). La
ventana de 30 días del informe pertenece a otra feature, `user_tx_count_30d`
(`deviation.py:127`), que **no** interviene en la decisión de cold start.

### 4.2 Hallazgos

#### D-12 — `is_cold_start` tiene tres semánticas distintas y ninguna coincide

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Se computó el flag bajo las tres reglas sobre las 7.659
  filas de `val` y sobre las 35.740 de `train`.
- **B. Qué evidencia existe.**
  - Regla de entrenamiento (temporal, legit, por vida): **69,26 %** de las filas
    de `train` son cold y **13,54 %** de las de `val`.
  - Regla de validación del laboratorio (congelada, legit, por vida): **32,51 %**
    de las filas de `val` son cold.
  - Regla de serving (todas las aceptadas, por vida): **28,71 %** de las filas de
    `val` son cold; discrepa de la regla de validación en el **3,80 %** de las
    filas.
  - La definición del informe (legítimas en los últimos 30 días) marcaría como
    cold al **99,97 %** de las filas de `val`: no describe la implementación.
  - Discrepancia entre semántica de entrenamiento y de evaluación: una fila de
    `train` es cold si el usuario aún no tenía 5xies legítimas **en ese momento**;
    la misma fila en `val` se evalúa contra un perfil congelado. Es la misma
    feature con dos definiciones opuestas.
- **C. Qué problema intenta resolver.** Distinguir las filas en las que el
  historial conductual es insuficiente para que las features de desviación
  tengan significado.
- **D. Qué limitación permanece.** En training la feature es temporal y
  monótona; en validación es una etiqueta estática; en producción es otra vez
  dinámica pero contando un conjunto distinto de transacciones (las aceptadas,
  que incluyen fraudes no detectados). El modelo se entrena con una noción y se
  despliega con otra.
- **E. Qué alternativa exists.** (i) Definir el flag como función del estado
  **vivo** del perfil y construir el entrenamiento replicando esa semántica
  (contador de transacciones aceptadas, no de legítimas); (ii) sustituir el flag
  por el propio vector de "features de desviación no informativas"
  (`amount_ratio_to_avg` ≈ 1, `is_new_*` = 0), que ya es la información
  equivalente y no requiere un contador adicional; (iii) eliminar el flag y
  confiar en las features continuo.
- **F. Qué evidencia permitida elegir entre ambas.** Ver P-03: sustituir el flag
  real por un flag aleatorio con la misma distribución marginal. Si el
  rendimiento no cambia, la ganancia medida no procede de información de riesgo.

#### D-13 — El cold start **no** identifica usuarios más arriesgados

**Clasificación:** CONTRADICHO (respecto de la lectura de riesgo del flag) ·
**Confianza:** Alta

- **A. Qué se hizo.** Se midió la tasa de fraude dentro y fuera del segmento cold
  bajo cada semántica.
- **B. Qué evidencia existe.**
  - Train (semántica temporal): cold 0,056759 vs warm 0,054433 → **lift 1,043**.
  - Val (semántica congelada, la que usa e18): cold 0,049799 vs warm 0,049913 →
    **lift 0,998**. En `val_confirm`: cold 0,045643 (44 fraudes en 964 filas)
    frente a warm 0,053333 (112 fraudes en 2.100) → el segmento cold tiene
    **menos** fraude que el warm.
  - La feature aislada alcanza un PR-AUC de **0,0527** (orientación inversa),
    frente a una base de 0,0509, y `P(fraude | is_cold_start=1) = 0,0456`
    < 0,0509. Es decir, **no aporta información de riesgo por sí misma**.
- **C. Qué problema intenta resolver.** La hipótesis implícita es que los
  usuarios nuevos concentran el fraude no capturable.
- **D. Qué limitación permanece.** El flag no es un factor de riesgo: es un
  **marcador de fiabilidad de otras features**. Su valor es que permite al modelo
  aplicar un régimen de decisión distinto a las filas en las que
  `amount_ratio_to_avg`, `amount_z_score` e `is_new_*` son valores neutros por
  construcción. Eso explica el efecto medido: al añadirlo a e16 (Spw `auto`, sin
  TE) el PR-AUC salta de 0,8007 a 0,8522 (+0,0515), y el ranking cambia en el
  **13,58 % de los pares**, pese a que la feature recibe solo el **0,65 %** del
  gain de e18. Es una variable de interacción, no un factor de riesgo.
- **E. Qué alternativa exists.** (i) Sustituir el flag por las variables de
  "perfil no informativo" ya presentes; (ii) mantenerlo y reescribir la
  interpretación (no es "fraque en cold start" sino "el modelo sabe menos");
  (iii) mantenerlo y medir su valor en un dataset donde los usuarios nuevos sí
  concentren fraude.
- **F. Qué evidencia permitida elegir entre ambas.** P-03 (flag aleatorio) y,
  además, el PR-AUC de e18 calculado solo sobre el subconjunto warm (0,9400) y
  solo sobre el cold (0,6420): el modelo es bueno donde el perfil existe y
  claramente peor donde no.

#### D-14 — Distribución del fraude y rendimiento por segmento

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Se recalcularon las métricas de e18 en `val_confirm` con el
  bundle congelado y el umbral que el propio run seleccionó (0,141314, minimise
  coste en `val_select`), segmentando por cold start, franja horaria y entidades
  nuevas.
- **B. Qué evidencia existe.**

| Segmento | Filas | Fraudes | Tasa | PR-AUC | Precision | Recall | FPR | Coste |
|---|---|---|---|---|---|---|---|---|
| Global | 3.064 | 156 | 5,09 % | 0,8515 | 0,5187 | 0,8910 | 0,0444 | $3.195 |
| `is_cold_start = 1` | 964 | 44 | 4,56 % | **0,6420** | 0,3299 | 0,7273 | 0,0707 | **$2.125** |
| `is_cold_start = 0` | 2.100 | 112 | 5,33 % | **0,9400** | 0,6257 | 0,9554 | 0,0322 | $1.070 |
| `is_night = 1` | 105 | 80 | 76,19 % | **1,0000** | 0,8696 | 1,0000 | 0,4800 | $60 |
| `is_night = 0` | 2.959 | 76 | 2,57 % | 0,5320 | 0,3352 | 0,7763 | 0,0406 | **$3.135** |
| `is_new_device = 1` | 35 | 25 | 71,43 % | 0,9617 | 0,7353 | 1,0000 | 0,9000 | $45 |
| `is_new_country = 1` | 44 | 32 | 72,73 % | 0,9867 | 0,7619 | 1,0000 | 0,8333 | $50 |

- **C. Qué problema intenta resolver.** Conocer dónde falla el modelo.
- **D. Qué limitación permanece.** Dos conclusiones que el informe no formula:
  (i) **El 66,5 % del coste total ($2.125 de $3.195) se genera en el segmento
  cold**, donde el modelo es mucho peor (PR-AUC 0,6420) pese a que hay **menos**
  fraude que en el warm; (ii) **el 98,1 % del coste ($3.135 de $3.195) se genera
  en las filas no nocturnas** (`is_night = 0`), donde el PR-AUC cae a 0,5320. El
  rendimiento casi perfecto del modelo está concentrado en 105 filas cuyo
  parecido con el fraude es determinista por construcción (D-02). Fuera de ese
  artefacto horario, el modelo discrimina mucho peor de lo que sugiere el
  agregado.
- **E. Qué alternativa exists.** (i) Optimizar el umbral por segmento (el
  laboratorio ya tiene `s06`/`s07` como Exploring); (ii) reportar el PR-AUC y el
  coste segmentados de forma obligatoria en toda comparación futura; (iii)
  investigar el subconjunto `is_night = 0` (ráfagas y montos) como objetivo
  prioritario.
- **F. Qué evidencia permitida elegir entre ambas.** Curva coste-recall por
  segmento (no solo agregada) sobre `val_confirm` y, en producción, la
  distribución real de alertas por segmento.

#### D-15 — El forzaje de cold start destruye el valor de `is_new_device` /
`is_new_country` en las filas nuevas

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Se comparó la implementación del repo (que fuerza
  `is_new_* = 0` cuando el usuario está en cold start, `deviation.py:103-107`)
  con una variante sin forzaje, sobre train+val.
- **B. Qué evidencia existe.**

| Flag | Variante repo (congelada) | P(fraude \| flag) | Variante sin forzaje | P(fraude \| flag) |
|---|---|---|---|---|
| `is_new_device` | 326 filas (217 fraude) | **0,6657** | 8.291 filas (861 fraude) | 0,1038 |
| `is_new_country` | 321 filas (204 fraude) | **0,6355** | 8.276 filas (845 fraude) | 0,1021 |
| `is_new_merchant` | 7.022 filas (649 fraude) | 0,0924 | 26.902 filas (1.910 fraude) | 0,0710 |

  Base de fraude de la población: 0,0550. Con forzaje, las flags se disparan en
  321-7.022 filas con precisión 0,64 / 0,64 / 0,09; sin forzaje se disparan en
  8.291-26.902 filas con precisión 0,07-0,10.

  El forzaje **no destruye** la señal: la *concentra*. Al exigir 5
  transacciones legítimas previas, el conjunto de entidades conocidas del usuario
  está estabilizado y "entidad nueva" pasa a significar algo (P(fraude) 0,64
  frente a 0,055 de base, un lift de 11,6 para `is_new_country`). El coste es de
  cobertura: solo 321 filas de 43.399 pueden activar la flag de país.

- **C. Qué problema intenta resolver.** Evitar afirmar "entidad desconocida"
  cuando en realidad no hay historial del usuario que permita judging (el
  comentario del código en `profiler.py:241-244` es explícito al respecto).
- **D. Qué limitación permanece.** Las tres flags cubren una fracción pequeña de
  las filas, y elalzamiento que aportan es puramente determinista: **0 filas
  legítimas** tienen país fuera de su conjunto típico y **0** tienen un device
  `D_NEW_*`. Un modelo real tendría ambas poblaciones.
- **E. Qué alternativa exists.** (i) Mantener el forzaje (es la decisión
  metodológicamente correcta) y medir el valor de las flags sobre datos reales;
  (ii) Sustituir el booleano por una variable continua ("número de entidades
  desconocidas") que degrada de forma suave en cold start.
- **F. Qué evidencia permitida elegir entre ambas.** Distribución real de
 legítimas nuevas entidades por usuario (frecuencia con la que un cliente legítimo
  compra en un comercio o país por primera vez) y PR-AUC de las flags en ese
  dataset.

---

## 5. Escalado de clases (`scale_pos_weight_mode=auto`)

### 5.1 Cálculo

`src/models/lgbm_model.py:90-97`: si `scale_pos_weight` es explícito, manda
él; si el modo es `sqrt`, `spw = sqrt(n_neg/n_pos)`; si el modo es `auto`,
`spw = n_neg/n_pos`. Valores efectivos medidos en `run.json`:

| Run | Modo | spw efectivo | Features | PR-AUC (`val_confirm`) |
|---|---|---|---|---|
| `e05` | `scale_pos_weight=1.0` explícito | 1,0000 | 25 | 0,795812 |
| `e15` | `sqrt` | 4,0933 | 22 | 0,834886 |
| `e06` | `auto` | 16,7551 | 25 | 0,824354 |
| `e16` | `auto` | 16,7551 | 22 (sin TE) | 0,800741 |
| `e17` | `auto` + cold | 16,7551 | 23 | 0,852167 |
| `e18` | `auto` + cold | 16,7551 | 19 | 0,851516 |

`n_neg = 28.668`, `n_pos = 1.711` sobre `train_fit`.

### 5.2 Efectos medidos

#### D-16 — El reweighting modifica el ranking, no solo la escala

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Comparación emparejada de las puntuaciones de e05 (spw=1)
  y e06 (spw=auto) sobre las mismas 3.064 filas de `val_confirm`.
- **B. Qué evidencia exists.** Correlación de rangos de Spearman **0,8178**;
  **18,05 % de los pares de filas quedan en orden discordante** al pasar de spw=1
  a spw=auto. El PR-AUC sube de 0,7958 a 0,8244 (+0,0285) y el ROC-AUC de
  0,9397 a 0,9562. Es decir, **la ventaja de e06 no proviene de mover el
  umbral** (cada run elige el suyo) sino de un cambio real en la función
  aprendida. Lo mismo ocurre al añadir el flag de cold start a e16: Spearman
  0,8637 y **13,58 % de pares discordantes**.
- **C. Qué problema intenta resolver.** Corregir el sesgo del modelo hacia la
  clase mayoritaria sin recurrir a submuestreo o sobremuestreo.
- **D. Qué limitación permanece.** El reweighting es una corrección de la
  *función de pérdida*, no de la escala de salida: aplicarlo no "arregla" la
  probabilidad y no puede compararse con una simple trans calibración monotónica.
  Además, en e16 el reweighting completo **empeora** el ranking (0,8007 frente a
  0,8349 de e15 con `sqrt`), lo que indica que su beneficio es condicional al
  conjunto de features, no universal.
- **E. Qué alternativa exists.** (i) `sqrt` (4,0933), que en este dataset es
  superior a `auto` cuando no hay TE; (ii) reweighting con evaluación de
  calibración posterior; (iii) submuestreo/sobremuestreo con calibración.
- **F. Qué evidencia permitían elegir entre ambas.** Comparar los tres modos con
  la misma arquitectura y con calibración (Platt/isotónica) aplicada después,
  midiendo Brier y PR-AUC.

#### D-17 — El reweighting deteriora la calibración

**Clasificación:** CONTRADICHO (respecto de la explicación del informe §9) ·
**Confianza:** Alta

- **A. Qué se hizo.** Curva de fiabilidad por deciles sobre `val_confirm` para
  e05, e06 y e18.
- **B. Qué evidencia existe.**

| Modelo | Probabilidad media | Tasa real | Brier | Último decil: media pred. / real |
|---|---|---|---|---|
| `e05` (spw = 1) | 0,0460 | 0,0509 | **0,0189** | 0,408 / 0,420 |
| `e06` (auto) | 0,0668 | 0,0509 | 0,0208 | 0,569 / 0,440 |
| `e18` (auto) | 0,0788 | 0,0509 | 0,0201 | 0,592 / 0,456 |

  El modelo **sin** reweighting es el mejor calibrado de los tres: su promedio
  predicho (0,0460) es el más próximo a la tasa real (0,0509) y el decil alto
  está casi calibrado (0,408 frente a 0,420). Los modelos con `auto`
  **sobrestiman** de forma sistemática: e18 predice 0,0788 de media frente a
  una tasa real de 0,0509 (+55 %), y en el decil alto 0,592 frente a 0,456.
- **C. Qué problema intenta resolver.** El reweighting busca prioritizar la
  clase minoritaria en la clasificación, no producir probabilidades honestas.
- **D. Qué limitación permanece.** El informe §9 atribuye el peor resultado de e05
  a que "sin `scale_pos_weight` el modelo no está calibrado para la clase
  minoritaria". **La medición contradice esa explicación**: e05 es el mejor
  calibrado de los tres. La inferioridad de e05 se explica por el cambio de
  ranking (D-16) y por la escala (D-18), no por la calibración. La conclusión
  del informe ("el reweighting `sqrt` de producción es correcto") no se deduce
  del argumento que lo acompaña.
- **E. Qué alternativa exists.** (i) Mantener `auto` y calibrar la salida
  (Platt o isotónica) sobre `val_select`; (ii) usar `sqrt`; (iii) usar `auto` y
  declarar explícitamente que la salida es un *score de priorización*, no una
  probabilidad, y renombrar en consecuencia.
- **F. Qué evidencia permitida elegir entre ambas.** Brier y curva de fiabilidad
  después de calibrar cada variante sobre `val_select`, con `val_confirm` como
  verificación.

#### D-18 — El reweighting desplaza el umbral operativo un orden de magnitud

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Umbral de mínimo coste elegido por cada run en
  `val_select` y evaluación de `val_confirm` en ese umbral y en 0,50 fijo.
- **B. Qué evidencia existe.**

| Run | spw | Umbral de coste | Coste en `val_confirm` | Coste a umbral fijo 0,50 |
|---|---|---|---|---|
| `e05` | 1 | 0,008069 | $5.610 | $9.065 (P 0,881 / R 0,615) |
| `e06` | 16,76 | 0,028634 | $4.420 | $5.915 (P 0,733 / R 0,756) |
| `e15` | 4,09 | 0,084607 | $3.325 | $7.530 (P 0,748 / R 0,686) |
| `e16` | 16,76 | 0,121303 | $3.805 | **$22.650** (R 0,032) |
| `e17` | 16,76 | 0,104056 | $3.260 | $4.760 (P 0,708 / R 0,808) |
| `e18` | 16,76 | 0,141314 | $3.195 | $4.740 (P 0,724 / R 0,808) |

- **C. Qué problema intenta resolver.** Declarar un punto de operación
  reproducible entre arquitecturas.
- **D. Qué limitación permanece.** El umbral de producción vigente
  (`artifacts/3.0.0/thresholds.json`, versión 3.1.1: `critical = 0,50`,
  `high = 0,25`, `medium = 0,05`) **solo es interpretable junto con la escala de
  probabilidades de su propio modelo**. e16, con el mismo `auto`, a umbral 0,50
  detecta 5 de 156 frauds (recall 0,032) y cuesta $22.650. La comparison
  inter-arquitecturas del informe usa, correctamente, umbrales propios, pero la
  recomendación final (e18 como candidato a desplegar) convive con una política
  de umbrales que no se ha reajustado para su escala: e18 a 0,50 da P 0,724 /
  R 0,808 / FPR 0,0165, frente a P 0,519 / R 0,891 / FPR 0,0444 en su umbral
  óptimo. Son dos puntos de operación muy distintos (174 frente a 268 alertas),
  y el propio informe lo reconoce como "coste de la decisión" sin cuantificarlo
  por separado.
- **E. Qué alternativa exists.** (i) Publicar el punto de operación con
  calibración explícita (Platt) de modo que 0,50 signifique lo mismo en todas las
  arquitecturas; (ii)(versionar la política de umbrales junto con el modelo, que
  es lo que ya hace `thresholds.json`; (iii) comparar arquitecturas con
  calibración común en lugar de umbrales propios.
- **F. Qué evidencia permitida elegir entre ambas.** Coste y alertas de e18 a
  0,50 frente a su umbral óptimo, y de las alternativas calibradas, sobre
  `val_confirm` y sobre la política de umbrales vigente.

---

## 6. Contrato de features

### 6.1 Reconstrucción exacta

**A. Qué se hizo.** Se reconstruyó el conjunto de e18 desde su configuración y
sus manifiestos reales, y se aplicó el bundle congelado del run a las
particiones de validación.

**B. Qué evidencia existe.**

- `run.json` → `features.excluded = [tx_count_5min, tx_count_1h,
  amount_sum_1h, is_duplicate_candidate, country_encoded, merchant_target_enc,
  device_target_enc]`, `features.extras = [is_cold_start]`,
  `features.n_features = 19`.
- `feature_config.json` → `feature_list` de **19** nombres, en el mismo orden.
- `model.joblib` → `feature_names` = los mismos **19** nombres, mismo orden.
- Reconstrucción aritmética (`src/experiment_lab/config.py:195-202`):
  `MODEL_FEATURES` (25) − 7 exclusiones + 1 extra = **19**.
- El bundle congelado transforma `val` a un frame de **19 columnas** en ese
  orden exacto (`matches_feature_config_order = true`), y las puntuaciones
  recomputadas coinciden con `predictions_val.csv` con desviación máxima
  1,11 × 10⁻¹⁶.

#### D-19 — La discrepancia "19 vs 21 features": el 21 pertenece a `e13`

**Clasificación:** CONTRADICHO · **Confianza:** Alta

- **A. Qué se hizo.** Se buscó el origen del número 21 en los manifiestos de
  todos los runs.
- **B. Qué evidencia existe.** `e13_abl_drop_dead_velocity__46b02421ad35` tiene
  `features.n_features = 21`: es la baseline de 25 menos las 4 features de
  velocity (`tx_count_5min`, `tx_count_1h`, `amount_sum_1h`,
  `is_duplicate_candidate`), **sin** retirar los target encodings y **sin** añadir
  `is_cold_start`. e18 excluye además los tres codificados y añade el flag de
  cold start: 25 − 7 + 1 = **19**. No existe ningún artefacto de e18 con 21
  features.
- **C. Qué problema intenta resolver.** Documentar el tamaño del modelo
  candidato.
- **D. Qué limitación permanece.** La cifra "21 features" del informe (§10,
  candidato A) no corresponde a e18; describe e13. La consecuencia práctica es
  que la afirmación "pipeline más simple" está cuantificada sobre una base
  equivocada: e18 no es 21 features sino 19, y su lista incluye una feature
  (`is_cold_start`) que **no existe en el pipeline de serving actual** (D-20).
- **E. Qué alternativa existe.** (i) Corregir la cifra a 19; (ii) publicar el
  conjunto de features nominal de e18 junto al número, que es lo que permite
  auditar.
- **F. Qué evidencia permitida elegir entre ambas.** No aplica: la evidencia es
  determinista y ya está identificada.

#### D-20 — Entrenamiento e inferencia **no** comparten contrato: e18 no es servible tal cual

**Clasificación:** CONTRADICHO (respecto de "un único modelo, pipeline más
simple") · **Confianza:** Alta

- **A. Qué se hizo.** Se reprodujo la construcción del vector de inferencia con
  `build_feature_vector_inference` (la misma función que usa el servicio) y se
  intentó aplicar el modelo de e18.

- **B. Qué evidencia existe.**
  - `src/features/feature_pipeline.py:34-65` define `MODEL_FEATURES` con **25**
    columnas; `artifacts/3.0.0/feature_config.json` confirma las mismas 25.
  - El vector de inferencia tiene **25 columnas** y **no contiene `is_cold_start`**
    (la feature no existe en `MODEL_FEATURES`; en el servicio el flag solo se usa
    para el motor de fusión de riesgo, `service.py:160`).
  - El modelo de e18 espera **19** columnas. La llamada falla con
    `LightGBMError: The number of features in data (25) is not the same as it was
    in training data (19)`.
  - Además, el orden difiere: el vector de serving intercala velocity y
    codificados que e18 no usa, y añade `is_cold_start` al final.
  - El servicio **sí** conserva `is_duplicate_candidate` (lo calcula en
    `service.py:182-193` a partir del historial) mientras que
    `build_feature_vector_inference` lo fija a 0,0 (`feature_pipeline.py:140`) y
    lo sobrescribe después (`service.py:226-228`): la feature tiene dos fuentes
    de verdad.
- **C. Qué problema intenta resolver.** El informe presenta e18 como
  "un único modelo, pipeline más simple", implicando que es desplegable con el
  servicio actual.
- **D. Qué limitación permanece.** Desplegar e18 exige: (i) extender
  `MODEL_FEATURES` con `is_cold_start` y reordenar las 19 columnas; (ii)
  modificar `build_feature_vector_inference` para producir ese orden; (iii)
  garantizar que la semántica de `is_cold_start` en serving sea la que el
  modelo espera (y hoy no lo es, D-12); (iv) decidir qué hacer con las 7
  columnas que el modelo ya no usa. Nada de esto está hecho ni documentado en el
  informe, que no lo menciona como requisito del candidato.
- **E. Qué alternativa exists.** (i) Publicar un `feature_contract.json`
  versionado por run, consumido tanto por el trainer como por el servicio
  (patrón ya presente en el laboratorio: `feature_config.json`); (ii) hacer que
  el servicio valide el contrato al cargar el modelo y falle de forma explícita
  si no coincide.
- **F. Qué evidencia permitida elegir entre ambas.** Un test de contrato que
  construya el vector de inferencia con los artefactos de un run y verifique
  que `model.predict_proba` responde sin error.

#### D-21 — La capacidad de gain de e18 está mal distribuida respecto a la señal medible

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **A. Qué se hizo.** Se cruzó el gain por feature de e18
  (`feature_importances.csv`, share) con el PR-AUC individual de cada feature
  en `val_confirm` (base 0,0509).

- **B. Qué evidencia exists.**

| Feature | Gain e18 | PR-AUC individual (val_confirm) | Valor en validación |
|---|---|---|---|
| `amount_log` | 18,22 % | 0,3031 | informativo |
| `hour_cos` | 16,06 % | 0,3838 | informativo (artefacto horario) |
| **`tx_count_24h`** | **9,89 %** | 0,0509 | **constante 0** |
| **`unique_merchants_24h`** | **8,32 %** | 0,0509 | **constante 0** |
| `amount_ratio_to_avg` | 8,22 % | 0,2397 | informativo |
| `hour_sin` | 7,86 % | 0,1558 | informativo (artefacto horario) |
| `is_night` | 7,19 % | 0,4155 | informativo (artefacto horario) |
| `amount_z_score` | 5,88 % | 0,3961 | informativo |
| **`days_since_last_tx`** | **4,48 %** | 0,0515 | ruido |
| `user_avg_amount_30d` | 3,11 % | 0,0587 | marginal |
| `is_new_device` | 2,72 % | 0,1572 | informativo (35 filas) |
| `is_new_country` | 2,44 % | 0,1897 | informativo (44 filas) |
| `user_std_amount_30d` | 2,03 % | 0,0528 | marginal |
| **`user_tx_count_30d`** | **1,44 %** | 0,0510 | ruido |
| **`day_of_week`** | **1,20 %** | 0,0497 | ruido |
| `is_cold_start` | 0,65 % | 0,0527 | sin señal aislada |
| `is_new_merchant` | 0,17 % | 0,0689 | marginal |
| `is_weekend` | 0,09 % | 0,0543 | ruido |
| `unique_countries_24h` | 0,02 % | 0,0509 | constante 0 |

  **El 18,21 % del gain se reparte entre dos features constantes en validación**;
  un 7,13 % adicional va a tres features sin señal medible
  (`days_since_last_tx`, `user_tx_count_30d`, `day_of_week`); y un 14,98 % va a
  las tres features horarias, cuya señal es un artefacto determinista del
  generador (D-02). Las features con señal causal defendible
  (`is_new_device`, `is_new_country`, `amount_z_score`, `amount_ratio_to_avg`)
  suman el 20,65 %.

- **C. Qué problema intenta resolver.** Un modelo compacto con pocas features y
  buen rendimiento agregado.
- **D. Qué limitación permanece.** El modelo aprende a partir de features que en
  el momento de la evaluación no existen, y reserva su mayor capacidad para
  señales que no seAssertion generalizarían fuera del generador. El PR-AUC
  agregado de 0,8515 no es una medida de capacidad antifraude: es una medida de
  la capacidad de reproducir las reglas del generador más el acierto en las
  105 filas nocturnas deterministas.
- **E. Qué alternativa exists.** (i) Reportar, junto al PR-AUC agregado, el PR-AUC
  por segmento y el PR-AUC de las features con señal defendible; (ii) reentrenar
  sin las features constantes y sin las horarias para medir el suelo real del
  modelo; (iii) un modelo baseline con solo importe + hora + nuevas entidades.
- **F. Qué evidencia permitida elegir entre ambas.** PR-AUC y coste de un modelo
  mínimo (5-7 features sin artifacts) frente a e18 sobre `val_confirm` y sobre
  un dataset con soporte horario legítimo completo.

---

## 7. Valoración de la validez de las features de e18 fuera del generador sintético

### 7.1 Resumen por feature

| Feature | Mecanismo | ¿La señal existe fuera del generador? | Base de la valoración |
|---|---|---|---|
| `is_night`, `hour_sin`, `hour_cos` | Franja horaria | **Parcialmente.** El phenomenon (fraude nocturno) es real, pero en este dataset la separación de soportes es artificial y no produce falsos positivos. | 0 legítimas en 01:00-05:59; PR-AUC 0,4155 / 0,3838 / 0,1558 |
| `amount_log`, `amount_z_score`, `amount_ratio_to_avg` | Desviación de monto respecto al perfil | **Sí, en principio.** Es el mecanismo más transferible: el generador usa multiplicadores 5-20× (patrón `high_amount`) y ≈3× (ráfagas). En producción el multiplicador y la línea base son otros. | PR-AUC 0,3031 / 0,3961 / 0,2397; ratio mediano fraude 2,55 vs legítimo 1,00 |
| `is_new_device` | Dispositivo no visto | **Sí, con matiz.** La detección de dispositivo nuevo es un patrón real, pero aquí la señal es binaria y determinista (0 legítimas con `D_NEW_*`). El forzaje de cold start hace que solo 326 filas puedan activarla. | P(fraude \| flag) 0,6657 con 217 filas; 0 legítimas con `D_NEW_*` |
| `is_new_country` | País no visto | **Sí, con matiz mayor.** "País que el usuario nunca ha usado" es plausible en fraude real, pero en este generador es un separador perfecto (0/41.014). | P(fraude \| flag) 0,6355 con 204 filas; 0 legítimas |
| `is_new_merchant` | Comercio no visto | **Parcialmente.** 649 filas con precisión 0,0924 (lift 1,68). El primer uso de un comercio legítimo es frecuente → en datos reales la precisión sería aún menor. | 6.373 filas legítimas también marcadas |
| `user_avg_amount_30d`, `user_std_amount_30d`, `user_tx_count_30d`, `days_since_last_tx` | Perfil de actividad | **Marginal.** Tres de las cuatro no tienen señal medible. | PR-AUC 0,0587 / 0,0528 / 0,0510 / 0,0515 |
| `is_cold_start` | Régimen de fiabilidad del perfil | **Sí como mecanismo, no como factor de riesgo.** El lift de fraude es 1,00. Su valor es operativo (saber que el modelo va ciego), y eso es una información legítima en producción, pero no es "detección de fraude en usuarios nuevos". | lift 0,998 en val; PR-AUC aislado 0,0527; 66,5 % del coste en ese segmento |
| `tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h` | Actividad reciente | **Teóricamente sí, pero aquí no son medibles:** constantes cero en validación y con 18,2 % del gain. | 0,00 % de filas no nulas en val |
| `tx_count_5min`, `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate` | Ráfaga / duplicados | **Sí para las tres primeras** (señales con PR-AUC 0,38-0,40 bajo semántica online) y **no para la cuarta** (0 activaciones). La eliminación de e18 se decidió sin evidencia midible. | PR-AUC online 0,4012 / 0,3803 / 0,3922; `is_duplicate_candidate` 0 filas |
| `country_encoded`, `merchant_target_enc`, `device_target_enc` | Codificaciones | **No en su forma actual.** El TE es inestable entre train e inferencia (100 % de filas cambian de valor), mezcla futuro en entrenamiento (81,2 %) y su valor más alto no es reproducible en serving. `country_encoded` es un ordinal alfabético. | 100 % filas con Δ≠0; 81,2 % con soporte futuro; PR-AUC 0,0547-0,0672 |

### 7.2 Valoración global

**Lo que la evidencia sostiene.** La arquitectura e18 es un modelo *funcional*
sobre este dataset: reconstruye exactamente la matriz con la que se entrenó,
supera al baseline en las métricas declaradas y su ventaja se reproduce con
bootstrap pareado. Eso está verificado.

**Lo que la evidencia no sostiene.** Que esas métricas midan capacidad antifraude
transferible. Tres razones independientes, cada una medida:

1. **La etiqueta es una función del propio conjunto de variables** (D-01). El
   99,46 % del fraude lleva al menos una firma determinista y ninguna clase
   legítima comparte esas firmas. Un modelo que aprenda las firmas del generador
   tendrá exactamente el rendimiento observado.
2. **La mitad del fraude (48,05 %) es de un patrón que el modelo solo ve por el
   monto** (ráfagas: 0,0 % de device nuevo, 0,8 % de país inusual, y solo el
   16,8 % por encima de 5×), y las features que lo identifican directamente
   (velocity) son constantes cero en la evaluación del laboratorio (D-09).
3. **El rendimiento se concentra en 105 filas deterministas**: `is_night = 1`
   aporta PR-AUC 1,0000 en su subconjunto y la mitad del gain del modelo; fuera
   de ese subconjunto el PR-AUC del modelo cae a 0,5320 y se genera el 98,1 %
   del coste.

**Lo que sí es transferible, con matices.** Las features de desviación de monto
(`amount_z_score`, `amount_ratio_to_avg`) y las de entidad no vista
(`is_new_device`, `is_new_country`) responden a mecanismos reales de fraude y
mantienen aquí un lift de 11-18× sobre la base, pero su cobertura es diminuta
(35-321 filas en `val_confirm`) y su precisión depende de que la población
legítima no comparta esos rasgos, cosa que en este dataset es exactamente lo que
ocurre y en producción no.

**Lo que no es transferible.** El indicador horario, las codificaciones en su
forma actual, y la assumption de que `is_cold_start` es un factor de riesgo. El
flag de cold start sí es una pieza de información operativa válida —"este modelo
no tiene perfil de este usuario"— y el hecho de que concentre el 66,5 % del coste
es precisamente el argumento a su favor: es el punto donde el sistema pierde
capacidad y donde un producto real necesitaría otras señales (reputación de
dispositivo, grafo de cuentas, velocity real, revisión manual).

**Estado del contrato.** e18, tal como está, **no es desplegable** con el
servicio actual (D-20): el vector de inferencia tiene 25 columnas y el modelo
espera 19, y `is_cold_start` no existe en la ruta de serving. Ninguna de las tres
entradas del informe (19/21 features, velocity reproducible o no, definición de
cold start) refleja el estado ejecutable del sistema.

### 7.3 Veredicto por decisión de diseño de e18

| Decisión | Juicio | Motivo |
|---|---|---|
| Eliminar target encodings de alta cardinalidad | **Correcta, y mejor justificada de lo que el informe argumentó.** El motivo real no es el artefacto `D_NEW_*` (que solo afecta a 369 filas de `train_fit`) sino la inestabilidad estructural del TE: 100 % de filas cambian de valor entre train e inferencia, 81,2 % del soporte mira al futuro y el valor máximo no es reproducible. | D-04, D-05, D-06, D-15 |
| Eliminar las features de velocity | **Sin base empírica.** La decisión se tomó sobre features que eran constantes cero en el conjunto de evaluación; no hay evidencia de que su pérdida sea irrelevante (su semántica online alcanza PR-AUC 0,40). La premisa del informe (no reproducibles tras reinicio) es falsa. | D-09, D-10, D-11 |
| Incorporar `is_cold_start` | **Mecanismo útil, interpretación errónea.** No es un factor de riesgo (lift 1,00); es un indicador de fiabilidad del perfil, y como tal rinde (PR-AUC de 0,64 en cold frente a 0,94 en warm). Pero se entrena con una semántica, se valida con otra y se serviría con una tercera. | D-12, D-13, D-14 |
| `scale_pos_weight_mode=auto` | **Defendible como ajuste de ranking, no como calibración.** Cambia el ranking (18,05 % de pares discordantes frente a spw=1), desplaza el umbral operativo ×17 y empeora la calibración (media predicha 0,0788 frente a tasa real 0,0509). | D-16, D-17, D-18 |
| Reducir 25 → 19 features | **Coherente con el principio, mal cuantificada en el informe (dice 21) y sin resolver el contrato de serving.** Además, 3 de las 19 conservadas son constantes en validación y concentran el 18,2 % del gain. | D-19, D-20, D-21 |

---

## 8. Preguntas abiertas y experimentos mínimos propuestos

Ningún experimento se ha ejecutado. Todos los siguientes son los **mínimos**
necesarios para cerrar la incertidumbre correspondiente.

| # | Pregunta | Experimento mínimo | Métrica de decisión |
|---|---|---|---|
| P-01 | ¿Cuánto de la ventaja de e18 sobrevive a un dataset con soporte horario legítimo completo? | Regenerar el dataset con una única modificación: permitir horas 0-6 en el rango horario legítimo (`generate_synthetic.py:99`), manteniendo seed 42. Reejecutar e01, e15, e17 y e18 con el mismo arnés. | ΔPR-AUC(e18 − e01) en el dataset original vs. en el modificado. Si el delta seReduce más de un 50 %, el rendimiento de e18 depende del artefacto horario. |
| P-02 | ¿Qué parte del valor de la velocity se recupera con semántica online? | Modificar el arnés para que la velocidad de validación se calcule con el historial en línea (filas previas de la propia partición), sin tocar el generador. Reejecutar e17 (con velocity) y e18 (sin velocity). | ΔPR-AUC entre las dos, y PR-AUC individual de `tx_count_5min` online (0,4012 es el valor esperado). |
| P-03 | ¿La ganancia de `is_cold_start` es información de riesgo o efecto de régimen? | Añadir a e16 una variable binaria **aleatoria** con la misma distribución marginal que `is_cold_start` (964/3.064 en val), sin relación con la etiqueta, y reentrenar con la misma semilla. | Si el PR-AUC sube de 0,8007 a un valor cercano a 0,8522, la ganancia no procede de información de riesgo sino de capacidad de interacción. |
| P-04 | ¿Cuánto cuesta la desalineación OOF↔full-fit? | Reentrenar e01 con el encoder full-fit en train y val (mismo modelo, misma semilla) y, en segundo término, con OOF forward-chaining. | ΔPR-AUC y Δcoste; además, diferencia de estabilidad entre `val_select` y `val_confirm`. |
| P-05 | ¿Es reproducible la performance de e18 con un contrato de features ejecutable? | Publicar un `feature_contract.json` de 19 features, extender `build_feature_vector_inference` para producir ese orden y verificar que `model.predict_proba` responde sin error. | Test de contrato en verde y diferencia nula de predicciones sobre las mismas filas. |
| P-06 | ¿La calibración sobrevive a la calibración explícita? | Ajustar Platt o isotónica sobre `val_select` para e05, e06 y e18, y evaluar Brier y coste en `val_confirm` con el umbral de coste recalculado. | Brier, curva de fiabilidad y coste; objetivo: Brier ≤ 0,0190 (el de e05 sin reweighting) manteniendo el coste de e18. |
| P-07 | ¿Cuánto de la ventaja de e18 depende de la ventana de 24 h del generador? | Reejecutar e18 y e15 con el umbral de `is_cold_start` en 1, 3, 5 y 10 transacciones, y con el flag definido por ventana de 30 días. | Sensibilidad del PR-AUC y del coste al umbral; si el resultado es plano, el umbral de 5 no está justificado por los datos. |
| P-08 | ¿Funciona la arquitectura confeatures que no dependan del generador? | Reentrenar e18 con un subconjunto mínimo: `amount_log`, `amount_z_score`, `amount_ratio_to_avg`, `is_new_device`, `is_new_country`, `is_cold_start`. | PR-AUC y coste: es el "suelo real" del modelo; la diferencia con e18 cuantifica el aporte de los artefactos. |

---

## Anexo A — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| Partición test utilizada | No. El marco de análisis se construyó con `build_lab_split` y se conservaron solo `train` + `val` (43.399 de 51.058 filas). |
| Modelos entrenados | Ninguno. Solo `predict_proba` sobre modelos congelados. |
| Archivos del repositorio modificados | Ninguno por esta auditoría. `git status` muestra modificaciones preexistentes en `fraud_detection_ml/` (`data/generate_synthetic.py`, `src/behavioral/profiler.py`, `src/inference/service.py`, `train.py` y otros) que son estado previo del working tree y no proceden de esta auditoría; el diff de `generate_synthetic.py` afecta únicamente a `main()` (escritura de metadatos) y **no toca la lógica de generación de etiquetas** auditada en §1. Los scripts están en `%TEMP%\opencode`. |
| Generador modificado | No. |
| Fidelidad de la reconstrucción | Las puntuaciones recomputadas de e18 coinciden con `predictions_val.csv` con desviación máxima 1,11 × 10⁻¹⁶ (0 filas > 1e-9). |
| Informe auditado | `docs/ml/experimentos-arquitectura-v32.md` no ha sido modificado por esta auditoría. |

## Anexo B — Índice de hallazgos

| Id | Hallazgo | Clasificación | Confianza |
|---|---|---|---|
| D-01 | La etiqueta es una función determinista de las variables que el modelo lee | VERIFICADO | Alta |
| D-02 | `is_night` separa por soporte horario disjoint (0 legítimas en 1-5 h) | VERIFICADO / CONTRADICHO (como riesgo) | Alta |
| D-03 | `is_duplicate_candidate` se activa en 0 de 43.399 filas | VERIFICADO | Alta |
| D-04 | 100 % de las filas de train cambian de valor TE entre OOF y full-fit | VERIFICADO | Alta |
| D-05 | Categoría singleton fraudulenta ⇒ TE = 2,52× la media global; irreproducible en serving | VERIFICADO | Alta |
| D-06 | El OOF alejadizo usa etiquetas futuras en el 81,2 % de las filas | VERIFICADO | Alta |
| D-07 | `country_encoded` es un ordinal alfabético (20 categorías) | VERIFICADO | Alta |
| D-08 | Los tres codificados tienen PR-AUC individual ≤ 0,0672 con 31-38 % del gain | VERIFICADO | Alta |
| D-09 | Las features de velocity son constantes cero en toda la validación del laboratorio | CONTRADICHO | Alta |
| D-10 | El estado de velocity **sí** persiste entre reinicios (4.995 usuarios con historial) | CONTRADICHO | Alta |
| D-11 | e18 conserva 3 features de velocity constantes que concentran el 18,2 % del gain | VERIFICADO | Alta |
| D-12 | `is_cold_start` tiene tres semánticas distintas (69,3 % / 32,5 % / 28,7 % de filas cold) | VERIFICADO | Alta |
| D-13 | El cold start no identifica usuarios más arriesgados (lift 0,998) | CONTRADICHO | Alta |
| D-14 | El 66,5 % del coste de e18 se genera en el segmento cold; el 98,1 % en `is_night = 0` | VERIFICADO | Alta |
| D-15 | El forzaje de cold start concentra (no destruye) la señal de `is_new_*` (lift 11,6) | VERIFICADO | Alta |
| D-16 | El reweighting cambia el ranking (18,05 % de pares discordantes) | VERIFICADO | Alta |
| D-17 | El reweighting empeora la calibración; e05 es el mejor calibrado | CONTRADICHO | Alta |
| D-18 | El reweighting desplaza el umbral operativo ×17 y vuelve 0,50 no interpretable entre modelos | VERIFICADO | Alta |
| D-19 | El "21 features" del informe corresponde a `e13`, no a `e18` (19) | CONTRADICHO | Alta |
| D-20 | e18 no es servible con el pipeline actual (25 columnas vs 19; falta `is_cold_start`) | CONTRADICHO | Alta |
| D-21 | El 18,2 % del gain de e18 está en features constantes en validación | VERIFICADO | Alta |

## Anexo C — Nota sobre el alcance de esta auditoría

Este documento audita **variables, mecanismos de etiquetado y contrato de
features**. No evalúa el rendimiento comparativo de las 34 corridas, la
significación estadística ni las conclusiones de fusión, que fueron objeto de
`docs/ml/independent_architecture_audit.md`. Cuando aquí se cita una métrica
del informe es para contrastarla con la medición de feature, no para
reevaluar la matriz de resultados.
