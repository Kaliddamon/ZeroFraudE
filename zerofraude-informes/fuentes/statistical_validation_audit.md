# Auditoría de validación estadística — protocolo de comparación de las 34 corridas (ZeroFraudE)

**Tipo de documento:** auditoría independiente de la metodología de comparación
experimental: particiones, inferencia, multiplicidad, métricas y umbrales.
**Objeto auditado:** el protocolo de las 34 corridas de
`fraud_detection_ml/experiments/lab_runs/` (18 supervisadas + 16 de fusión) y su
presentación en `docs/ml/experimentos-arquitectura-v32.md`.
**Fecha:** 2026-11-12.
**Perfil:** investigador senior en Statistical Learning, inferencia para modelos
desbalanceados y diseño de experimentos comparativos.

> **Nota de alcance.** Esta auditoría no repite la verificación numérica de las
> tablas del informe (ya realizada en `docs/ml/independent_architecture_audit.md`,
> ~700 celdas, 0 diferencias) ni la auditoría de variables
> (`docs/ml/feature_engineering_and_leakage_audit.md`). Aquí lo que se audita es
> **el procedimiento estadístico**: qué se puede y qué no se puede concluir a
> partir del protocolo ejecutado, con qué nivel de error tipo I y con qué
> cobertura.

---

## 0. Alcance, método y autolimitaciones

### 0.1 Qué se hizo

1. Lectura íntegra de la infraestructura de evaluación:
   `src/experiment_lab/metrics.py`, `program.py`, `report.py`, `fusion.py`,
   `oof.py`, `splits.py`, `config.py` y `src/evaluation/metrics.py`.
2. Reconstrucción de las particiones con el código del repositorio y auditoría
   de las 34 corridas (qué se ajustó dónde, qué partición se usó para qué).
3. Reproducción exacta del bootstrap implementado, con la semilla 42, y
   medición de su estabilidad con 20 semillas adicionales.
4. Recálculo, **en solo lectura y sobre las predicciones ya persistidas**, de:
   intervalos simultáneos de la familia de 33 comparaciones (método max-T /
   Westfall–Young), corrección de Holm y Bonferroni, jackknife por cluster
   (2.300 usuarios), bootstrap por bloques diarios (10 días), leave-one-day-out,
   comparaciones pareadas directas entre los tres candidatos y cuantificación del optimismo
   de la selección retrospectiva de umbrales (200 medias aleatorias).
5. Cotejo de cada definición de métrica entre el código y la práctica habitual.

### 0.2 Qué NO se hizo (restricciones respetadas)

| Restricción | Cumplimiento |
|---|---|
| No utilizar test | El marco de análisis se construyó con `build_lab_split`, que devuelve el frame de test sellado y no lo materializa. Ningún script leyó filas de test: se verificó que las 34 predicciones cubren exactamente `val_select` ∪ `val_confirm` (0 filas fuera de `val`). |
| No recalibrar modelos | Ninguna calibración (Platt, isotónica) fue aplicada. El meta-modelo de `s08` se leyó tal como está persistido. |
| No modificar umbrales | Todos los umbrales se leen de `metrics.json` / `predictions_val.csv`. El bootstrap de coste usa la bandera persistida `alert_at_selected`, que es exactamente la decisión del runner. |
| No ejecutar nuevos experimentos | No se entrenó ningún modelo. El único cálculo nuevo es bootstrap/jackknife **sobre predicciones ya existentes**, que es re-análisis de datos, no un experimento del laboratorio. |
| No inventar valores p | Todos los números proceden de remuestreos sobre datos reales. Cuando una magnitud no puede acotarse con los artefactos, se declara NO VERIFICABLE. |
| No presentar una proporción bootstrap como certeza | §C (D-09) y §B (D-07) formulan explícitamente qué es `p_improvement` y qué no es. |

### 0.3 Reproducibilidad

Scripts en `C:\Users\CRIST\AppData\Local\Temp\opencode\` (fuera del repositorio):

| Script | Objeto | Salida |
|---|---|---|
| `sv1_partitions_bootstrap.py` | Particiones, auditoría de las 34 corridas, estructura de clusters, reproducción y estabilidad del bootstrap, esquemas de remuestreo alternativos | `sv1_results.json` |
| `sv2_multiples_thresholds.py` | Familia de 33 comparaciones, pares entre candidatos, umbrales retrospectivos vs honestos, definiciones de métricas, cobertura de entrenamiento | `sv2_results.json` |
| `sv2b_holm.py` | Corrección de multiplicidad (Holm y Bonferroni), con separación PR-AUC / coste | (integrado en `sv2_results.json`) |
| `sv3_dependence_optimism.py` | Jackknife por usuario, leave-one-day-out, optimismo de la selección de umbral, sensibilidad de P@K | `sv3_results.json` |
| `sv4_selection.py` | Bootstrap conjunto de la familia, intervalos simultáneos max-T, frecuencias de selección (winner's curse) | `sv4_results.json` |

**Control de fidelidad.** La reproducción con semilla 42 del código del
repositorio devuelve exactamente los valores publicados por el informe:
ΔPR-AUC = 0,0352906 con IC [0,0094324, 0,0668714] y proporción 0,9967
(publicado: +0,0353, [+0,0094, +0,0669], P = 0,997); Δcoste = $1.365 con IC
[$249,63, $2.360,37] y proporción 0,995 (publicado: −$1.365, [$250, $2.360],
P = 0.995). Toda la re-análisis posterior es, por tanto, consistente con el
código real.

### 0.4 Clasificaciones

- **VERIFICADO** — código y medición coinciden; el dato es reproducible.
- **PARCIALMENTE VERIFICADO** — el mecanismo existe; la magnitud no se acota con
  los artefactos disponibles.
- **NO VERIFICABLE** — requiere un experimento no realizado.
- **CONTRADICHO** — la afirmación auditada se opone al código o a los datos.

Confianza: **Alta** (código + medición numérica), **Media** (solo código o solo
artefacto), **Baja** (solo inferencia).

---

## A. Validez del protocolo

### D-01 · El protocolo de ajuste no toca `val_confirm` en ninguna de las 34 corridas

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se auditó el artefacto de cada corrida y el código que la
  produce, buscando cualquier uso de la partición de confirmación en el ajuste
  de transformadores, pesos, umbrales o modelos.
- **Evidencia.**
  - Las 34 corridas registran `thresholds.selection_partition = "val_select"`,
    `thresholds.confirmation_partition = "val_confirm"` y `test.status = "sealed"`.
  - `predictions_val.csv` contiene exactamente las filas de `val_select` y
    `val_confirm` (3.064 + 4.595 = 7.659) en las 34 corridas; **0 filas** fuera de
    `val`, **0 filas** de test.
  - Los pesos de fusión (`s03`, `s04`, `s05`) se eligen minimizando el coste en
    `val_select` (`fusion.py:396-428`); la ECDF de `s07` se ajusta solo con
    `val_select` (`fusion.py:457-470`); el meta-modelo de `s08` se ajusta sobre el
    **OOF temporal de `train`** (23.820 predicciones) y nunca sobre validación
    (`fusion.py:483-525`, `oof.py:109-206`), con verificación explícita de que el
    OOF no contiene filas de validación (`fusion.py:340-341`).
  - El umbral de cada modelo se elige con `lab_metrics.select_threshold` sobre
    la tabla de umbrales de `val_select` (`fusion.py:695-698`,
    `runner` equivalente), con desempate determinista.
- **Qué problema resuelve.** Permitir que `val_confirm` funcione como
  partición de confirmación y no como un segundo conjunto de ajuste.
- **Qué limitación permanece.** Ninguna en este punto: la separación entre
  *ajuste* y *confirmación* es correcta y está implementada.
- **Alternativa.** No procede: el diseño actual es el adecuado.
- **Evidencia para decidir.** No procede.

> **Consecuencia directa:** la separación "no hay fuga de `val_confirm` hacia los
> estimadores" es **VERIFICADA**. El problema de este estudio no es de
> contaminación del ajuste, sino de **uso de `val_confirm` para seleccionar**,
> que se trata en §B.

### D-02 · Las particiones se reconstruyen exactamente y son temporalmente ordenadas

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Reconstrucción con `build_lab_split` y verificación contra los
  artefactos de las 34 corridas.
- **Evidencia.**

| Partición | Filas | Fraudes | Verificación |
|---|---|---|---|
| Total | 51.058 | 2.808 | — |
| `train` | 35.740 | — | `train_fit` + `train_tail` |
| ↳ `train_fit` | 30.379 | 1.711 | ajuste de transformadores y modelo |
| ↳ `train_tail` | 5.361 | — | early stopping (15 % final) |
| `val` | 7.659 | 382 | `val_select` + `val_confirm` |
| ↳ `val_select` | 4.595 | 226 | selección de umbrales y pesos |
| ↳ `val_confirm` | 3.064 | 156 | confirmación |
| `test` | 7.659 | — | **sellado, 0 filas materializadas** |

  - Frontera temporal: `train_fit` termina el 2023-03-31 13:17:24 y `val`
    empieza el 2023-04-16 07:51:32 → **15,77 días de hueco**; `train` termina
    14,4 minutos antes de que empiece `val`.
  - Las 34 corridas comparten el mismo dataset (SHA-256 `c031d4b8b458aa76…`), la
    misma semilla (42) y el mismo `val_confirm` (3.064 filas / 156 fraudes).
  - El hueco de 15,77 días es la causa de que las features de velocity sean
    constantes en validación (hallazgo D-09 de
    `docs/ml/feature_engineering_and_leakage_audit.md`): es un hecho temporal,
    no un defecto de la partición.
- **Qué problema resuelve.** Que la comparación entre arquitecturas no mezcle
  información de periodos distintos.
- **Qué limitación permanece.** `val_confirm` cubre **10 días naturales**
  (2023-04-29 a 2023-05-08), no un periodo muestral representativo. Es el punto
  donde el estudio se apoya con más peso del que su diseño puede sostener
  (§F).
- **Alternativa.** Rejilla de cortes temporales adicionales (rolling origin).
- **Evidencia para decidir.** Variabilidad de las conclusiones entre cortes
  (P-08, §G).

### D-03 · `e07` (logística) se entrena con más datos que las demás corridas

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se comparó el tamaño efectivo del conjunto de ajuste de las
  34 corridas.
- **Evidencia.** 17 de las 18 corridas supervisadas declaran
  `feature_config.n_train = 30.379` (es decir, `train_fit`, con `train_tail`
  reservado a early stopping). **`e07_logistic_baseline` declara
  `n_train = 35.740`**: su configuración usa `es_mode = "none"` y
  `es_fraction = 0.0`, de modo que la partición `train_tail` es la partición
  `train` completa y el modelo se ajusta sobre las 35.740 filas
  (`program.py:171-179`).
- **Qué problema resuelve.** `e07` es el "piso de rendimiento" del estudio, y el
  informe concluye que LightGBM aporta +0,125 de PR-AUC frente a la logística.
- **Qué limitación permanece.** La comparación `e01` ↔ `e07` **no es
  like-for-like**: el modelo lineal dispone de un 17,6 % más de datos de
  ajuste que todos los demás. La diferencia observada (PR-AUC 0,8162 frente a
  0,6917) es tan grande que la conclusión no se invierte, pero el contraste no
  está controlado.
- **Alternativa.** Ajustar `e07` sobre `train_fit` con `es_mode = "none"`, o
  declarar la diferencia de cobertura como parte del resultado.
- **Evidencia para decidir.** Repetir `e07` con la misma cobertura de ajuste
  (P-06).

### D-04 · Las métricas están implementadas según la definición estándar

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Cotejo de cada definición entre el código y la práctica.
- **Evidencia.**
  - **PR-AUC**: `average_precision_score` de scikit-learn, sin ninguna
    transformación (`src/evaluation/metrics.py:79`). Verificado numéricamente:
    `pr_auc_lab == average_precision_score` con diferencia < 1e-12. Es la
    definición correcta para datos desbalanceados (es la media de precisión en
    cada umbral donde hay positivos, ponderada por la masa de positivos).
  - **ROC-AUC**: `roc_auc_score`; se reporta pero no se usa para selección.
  - **Precision / recall / FPR**: `sklearn.metrics.confusion_matrix` con
    `labels=[0,1]`; FPR = `fp/(fp+tn)` (`metrics.py:71`).
  - **Brier**: `mean((s − y)²)` sobre las probabilidades predichas
    (`metrics.py:122`). Correcto, aunque es un score y no una probabilidad
    calibrada.
  - **precision@K / recall@K**: `argsort(-s, mergesort)` sobre los K mayores
    scores (`metrics.py:50-68`). El desempate es estable (orden por
    `transaction_id`), y la medición confirma que **los empates no cambian el
    valor**: perturbando aleatoriamente los scores en 1e-12, el rango de
    precision@100 / @250 / @500 es [0,94; 0,94], [0,524; 0,524] y [0,276; 0,276]
    para `e01`; idéntico en `e18` y `s08@e18`. La mayorEmpate agrupado afecta
    al 0,20 % de las filas.
  - **Coste**: `fp×$5 + fn×$150` con **constantes idénticas en las 34
    corridas** (mismo `EvaluationConfig`), por lo que las comparaciones de coste
    entre corridas son homogéneas. Lo que no está validado es el valor de esas
    constantes, como el propio informe reconoce (§2.4).
- **Qué problema resuelve.** Que las diferencias observadas sean atribuibles a
  las arquitecturas y no a definiciones distintas.
- **Qué limitación permanece.** PR-AUC y Brier son magnitudes no comparables
  entre modelos con escalas de probabilidad distintas (aquí `e18` y `e05` tienen
  escalas muy diferentes por el `scale_pos_weight`); el Brier solo es
  interpretable si se accompanied de calibración, y el meta-modelo `s08` no la
  tiene (Brier 0,0429). Es una limitación conocida y declarada.
- **Alternativa.** Ranking por PR-AUC + punto de operación; no añadir Brier al
  criterio de decisión sin calibrar.
- **Evidencia para decidir.** No procede: las definiciones son correctas.

---

## B. Riesgos de selección

### D-05 · `val_confirm` **sí** interfiere en la elección de modelo, pese a lo que afirma el informe

**Clasificación:** CONTRADICHO · **Confianza:** Alta

- **Qué se hizo.** Se contrastó la afirmación metodológica del informe (§2.2)
  con el uso real que el informe hace de `val_confirm`, y con la secuencia de
  diseño de los experimentos.
- **Evidencia.**
  1. **La afirmación.** Informe §2.2: «`val_confirm` se lee **una sola vez** por
     arquitectura y **no puede influir en el umbral, en los pesos de fusión ni en
     la elección de modelo**».
  2. **El uso.** Informe §10 («Candidatos: los tres mejores») ordena y
     recomienda `e18`, `s08` y `s06` **exclusivamente con métricas de
     `val_confirm`**: PR-AUC, precision, recall, FPR, coste, rango operativo y
     P@K. El §0 del resumen ejecutivo elige como "resultado más sólido del
     estudio" un par de cifras calculadas sobre `val_confirm`. El §12 concluye
     que `e18` «**es el mejor resultado del estudio**» leyendo su PR-AUC y su
     coste de `val_confirm`.
  3. **El diseño.** La fase `confirmation` es **adaptativa y reactiva**, y su
     propia tabla de preguntas lo declara: `e16` se crea para comprobar «si el
     beneficio del reweighting completo (e06) **sobrevive** al eliminar los
     target encodings (e15) o **dependía de ellos**» (`program.py:253-265`);
     `e17` se crea «sobre la mejor combinación sin target encodings y con
     reweighting completo» (`program.py:266-282`), es decir, sobre el resultado
     de `e16`; `e18` combina las tres piezas «derivadas de los hallazgos
     anteriores» (informe §12). Los tres resultados se leen sobre
     `val_confirm`. Es decir: **el conjunto de hipótesis de la fase final se
     construyó después de observar `val_confirm`**.
  4. **La propia contradicción del informe.** Su §13.3 afirma que «las
     diferencias de PR-AUC menores que 0,01 **no son distinguibles**», y sin
     embargo ordena a los candidatos por PR-AUC con una diferencia de
     **0,0072** entre `e18` (0,8515) y `s06@e18` (0,8588).
- **Qué problema resuelve.** El diseño preespecificado con confirmación
  separada protege contra el sobreajuste al modelo; no protege contra el
  sobreajuste al **conjunto de alternativas**.
- **Qué limitación permanece.** La partición de confirmación ha sido consumida
  como partición de *comparación exploratoria* y, en último término, de
  *selección definitiva*. Tras esa observación, las cifras de `val_confirm` de
  la arquitectura elegida **están sesgadas al alza** y sus intervalos no
  cubren con la probabilidad nominal.
- **Alternativa.** (i) Declarar `val_confirm` como partición de *comparación*
  y dejar el *test* para la confirmación final de una única arquitectura
  ya elegida; (ii) seleccionar el candidato usando solo `val_select` (con
  validación cruzada temporal dentro de `train`) y usar `val_confirm` como
  confirmación única; (iii) conservar el diseño actual pero reportar las
  conclusiones como hipótesis, no como validación.
- **Evidencia para decidir.** §D-06, §D-07 y §E cuantifican el tamaño del sesgo de
  selección.

> **Clasificación del procedimiento real frente a las tres situaciones del
> encargo:**
>
> | Situación | ¿Describe al procedimiento? | Evidencia |
> |---|---|---|
> | (a) Evaluación de candidatos preespecificados | **Sí, dentro de cada corrida** | Umbral, pesos de fusión y meta-modelo se fijan en `val_select`/OOF de train (D-01). Para `e01`–`e15`, cuyas preguntas están preespecificadas en `program.py`, la evaluación de `val_confirm` es una confirmación limpia de una sola pasada. |
> | (b) Comparación exploratoria de resultados | **Sí, en el nivel de las 34 corridas** | 33 comparaciones contra el baseline sobre la misma partición, sin ninguna corrección por multiplicidad (§D-07), leídas en las tablas §4–§6 del informe. |
> | (c) Selección definitiva basada en resultados observados | **Sí, en la recomendación** | §10 del informe recomienda `e18` y ordena los tres candidatos usando `val_confirm`; la fase `confirmation` se diseñó de forma reactiva a resultados de `val_confirm`. |
>
> **No hay contaminación del ajuste** (a es cierto), pero **la afirmación de
> independencia del §2.2 es falsa en su tercera cláusula** («ni en la elección de
> modelo»). El procedimiento global es una mezcla de (a), (b) y (c), y por eso
> no puede describirse como "confirmación preespecificada de un único
> candidato".

### D-06 · El "winner's curse" del estudio: e18 **no** es el ganador por PR-AUC y su superioridad es frágil

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Bootstrap **conjunto** de la familia de 33 candidatos (los
  mismos índices de remuestreo para todas las corridas, que es lo correcto
  porque comparten la misma `y`), aplicando la **regla de selección del
  informe** (elegir el mejor Δ contra el baseline) en cada replicado.
- **Evidencia.**

  | | PR-AUC | Coste |
  |---|---|---|
  | Ganador observado | `s06@e18` (Δ = +0,0425) | `s08@e18` (Δ = −$1.585) |
  | `e18` — posición por Δ | **7.ª de 33** (Δ = +0,0353) | 2.ª (empate con `s06@e18`) |
  | Frecuencia con la que `e18` es el seleccionado | **2 de 300 replicados (0,67 %)** | 20 de 400 (5,0 %) |
  | Frecuencia con la que `s06@e18` es el seleccionado | **246 de 300 (82,0 %)** | 59 de 400 (14,8 %) |
  | Frecuencia con la que `s08@e18` es el seleccionado | 16 de 300 (5,3 %) | 225 de 400 (56,3 %) |
  | Otros ganadores | `e17` 12 (4,0 %), `s05@e18` 11 (3,7 %) | `e15` 69 (17,3 %), `e13` 4, `e16` 3 |

  En los replicados en los que `e18` es el seleccionado, su ΔPR-AUC medio cae a
  **0,0275** (p05 0,0242 / p95 0,0308), frente al 0,0353 observado: el Δ
  observado está en el extremo alto de su propia distribución de selección.
- **Qué problema resuelve.** Cuantificar el sesgo que introduce elegir el máximo
  de 33 estimaciones ruidosas sobre una misma partición.
- **Qué limitación permanece.** El efecto es grande en la **identidad** del
  ganador y moderado en la **existencia** de una mejora: el IC 95 % bootstrap
  del máximo de la familia es **[+0,0168, +0,0714]** en PR-AUC y
  **[$725, $2.777]** en coste, con `P(máx Δ ≤ 0) = 0,000`. Es decir: **sí** está
  establecido que *alguna* arquitectura mejora al baseline en esta partición;
  **no** está establecido *cuál*.
- **Alternativa.** (i) Declarar un criterio de selección **a priori** (por
  ejemplo: menor coste subject a recall ≥ 0,90, o PR-AUC máximo) y aplicarlo
  ciegamente; (ii) seleccionar sobre `val_select` y confirmar sobre
  `val_confirm`; (iii) reportar la región simultaneously en lugar de un
  ganador.
- **Evidencia para decidir.** §D-07: la inferencia simultánea sobre la familia.

### D-07 · Con control de multiplicidad, **ninguna** arquitectura mantiene una mejora de PR-AUC frente al baseline

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se recalcularon las 33 comparaciones con tres correcciones
  distintas: Bonferroni, Holm y un intervalo **simultáneo** tipo max-T
  (Westfall–Young) obtenido del bootstrap conjunto ya realizado.
- **Evidencia.**

  | Corrección | Umbral exigido | PR-AUC: supervivientes | Coste: supervivientes |
  |---|---|---|---|
  | Individual (lo que hace el informe) | p ≥ 0,975 | **8** de 33 | **7** de 33 |
  | Bonferroni, FWER 0,05 | p ≥ 0,99848 | 3 (`e17`, `s06@e18`, `s08@e18`) | 2 (`s06@e18`, `s08@e18`) |
  | Holm, FWER 0,05 | — | 3 (`e17`, `s06@e18`, `s08@e18`) | 2 (`s06@e18`, `s08@e18`) |
  | Holm, FWER 0,10 | — | 7 (incluye `e18`) | 2 |
  | **Simultáneo max-T (95 %)** | — | **0 de 33** | **0 de 33** |

  - Intervalos simultáneos (cota inferior): `s06@e18` (el mejor) **−0,0280**;
    `e18` **−0,0353**; `s08@e18` −0,0343. Cuantil simultáneo q₉₅ = 0,0705
    (PR-AUC) y $1.771 (coste), mayor que **todos** los Δ individuales de la
    familia.
  - Por el criterio de Bonferroni, **`e18` no sobrevive** ni en PR-AUC ni en
    coste: su proporción bootstrap es 0,9967 (PR-AUC) y 0,995 (coste), por
    debajo de 0,99848. Su p-valor de Holm es **0,10** (PR-AUC) y **0,155**
    (coste).
  - Con el bootstrap por filas tal como está implementado, el número esperado de
    falsos positivos a α = 0,05 en 33 comparaciones es **1,65**: de los 8
    resultados «significativos» de PR-AUC, en torno a 1,6 son explicables por
    azar de entre comparaciones.
- **Qué problema resuelve.** Determinar si las diferencias observadas entre 33
  arquitecturas son separables del ruido cuando se comparan todas a la vez.
- **Qué limitación permanece.** El intervalo simultáneo max-T es **conservador**
  (controla el error de la familia completa, mucho más estricto que la pregunta
  «¿hay alguna mejora?»). El matiz correcto y medido es:
  - **Sí** hay una mejora de la familia (IC del máximo [+0,0168, +0,0714]).
  - **No** se puede atribuir a ninguna arquitectura concreta en particular.
  - La comparación que el informe realmente necesita —*¿cuál de estos tres
   AGOAGO llevo?*— es una comparación **pareada** entre candidatos, que el
    estudio no realizó (§D.3) y que, cuando se realiza, no resuelve la
    diferencia (§E).
- **Alternativa.** (i) Prespecificar un único criterio de selección y un único
  candidato antes de mirar `val_confirm`; (ii) aplicar el intervalo simultáneo
  como informe principal; (iii) reservar `test` para confirmar el candidato
  elegido.
- **Evidencia para decidir.** Ninguna adicional es posible con esta partición:
  la inferencia sobre los datos disponibles ya está completa. La salida es
  cambiar el protocolo (§G).

---

## C. Auditoría del bootstrap

### D-08 · Implementación literal: qué hace exactamente el código

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Lectura y reproducción del código.
- **Evidencia.**

| Aspecto | Implementación | Ubicación |
|---|---|---|
| **Unidad de remuestreo** | **Fila** (`rng.integers(0, n, size=n)`), sin estratificación | `metrics.py:351`, `program.py:659` |
| **Pareado** | Sí: los dos modelos reciben **los mismos índices** en cada replicado | `metrics.py:352-353` |
| **Método de CI** | Percentil (2,5 % / 97,5 %) sobre la distribución de Δ | `metrics.py:359-360`, `program.py:810-811` |
| **Estadístico** | PR-AUC = `average_precision_score`; coste = `fp×5 + fn×150` sobre las banderas `alert_at_selected` | `program.py:663`, `program.py:800-802` |
| **Remuestreos** | 300 para PR-AUC, 400 para coste | `program.py:643`, `program.py:736` |
| **Semilla** | 42, reinicializada por candidato (`np.random.default_rng(42)` dentro de la función) | `program.py:655` |
| **`p_improvement` / `p_cheaper`** | `mean(deltas > 0)`: **proporción de remuestreos** | `metrics.py:361`, `program.py:674`, `program.py:812` |
| **Remuestreos descartados** | Solo en PR-AUC, si el replicado tiene una sola clase | `program.py:660-661` |
| **Control de multiplicidad** | **Ninguno** | — |

  Detalles que conviene conocer:
  - La semilla se reinicia dentro de la función, de modo que **todos** los
    candidatos reciben la *misma* secuencia de índices. Eso es correcto y
   lo que hace comparables las estimaciones entre sí entre candidatos, aunque el informe
    no lo menciona.
  - En el bootstrap de coste los índices se generan una sola vez
    (`program.py:790`) y se reutilizan para todos los candidatos: también
    correcto.
  - En labootstrap de PR-AUC **no se descartó ni un solo replicado** en 300
    (medido con 20 semillas: 0 descartes en 6.000 replicados). Con 156 fraudes
    y 3.064 filas, la probabilidad de un replicado monoclasse es despreciable.
    El `n_boot` efectivo es por tanto 300, no menos.
  - La bandera `alert_at_selected` persistida se usa en lugar de recalcular
    `score ≥ umbral` (`program.py:502-523`), lo que evita el redondeo ULP que
    el propio código documenta. Correcto.
- **Qué problema resuelve.** Cuantificar la incertidumbre de la diferencia entre
  dos modelos sobre **la misma** muestra, sin recalibrar ni reentrenar.
- **Qué limitación permanece.** Tres, todas cuantificadas en §D-09 a §D-11: (i) la
  unidad de remuestreo ignora la estructura de dependencia; (ii) la proporción
  `mean(Δ > 0)` no es un p-valor y se ha presentado como si lo fuera; (iii) no
  hay control de multiplicidad.
- **Alternativa.** Ver §G.
- **Evidencia para decidir.** §G.

### D-09 · `P = 0,997` es una **proporción bootstrap**, no un valor p, y su incertidumbre propia es mayor que su resolución

**Clasificación:** CONTRADICHO (respecto de la lectura que el informe hace de la columna) · **Confianza:** Alta

- **Qué se hizo.** Se cuantificó el error de Monte Carlo de la proporción
  bootstrap y se tradujo a un intervalo de valores compatibles.
- **Evidencia.**
  - `p_improvement = mean(deltas > 0)` sobre 300 replicados: **P = 0,997
    significa 299 de 300 replicados con Δ > 0**.
  - Error estándar de Monte Carlo: `se = √(p(1−p)/B)` = **0,0032** para
    p = 0,997 con B = 300 (0,0035 para p = 0,995 con B = 400).
  - Consecuencia: el intervalo de valores de la proporción compatibles con
    "299 de 300" es aproximadamente **[0,990; 1,000]**. Un resultado de
    P = 0,997 es compatible con un efecto real, con un efecto trivial, y con
    cualquier valor intermedio.
  - La analogía con un p-valor es de **familia**: bajo una hipótesis nula
    simétrica, `1 − p_bootstrap` se aproxima al p-valor unilateral. Pero
    (i) eso requiere simetría, que no está verificada; (ii) la proporción
    **no** es un p-valor calibrado y su cobertura como procedimiento de
    decisión no está garantizada por nada en el código; (iii) aplicada a 33
    comparaciones simultáneas, la lectura «P = 0,997 significa un 0,3 % de
    probabilidad de error» es incorrecta: el error tipo I de la **decisión**
    (elegir entre las 33) es del orden de 33 × 0,003 = 0,10, y la
    interpretación correcta requiere el ajuste de §D.7.
  - El informe emplea la columna con tres etiquetas distintas a lo largo del
    documento: «P(supera al baseline)» (§5.1), «P(más barato)» (§5.2) y «P =
    0,997» en prosa (§0, §10, §12), y la etiqueta «mejora significativa» en la
    columna «Lectura». El rótulo es defendible; el valor de la prosa y el
    adjetivo «significativa» no lo son sin la corrección de multiplicidad.
- **Qué problema resuelve.** Evitar que una proporción bootstrap se lea como una
  probabilidad de error.
- **Qué limitación permanece.** El intervalo del CI sí es informativo y
  correcto: el Δ de PR-AUC de `e18` tiene un IC 95 % de [0,0094; 0,0669] **en
  el marco de remuestreo por filas**. Lo que no se sostiene es la etiqueta
  «significativa» sin ajuste por las 33 comparaciones, ni la lectura de la
  columna `P` como probabilidad de error.
- **Alternativa.** (i) Renombrar la columna a «proporción de remuestreos con Δ
  > 0» y acompañarla del error de Monte Carlo; (ii) publicar el p-valor
  equivalente bajo la hipótesis de simetría; (iii) publicar el intervalo
  simultáneo de la familia.
- **Evidencia para decidir.** §D.7.

### D-10 · La **estabilidad frente a la semilla** no es un problema: el bootstrap es robusto al azar que lo genera

**Clasificación:** VERIFICADO (contrario a la preocupación habitual) · **Confianza:** Alta

- **Qué se hizo.** Se recalcularon los dos bootstraps de `e18` vs `e01` con **20
  semillas** (42–61), sin reentrenar nada.
- **Evidencia.**

| Estadístico | Mínimo | Máximo | Media | Desviación típica |
|---|---|---|---|---|
| Proporción PR-AUC | 0,9833 | 1,0000 | 0,9943 | 0,0051 |
| Proporción coste | 0,9875 | 1,0000 | 0,9946 | 0,0028 |
| Cota inferior del IC de PR-AUC | 0,00457 | 0,01152 | — | — |
| Cota inferior del IC de coste | $164,75 | $444,88 | — | — |

  En **las 20 semillas**, la cota inferior del IC de PR-AUC fue > 0 y la del
  coste también. El remuestreo no introduce inestabilidad apreciable.
- **Qué problema resuelve.** Descarta la objeción de que 300/400 remuestreos
  con una sola semilla sean una fuente de fragilidad. No lo son: la fuente de
  fragilidad es la **estructura de dependencia** (§D-11), no el azar del
  remuestreo.
- **Qué limitación permanece.** La semilla 42 es la que se usó para el informe;
  las otras 19 muestran que el resultado no depende de ella. La *única* semilla
  relevante es la del **entrenamiento** (modelo, early stopping, Isolation
  Forest, meta-modelo), que sí es única en todo el estudio (§F).
- **Alternativa.** No procede.
- **Evidencia para decidir.** No procede.

### D-11 · El bootstrap por filas **subestima** la incertidumbre: con corrección por cluster, la mejora de PR-AUC de `e18` deja de ser distinguible de cero

**Clasificación:** CONTRADICHO (respecto de la solidez del IC publicado para PR-AUC) · **Confianza:** Alta

- **Qué se hizo.** Se recalcularon los mismos Δ con tres esquemas de remuestreo
  y con un **jackknife por cluster de usuario** (2.300 clusters), que es el
  estimador de incertidumbre robusto a la agrupación con mayor número de
  unidades y, por tanto, el más fiable de los disponibles aquí.
- **Evidencia.**

  | Esquema | PR-AUC Δ (`e18`−`e01`) | IC 95 % | ¿Excluye 0? | Anchura |
  |---|---|---|---|---|
  | **Filas** (implementado) | +0,0353 | [0,0094; 0,0669] | **Sí** | 0,0574 |
  | **Jackknife por usuario** (2.300 clusters) | +0,0353 | **[−0,0096; 0,0802]** | **No** | 0,0899 |
  | **Bloques diarios** (10 bloques) | +0,0353 | [−0,0083; 0,0912] | **No** | 0,0995 |

  | Esquema | Coste Δ | IC 95 % | ¿Excluye 0? | Anchura |
  |---|---|---|---|---|
  | **Filas** (implementado) | +$1.365 | [$250; $2.360] | **Sí** | $2.111 |
  | **Jackknife por usuario** | +$1.365 | [$71; $2.659] | **Sí** | $2.587 |
  | **Bloques diarios** | +$1.365 | [$30; $3.050] | **Sí** | $3.020 |

  - El error estándar del jackknife (0,0229) es **1,56 veces** el del bootstrap por
    filas (0,0147); con bloques diarios, 1,73 veces.
  - Aplicado a las **33 comparaciones**, el jackknife por usuario deja **0 de 33
    con IC de PR-AUC que excluya el cero** (frente a 8 con el bootstrap por
    filas), y **4 de 33** en coste (frente a 7): `e18`, `s08@e18`, `s08@e01` y
    `s04@e18`.
  - **Mecanismo y su diagnóstico.** La correlación intracluster de la *etiqueta*
    es despreciable (ICC por usuario 0,000177; por día 0,00055), de modo que el
    problema no es la correlación de las clases sino la **composición**: el PR-AUC
    es un estadístico de ranking global, no una media, y la varianza de la
    diferencia depende de qué usuarios se extraen del conjunto. Por eso el
    intervalo correcto se ensancha aunque las clases no estén correlacionadas.
  - **Contraprueba (leave-one-day-out).** La mejora de PR-AUC de `e18` frente a
    `e01` es **positiva en los 10 días** (rango 0,0222–0,0489, desviación
    entre días 0,0087) y la mejora de coste también en los 10 ($775–$1.690).
    La superioridad de `e18` no es, por tanto, un artefacto de un día
    concreto: es **consistente en signo y magnitud** en toda la ventana. Lo que
    el jackknife añade es la incertidumbre sobre esa ventana.
- **Qué problema resuelve.** El intervalo publicado responde a la pregunta «¿qué
  pasa si se extrajeran 3.064 filas nuevas del mismo mixture?». La pregunta de
  producción es «¿qué pasa en el próximo periodo, con usuarios distintos?», que
  exige un estimador que respete la estructura de los datos.
- **Qué limitación permanece.** El bootstrap por bloques diarios usa **solo 10
  bloques** y es, por tanto, un estimador muy impreciso en sí mismo (anchura
  $3.020). No es la herramienta adecuada; el jackknife por usuario (2.300
  clusters) es el estimador de referencia en este conjunto. Y aun así, con
  jackknife por usuario **la diferencia de coste de `e18` sí se mantiene**
  ([$71; $2.659]), mientras que la de PR-AUC no.
- **Alternativa.** (i) Bootstrap por cluster de usuario (equivalente al
  jackknife aquí); (ii) moving-block bootstrap con bloques semanales sobre la
  partición de validación completa (7.659 filas, ~25 días), que aumentaría el
  número de bloques; (iii) reportar ambos y usar el jackknife como referencia.
- **Evidencia para decidir.** El reporting de intervalos robustos a cluster en
  la comparación final (P-01, §G).

### D-12 · `val_confirm` abarca **10 días**: el tamaño efectivo de la partición es mucho menor que 3.064

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se cuantificó la estructura temporal de la partición de
  confirmación.
- **Evidencia.**
  - `val_confirm` cubre del **2023-04-29 al 2023-05-08**: 10 días naturales,
    306 filas/día de media (183–359).
  - Los **156 frauds** se distribuyen de forma muy desigual entre días:
    9, 8, 5, **21, 16, 26, 26, 13, 21, 11**. Tres días concentran el 47 % del
    fraude de la partición.
  - La partición de confirmación empieza además **15,77 días después** del final
    de `train_fit`, de modo que `val_select` (4.595 filas, 226 frauds) y
    `val_confirm` (3.064, 156) cubren **periodos consecutivos** que suman unos
    25 días.
  - Consecuencia: el remuestreo por filas trata 3.064 filas como 3.064
    observaciones independientes; el número de bloques temporales
    independientes es **10**, no 3.064.
- **Qué problema resuelve.** Dimensionar correctamente la incertidumbre y
  explicar por qué el leave-one-day-out y el bootstrap por bloques son
  sensibles.
- **Qué limitación permanece.** Con 10 bloques, ninguna inferencia temporal
  fiable es posible **dentro** de esta partición: el bootstrap por bloques es
  demasiado ruidoso y el jackknife por día no es aplicable (10 observaciones).
- **Alternativa.** Evaluar sobre una partición de validación más larga
  (más cortes temporales) para aumentar el número de bloques.
- **Evidencia para decidir.** §F y P-08.

---

## D. Comparaciones estadísticas válidas

### D-13 · Lo que el estudio **sí** sostiene

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Recuento de las afirmaciones del informe que sobreviven a
  esta auditoría.
- **Evidencia.** Las siguientes afirmaciones están respaldadas por las
  mediciones:

| Afirmación | Respaldo | Alcance |
|---|---|---|
| El protocolo de ajuste no usa `val_confirm` | 34/34 corridas (D-01) | Completo |
| `e18` reduce el coste operativo frente a `e01` | Δ = −$1.365; IC filas [$250; $2.360]; IC jackknife [$71; $2.659]; IC bloques [$30; $3.050]; **10/10 días** | **Robusto** en esta partición |
| `e18` mejora el PR-AUC frente a `e01` | Δ = +0,0353; IC filas [0,0094; 0,0669]; **10/10 días** positivo; IC jackknife **[−0,0096; +0,0802]** | **Depende del esquema de remuestreo**: válido bajo i.i.d. por filas, no bajo agrupación por usuario |
| El reweighting `sqrt` de producción (`e05`) es peor que `auto` | `e05` ΔPR-AUC −0,0204, IC [−0,0345; −0,0074] y Δcoste +$1.050, IC [−$1.665; −$339] frente al baseline | Robusto (no requiere corrección de multiplicidad: 1 de 33 comparaciones, y el bootstrap por filas ya lo separa de 0) |
| La logística es peor (`e07`) | ΔPR-AUC −0,1245, IC [−0,1691; −0,0792] | Robusto (aunque con el desfase de cobertura de D-03) |
| La fusión por rangos (`s07`) destruye el score | ΔPR-AUC −0,1422 / −0,1543, ICs muy alejadas de 0 | Robusto |
| El meta-modelo `s08` no está calibrado | Brier 0,0317–0,0429 frente a 0,0186–0,0201 | Medición directa, sin inferencia |
| `e18` y `s08`/`s06` **no** se distinguen entre sí | §E | Completo |
| El protocolo es reproducible | Reproducción exacta con semilla 42 (0 diferencias) | Completo |
| El test no se ha materializado | 0 filas de test en las 34 corridas | Completo |

- **Qué problema resuelve.** Separar lo que el estudio demuestra de lo que solo
  sugiere.
- **Qué limitación permanece.** Todas estas afirmaciones **siguen siendo
  afirmaciones sobre una partición de 10 días con 156 frauds y una sola
  semilla** (§F).
- **Alternativa.** No procede.
- **Evidencia para decidir.** No procede.

---

## E. Comparaciones no concluyentes

### D-14 · Los tres candidatos son **estadísticamente indistinguibles** entre sí

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se construyeron las comparaciones **pareadas directas** que el
  estudio nunca realizó (sólo existen comparaciones contra el baseline), con
  bootstrap pareado y con jackknife por cluster de usuario, cada modelo en su
  propio umbral de `val_select`.
- **Evidencia.**

| Comparación | ΔPR-AUC | IC 95 % (filas) | IC 95 % (jackknife usuario) | Δcoste | IC 95 % (filas) | IC 95 % (jackknife) |
|---|---|---|---|---|---|---|
| `e18` → `s08@e18` | +0,0010 | [−0,0047; +0,0058] | [−0,0082; +0,0102] | +$220 | [−$95; +$680] | [−$199; +$639] |
| `e18` → `s06@e18` | +0,0072 | [−0,0027; +0,0172] | [−0,0040; +0,0185] | $0 | [−$603; +$643] | [−$785; +$785] |
| `s08@e18` → `s06@e18` | +0,0062 | [−0,0037; +0,0161] | [−0,0077; +0,0202] | −$220 | [−$708; +$268] | [−$738; +$298] |

  **Ninguno de los seis intervalos excluye el cero.** En los tres pares, en las
  dos métricas, y con los dos estimadores.

  Sentido de las diferencias: `s06@e18` tiene PR-AUC más alto (+0,0072 frente a
  `e18`), `s08@e18` tiene coste más bajo (−$220 frente a `e18`), `e18` no
  domina ningún par.

  Una prueba de **dirección** con leave-one-day-out (que no es un test de
  significancia, sino una sensibilidad):
  - `e18` vs `s08@e18` en coste: `s08` es más barato en **10 de 10 días**
    ($80–$235).
  - `e18` vs `s06@e18` en PR-AUC: `s06` es mejor en **10 de 10 días**
    (+0,0041 a +0,0126); en coste, solo en 7 de 10.
  - `s08@e18` vs `s06@e18` en coste: `s08` es más barato en **10 de 10 días**
    (−$25 a −$370).
- **Qué problema resuelve.** La pregunta operativa del informe («¿cuál de los
  tres despliego?») necesita comparaciones **pareadas** entre candidatos, no
  comparaciones de cada uno contra el baseline.
- **Qué limitación permanece.** Los signos son muy consistentes día a día, pero
  las magnitudes son pequeñas en comparación con la variabilidad de la
  partición; no hay base para elegir.
- **Alternativa.** (i) Criterio de decisión no estadístico y explícito
  (complejidad de serving, número de modelos en cascada, calibración,
  compatibilidad con la política de umbrales vigente), aplicado a los tres
  candidatos **sin** pretender que elija por rendimiento; (ii) ampliar la
  partición de confirmación para resolver la diferencia (difícil: $220 sobre
  $3.000 es un 7 %, y el IC con 156 frauds no cerrará esa brecha en esta
  partición); (iii) reducir el espacio de candidatos — por ejemplo, descartar
  `s06` por su FPR (0,075 frente a 0,044) y su dependencia del Isolation
  Forest, y comparar solo `e18` vs `s08`.
- **Evidencia para decidir.** P-03 y P-08 de §G: comparación pareada sobre una
  partición mayor y con criterio no estadístico declarado.

> **Sobre la inferencia transitiva.** El informe nunca afirma «e18 es
> significativamente mejor que el baseline, luego es el mejor». Pero su §10
> **ordena** los tres candidatos y su §0 califica a `e18` de «el resultado más
> sólido del estudio» usando la significación frente al baseline. La
> inferencia correcta es la de la tabla anterior: **los tres son
> estadísticamente equivalentes en esta partición**, y el orden del informe
> expresa preferencias de diseño, no diferencias demostradas.

### D-15 · El rango operativo de §6.1 es una maximización **retrospectiva** sobre `val_confirm` y sus valores no son distinguibles

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se reprodujeron los valores de §6.1 desde
  `threshold_analysis_confirm.csv` y se cuantificó el sesgo de la maximized
  retrospectiva, con 200 medias aleatorias repetidas.
- **Evidencia.**
  - **Reproducción exacta.** `e01` en recall ≥ 0,70: precision 0,8209, FPR
    0,008253, 134 alertas, coste **$7.020**. `e18`: 0,8271, FPR 0,007909, 133
    alertas, coste **$7.015**. (El texto del informe intercambia las dos cifras
    de coste al describir al baseline como el de «menor coste»; hallazgo ya
    registrado como C-08 en la auditoría previa.)
  - **El punto no es alcanzable a priori.** Cada valor de §6.1 es el máximo de
    precision sobre la curva de umbrales **de `val_confirm`**: el umbral
    (0,10195 para `e18` en recall ≥ 0,90) se elige mirando las etiquetas de la
    partición que se quiere confirmar. Un despliegue real solo puede elegir el
    umbral con `val_select`.
  - **Optimismo medido** (200 medias aleatorias, objetivo recall ≥ 0,90):

| Modelo | Optimismo medio | Mediana | P5–P95 | Desviación típica de la precision honesta |
|---|---|---|---|---|
| `e01` | +0,0068 | +0,0172 | [−0,278; +0,277] | 0,087 |
| `e18` | +0,0055 | −0,0203 | [−0,291; +0,311] | 0,099 |
| `s06@e18` | +0,0072 | −0,0333 | [−0,323; +0,332] | 0,108 |
| `s08@e18` | +0,0049 | −0,0184 | [−0,311; +0,303] | 0,102 |

    El sesgo medio es pequeño, pero la **dispersión es enorme**: la precision
    medida en el punto de recall ≥ 0,90 tiene una desviación típica de ≈ 0,10
    entre submuestras. En consecuencia, las diferencias entre modelos en esa
    columna (0,4505 para `e18`, 0,4623 para `s06`, 0,5018 para `s08`) son de
    un orden de magnitud **inferior a su propia incertidumbre**.
  - **El punto honesto es mejor que el retrospectivo para `e18`.** Aplicando el
    umbral elegido en `val_select` (0,14131) sobre `val_confirm`, `e18` obtiene
    precision **0,5167** con recall 0,8910, FPR 0,0447, 269 alertas y coste
    $3.200: un punto **dominante** en precisión y recall frente al punto
    retrospectivo de recall ≥ 0,90 (0,4505 @ 0,9038). La tabla §6.1, por tanto,
    no "subestima" a `e18`: elige un punto de operación distinto y peor.
  - **El mismo argumento para la capacidad de revisión (§6.2).** `s08@e18` vs
    `e18` en P@250: 0,556 frente a 0,544, es decir **3 fraudes de 250**. El error
    estándar binomial de una precision ≈ 0,55 con K = 250 es 0,0315: la
    diferencia es **0,4 desviaciones estándar**. La afirmación «con la misma
    capacidad de revisión captura más frauds que el baseline» es del mismo
    orden de magnitud.
- **Qué problema resuelve.** Separa "qué punto de operación existe" de "qué
  punto de operación es alcanzable sin mirar la partición de confirmación".
- **Qué limitación permanece.** El §6.1 no está apresentado como una
  recomendación de umbral (el propio informe dice que no depende de la
  suposición de coste), pero se usa en §10 para afirmar que `e18` «domina
  todos los rangos operativos» y en el §0 para comparar candidatos. Con la
  incertidumbre medida, esa afirmación no es sostenible.
- **Alternativa.** (i) Reportar el punto de operación de `val_select` evaluado
  sobre `val_confirm` (una fila por modelo, sin maximización retrospectiva) y
  usar el rango operativo como **descripción de la curva**, no como
  comparación; (ii) si se quiere un rango operativo, elegir el umbral en
  `val_select` y reportar el recall/precision resultante.
- **Evidencia para decidir.** P-02 de §G.

### D-16 · La única inferencia de significación que el informe aplica es frente al baseline, y eso no responde a la pregunta del informe

**Clasificación:** VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Se comprobó qué comparaciones existen en el código y en los
  artefactos.
- **Evidencia.** `pr_auc_significance_table` y `cost_significance_table`
  construyen **siempre** el contraste contra `BASELINE_NAME`
  (`program.py:684-704` y `program.py:733-764`): recorren las corridas y
  comparan cada una con `e01`. No existe ninguna función que compare dos
  candidatos entre sí. Los artefactos `pr_auc_significance.csv` y
  `cost_significance.csv` del laboratorio contienen únicamente la columna
  «delta frente al baseline».
- **Qué problema resuelve.** El estudio sí sabe responder "¿hay alguna
  arquitectura mejor que la de producción?".
- **Qué limitación permanece.** No responde "¿cuál de las que son mejores
  elijo?", que es la decisión que el §10 del informe dirige y que el §0 del
  resumen ejecutivo ya toma ("con diferencia, el resultado más sólido").
- **Alternativa.** Añadir el contraste pareado entre candidatos, con el mismo
  protocolo (mismos umbrales, misma partición, bootstrap pareado).
- **Evidencia para decidir.** §E (D-14) ya contiene el resultado de ese
  contraste: ninguna diferencia se sostiene.

---

## F. Limitaciones de generalización

### D-17 · Qué se puede y qué no se puede concluir con un split, una semilla y 10 días

**Clasificación:** PARCIALMENTE VERIFICADO · **Confianza:** Alta

- **Qué se hizo.** Inventario de las fuentes de incertidumbre que el diseño
  actual no cubre y evaluación de cuáles son realmente necesarias.
- **Evidencia.** Fuentes de incertidumbre identificadas y su estado:

| Fuente | ¿Cubierta? | Impacto medido |
|---|---|---|
| Azar del remuestreo bootstrap | Sí | Nulo (20 semillas: resultado estable) |
| **Agrupación por usuario** | **No** | **Alto**: cambia el IC de PR-AUC de [0,0094; 0,0669] a [−0,0096; 0,0802] |
| **Dependencia temporal (10 días)** | **No** | Alto en incertidumbre; bajo en signo (10/10 días concordantes) |
| **Multiplicidad (33 comparaciones)** | **No** | **Alto**: 8 → 0PRC-AUC, 7 → 0 en coste bajo inferencia simultánea |
| **Variabilidad del modelo (semilla de entrenamiento)** | **No** | **No cuantificable con los artefactos**: una sola semilla (42) en las 34 corridas |
| Variabilidad del split temporal | No | No cuantificable: un solo corte temporal |
| Coste real de revisión | No (declarado) | reconocido en el informe §2.4 |

  - **La semilla de entrenamiento es la brecha más grande y menos explorada.**
    Todas las 34 corridas usan `seed = 42`: la inicialización de LightGBM, el
    submuestreo de filas y de features, el `feature_fraction`, el
    `bagging_fraction`, el Isolation Forest y el meta-modelo logístico dependen
    de ella. El bootstrap del §C no mide esa variabilidad: remuestrea las
    *filas*, no las *corridas*. Con el artefacto disponible no es posible
    estimarla sin reentrenar, y el encargo prohíbe ejecutar experimentos.
    - En consecuencia, las diferencias entre candidatos que el informe trata
      como estructura (por ejemplo, `e15` frente a `e18`, o `s06` frente a
      `s08`) **no tienen una cota de error** por la variabilidad del
      entrenamiento.
  - **El tamaño de la partición impone un techo.** Con 156 frauds, la
    desviación típica de una proportion estimada sobre esa partición es de
    ≈ 0,032 (√(0,05·0,95/156)). Ninguna diferencia de PR-AUC inferior a ~0,01
    ni de coste inferior a ~$300 será resoluble con este `val_confirm` (ya lo
    advierte el informe §13.3).
  - **La ventana es estrecha.** `val_confirm` son 10 días de un dataset
    sintético de 5 meses, y la mejora de `e18` sobre `e01` es consistente en
    los 10 días. Eso es evidencia **a favor** de la estabilidad a corto plazo, y
    no es extrapolable a otras estaciones, otras tasas de fraude o otro
    generador.
- **Qué problema resuelve.** Acotar el alcance de las conclusiones y priorizar
  las cuatro herramientas candidatas.
- **Qué limitación permanece.** No se puede cuantificar la variabilidad de
  semilla ni la de split con los artefactos actuales: es un **NO VERIFICABLE**
  que solo se resuelve reentrenando.
- **Alternativa.** §G.
- **Evidencia para decidir.** §G.

### D-18 · La variabilidad de la semilla de entrenamiento no está acotada, y es la incertidumbre que domina el rango que realmente decide

**Clasificación:** NO VERIFICABLE con los artefactos actuales · **Confianza:** Media

- **Qué se hizo.** Se buscó en los 34 artefactos si existía alguna repetición
  con distinta semilla o algún indicador de dispersión entre corridas.
- **Evidencia.** `distinct_seeds = [42]` en las 34 corridas. No existe ninguna
  repetición por semilla, ni por split, ni por submuestreo de bootstrap de
  columnas. No hay ningún `predictions_val.csv` alternativo en el repositorio.
- **Qué problema resuelve.** Documentar el hueco sin inventar una magnitud.
- **Qué limitación permanece.** La magnitud de esa variabilidad es
  desconocida. Una regla empírica habitual en tabulares con 3.064 filas de
  validación sugiere que la desviación del PR-AUC entre semillas puede ser del
  orden de ±0,01–0,02, es decir **comparable o superior a la mitad de la
  ventaja medida** (+0,0353) y del orden de las diferencias que separan a los
  tres candidatos. **No es un dato medido de este estudio**: es una expectativa
  que la literatura y la práctica sugiere, y que por eso se marca como no
  verificable y no se usa como cifra.
- **Alternativa.** Reentrenar los tres candidatos (y solo ellos) con 3–5
  semillas y reportar la dispersión. Es el experimento de mayor relación
  coste/beneficio de §G.
- **Evidencia para decidir.** P-01 de §G.

---

## G. Protocolo adicional mínimo necesario

La pregunta que se responde aquí es cuáles de las cuatro herramientas
propuestas (rolling-origin, múltiples semillas, bootstrap por usuarios,
bootstrap por bloques temporales) son **realmente necesarias** para cerrar las
incertidumbres que este estudio deja abiertas, y cuáles son redundantes o
prematuras.

| Herramienta | ¿Necesaria? | Qué incertidumbre cierra | Coste |
|---|---|---|---|
| **Bootstrap/jackknife por cluster de usuario** | **Sí, imprescindible** | Ya está medido: cambia la conclusión de PR-AUC de `e18`. Es la corrección de mayor impacto y **no requiere reentrenar**. | Nulo (solo re-análisis) |
| **Control de multiplicidad (simultáneo max-T u Holm)** | **Sí, imprescindible** | Ya está medido: 8 → 0 resultados individuales. **No requiere reentrenar.** | Nulo (solo re-análisis) |
| **Comparaciones pareadas entre candidatos** | **Sí, imprescindible** | Ya está medido: ninguna de las 6 comparaciones se resuelve. Es la pregunta operativa del informe. | Nulo (solo re-análisis) |
| **Múltiples semillas** | **Sí, pero solo para los 3 candidatos** | Cierra el NO VERIFICABLE de D-18. Con 3–5 semillas se obtiene una cota de error para las diferencias entre candidatos que hoy no existe. | Medio (3 corridas × 3–5 semillas × 3 modelos) |
| **Rolling-origin (varios cortes temporales)** | **Sí, pero acotado** | Cierra la generalización temporal (10 días) y la variabilidad del split. El dataset abarca 2023-01 a 2023-05, por lo que caben ~2–3 orígenes adicionales. | Alto (reentrenar la matriz completa), por lo que se recomienda **solo para los 3 candidatos y el baseline**, no para las 34 |
| **Bootstrap por bloques temporales** | **No como estimador principal; sí como informe de sensibilidad** | Con 10 bloques es demasiado impreciso (anchura $3.020). Preferible: jackknife por usuario + leave-one-day-out. | Bajo |
| **Test set** | **Sí, pero solo al final y una sola vez** | Es la única partición que puede confirmar una única arquitectura preespecificada. Hoy está sin usar: es el recurso intacto del estudio. | Bajo, pero irreversible |

### Orden mínimo propuesto

1. **P-01 — Corregir el marco de inferencia sin reentrenar** (semana 0):
   re-emitir las tablas §5.1 y §5.2 con (a) jackknife por cluster de usuario,
   (b) intervalo simultáneo max-T sobre la familia de 33 y (c) la proporción
   bootstrap **rotulada** como proporción, con su error de Monte Carlo.
   Salida esperada: la tabla de significancia pasa de 8/7 resultados a 0/4 y
   deja de ser compatible con la etiqueta «significativa».
2. **P-02 — Sustituir el rango operativo retrospectivo** por el punto de
   operación de `val_select` evaluado en `val_confirm`, y reportar la curva
   completa como descripción (no como comparación). Añadir el IC de la
   precision@K.
3. **P-03 — Añadir la matriz de comparaciones pareadas** `e18`×`s08`,
   `e18`×`s06`, `s08`×`s06` (ya calculada en esta auditoría) y **declarar que
   no resuelven**, antes de tomar la decisión de despliegue.
4. **P-04 — Decidir con criterios no estadísticos y declararlos** (nº de
   modelos en cascada, calibración, FPR, compatibilidad con la política de
   umbrales vigente, complejidad de serving). Si la decisión es de arquitectura
   y no de ranking, no hace falta más potencia estadística: hace falta
   explicitar el criterio.
5. **P-05 — Acotar la variabilidad de semilla** reentrenando **solo** `e01`,
   `e18`, `s08@e18` y `s06@e18` con 5 semillas y reportando la dispersión del
   PR-AUC y del coste. Cierra D-18.
6. **P-06 — Repetir `e07`** con la misma cobertura de ajuste que el resto
   (30.379 filas) para que el contraste con la logística sea like-for-like
   (D-03).
7. **P-07 — Congelar el protocolo y usar el test una sola vez**, sobre la
   arquitectura que supere P-01…P-06, con el contrato de features y la política
   de umbrales recalibrados. Solo después de ese paso el resultado será una
   **validación** y no una promesa.
8. **P-08 — Extender la evaluación a 2 cortes temporales adicionales**
   (rolling-origin acotado) **solo** para `e01`, `e18`, `s08@e18` y `s06@e18`,
   con el dataset completo (2023-01 a 2023-05). Es la única forma de separar
   «la arquitectura es mejor» de «esta ventana de 10 días fue favorable».
   Coste: medio-alto; se ejecuta **después** de P-05, no antes, y no sustituye
   al test: lo precede.

### Lo que **no** se propone

- No hace falta repetir las 34 corridas con múltiples semillas: la decisión se
  toma sobre 3–4, y el resto del estudio ya ha cumplido su función (mapa de
  efectos y de trampas metodológicas).
- No hace falta un bootstrap por bloques temporales como estimador principal: con
  10 bloques es intrínsecamente impreciso. El leave-one-day-out ya cubre el
  objetivo (sensibilidad a días individuales).
- No hace falta ampliar el número de remuestreos bootstrap: con 20 semillas se
  mostró que el resultado es estable (D-10); el límite no es el azar del
  remuestreo, es la estructura de los datos.

---

## 10. Veredicto final

### ¿Son `e18`, `s08` y `s06` candidatos validados estadísticamente, o solo
### candidatos prometedores dentro de este estudio?

**Son candidatos prometedores dentro de este estudio. No son candidatos
validados estadísticamente.** Y la diferencia entre ambas categorías no es de
matiz: es de categoría.

La justificación se apoya en cinco hallazgos verificados, todos reproducibles
desde los artefactos del repositorio:

1. **Lo que sí está validado es el protocolo de ajuste, no la comparación.**
   Ninguna de las 34 corridas ajusta transformadores, pesos, umbrales ni modelos
   sobre `val_confirm` (D-01). Cada corrida es una confirmación limpia de una
   arquitectura preespecificada frente al baseline.

2. **La confirmación se ha usado para seleccionar, y eso no está controlado.**
   El informe afirma (§2.2) que `val_confirm` «no puede influir […] en la
   elección de modelo», pero su §10 elige y ordena tres candidatos con métricas
   de `val_confirm`, y la fase `confirmation` (e16 → e17 → e18) se diseñó de
   forma reactiva a resultados observados en `val_confirm` (D-05). La afirmación
   es contradicha por el propio informe.

3. **Sin corrección por multiplicidad, los resultados no significan lo que la
   tabla sugiere.** Con 33 comparaciones contra el baseline, 8 tienen IC de
   PR-AUC que excluyen el cero; bajo inferencia simultánea (max-T) **ninguno**
   lo hace, y `e18` tampoco sobrevive a Bonferroni ni a Holm al 5 % (p de Holm:
   0,10 en PR-AUC, 0,155 en coste) (D-07). Lo que sí queda establecido es más
   modesto y más honesto: **existe** una mejora de la familia (IC del máximo
   [+0,0168; +0,0714] en PR-AUC; [$725; $2.777] en coste); **cuál** de las 33
   es, no.

4. **La ventaja de PR-AUC de `e18` no sobrevive al ajuste por la estructura de
   los datos; su ventaja de coste sí.** Con jackknife por cluster de usuario
   (2.300 clusters) el IC del ΔPR-AUC pasa a [−0,0096; +0,0802] — **incluye el
   cero** — mientras que el del Δcoste es [$71; +$2.659] y se mantiene bajo los
   tres esquemas de remuestreo y en 10 de 10 días (D-11). Es decir: la
   afirmación defendible es «**`e18` cuesta menos**, con mayor precision y menor
   FPR»; la afirmación «`e18` tiene mejor PR-AUC» es dependiente del supuesto
   de independencia fila a fila.

5. **Los tres candidatos son indistinguibles entre sí.** Las seis comparaciones
   pareadas (3 pares × 2 métricas) tienen intervalos que incluyen el cero, con
   bootstrap por filas y con jackknife por usuario (D-14). El orden
   «Candidato 1 / 2 / 3» del informe expresa una preferencia de diseño
   (un solo modelo en serving frente a dos, FPR frente a recall), **no** una
   diferencia demostrada. Y el propio §13.3 del informe ya advertía que las
   diferencias de PR-AUC inferiores a 0,01 no son distinguibles: la diferencia
   que separa a `e18` de `s06@e18` es de 0,0072.

### Qué sí puede afirmarse con el estudio completo

- El protocolo de ajuste es correcto, reproducible y no toca la partición de
  confirmación ni el test set.
- **Al menos una** de las 34 arquitecturas mejora al modelo productivo en
  PR-AUC y en coste operativo dentro de esta partición, y esa mejora es
  consistente en los 10 días de `val_confirm`.
- `e18`, `s08@e18` y `s06@e18` **forman parte del grupo de cabeza** de esa
  mejora y son **mutuamente equivalentes** en términos estadísticos.
- La mejora de **coste operativo** de `e18` frente a `e01` es la conclusión más
  sólida del estudio: sobrevive al jackknife por cluster, al bootstrap por
  bloques y a la prueba de leave-one-day-out.
- La superioridad de `e18` en PR-AUC, y la ordenación entre los tres
  candidatos, **no** están estadísticamente establecidas.

### Qué debe ocurrir para que la respuesta cambie

El estudio tiene un recurso intacto y una ruta corta (§G): corregir el marco de
inferencia sin reentrenar (P-01 a P-03, coste cero), acotar la variabilidad de
semilla de los tres candidatos (P-05), y **usar el test una sola vez, sobre una
arquitectura preespecificada y con el contrato de features y la política de
umbrales ya resueltos**. Solo después de ese último paso, y solo si la
arquitectura elegida mantiene la ventaja de coste y la pierde o la conserva de
forma clara en PR-AUC, el término correcto sería «candidato validado».

---

## Anexo A — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| Partición test utilizada | **No.** Las 34 predicciones cubren exactamente `val_select` ∪ `val_confirm`; 0 filas fuera de `val`; 0 filas de test. |
| Modelos entrenados | **Ninguno.** Solo re-análisis sobre predicciones y artefactos persistidos. |
| Umbrales modificados | **Ninguno.** Se usó la bandera persistida `alert_at_selected` y `metrics.json:thresholds.selected`. |
| Recalibración | **Ninguna.** No se aplicó Platt ni isotónica. |
| Generador modificado | **No.** |
| Archivos del repositorio modificados | **Ninguno por esta auditoría.** `git status` muestra modificaciones preexistentes en `fraud_detection_ml/` (`data/generate_synthetic.py`, `src/behavioral/profiler.py`, `src/inference/service.py`, `train.py`) que son estado previo del working tree y no proceden de esta auditoría. |
| Reproducción del bootstrap del informe | **Exacta** con semilla 42: ΔPR-AUC 0,0352906, IC [0,0094324; 0,0668714], proporción 0,9967; Δcoste $1.365, IC [$249,63; $2.360,37], proporción 0,995. |
| Script de auditoría | `C:\Users\CRIST\AppData\Local\Temp\opencode\sv1..sv4*.py` + sus salidas `.json`. |
| Informe auditado | `docs/ml/experimentos-arquitectura-v32.md` no ha sido modificado. |

## Anexo B — Índice de hallazgos

| Id | Hallazgo | Clasificación | Confianza |
|---|---|---|---|
| D-01 | Ninguna de las 34 corridas ajusta nada sobre `val_confirm`; umbrales y pesos en `val_select`, meta-modelo sobre OOF de `train` | VERIFICADO | Alta |
| D-02 | Particiones reconstruidas exactamente (35.740 / 30.379 / 5.361 / 7.659 / 4.595 / 3.064 / 156 frauds); hueco de 15,77 días entre `train_fit` y `val` | VERIFICADO | Alta |
| D-03 | `e07` (logística) se ajusta sobre 35.740 filas frente a 30.379 de las otras 17 corridas supervisadas | VERIFICADO | Alta |
| D-04 | Definiciones de PR-AUC, ROC-AUC, precision, recall, FPR, Brier y P@K/R@K correctas y homogéneas; P@K insensible a empates | VERIFICADO | Alta |
| D-05 | El §2.2 del informe afirma que `val_confirm` no influye en la elección de modelo; el §10 y el diseño adaptativo de la fase `confirmation` lo contradicen | CONTRADICHO | Alta |
| D-06 | Con la regla de selección del informe, `e18` es el ganador en 2/300 replicados (PR-AUC) y 20/400 (coste); `s06@e18` gana el 82 % en PR-AUC | VERIFICADO | Alta |
| D-07 | Con inferencia simultánea (max-T) o Bonferroni/Holm al 5 %, **0 de 33** comparaciones de PR-AUC y de coste conservan significación; `e18` no sobrevive | VERIFICADO | Alta |
| D-08 | Bootstrap: unidad = fila, pareado, IC percentil, 300/400, semilla 42, `p = mean(Δ>0)`, sin control de multiplicidad, 0 remuestreos descartados | VERIFICADO | Alta |
| D-09 | `P = 0,997` es una proporción bootstrap (299/300) con error de Monte Carlo 0,0032; no es un p-valor | CONTRADICHO | Alta |
| D-10 | El resultado es estable frente a la semilla del bootstrap: 20 semillas, IC inferior siempre > 0 | VERIFICADO | Alta |
| D-11 | Con jackknife por usuario el IC del ΔPR-AUC de `e18` pasa a [−0,0096; +0,0802] (**incluye 0**); el del Δcoste se mantiene en los tres esquemas | CONTRADICHO | Alta |
| D-12 | `val_confirm` abarca 10 días con 5–26 frauds por día; el tamaño efectivo es ~10 bloques, no 3.064 filas | VERIFICADO | Alta |
| D-13 | Balance: el ajuste, la reproducibilidad, el sellado del test y la mejora de **coste** de `e18` están validados en esta partición | VERIFICADO | Alta |
| D-14 | `e18`, `s08@e18` y `s06@e18` son **estadísticamente indistinguibles** (6/6 ICs incluyen 0) | VERIFICADO | Alta |
| D-15 | El rango operativo §6.1 es una maximización retrospectiva sobre `val_confirm`; su dispersión (±0,10 de precision) supera las diferencias entre modelos | VERIFICADO | Alta |
| D-16 | El laboratorio solo implementa contrastes contra el baseline; no existe ninguna comparación pareada entre candidatos | VERIFICADO | Alta |
| D-17 | Inventario de incertidumbres no cubiertas: cluster, multiplicidad, dependencia temporal, semilla, split | PARCIALMENTE VERIFICADO | Alta |
| D-18 | La variabilidad de la semilla de entrenamiento no es acotable con los artefactos actuales | NO VERIFICABLE | Media |

## Anexo C — Nota sobre el alcance

Esta auditoría evalúa **el procedimiento de comparación**. No reevalúa la
matriz de resultados (verificada en `docs/ml/independent_architecture_audit.md`:
~700 celdas, 0 diferencias), ni las variables y sus mecanismos
(`docs/ml/feature_engineering_and_leakage_audit.md`). Cuando aquí se citan
cifras del informe es para contrastar la **lectura estadística** con la
medición, no para revalidar la aritmética.
