# Auditoría independiente del informe de arquitectura ML v3.2

> **Documento de auditoría externa. No es un plan de trabajo, no es una propuesta de
> arquitectura y no respalda ninguna de las opciones que el informe recomienda.**
> Su único objeto es contrastar las afirmaciones de
> `docs/ml/experimentos-arquitectura-v32.md` (en adelante, *el informe*) con la
> evidencia disponible en el repositorio, y dejar por escrito qué está respaldado,
> qué no lo está, y qué sigue sin saberse.

| | |
|---|---|
| **Objeto auditado** | `docs/ml/experimentos-arquitectura-v32.md` (775 líneas, 15 secciones) |
| **Artefactos contrastados** | `fraud_detection_ml/experiments/lab_runs/` (34 corridas + 2 estudios de fusión), `fraud_detection_ml/src/experiment_lab/`, `fraud_detection_ml/src/`, `fraud_detection_ml/configs/`, `artifacts/3.0.0/`, `docs/decisiones/`, historial Git |
| **Fecha de la auditoría** | 2026-11-12 |
| **Perfil del auditor** | investigador senior en ML / revisor científico / evaluador de fraude |
| **Veredicto global** | **El informe es numerically faithful pero interpretativamente sobredimensionado.** Todas las celdas de las tablas 4.1–4.3, 5.1, 5.2, 6.1, 6.2 y 6.3 se reproducen desde los artefactos; las conclusiones narrativas, en cambio, se apoyan en (a) una columna mal nombrada, (b) dos referencias de baseline mezcladas en la misma tabla, (c) una notación `P` que se lee como p-valor y no lo es, y (d) tres afirmaciones de superiority que el propio informe desmiente en sus propias tablas. |

---

## 0. Método, alcance y límites de esta auditoría

### 0.1 Qué se hizo

1. Lectura íntegra del informe (775 líneas) y mapeo de cada afirmación a las
   tablas 4.1–4.3, 5.1, 5.2, 6.1, 6.2, 6.3, 7 y a los artefactos que las originan.
2. **Verificación numérica reproducible** (solo lectura) de las tablas del informe
   contra `comparison_all.csv`, `pr_auc_significance.csv`, `cost_significance.csv`,
   `operating_range.csv` y los `confusion_matrix.json` / `predictions_val.csv` de
   cada corrida.
3. **Recálculo independiente**: coste = `FP·5 + FN·150`, `TP+FN`, `TP+FP+FN+TN`,
   recall, precision, FPR, PR-AUC desde `predictions_val.csv`, bootstrap pareado de
   PR-AUC (300 remuestreos, seed 42) y de coste (400 remuestreos), solapes de
   detección (`added_tp`, `added_fp`,erpados reales ganados/perdidos).
4. **Inspección de código** del laboratorio (`src/experiment_lab/`), del pipeline
   productivo (`src/features/`, `src/preprocessing/`, `src/inference/`,
   `src/behavioral/`), de la configuración (`configs/`) y de los ADRs.
5. **Contraste con el historial Git** de la configuración, de los ADRs y del
   estado de versionado del propio laboratorio.
6. Reconstrucción del dataset sintético para cuantificar los artefactos del
   generador (`D_NEW_*`), la semántica real de `is_cold_start` y el
   comportamiento del target encoding en train vs. evaluación.

### 0.2 Qué NO se hizo (y por qué importa)

- **No se ejecutó ni una sola corrida nueva.** Todos los artefactos existentes
  bastan para verificar lo verificable; además, reentrenar habría introducido
  resultados que el informe no contiene y que no podrían contrastarse con él.
- **No se modificó código, configuración, artefactos ni el informe auditado.**
  Todos los scripts de verificación se escribieron fuera del repositorio
  (`%TEMP%\opencode\`) y son de solo lectura.
- **No se evaluó la suite de pruebas.** No forma parte del objeto auditado.
- **No se consultó información externa.** Toda la evidencia es interna al
  repositorio en el estado en que se entrega.

### 0.3 Límites de esta auditoría (declarados, no resueltos)

| # | Límite | Consecuencia |
|---|---|---|
| L1 | El laboratorio (`src/experiment_lab/`) y sus artefactos (`experiments/`) **no están versionados en Git** (`git status` → `?? fraud_detection_ml/src/experiment_lab/`, `?? fraud_detection_ml/experiments/`, `?? docs/ml/…`) | El `git_sha` que registran las corridas (`3654cb0…`) **no reconstruye el laboratorio**. La reproducibilidad que el informe afirma en §2.5 es *interna al directorio de trabajo*, no *reproducible desde el repositorio*. |
| L2 | No hay log del intento de fusión abortado por el guard (`INC-001`); `fusion_run.log` sólo contiene la ejecución posterior | La causa raíz del incidente sólo consta en `incidents.json`, un documento redactado por quien ejecutó el incidente. |
| L3 | `val_confirm` se evaluó una sola vez por corrida y el `test` nunca se materializó | No es posible reconstruir el proceso de decisión desde los artefactos; sólo desde las preguntas registradas en `program_matrix.json` / `program_confirmation.json`. |
| L4 | El dataset es sintético | Toda conclusión sobre `device_target_enc`, `D_NEW_*` o la cold start es una conclusión **sobre este generador**, no sobre fraude real. El informe lo reconoce en §13.1; esta auditoría lo confirma. |
| L5 | `FP=$5`, `FN=$150` son costos **declarados**, no validados | Todo el ranking por coste depende de esa suposición. El informe lo reconoce en §2.4. |

### 0.4 Clasificación usada

| Clase | Significado |
|---|---|
| **VERIFICADO** | La afirmación se reproduce exactamente desde los artefactos o el código. |
| **PARCIALMENTE VERIFICADO** | La parte numérica se reproduce; la interpretación o el alcance no se sostiene sin matices no declarados. |
| **NO VERIFICABLE** | No existe evidencia suficiente en el repositorio; el informe afirma más de lo que los artefactos sostienen. |
| **CONTRADICHO** | Los artefactos o el código contradicen la afirmación. |

En las secciones 2 y 3 cada afirmación se desglosa en los siete campos exigidos:
**(1) afirmación del informe**, **(2) evidencia documental**, **(3) evidencia en
código/artefactos**, **(4) resultado**, **(5) contraargumento técnico**, **(6)
nivel de confianza y clasificación**, **(7) información faltante**. La sección 5
es la lista consolidada de correcciones, con referencia al hallazgo de detalle.

---

## 1. Resumen de hallazgos

### 1.1 Resultado agregado

| Dimensión | Resultado |
|---|---|
| Celdas numéricas verificadas | ~700 (tablas 4.1, 4.2, 4.3, 5.1, 5.2, 6.1, 6.2, 6.3) |
| Celdas que **no** reproducen el artefacto | **0** (con un parser de miles corregido: `$4.560` = 4560, `1.115` = 1115) |
| Correlaciones internally inconsistent (TP+FN≠156, suma≠3064, coste≠FP·5+FN·150) | **0 de 34** |
| PR-AUC recomputado desde `predictions_val.csv` | **34/34 reproducen el valor persistido** |
| Bootstrap pareado (PR-AUC n=300, coste n=400, seed 42) | **reproduce bit a bit** `pr_auc_significance.csv` y `cost_significance.csv` |
| Guard de artefactos | 34/34 con `production_artifacts_unchanged: true` |
| Test split | 34/34 `sealed`; 0 `predictions_test.csv`; 0 evaluaciones |
| **Afirmaciones narrativas con contradicción en los propios artefactos** | **13** (I-01 … I-13) |
| **Decisiones sin justificación suficiente** | **9** (D-01 … D-09) |
| **Afirmaciones plenamente respaldadas** | **14** (R-01 … R-14) |
| **Correcciones de redacción necesarias** | **19** (C-01 … C-19) |
| **Preguntas abiertas que el informe no cierra** | **10** (P-01 … P-10) |

### 1.2 Lo que el informe acierta

El trabajo experimental **está bien hecho en lo mecánico**. Las 34 corridas están
persistidas de forma reproducible (config, hash, dataset SHA-256, versiones,
`git_sha`, predicciones por fila), las matrices de confusión son internamente
consistentes en el 100 % de los casos, el bootstrap pareado es reproducible
exactamente, el `test` está efectivamente sellado y el guard de artefactos
funcionó (detectó y abortó una mutación real). Los números publicados en las
tablas **son** los números de los artefactos. Esto es un logro real y esta
auditoría lo reconoce explícitamente.

### 1.3 Lo que el informe exagera o contradice

El problema no es aritmético: es **interpretativo**. Los hallazgos que siguen
son, en orden de gravedad:

1. **La tabla 7 mezcla dos baselines.** Las filas `s08@e18` y `s06@e18` se han
   copiado de `fusion_studies/e18/…/incremental_gain.json` (base = **e18**,
   TP 2/FP 25 y TP 4/FP 99), mientras que las otras 20 filas provienen de
   `comparison_all.csv`, donde **todas** las columnas incrementales se calculan
   contra **e01** (`program.py:529` → `baseline_name = BASELINE_NAME =
   "e01_lgbm_production_reference"`). En la misma tabla, dos filas están medidas
   contra un modelo y el resto contra otro, sin declararlo.
2. **La columna «Fraudes perdidos vs baseline» no es eso.** Es el **FN propio**
   del modelo (`program.py:562`: `missed_tp = sum(~flagged & (y_true == 1))`).
   Verificado en las 34 filas: `frauds_missed_vs_baseline == val_confirm_fn` en
   todas. e18 **gana 7 fraudes y pierde 6** frente a e01 (138 → 139 TP); la
   columna dice 17.
3. **`P` no es un p-valor.** Es `mean(deltas > 0)` sobre el bootstrap
   (`p_improvement` / `p_cheaper`). Un «P = 0.997» significa *«99,7 % de los
   remuestreos favorecen al candidato»*; un p-valor de 0.997 significaría *no
   significativo*. El resumen ejecutivo (§0), §10, §12 y §15 lo redactan con
   notación de p-valor.
4. **«e18 domina todos los rangos operativos» es falso sobre las 34 corridas.**
   En `operating_range.csv`, `s06@e18` le gana en recall ≥ 0,70 (0,8615 vs
   0,8271) y `s08@e18` en recall ≥ 0,90 (0,5018 vs 0,4505). *Es cierto* si se
   restringe a las 18 corridas supervisadas — pero el informe define el estudio
   como de 34 corridas y en §10/§15 presenta `s06` y `s08` como candidatos
   viables. El propio §6.1 del informe publica la tabla que desmiente la frase.
5. **«Recall idéntico al baseline (0,891)» es falso.** e01 = 0,8846 (138 TP);
   e18 = 0,8910 (139 TP). No son idénticos; la diferencia es de un fraude.
6. **«e18 tiene menor PR-AUC que e06» (§6.1) es falso**, y **«e06 es el mejor en
   el rango medio»** también: e15 = 0,8349 > e06 = 0,8244, y en recall ≥ 0,80
   e18 = 0,7440 > e06 = 0,6906. **«El baseline es el mejor en el rango
   conservador»** también es falso: en recall ≥ 0,70 e18 gana en precision
   (0,8271 vs 0,8209), FPR (0,00791 vs 0,00825), alertas (133 vs 134) y coste
   ($7.015 vs $7.020).
7. **«21 features» (§15) es falso**: `feature_config.json` de e18 contiene **19**
   features. El propio §10 dice 19. Contradicción interna.
8. **«Reutiliza una decisión ya vigente (pesos 0,70/0,30 para cold start,
   ADR-001)» es incorrecto**: la política vigente en `configs/risk_fusion.yaml`
   y en ADR-001 es **0,85/0,15/0,00**. Los pesos 0,70/0,30 pertenecen al
   *config anterior* (commit `ecf2588`) y fueron cambiados en `5666971`. El
   propio código del laboratorio reproduce el valor desactualizado
   (`fusion.py:88` `w_anomaly_cold: float = 0.30`, con el comentario «production
   cold weights 0.70/0.30»).
9. **La justificación del `device_target_enc` como «artefacto del generador» no
   se sostiene con los datos**: los dispositivos `D_NEW_*` son 591 filas, 100 %
   fraude, **cada uno único**, y su target encoding cae a la media global
   (0,0563) por ser categorías no vistas. El PR-AUC del `device_target_enc`
   **restringido a filas con dispositivo visto** es **0,0469** — por debajo de la
   prevalencia base (0,0552). El artefacto `D_NEW_*` explica `is_new_device`, no
   el gain de `device_target_enc`. Lo que sí es real es una **desalineación
   train/serving**: en train el encoder produce valores *out-of-fold*
   (PR-AUC 0,2475) y en evaluación produce valores *full-fit* (PR-AUC 0,0712);
   el 99,74 % de las filas de train cambia de valor entre ambos ajustes.
10. **«La velocity vuelve a 0 tras un reinicio» (§3.1) es falso**: el perfil de
    comportamiento **se persiste** (`behavior_profiles.pkl`, 4.995 usuarios con
    historial reciente: 1–19 transacciones, media 7,2) y **se recarga al
    arrancar** (`service.py:79-92`). La discrepancia train/serve de la velocity
    es real, pero por otra causa (historial completo de train vs. perfil en
    memoria con solo transacciones legítimas, y `is_duplicate_candidate`).
11. **El laboratorio no está versionado** y `af180ebe…` — que el §11 llama
    «el estado del commit» — **no es un objeto de Git** (`git cat-file -t
    af180ebe` → *Not a valid object name*): es el digest del árbol de
    `artifacts/3.0.0`.

### 1.4 La lectura honesta del conjunto

El resultado de fondo del estudio es real: **existe una arquitectura
supervisada (`e18`) que mejora de forma medible y reproducible el PR-AUC
(+0,0353) y el coste (−$1.365) frente al baseline, con FPR un 65 % menor, y
que lo hace eliminando features que en serving se comportan de forma distinta
de como se entrenaron.** Eso está respaldado (R-01, R-02, R-05, R-06, R-07).

Lo que **no** está respaldado es la superlativa que el informe le añade: que
`e18` sea «el mejor resultado del estudio» (§12), que «domine todos los rangos
operativos» (§0, §10, §15), que su recall sea «idéntico» al baseline (§10), ni
que su advantage se componga de «tres piezas necesarias» (§12). El propio
informe publica los datos que desmienten esas cuatro frases.

---

## 2. Inconsistencias detectadas

### I-01 · La tabla 7 mezcla dos referencias de baseline sin declararlo

1. **Afirmación del informe.** §7, tabla «Detección incremental respecto al
   baseline»: 22 filas con la columna «Fraudes añadidos / FP añadidos /
   Precision de lo añadido / Fraudes perdidos vs baseline / Coste de lo añadido»,
   '') bajo el título «Alertas que el baseline **no** lanza». Fila
   `s08@e18 (meta-modelo) | 2 | 25 | 0.0740 | 15 | −$175` y fila
   `s06@e18 (pesos cold-start) | 4 | 99 | 0.0388 | 14 | −$105`.
2. **Evidencia documental.** `docs/ml/experimentos-arquitectura-v32.md`, §7
   (tabla de 22 filas); §14.2 lista `comparison_all.csv` y
   `fusion_studies/<base_run_id>/incremental_gain.json` como fuentes.
3. **Evidencia en código/artefactos.**
   - `program.py:529` → `baseline_name: str = BASELINE_NAME`, y
     `program.py:544-547` fija `base_flags` **a partir del baseline global**
     (`e01`) para **todas** las corridas, sin mirar `study.base_run_id`.
   - `comparison_all.csv` → la fila de `s08_meta_logistic_oof` con base e18
     tiene `added_tp=8, added_fp=25, added_precision=0.2424,
     cost_added=−1075`; la de `s06_fusion_cold_start_weights` con base e18
     tiene `added_tp=8, added_fp=70, added_precision=0.1026,
     cost_added=−850`.
   - `fusion_studies/e18_conf_full_hygiene__96463c5d184b/incremental_gain.json`
     → `s08`: `added_tp=2, added_fp=25, added_precision=0.0741,
     cost_delta_vs_base=−175`; `s06`: `added_tp=4, added_fp=99,
     added_precision=0.0388, cost_delta_vs_base=−105`.
   - Conclusión: **las dos filas `s0x@e18` de la tabla 7 coinciden exactamente
     con `incremental_gain.json` (base e18); las otras 20 coinciden exactamente
     con `comparison_all.csv` (base e01).**
4. **Resultado.** La tabla es internamente incoherente: mezcla dos baselines en
   la misma columna. Ejemplo verificable: para `s08@e18`, el número «2 Krebs
   añadidos» mide la ganancia sobre **e18**, mientras que para `e18` (fila
   inmediatamente anterior) el número «7» mide la ganancia sobre **e01**. La
   comparación visual entre filas no es válida.
5. **Contraargumento técnico.** Podría argumentarse que el incremental gain es
   siempre relativo a la base *del estudio de fusión*, y que la tabla documenta
   dos estudios distintos. Pero (a) el encabezado de la sección y de cada fila
   no lo dice, (b) `s08@e01` y `s05@e01` sí están en la tabla con base e01,
   de modo que la columna mezcla ambas bases, y (c) el §7 cierra con una
   comparación de ratios FP/fraude entre filas que, por tanto, no son
   comparables.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Qué baseline se usa en cada fila debería figurar
   como columna explícita (o la tabla debería dividirse en dos).

---

### I-02 · La columna «Fraudes perdidos vs baseline» es el FN propio del modelo

1. **Afirmación del informe.** §7, columna «Fraudes perdidos vs baseline»:
   `e18` = 17, `e15` = 17, `e13` = 12, `s01` = 49, `s02` = 50. Con la lectura
   natural («cuántos fraudes deja de ver respecto al baseline»), la fila de
   `e18` debería mostrar las **pérdidas** de e18 frente a e01.
2. **Evidencia documental.** §7: «Alertas que el baseline no lanza… La columna de
   coste es el coste de las alertas añadidas». Nowhere se define la columna
   «Fraudes perdidos vs baseline».
3. **Evidencia en código/artefactos.**
   - `program.py:562` → `missed_tp = int(np.sum(~flagged & (y_true == 1)))`:
     **falsos negativos propios del modelo**, no una comparación con el baseline.
   - `report.py:151` etiqueta la columna como «Fraudes perdidos vs baseline»
     sobre un valor que significa otra cosa.
   - Verificación independiente sobre `predictions_val.csv`: para las 34
     corridas, `frauds_missed_vs_baseline == val_confirm_fn` en el **100 %** de
     los casos.
   - Solape real e18 vs e01 recalculado: e18 TP = 139, e01 TP = 138;
     **gana 7** (e18 los ve, e01 no) y **pierde 6** (e01 los ve, e18 no).
4. **Resultado.** **CONTRADICHO.** El número correcto de fraudulencias que e18
   pierde frente a e01 es **6**, no 17. El 17 es el total de fraudes que e18 no
   detecta (de 156).
5. **Contraargumento técnico.** Un lector distraído podría leer «17» como
   «fraudes no detectados por e18» (que es cierto) — pero el encabezado dice
   «vs baseline», que es falso. El riesgo es real: la columna se usa en §7 para
   argumentar que `e18` «detecta 7 frauds adicionales», lo que sólo es
   interpretable si se sabe que la columna homónima no mide pérdidas.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** El solape de detección (ganados/perdidos) no se
   publica en ninguna tabla del informe; sin él, la columna es engañosa.

---

### I-03 · «P = 0.997» no es un p-valor

1. **Afirmación del informe.** §0 L26: «(+0.0353, IC 95 % [+0.0094, +0.0669],
   **P = 0.997**)»; §10: «P = 0.997», «P = 0.995», «P = 1.000»; §12:
   «P = 0.997», «P = 0.995», «P = 0.988»; §15: «PR-AUC +0.0353 (P=0.997),
   coste -$1.365 (P=0.995)». En las tablas 5.1 y 5.2 la columna se titula
   «P(supera al baseline)» / «P(más barato)».
2. **Evidencia documental.** `program.py:674` y `program.py:812`.
3. **Evidencia en código/artefactos.**
   - `program.py:674` → `"p_improvement": float(np.mean(deltas > 0))`.
   - `program.py:812` → `"p_cheaper": float(np.mean(deltas > 0))`.
   - `metrics.py:361` → idéntica construcción.
   - En consecuencia: **0,997 = fracción de remuestreos del bootstrap en los que
     el delta favorece al candidato**. No es una probabilidad nula, no tiene
     nivel de significación nominal y no admite corrección por multiplicidad
     como un p-valor.
   - Coherencia con el intervalo: el CI 95 % es de percentiles y el valor `P` es
     una probabilidad bootstrap distinta; **no** son el mismo objeto y el
     informe los usa como si fueran dos formas de expresar lo mismo.
4. **Resultado.** **CONTRADICHO en la forma**, correcto en la sustancia: el
  bootstrap sí indica que la mejora de e18 es robusta (IC 95 % [+0,0094,
   +0,0669] excluye 0). Pero la notación `P = 0.997` en el resumen ejecutivo y
   en las conclusiones es indistinguible de un p-valor, y se lee al revés.
5. **Contraargumento técnico.** En las tablas 5.1/5.2 el rótulo («P(supera al
   baseline)») es correcto y no engañoso; el problema está en el resumen, que
   condensa a notación de p-valor sin conservar el rótulo. Una corrección
   cosmetics (cambiar «P = 0.997» por «P(remuestreos a favor) = 0,997») resuelve
   el problema sin tocar ninguna cifra.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO (notación) /
   PARCIALMENTE VERIFICADO (contenido)**.
7. **Información faltante.** Ni el informe ni el código declaran que se trata de
   una probabilidad bootstrap. Falta además el número de remuestreos en el
   cuerpo del texto (sí aparece en §2.3: 300 y 400).

---

### I-04 · «e18 domina todos los rangos operativos» es falso sobre las 34 corridas

1. **Afirmación del informe.** §0 (hallazgo 1): «**La arquitectura completa
   (`e18`) domina todos los rangos operativos**»; §10: «**Domina todos los
   rangos operativos**: mejor precision en recall ≥ 0.70 (0.827), ≥ 0.80 (0.744)
   y ≥ 0.90 (0.4505), con el menor FPR y el menor número de alertas en cada
   rango»; §12: «y dominate en todos los rangos operativos»; §15 opción A:
   «Domina todos los rangos operativos».
2. **Evidencia documental.** §6.1 (tabla de rango operativo), §4.3 (tabla de
   fusión sobre e18), §10 (candidatos 2 y 3).
3. **Evidencia en código/artefactos.** `operating_range.csv` (34 corridas × 3
   objetivos de recall):
   | recall ≥ | mejor precision | e18 | posición de e18 |
   |---|---|---|---|
   | 0,70 | `s06@e18` 0,8615 (fpr 0,00619, 130 alertas) | 0,8271 (fpr 0,00791, 133) | **5.ª de 34** |
   | 0,80 | `s04@e18` / `e18` / `s05@e18` 0,7440 | 0,7440 (fpr 0,01479, 168) | 2.ª (empate) |
   | 0,90 | `s08@e18` 0,5018 (fpr 0,04814, 281) | 0,4505 (fpr 0,05915, 313) | **3.ª de 34** |
   Además, en recall ≥ 0,90 e18 **no** tiene el menor FPR (`s08@e18` 0,04814 vs
   0,05915) **ni** el menor número de alertas (281 vs 313) **ni** el menor coste
   ($2.950 vs $3.110), contra lo afirmado literalmente.
4. **Resultado.** **CONTRADICHO** sobre el conjunto de 34 corridas. La propia
   tabla §6.1 del informe lo muestra: la fila `s06@e18` lleva 0,8615 en negrita
   en la columna «P @recall ≥ 0.70» y la fila `s08@e18` lleva 0,5018 en negrita
   en «P @recall ≥ 0.90».
5. **Contraargumento técnico.** **El contraargumento es válido si se acota el
   alcance.** Recalculado sobre **sólo las 18 corridas supervisadas**, `e18`
   es **1.ª en precision en los tres tramos** (0,8271 / 0,7440 / 0,4505), por
   encima de `e01` (0,8209 / 0,6250 / 0,2366), `e15` (0,7285 / 0,6737 / 0,4448)
   y `e17` (0,8029 / 0,7119 / 0,4396). Es decir: la afirmación es **verdadera
   dentro de la familia supervisada** y **falsa sobre el estudio tal como el
   informe lo define** («en total 34 corridas»). En coherencia con su propia §6.1
   (que incluye las 8 filas de fusión), la frase debeQualifier el alcance.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO** (con
   contraargumento que reduce el alcance a las 18 corridas supervisadas).
7. **Información faltante.** Falta la frase «entre las 18 corridas
   supervisadas» y la comparación con las 8 de fusión en el mismo tramo.

---

### I-05 · «Recall idéntico al baseline (0,891)» es falso

1. **Afirmación del informe.** §0 (hallazgo 1): «con el **mismo recall** (0.891)»;
   §10 candidato 1: «Recall **idéntico** al baseline (0.891) con precision
   0.271 → 0.519».
2. **Evidencia documental.** §4.1 (tabla comparativa) — donde los valores de
   recall **sí** son correctos y **difieren**: `e01` 0,8846, `e18` 0,8910.
3. **Evidencia en código/artefactos.** `confusion_matrix.json` de e01
   (`tp=138, fn=18`) y de e18 (`tp=139, fn=17`); `comparison_all.csv`
   (`val_confirm_recall` 0,884615… y 0,891025…; TP 138 y 139). El denominador
   es el mismo (156 frauds). Solape recalculado: e18 gana 7, **pierde 6**.
4. **Resultado.** **CONTRADICHO.** El recall de e18 es 0,8910 y el de e01 es
   0,8846: e18 detecta **un fraude más**, no el mismo número. La afirmación
   «idéntico» es falsa; la afirmación «muy próximo» sería cierta.
5. **Contraargumento técnico.** La diferencia es de 1 fraude sobre 156 (0,64 pp);
   en términos operativos la diferencia es marginal, y el argumento de fondo del
   §10 («mismo recall con menos falsos positivos») **sigue siendo sustantivamente
   defendible**: e18 pasa de 372 a 129 FP con 1 TP más. La errata está en la
   palabra «idéntico» y en el número entre paréntesis, no en la tesis.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Publicar el solape (7 ganados / 6 perdidos) haría
   la afirmación precisa sin perder fuerza.

---

### I-06 · §6.1 «Lectura clave»: tres afirmaciones refutadas por la tabla que las precede

1. **Afirmación del informe.** §6.1: «**Lectura clave**: `e15` tiene **menor
   PR-AUC global** que `e06` en su punto de coste, pero **duplica la precision
   en el rango de recall alto** […] `e06` es el mejor en el rango medio (recall
   ≥ 0.80: precision 0.691). El baseline es el mejor en el rango conservador
   (recall ≥ 0.70: FPR 0.0083 con 134 alertas frente a 133 de `e18`, pero con
   precision 0.821 frente a 0.827 y **el menor coste: $7.015 frente a $7.020**,
   diferencia no concluyente)».
2. **Evidencia documental.** La propia tabla §6.1 del informe.
3. **Evidencia en código/artefactos.**
   - PR-AUC `val_confirm`: `e15` = **0,8349**, `e06` = **0,8244** →
     e15 tiene **mayor** PR-AUC, no menor. (`comparison_all.csv`; §4.1 del
     informe lo muestra: e15 0,8349, e06 0,8244.)
   - recall ≥ 0,80: `e18` = **0,7440**, `e06` = **0,6906**, `e01` = 0,6250
     (`operating_range.csv`) → e06 **no** es el mejor en el rango medio.
   - recall ≥ 0,70: `e18` = precision 0,8271 / FPR 0,00791 / 133 alertas /
     $7.015; `e01` = precision 0,8209 / FPR 0,00825 / 134 alertas / $7.020
     (`operating_range.csv`) → el baseline **no** es el mejor: e18 gana en los
     cuatro criterios. El propio texto reconoce «precision 0.821 frente a
     0.827» y aun así afirma que el baseline es el mejor.
4. **Resultado.** **CONTRADICHO** en las tres proposiciones.
5. **Contraargumento técnico.** La frase «duplica la precision en el rango de
   recall alto» sí es defendible si se refiere a `e15` frente a `e01`
   (0,4448 vs 0,2366, ×1,88). Y la «diferencia no concluyente» en el rango
   conservador es honesta: la diferencia de coste es de $5 sobre $7.000. Lo que
   no es defendible es calificar al baseline de «el mejor» cuando el propio
   enunciado enumera cuatro métricas en las que e18 le gana.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Ninguna: los tres datos están en la tabla
   inmediatamente anterior y en `operating_range.csv`.

---

### I-07 · «21 features» (e18) frente a 19 reales

1. **Afirmación del informe.** §15, opción A: «**Un solo modelo**, 21 features,
   pipeline más simple»; §10, candidato 1: «**19 features en lugar de 25**
   (pipeline más simple)».
2. **Evidencia documental.** Ambos enunciados en el mismo documento.
3. **Evidencia en código/artefactos.**
   `experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/feature_config.json`
   → `feature_list` con **19** entradas (las 25 de producción menos
   `country_encoded`, `merchant_target_enc`, `device_target_enc`, `tx_count_5min`,
   `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate`, más
   `is_cold_start`). `run.json` → `n_features = 19`. Recuento automático de las
   34 corridas: e01–e07 = 25, e08/e09/e11 = 26, e10 = 27, e12 = 23, e13 = 21,
   e14 = 20, **e15 = 22**, e16/e17/e18 = 19.
4. **Resultado.** **CONTRADICHO** con la tabla §15 y con el propio §10, que dice
   19. (El 21 corresponde a `e13_abl_drop_dead_velocity`, no a e18.)
5. **Contraargumento técnico.** Podría ser una errata de transcripción; el resto
   del §10 y del §12 es coherente con 19. Pero aparece en la **tabla de
   decisión final**, que es la parte que un lector usa para elegir.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Ninguna.

---

### I-08 · «Reutiliza una decisión ya vigente (pesos 0,70/0,30, ADR-001)»

1. **Afirmación del informe.** §10, candidato 3: «**Reutiliza una decisión ya
   vigente** (pesos 0.70/0.30 para cold start, ADR-001): no requiere un segundo
   modelo»; §4.2/§4.3: «pesos cold-start (0.70/0.30)»; §15, opción C: «los
   pesos de cold start 0.70/0.30».
2. **Evidencia documental.**
   `docs/decisiones/adr-001-risk-fusion-v311.md` → «Pesos cold start:
   0.85/0.15/0.00 (intencionalmente distintos)».
   `fraud_detection_ml/configs/risk_fusion.yaml` → `cold_start_weights` con
   `fraud_probability: 0.85, anomaly_score: 0.15, behavioral_deviation: 0.00`.
3. **Evidencia en código/artefactos.**
   - `git log -- configs/risk_fusion.yaml` → `ecf2588` (config con 0,70/0,30) y
     `5666971` («feat(ml): mejora de señales auxiliares… - Pesos cold start:
     0.85/0.15/0.00 (intencionalmente distintos)»).
   - `src/experiment_lab/fusion.py:15` — comentario: «s06 cold-start-aware
     weights (production cold weights **0.70/0.30**)»; `fusion.py:88` —
     `w_anomaly_cold: float = 0.30`; `fusion.py:209` — la *pregunta* del
     experimento: «Los pesos de cold start de produccion (0.70/0.30)».
   - `src/experiment_lab/fusion.py:446-451` aplica esos valores.
4. **Resultado.** **CONTRADICHO.** La decisión vigente es **0,85/0,15/0,00**.
   Los pesos 0,70/0,30 son la política **retirada** en `5666971` (24-10-2026),
   replicada por el laboratorio en su propio código. Es decir: el laboratorio
   evaluó una política de cold start que **el producto ya no aplica**.
5. **Contraargumento técnico.** El ADR-001 (versión 3.1.1) es el que el
   laboratorio cita; podría argumentarse que el documento contiene ambos
   juegos de pesos en secciones distintas (el histórico y el vigente). Pero el
   `git show 5666971` del propio ADR deja claro cuál sustituye a cuál, y
   `configs/risk_fusion.yaml` — la fuente que el servicio carga — usa
   0,85/0,15/0,00. La caracterización «decisión ya vigente» no es sostenible.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Por qué se eligió reimplementar en el laboratorio
   los pesos **retirados** en lugar de los vigentes. No hay ninguna nota que lo
   justifique.

---

### I-09 · El target encoding y el «artefacto del generador»

1. **Afirmación del informe.** §3: «**Target encodings de alta cardinalidad**:
   `country_encoded`, `merchant_target_enc`, `device_target_enc`. Son las
   features de mayor cardinalidad y las que más dependen del comportamiento del
   generador sintético»; §3: e11 «¿Qué cota superior aporta `device_seen_in_train`
   (**artefacto del generador**)?»; §10: «(a) eliminar los target encodings de
   alta cardinalidad, que en el baseline eran la **segunda feature por ganancia**
   (18 %) y en `e06` la primera (31 %), **correlacionadas con el artefacto del
   generador (`D_NEW_*`)** y por tanto no reproducibles en producción real».
2. **Evidencia documental.** §3.1 y §13.1 (que advierte que las conclusiones
   sobre `device_target_enc` «son conclusiones **sobre este generador**»).
3. **Evidencia en código/artefactos.**
   - `data/generate_synthetic.py:170` → `device = f"D_NEW_{rng.randint(...)}"`:
     cada dispositivo `D_NEW_*` es **único**. En el dataset: 591 filas `D_NEW_*`,
     **591 fraudulentas (100 %)**, 21,05 % de todos los frauds, 0 legítimas;
     5.834 dispositivos en total, 591 de ellos de una sola aparición.
   - Reconstrucción del target encoding con el encoder real
     (`src/preprocessing/encoder.py`, smoothing 10, fit en `train_fit`):
     PR-AUC de `device_target_enc` en `val_confirm` = **0,0712**; **restringido
     a las filas con dispositivo visto** = **0,0469**, por debajo de la
     prevalencia base (0,0552).
   - Los dispositivos `D_NEW_*` **no aparecen en el mapa de encoding** (son
     categorías no vistas) → su valor es la media global (0,0563), es decir,
     **no aportan señal**. El artefacto explica `is_new_device`, no
     `device_target_enc`.
   - `feature_importances.csv` de e01: `device_target_enc` 18,08 % de la ganancia;
     de e06: 31 % (coincide con el informe).
   - `src/preprocessing/encoder.py:149` → `ORDINAL_COLS = ["country"]`:
     **`country_encoded` NO es un target encoding**; es un `OrdinalEncoding`
     de 20 valores. El §3 lo llama «target encoding de alta cardinalidad».
4. **Resultado.** **CONTRADICHO** en el mecanismo (la correlación con `D_NEW_*`
   no se sostiene: los dispositivos `D_NEW_*` no aportan señal al encoding) y
   en la clasificación de `country_encoded` (no es target encoding, ni de alta
   cardinalidad: 20 valores). La afirmación de que los target encodings «no son
   reproducibles en producción real» **sí** se sostiene por otra razón, que el
   informe no menciona.
5. **Contraargumento técnico.** El argumento del informe tiene un núcleo
   verdadero: los target encodings **sí** son problemáticos en producción. Pero
   el motivo real, verificable, es distinto y más fuerte: **el encoder calcula
   valores out-of-fold en train y full-fit en evaluación/serving.** Medido con
   el encoder del repositorio: en `train_fit` el `device_target_enc` tiene
   PR-AUC **0,2475** (OOF) frente a **0,0712** (full-fit sobre `val_confirm`);
   el **99,74 %** de las filas de train cambia de valor entre ambos ajustes
   (desviación media 0,0107, máx. 0,2530). El modelo **aprende** una señal
   que en serving **no es la misma** — una discrepancia *train/serve* real,
   medida, y mucho más relevante que la hipótesis del generador.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO** (mecanismo
   atribuido) / **PARCIALMENTE VERIFICADO** (conclusión de fondo).
7. **Información faltante.** Falta la medición del shift OOF→full-fit, que es
   la evidencia que realmente sostiene la recomendación de eliminar los target
   encodings.

---

### I-10 · «La velocity vuelve a 0 tras un reinicio»

1. **Afirmación del informe.** §3.1: «**Velocity no reproducible en serving**
   (`tx_count_5min`, `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate`):
   en entrenamiento se calculan en batch sobre todo el historial del usuario; en
   serving se recalculan para una única transacción a partir del perfil **en
   memoria del proceso** (`src/inference/service.py:174`), que **vuelve a su
   valor por defecto (0) tras un reinicio** o en despliegues sin estado. Es una
   discrepancia *train/serve*, no una feature muerta en sentido absoluto».
2. **Evidencia documental.** §3.1; §10 («sin velocity no reproducible»);
   §15 opción A («sin velocity no reproducible en serving»).
3. **Evidencia en código/artefactos.**
   - `src/inference/service.py:79-92` → el servicio **carga**
     `behavior_profiles.pkl` al arrancar («Behavioral profiles loaded (N
     users)»).
   - `src/inference/service.py:351` (`save_profiles`) → **persiste** el perfil
     en `artifacts/3.0.0/behavior_profiles.pkl`; `atexit` (línea 93) y
     `update_profile` (línea 297) lo mantienen actualizado.
   - `artifacts/3.0.0/behavior_profiles.pkl` → **4.995 perfiles**, los 4.995 con
     `recent_timestamps` no vacío (1–19 transacciones, media 7,2; `last_transaction_at`
     hasta 2023-04-16).
   - `src/behavioral/profile.py:62` → `_max_recent: int = 200` (las 200 últimas
     transacciones; ninguno de los usuarios del producto supera 18).
4. **Resultado.** **CONTRADICHO.** En el despliegue estándar la velocity **no**
   vuelve a 0 tras un reinicio: el historial se persiste y se recarga. La
   discrepancia train/serve de la velocity es **real**, pero su causa es otra:
   en el laboratorio la velocity de validación se calcula con
   `_compute_velocity_with_history(self._train_history, X)`, es decir **todas**
   las filas de `train_fit` (incluidas las fraudulentas), mientras que en
   serving se usa el perfil en memoria, que **sólo acumula transacciones
   legítimas** y se actualiza en vivo (`service.py:297`).
5. **Contraargumento técnico.** En un despliegue **efímero** o sin volumen
   persistente (contenedor sin volumen montado, `artifacts/` regenerado) sí
   habría pérdida de estado. El informe no distingue esos despliegues. La
   afirmación, tal como está escrita, describe el caso por defecto y es falsa.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Falta la caracterización del mecanismo real
   (historial completo vs. sólo legítimas) y la evidencia de que la
   discrepancia medida en e13/e18 no es un artefacto de la ejecución.

---

### I-11 · `is_cold_start`: dos definiciones distintas con el mismo nombre

1. **Afirmación del informe.** §3.1: «**Cold start**: `is_cold_start` (el
   usuario tiene menos de 5 transacciones en la ventana de 30 días) marca las
   filas en las que no hay historial con el que comparar». §9/§12: la cold start
   es «una de las tres piezas necesarias» de la arquitectura.
2. **Evidencia documental.** §3.1 (definición), §10 y §12 (peso de la pieza).
3. **Evidencia en código/artefactos.**
   - `src/experiment_lab/features.py:193-199` (fit / train): la bandera es
     **temporal**: `prior_legit < 5` en el momento de esa fila.
   - `src/experiment_lab/features.py:242-249` (transform / eval): la bandera es
     **por usuario y congelada**: `profile.tx_count < COLD_START_MIN_TX` con el
     perfil construido sobre `train_fit` completo.
   - `src/behavioral/profile.py:100` → `tx_count` **no está acotado por fecha**:
     `update()` lo incrementa sin condición temporal; `fit_transform` recibe
     `window_days` pero **no poda** los perfiles (verificado: `'cutoff'/'prune'/
     'drop_recent'/'trim'` ausentes). Por tanto «menos de 5 transacciones en la
     ventana de 30 días» **no es** la definición real: es «menos de 5
     transacciones legítimas acumuladas desde el inicio del entrenamiento».
   - Medición con la semántica exacta del laboratorio: en `train_fit` la
     bandera cubre **23.343 filas (76,84 %)**; en `val_confirm` cubre
     **2.518 filas (32,88 %)**. El solape usuario a usuario entre «cold en train»
     y «cold en evaluación» es de **0,322**.
   - Discriminación de la propia bandera: **lift 1,009× en train** (P(fraude|
     cold) 0,0568 vs base 0,0563) y **1,093× en evaluación** (0,0604 vs 0,0552).
     En ninguna de las dos particiones la bandera es predictiva de fraude.
4. **Resultado.** **CONTRADICHO** en la definición documentada, y
   **PARCIALMENTE VERIFICADO** en el papel de la pieza. La columna que el modelo
   aprende (train) y la que recibe en `val_confirm` son **variables distintas
   con el mismo nombre**, y ninguna de las dos discrimina fraude de forma
   apreciable.
5. **Contraargumento técnico.** El soporte de `e18` no es la bandera en sí: la
   tabla §6.2 muestra que `e09` (+`is_cold_start` aislada) aporta +0,0049 de
   PR-AUC y `e10` (+ambas señales) **empeora** (−0,0286). El efecto real de la
   cold start en el conjunto está mediado por la **combinación** con
   `scale_pos_weight=auto` (e16 → e17: +0,0514 PR-AUC). Es decir: la pieza no
   aporta por sí misma, y su semántica inestable es un riesgo no cuantificado
   que el informe no registra.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO** (definición)
   / **NO VERIFICABLE** (mecanismo causal del gain).
7. **Información faltante.** Falta (a) la corrección de la definición, (b) una
   medición de qué parte del gain de e17→e18 es atribuible a la semántica
   desalineada, (c) la prueba de que la bandera no es una variable *muerta* en
   producción, donde el perfil **sí** evoluciona en vivo.

---

### I-12 · Dos incoherencias internas de las tablas 5.1 / 5.2

1. **Afirmación del informe.** §5.1 y §5.2: columna «Lectura» con etiquetas
   cualitativas («equivalente», «peor», «equivalente/peor», «mejora
   significativa») junto al IC 95 % y a `P`.
2. **Evidencia documental.** Las propias tablas §5.1 (línea ~276-282) y §5.2
   (línea ~305-317).
3. **Evidencia en código/artefactos.**
   - §5.2, fila `e07` logística: IC **[−$1.875, +$61]** (incluye 0) con Lectura
     «**peor**». `cost_significance.csv`: `ci_low=−1875.x`, `ci_high=61.x`,
     `p_cheaper=0.035`. Un IC que incluye 0 no permite afirmar «peor»;
     contradice la lectura de las filas vecinas, donde «peor» se reserva a ICs
     que excluyen 0 (`e05` [−$1.665, −$339], `s03@e01` [−$1.686, −$650],
     `s07@e01` [−$2.791, −$360]).
   - §5.2, fila `s07@e18` (rangos): IC **[−$2.120, +$896]** (incluye 0) con
     Lectura «**equivalente/peor**». `cost_significance.csv`: `ci_low=−2120.x`,
     `ci_high=896.x`, `p_cheaper=0.210`.
   - Convención de signos mezclada en la misma tabla: la columna «ΔCoste» usa
     `candidato − baseline` (negativo = más barato) mientras que el IC y el `P`
     usan `baseline − candidato` (positivo = más barato). Resultado: **el
     punto estimator no pertenece a su propio intervalo** en 12 de las 22 filas
     de §5.2 (p. ej. `e18`: ΔCoste −$1.365, IC [$250, $2.360]). Con la
     convención del IC, ΔCoste debería ser **+$1.365**.
4. **Resultado.** **CONTRADICHO** en dos filas por la etiqueta «Lectura» y
   **PARCIALMENTE VERIFICADO** en la convención de signos, que es correcta en
   los valores pero ilegible por la mezcla de convenciones.
5. **Contraargumento técnico.** Las etiquetas son interpretativas y el autor
   puede querer decir «no concluyente, pero en la dirección mala». Pero
   entonces la etiqueta no debe ser «peor», sino «no concluyente»; y la
   diferencia entre filas con y sin «peor» es exactamente la que distinguía
   «significativo» de «equivalente» en el resto de la tabla. En cuanto al
   signo, el §5.2 no declara la convención en ninguna nota.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO** (etiquetas)
   / **PARCIALMENTE VERIFICADO** (signos).
7. **Información faltante.** Una nota que declare explícitamente la convención
   de signo de ΔCoste frente al IC.

### I-13 · Dos superlativos del §10 que no se sostienen

1. **Afirmación del informe.** §10, candidato 3 (`s06` sobre `e18`): «**Recall
   0.9103**, el más alto de toda la matriz: 14 FN frente a 18 del baseline y 17
   de `e18`». §10, candidato 2 (`s08` sobre `e18`): «PR-AUC 0.8525 (**+0.0363,
   P = 1.000**), recall **0.9038** (**+0.013 sobre `e18`**)».
2. **Evidencia documental.** §4.1 (tabla supervisada) y §4.3 (fusión).
3. **Evidencia en código/artefactos.**
   - `comparison_all.csv`, recall `val_confirm` ordenado: `e14_abl_drop_redundant_24h`
     **0,9231** (FN 12), `e13_abl_drop_dead_velocity` **0,9231** (FN 12),
     `e11_feat_device_seen_diagnostic` **0,9231** (FN 12), `e03_lgbm_regularized`
     **0,9167** (FN 13) — los cuatro **superan** el 0,9103 de `s06@e18`, que es
     el quinto. La afirmación «el más alto de toda la matriz» es falsa; sí es
     el más alto **entre las 16 corridas de fusión**.
   - En la viñeta de `s08`, el `+0.0363` procede de `pr_auc_significance.csv`
     contra **e01** (0,8525 − 0,8162), mientras que el `+0.013` es contra
     **e18** (0,9038 − 0,8910). Son dos referencias distintas dentro de la
     misma viñeta, sin indicación.
4. **Resultado.** **CONTRADICHO** en el primer caso; **PARCIALMENTE VERIFICADO**
   en el segundo (los dos números son correctos; lo que falla es la mezcla de
   referencias, misma familia que I-01).
5. **Contraargumento técnico.** Es posible que «toda la matriz» significara
   «toda la matriz de fusión»; pero el §10 usa «toda la matriz» en un contexto
   que incluye las 34 corridas, y la propia tabla §4.1 del informe muestra
   0,9231 en tres filas que el lector tiene delante.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Ninguna: las cifras están en las tablas §4.1 y §4.3
   del propio informe.

---

## 3. Decisiones insuficientemente justificadas

### D-01 · `e18` como «el mejor resultado del estudio»

1. **Afirmación del informe.** §12: «**Sí, es el mejor resultado del estudio.**
   PR-AUC 0.8515 (+0.0353, P = 0.997), coste $3.195 (−$1.365, P = 0.995)».
2. **Evidencia documental.** §4.3 (fusión sobre e18) y §15 (opción C: «Lo
   anterior **más** los pesos de cold start 0.70/0.30. | PR-AUC máximo (0.8588)
   y recall máximo (0.910)»).
3. **Evidencia en código/artefactos.** `comparison_all.csv`:
   `s06_fusion_cold_start_weights@e18` → PR-AUC **0,8588** (> 0,8515) y coste
   **$3.195** (igual);
   `s08_meta_logistic_oof@e18` → coste **$2.975** (< $3.195).
   En el rango de recall ≥ 0,90, `s08@e18` tiene precision 0,5018 y 281
   alertas frente a 0,4505 y 313 de e18.
4. **Resultado.** **CONTRADICHO** por las tablas del propio informe. La
   superlativa de §12 es incompatible con §4.3, §6.1 y §15 del mismo
   documento.
5. **Contraargumento técnico.** e18 es la mejor arquitectura **supervisada de una
   sola etapa**, y §15 lo recomienda explícitamente como «opción A» Presentando
   «opción C» como alternativa. El problema es la frase «el mejor resultado del
   estudio», que abarca las 34 corridas.
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO**.
7. **Información faltante.** Falta un criterio explícito (¿mejor PR-AUC? ¿mejor
   coste? ¿menor complejidad de despliegue?) que justifique por qué se prefiere
   e18 sobre s06/s08.

---

### D-02 · «Las tres piezas son necesarias y su efecto es compuesto»

1. **Afirmación del informe.** §12: «Conclusión de la confirmación: **las tres
   piezas son necesarias y su efecto es compuesto** (no aditivo)».
2. **Evidencia documental.** §4.1, §4.3 y §12 (tabla de confirmación).
3. **Evidencia en código/artefactos.** Contribución marginal medida por
   comparación de corridas adyacentes (`comparison_all.csv`):
   | paso | ΔPR-AUC | Δcoste |
   |---|---|---|
   | e01 → e15 (quitar target encodings) | **+0,0187** | **−$1.235** |
   | e15 → e16 (añadir `spw=auto`) | **−0,0341** | **+$590** |
   | e16 → e17 (añadir cold start) | **+0,0514** | **−$655** |
   | e17 → e18 (quitar velocity) | **−0,0007** | **−$65** |
   La pieza «quitar velocity» aporta **−0,0007 PR-AUC** y **−$65** de coste
   sobre $3.195 (2 % del ahorro total). Es marginalmente negativa en PR-AUC.
   `e13_abl_drop_dead_velocity` aislada: PR-AUC 0,8103 (Δ −0,0059) y coste
   $4.245 (Δ −$315) — es decir, **aislada** la pieza mejora el coste, pero
   dentro de la arquitectura final es prácticamente neutra.
4. **Resultado.** **PARCIALMENTE VERIFICADO / CONTRADICHO.** La afirmación
   «compuesto, no aditivo» **sí** está respaldada por el patrón (e16 cae
   respecto a e15; e17 sube respecto a e16). La afirmación «las tres piezas son
   necesarias» **no**: la pieza de higiene de velocity aporta ~2 % del ahorro y
   PR-AUC ligeramente negativo.
5. **Contraargumento técnico.** Con n=1 por celda no puede excluirse ruido de
   entrenamiento; la pieza de velocity podría ser estructuralmente importante
   en un dataset distinto (p. ej. sin el artefacto `D_NEW_*`). La cifra
   «−0,0007» es, además, del orden del ruido de remuestreo.
6. **Nivel de confianza.** **Media-alta** — clasificación: **PARCIALMENTE
   VERIFICADO**.
7. **Información faltante.** No hay prueba pareada entre e17 y e18 en
   `pr_auc_significance.csv` / `cost_significance.csv` (sólo existen
   comparaciones contra e01): la significance de esa pieza concreta no está
   medida.

---

### D-03 · `e18` como una arquitectura «más simple»: no lo es en serving

1. **Afirmación del informe.** §10: «**19 features en lugar de 25** (pipeline
   más simple)»; §15: «**Un solo modelo**, 21 [sic] features, pipeline más
   simple».
2. **Evidencia documental.** §10, §15.
3. **Evidencia en código/artefactos.**
   - `src/features/feature_pipeline.py` → `MODEL_FEATURES` = **25** features
     **sin `is_cold_start`**. El pipeline de inferencia construye
     invariablemente ese vector.
   - `artifacts/3.0.0/feature_config.json` → las mismas 25.
   - `src/inference/service.py:160` → `is_cold_start` se extrae del resultado
     conductual y se pasa al vector.
   - `src/models/lgbm_model.py:134` → `predict_proba` consume el DataFrame tal
     cual; no hay selección dinámica de columnas.
   - Conclusión: desplegar e18 exige **(a)** añadir `is_cold_start` a
     `MODEL_FEATURES`, **(b)** reentrenar y versionar un artefacto nuevo, y
     **(c)** cambiar la lógica de serving del cold start, que hoy usa un perfil
     en vivo con semántica distinta (§ I-11).
4. **Resultado.** **PARCIALMENTE VERIFICADO.** El modelo *entrenado* tiene 19
   features; el *pipeline de producción* tiene 25 y hay que ampliarlo. La
   reducción de features es real en el modelo, pero la simplificación de
   serving no está acreditada y, tal como está redactada, es inexacta.
5. **Contraargumento técnico.** El laboratorio **no** despliega: el informe
   dice explícitamente que no se ha sustituido el modelo productivo, y la
   §15 es una tabla de *opciones*, no de acciones. Una reducción de 25 → 19
   features sí es una simplificación del *modelo*. El punto que se corrige es
   la extensión de «pipeline más simple» al serving.
6. **Nivel de confianza.** **Alta** — clasificación: **PARCIALMENTE VERIFICADO**.
7. **Información faltante.** Falta una lista explícita de los cambios de
   serving que exige e18 (o `e15`, que también cambia el vector: 22 features).

---

### D-04 · `e15` como «cambio mínimo de un solo punto de configuración»

1. **Afirmación del informe.** §10: «**`e15`** (solo eliminar los target
   encodings) como **cambio mínimo** — «un solo punto de configuración, sin
   tocar el modelo ni las features de servicio» — con −$1.235 (P = 0.975) y FPR
   0.053».
2. **Evidencia documental.** §10 (alternativas), §4.1.
3. **Evidencia en código/artefactos.**
   - `feature_config.json` de e15 → **22** features (25 − 3 target encodings);
     `run.json` → `n_features = 22`. El vector de servicio pasa de 25 a 22:
     **no es «un solo punto de configuración»**, hay que cambiar la lista de
     features del pipeline y reentrenar el encoder con 3 categorías menos.
   - `e15` a umbral de producción 0,50: precision 0,7483, recall 0,6859,
     **coste $7.530** frente a **$6.740** de e01 y **$4.740** de e18 → e15 es
     **peor que el baseline** a umbral fijo.
   - `e15` sí empeora el recall respecto a e18 (0,8910 vs 0,8910 igual) pero
     con FPR 0,0533 vs 0,0444.
4. **Resultado.** **PARCIALMENTE VERIFICADO.** El cambio es «una sola
   *dimensión de diseño*» en el sentido del laboratorio (un `exclude` en la
   config), pero **no** es «un solo punto de configuración» desde la
   perspectiva de despliegue, y su comportamiento a umbral de producción es
   peor que el del baseline.
5. **Contraargumento técnico.** En el marco del laboratorio, «cambio mínimo de
   diseño» es correcto y la comparación con e17/e18 (3 dimensiones) es justa.
   Lo que no está justificado es la extensión del calificativo a «sin tocar las
   features de servicio», que es literalmente falso (el vector pasa de 25 a 22).
6. **Nivel de confianza.** **Alta** — clasificación: **PARCIALMENTE VERIFICADO**.
7. **Información faltante.** Falta el comportamiento de e15 a 0,50 en la tabla
   §6.3 (que publica 6 de las 34 corridas y no incluye e15, e17 ni e18).

---

### D-05 · `is_cold_start` como pieza con valor predictivo propio

1. **Afirmación del informe.** §9 (tabla de resultados): e09 «+`cold_start`» →
   PR-AUC 0,8211 (+0,0049), coste $4.330 (−$230); §0 (hallazgo 3): «con el flag
   de cold start»; §12: la cold start es una de las tres piezas necesarias.
2. **Evidencia documental.** §4.1 (filas e09, e10), §5.1 (e09: ΔPR-AUC
   +0,0049, IC [−0,0030, +0,0121], `P` 0,893 → **IC que incluye 0**).
3. **Evidencia en código/artefactos.**
   - `pr_auc_significance.csv` → `e09_feat_cold_start`: `ci_low = −0.00299`,
     `ci_high = +0.01207` → **no significativo**. El propio §5.1 lo clasifica
     «equivalente».
   - `e10_feat_behavioral_cold` (ambas señales) → PR-AUC 0,7877 (**−0,0286**,
     IC [−0,0512, −0,0074], «peor»): añadir la señal auxiliar **empeora**.
   - Medición de la bandera (ver I-11): lift sobre fraude **1,009×** en train y
     **1,093×** en evaluación; la coincidencia entre la bandera de train y la
     de evaluación es de 0,322.
4. **Resultado.** **NO VERIFICABLE** como pieza predictiva aislada: el
   incremento de PR-AUC no es distinguible de cero (IC incluye 0) y la señal no
   discrimina fraude. Su aporte dentro de e17 es real pero **no está
   desagregado**: la comparación e16→e17 (+0,0514) mezcla el efecto de la
   bandera con el efecto de la recomposición del conjunto de features.
5. **Contraargumento técnico.** La bandera puede ser útil **interactivamente**
   (para activar la política de pesos de cold start en serving), que es
   precisamente el uso que describe el §10, candidato 3. Eso es un valor
   **operativo**, no predictivo, y el informe no lo distingue.
6. **Nivel de confianza.** **Media** — clasificación: **NO VERIFICABLE** (como
   pieza predictiva) / **PARCIALMENTE VERIFICADO** (como disparador de política).
7. **Información faltante.** Falta un diseño que separe «la bandera aporta
   información» de «la bandera activa una política».

---

### D-06 · `spw=auto` como mejora «del reweighting completo»

1. **Afirmación del informe.** §12: e16 «El beneficio del reweighting completo
   (`e06`) **sobrevive sin los target encodings?** **No.** PR-AUC cae a 0.8007
   (por debajo de `e15`), FPR 0.125. La ventaja de `e06` dependía de
   `device_target_enc` (31 % de su gain). El reweighting completo **solo es
   útil si el cold start entra en juego** (`e17`)».
2. **Evidencia documental.** §4.1, §5.1, §12.
3. **Evidencia en código/artefactos.**
   - `e06_lgbm_spw_auto` aislada: PR-AUC 0,8244 (+0,0081; IC [+0,0018,
     +0,0175] → excluye 0), coste $4.420 (−$140), FPR 0,1389 (peor que e01).
   - `e15_abl_drop_target_encoding`: PR-AUC **0,8349** (+0,0187), coste $3.325.
   - `e16_conf_te_spw_auto`: PR-AUC **0,8007**, coste $3.915, FPR 0,125.
   - `e17_conf_te_spw_auto_cold`: PR-AUC **0,8522**, coste $3.260, FPR 0,059.
   - La cadena de causalidad que propone el informe («spw=auto depende de los
     target encodings; sólo funciona con cold start») **no está aislada**: entre
     e15 y e16 cambian dos cosas a la vez (se añade `spw=auto` **y** se
     eliminan los target encodings), y entre e16 y e17 se añade `is_cold_start`.
     No hay ningún experimento que aísle `spw=auto` en presencia de cold start
     sin target encodings, ni que lo aísle en presencia de cold start **con**
     target encodings.
4. **Resultado.** **NO VERIFICABLE.** La explicación causal («dependía de
   `device_target_enc`», «solo es útil si el cold start entra en juego») es una
   **interpretación post-hoc** construida sobre tres puntos de un factorial
   incompleto (2³ = 8 celdas; se midieron 5). La correlación con el 31 % de
   gain de `device_target_enc` en `e06` es plausible pero no causal.
5. **Contraargumento técnico.** El diseño de confirmación **es** el habitual
   para este tipo de pregunta y la inferencia «el reweighting completo sin cold
   start es contraproducente» está respaldada por e16 vs e15/e17. Lo que no
   está respaldado es la explicación causal concreta.
6. **Nivel de confianza.** **Media** — clasificación: **NO VERIFICABLE**.
7. **Información faltante.** Las 3 celdas restantes del factorial
   (`spw=auto` + TE + cold; `spw=auto` + TE; `spw=auto` + cold sin TE) que
   permitirían separar los factores.

---

### D-07 · La decisión de «mantener la anomalía fuera del score» y su tensión con `s08`

1. **Afirmación del informe.** §8: «**Confirma el ADR-001** vigente: la
   anomalía debe seguir siendo señal de escalada separada, **nunca** dentro del
   score»; §9: «`s03`@e01, `s05`@e01 | fusión con anomaly destructiva |
   `anomaly_score` no debe entrar en el score (ADR-001)».
2. **Evidencia documental.** `docs/decisiones/adr-001-risk-fusion-v311.md` §2:
   «`anomaly_score` NO se suma a `risk_score` […] Se usa como señal separada
   `anomaly_alert` con umbral 0.70». §8 y §10 del informe.
3. **Evidencia en código/artefactos.**
   - `s03_fusion_fraud_anomaly` y `s05_fusion_three_signals` **sobre e18** sí
     incluyen `anomaly_score` en el score: `s03@e18` → PR-AUC 0,8520, coste
     $3.570; `s05@e18` → 0,8518, coste $3.595 (ambos por debajo de e18 en
     coste, pero *con* anomaly dentro). En `meta_model.json` del estudio e18,
     las features del meta-modelo son
     `["logit(fraud_probability)", "anomaly_score", "behavioral_deviation", "is_cold_start"]`.
   - `s08_meta_logistic_oof` (recomendado como candidato 2) **incluye
     `anomaly_score`** dentro del score.
   - El ADR-001 registra además que la fusión aprendida se descartó por
     sobreajuste a la validación.
4. **Resultado.** **PARCIALMENTE VERIFICADO / NO VERIFICABLE.** La evidencia que
   el informe cita (`s03`/`s05` **sobre e01**) sí es válida: con la base débil
   (`e01`, PR-AUC 0,8162 y fuerte dependencia de `device_target_enc`), meter la
   anomalía empeora (+$1.265 / +$665). Pero **el mismo ADR que se invoca como
   autoridad en §8/§9 es contradicho por el propio §10**, que recomienda
   `s08` (meta-modelo que incluye `anomaly_score`) como candidato viable. La
   contradicción **no se señala**.
5. **Contraargumento técnico.** El §10 candidato 3 sí matiza: «aquí funciona
   porque `e18` ya no arrastra el artefacto de los target encodings, pero es la
   opción **más frágil** de las tres». Es una mitigación real, pero (a) sólo
   cubre `s06`, no `s08`; y (b) contradice la formulación normativa del §8/§9,
   que es categórica («nunca dentro del score»).
6. **Nivel de confianza.** **Alta** — clasificación: **CONTRADICHO** (interno) /
   **PARCIALMENTE VERIFICADO** (el hallazgo sobre e01).
7. **Información faltante.** Falta una prueba pareada entre `s03@e18` y `e18`
   (con el IC y el `P` correspondientes) que cuantifique si la anomalía sigue
   siendo destructiva con la base fuerte.

---

### D-08 · La validez del diseño temporal del meta-modelo `s08`

1. **Afirmación del informe.** §10: «**Diseño temporal válido**: se ajusta sobre
   **23.820 predicciones out-of-fold** generadas con folds temporales sobre
   *train* (nunca validación ni test), se confirma internamente sobre el último
   40 % del OOF y se aplica **una sola vez** sobre `val_confirm`».
2. **Evidencia documental.** §10 y §2.2 («`val_confirm` se lee **una sola vez**
   por arquitectura y no puede influir en el umbral, en los pesos de fusión ni en
   la elección de modelo»).
3. **Evidencia en código/artefactos.**
   - `src/experiment_lab/oof.py` → OOF con **ventana expansiva y bloques
     temporales contiguos** (cada fold predice un bloque posterior) → la
     afirmación de validez temporal es **sustentada**.
   - `oof_predictions.csv` (estudio e18) → **23.820 filas**, todas de `train`
     (ninguna de `val_select` ni `val_confirm`).
   - `meta_model.json` → `n_oof: 23820`, `n_meta_fit: 14292`, `n_meta_confirm:
     9528`, **`refit_on_all_oof: true`**.
   - `oof_confirm_metrics_at_primary` → PR-AUC **0,6844**, Brier **0,1137**
     (estudio e18) — **corresponden al modelo *probe* 60/40, no al modelo final**
     que se aplica sobre `val_confirm` (PR-AUC 0,8525, Brier 0,0429).
4. **Resultado.** **PARCIALMENTE VERIFICADO.** El diseño temporal es válido y
   verificable. Pero la frase «se confirma internamente sobre el último 40 % del
   OOF» sugiere que esa confirmación valida **el modelo que se aplica**, y no
   es así: el modelo final se re-ajusta sobre **todo** el OOF
   (`refit_on_all_oof: true`), de modo que la confirmación interna no evalúa al
   artefacto desplegable. La diferencia de desempeño entre el probe (0,6844) y
   el modelo final en `val_confirm` (0,8525) es grande y no está explicada.
5. **Contraargumento técnico.** Re-ajustar sobre todo el OOF es la práctica
   habitual y no es una fuga (el OOF no contiene validación ni test). La
   observación es de **documentación**, no de validez: lo que no debe es
   insinuar que la confirmación interna del probe acota el error del modelo
   final.
6. **Nivel de confianza.** **Alta** — clasificación: **PARCIALMENTE VERIFICADO**.
7. **Información faltante.** Falta el desempeño del probe como función de
   calibración frente al final, y una declaración explícita de que la
   «confirmación interna» no es una validación del modelo final.

---

### D-09 · El presupuesto de error y el número de comparaciones múltiples

1. **Afirmación del informe.** §5.1 y §5.2 presentan 33 comparaciones × 2
   métricas (PR-AUC y coste) con IC 95 % y `P`, y las usan para supporting
   afirmaciones como «**única** opción que mejora PR-AUC y coste de forma
   significativa» (§12/§15).
2. **Evidencia documental.** §5.1 (≈33 filas), §5.2 (≈22 filas).
3. **Evidencia en código/artefactos.**
   - `program.py:639-700` (`pr_auc_significance`) y `program.py:733-820`
     (`cost_significance_table`) → bootstrap pareado, 300 / 400 remuestreos,
     seed 42; IC por percentiles.
   - Búsqueda de corrección por multiplicidad en `program.py` y `report.py`:
     `bonferroni`, `fdr`, `multiplic`, `holm`, `benjamini`, `family_wise` →
     **0 coincidencias**.
   - `pr_auc_significance.csv` y `cost_significance.csv` **no tienen columna de
     baseline**, y los nombres `s01`…`s08` aparecen **duplicados** (una fila por
     base de fusión): `s08` aparece dos veces con ΔPR-AUC +0,0363 y +0,0062.
     Sólo con el directorio de la corrida se puede saber a qué base pertenece
     cada fila → la tabla §5.1/§5.2 es **ambigua por construcción**.
4. **Resultado.** **NO VERIFICABLE** para el estatus «significativo» en sentido
   inferencial. Con ~66 comparaciones y sin corrección, la tasa de falsos
   positivos esperada es varias unidades: la formulación «única opción que
   mejora ambas métricas» no está protegida contra el error de tipo I
   acumulado. El valor `P` (fracción bootstrap) no es un p-valor y no admite
   esa corrección.
5. **Contraargumento técnico.** Los intervalos son honestos y el efecto de e18
   es grande (IC [+0,0094, +0,0669] excluye 0 con holgura); aunque la corrección
   multiple redujera la significación, la magnitud del efecto y el mecanismo
   (medidos por `e11`, `e13`, `e15`, `e16`, `e17`) sostienen la conclusión de
   fondo. Lo que no se sostiene es el lenguaje de «significancia» sin
   corregir, ni la palabra «única».
6. **Nivel de confianza.** **Alta** — clasificación: **NO VERIFICABLE**
   (para el estatus inferencial) / **VERIFICADO** (para la magnitud del efecto).
7. **Información faltante.** Falta (a) una corrección de multiplicidad o una
   jerarquía de hipótesis pre-registrada, (b) una columna de baseline en los
   CSV de significancia, y (c) una prueba pareada **entre candidatos** (e18 vs
   s06, e18 vs s08), que no existe: todos los IC son contra e01.

---

## 4. Afirmaciones respaldadas

Estas afirmaciones del informe **se reproducen exactamente** desde los artefactos.
Se listan para delimitar qué es sólido.

### R-01 · Las tablas del informe son fieles a los artefactos — **VERIFICADO**

Comparación celda a celda de las tablas 4.1, 4.2, 4.3, 5.1, 5.2, 6.1, 6.2 y 6.3
contra `comparison_all.csv`, `pr_auc_significance.csv`, `cost_significance.csv`
y `operating_range.csv`: **0 diferencias**. Verificado también en sentido
inverso: cada valor del informe aparece en el artefacto correspondiente.
*(Nota: el parser inicial producía diferencias que eran un artefacto del
separador de miles — `$4.560` = 4560 — y no una discrepancia real.)*

### R-02 · Las matrices de confusión y los costes son internamente consistentes — **VERIFICADO**

En las 34 corridas: `coste = FP·5 + FN·150` exacto; `TP + FN = 156` exacto;
`TP + FP + FN + TN = 3.064` exacto; `recall`, `precision` y `FPR` reproducen
`val_confirm_*` con tolerancia 1e-9; `confusion_matrices.csv` coincide con
`confusion_matrix.json` en las 34.

### R-03 · El PR-AUC es reproducible desde las predicciones — **VERIFICADO**

Recalculado con `average_precision_score` sobre `predictions_val.csv`
(`val_confirm`) para las 34 corridas: **34/34 reproducen el valor persistido**
en `metrics.json`.

### R-04 · El bootstrap pareado es reproducible — **VERIFICADO**

Reejecutado `pr_auc_significance` (300 remuestreos, seed 42) y
`cost_significance_table` (400) para `e18` y `e17`: coinciden **bit a bit** con
`pr_auc_significance.csv` y `cost_significance.csv` (Δ, IC y `P`).

### R-05 · La mejora de e18 frente a e01 es real y reproducible — **VERIFICADO**

PR-AUC 0,8162 → **0,8515** (Δ +0,0353; IC 95 % [+0,0094, +0,0669], `P` 0,997);
coste $4.560 → **$3.195** (Δ −$1.365; IC 95 % [$250, $2.360], `P` 0,995);
precision 0,2706 → **0,5187**; FPR 0,1279 → **0,0444** (−65 %); Brier 0,0190 →
0,0201. Todos los valores reconciliados con los artefactos.

### R-06 · El FPR de e18 se reduce un 65 % — **VERIFICADO**

0,12792 → 0,04444 ⇒ −65,3 %. Coincide con el §10 y con `comparison_all.csv`.

### R-07 · «7 frauds adicionales con solo 20 FP» — **VERIFICADO**

Solape recalculado sobre `predictions_val.csv`: e18 gana **7** fraudes y pierde
**6** frente a e01; FP nuevos 20, FP que e18 deja de marcar 263. El «+7» es
correcto; el nombre de la columna homónima (§7) es lo que no lo es (I-02).

### R-08 · La selección de umbral es por coste en `val_select` y nunca por F1 — **VERIFICADO**

Las 34 corridas registran `selection_metric = "cost"`,
`selection_partition = "val_select"` y `confirmation_partition = "val_confirm"`.
**0** corridas con `selection_metric = "f1"`. `parity_abs_diff = 0.0` en e18.

### R-09 · El `test` está sellado — **VERIFICADO**

34/34 con `test.status = "sealed"` y `test_policy.evaluated = false`; **0**
ficheros `predictions_test*` en todo el árbol de corridas; el módulo
`splits.py` no materializa el frame de test.

### R-10 · El guard de artefactos funcionó — **VERIFICADO**

34/34 con `production_artifacts_unchanged: true` y digest idéntico antes/después.
Digest actual de `artifacts/3.0.0` = `af180ebe…` (8 ficheros), y `git status
-- fraud_detection_ml/artifacts` sale limpio. El incidente INC-001 documenta que
el guard abortó un estudio de fusión al detectar la mutación.

### R-11 · Las particiones son las declaradas — **VERIFICADO**

`run.json` de e18: train 35.740 (5,60 % fraude), train_fit 30.379, train_tail
5.361, val 7.659, val_select 4.595, **val_confirm 3.064 (156 frauds, 5,09 %)**,
test 7.659 sellado. Split temporal por cuantiles 0,70/0,85
(`src/evaluation/temporal_split.py:100-106`), idéntico al del pipeline
productivo.

### R-12 · La reproducibilidad por corrida está bien documentada — **VERIFICADO (con matiz, C-17)**

Cada corrida persiste `run.json` (config, hash, `seed`, entorno, `git_sha`),
`metrics.json`, `confusion_matrix.json`, `predictions_val.csv`,
`threshold_analysis*.csv`, `pr_curve*.csv/png`, `feature_importances.csv` y
`feature_config.json`. El dataset tiene SHA-256 declarado
`c031d4b8…`, que **coincide** con el hash calculado sobre el fichero actual.

### R-13 · `e01` es un espejo razonable del modelo productivo — **VERIFICADO (con matiz)**

Los hiperparámetros de `e01` coinciden con el artefacto desplegado
(`n_estimators=500`, `num_leaves=24`, `learning_rate=0.05`, `max_depth=6`,
`min_child_samples=30`, `scale_pos_weight=4.x` ≡ `sqrt`); `feature_config.json`
de e01 y de `artifacts/3.0.0` tienen las mismas 25 features. Matiz: e01 se
re-entrenó desde cero, por lo que su PR-AUC (0,8162) **no** es el del artefacto
productivo (0,8061 en `artifacts/3.0.0/metrics.json`), que además fue medido
con `threshold_used = 0.1474` (umbral antiguo, ya retirado por ADR-002).

### R-14 · `s08` y `s06` son los mejores en sus categorías — **VERIFICADO**

- `s08_meta_logistic_oof@e18`: coste **$2.975**, el mínimo de las 34;
  P@250 = **0,556**, R@250 = **0,891**, P@100 = 0,950 — máximos del estudio.
- `s06_fusion_cold_start_weights@e18`: PR-AUC **0,8588** (máximo), recall
  **0,9103**, P@100 = **0,990** y R@100 = **0,6346** (máximos).
  *Matiz:* el recall 0,9103 **no** es el máximo absoluto (e11/e13/e14 llegan a
  0,9231 y e03 a 0,9167); sí es el máximo **entre las 16 corridas de fusión**.

### R-15 · Las afirmaciones sobre las señales auxiliares aisladas — **VERIFICADO**

`anomaly_score` aislada: PR-AUC 0,5461 (`s01`, base e18) / 0,5461 (`s01`, base
e01); `behavioral_deviation` aislada: PR-AUC 0,4274. Medido sobre
`signals_val.csv` en `val_confirm`: `anomaly_score` PR-AUC 0,5461 (ROC-AUC
0,8465), `behavioral_deviation` 0,4274 (ROC-AUC 0,7096), `fraud_probability`
0,8515. El §8 es correcto al describir ambas como débiles y a `behavioral_deviation`
como «más débil aún».

---

## 5. Afirmaciones a corregir

Tabla consolidada. El análisis de siete campos de cada afirmación está en §2
(inconsistencias) y §3 (decisiones); aquí se resume **la corrección literal
propuesta**.

| # | Afirmación (sección) | Clasificación | Corrección literal propuesta |
|---|---|---|---|
| C-01 | «La arquitectura completa (`e18`) **domina todos los rangos operativos**» (§0, §10, §12, §15) | CONTRADICHO | «Es la mejor arquitectura **supervisada** en los tres tramos de recall (0,827 / 0,744 / 0,4505) **entre las 18 corridas supervisadas**; entre las 34 corridas del estudio, `s06@e18` la supera en recall ≥ 0,70 (0,8615) y `s08@e18` en recall ≥ 0,90 (0,5018, 281 alertas frente a 313).» |
| C-02 | «con el **mismo recall** (0.891)» / «Recall **idéntico** al baseline (0,891)» (§0, §10) | CONTRADICHO | «con recall **prácticamente idéntico** (0,8910 frente a 0,8846: **un fraude más** de 156, a cambio de 243 falsos positivos menos)». |
| C-03 | Tabla §7, filas `s08@e18` y `s06@e18` | CONTRADICHO | Añadir columna «baseline de referencia» a las 22 filas y rehacer las dos de fusión contra e01, o separarlas en dos tablas. |
| C-04 | Columna «Fraudes perdidos vs baseline» (§7) | CONTRADICHO | Renombrar a «**Falsos negativos del modelo (sobre 156)**» y **añadir** una columna real «fraudes perdidos frente al baseline» (e18: **6**). |
| C-05 | «**P = 0.997**», «**P = 0.995**», «**P = 1.000**» (§0, §10, §12, §15) | CONTRADICHO (notación) | «**P(remuestreos a favor) = 0,997**» y consignar en la primera aparición que **no es un p-valor** ni admite corrección por multiplicidad. |
| C-06 | «**e15** tiene **menor PR-AUC global** que `e06`» (§6.1) | CONTRADICHO | «`e15` tiene **mayor** PR-AUC global que `e06` (0,8349 frente a 0,8244)». |
| C-07 | «`e06` es el mejor en el rango medio (recall ≥ 0.80: precision 0.691)» (§6.1) | CONTRADICHO | «El mejor en el rango medio es `e18` (0,7440), seguido de `e17` (0,7119) y `e06` (0,6906)». |
| C-08 | «El baseline es el mejor en el rango conservador (recall ≥ 0.70…)» (§6.1) | CONTRADICHO | «En el rango conservador `e18` es superior al baseline en los cuatro criterios (precision 0,827 frente a 0,821; FPR 0,0079 frente a 0,0083; 133 frente a 134 alertas; coste $7.015 frente a $7.020)». |
| C-09 | «**21 features**» (§15, opción A) | CONTRADICHO | «**19 features**» (coincide con §10 y con `feature_config.json`). |
| C-10 | «**Reutiliza una decisión ya vigente** (pesos 0.70/0.30 para cold start, ADR-001)» (§10, §15) | CONTRADICHO | «Reproduce la política de cold start **retirada** en `5666971` (0,70/0,30); la vigente en `configs/risk_fusion.yaml` y ADR-001 es **0,85/0,15/0,00**». |
| C-11 | «Target encodings de alta cardinalidad: `country_encoded`, …» (§3) | CONTRADICHO | «`country_encoded` es un **OrdinalEncoding** de 20 valores (`encoder.py:149`), no un target encoding; los target encodings de alta cardinalidad son `merchant_target_enc` y `device_target_enc`». |
| C-12 | «correlacionadas con el artefacto del generador (`D_NEW_*`)» (§10) | CONTRADICHO | Sustituir por la causa medida: «el encoder entrega valores **out-of-fold** en train (PR-AUC 0,2475) y **full-fit** en evaluación/serving (0,0712); el 99,74 % de las filas cambia de valor. Los dispositivos `D_NEW_*` no aportan señal al encoding (valor = media global)». |
| C-13 | «que **vuelve a su valor por defecto (0) tras un reinicio**» (§3.1) | CONTRADICHO | «que se **recalcula a partir del perfil en memoria**, que sólo acumula transacciones **legítimas** y se actualiza en vivo; el historial se persiste y se recarga al arrancar, por lo que no se pierde tras un reinicio». |
| C-14 | `is_cold_start` «(el usuario tiene menos de 5 transacciones en la ventana de 30 días)» (§3.1) | CONTRADICHO | «(menos de 5 transacciones legítimas registradas en el perfil del usuario; el contador `tx_count` **no** está acotado por la ventana de 30 días)», y añadir: «en train la bandera es **temporal** (prior legítimo < 5) y en evaluación es **congelada por usuario**; la coincidencia entre ambas es de 0,322». |
| C-15 | «Sí, es **el mejor resultado del estudio**» (§12) | CONTRADICHO | «Sí, es **el mejor resultado supervisado de una sola etapa**; `s06@e18` alcanza mayor PR-AUC (0,8588) y `s08@e18` menor coste ($2.975)». |
| C-16 | «af180ebe…, el estado del **commit**» (§11) | CONTRADICHO | «`af180ebe…` es el **digest SHA-256 del árbol** de `artifacts/3.0.0` (no es un objeto de Git: `git cat-file -t af180ebe` → *Not a valid object name*)». |
| C-17 | «cada corrida persiste … modelo, transformadores …» (§2.5) | PARCIALMENTE VERIFICADO | «Las **18 corridas supervisadas** persisten modelo, transformadores e importancias; las **16 corridas de fusión** no (no producen `model.joblib`, `encoder.joblib`, `imputer.joblib`, `config.yaml`, `feature_config.json` ni `feature_importances.csv`)». |
| C-18 | «**Recall 0.9103**, el más alto de toda la matriz» (§10, candidato 3) | CONTRADICHO | «**Recall 0.9103**, el más alto **entre las 16 corridas de fusión** (e11, e13 y e14 alcanzan 0,9231 y e03 0,9167 en la familia supervisada)». |
| C-19 | «PR-AUC 0.8525 (+0.0363, P = 1.000), recall 0.9038 (+0.013 sobre `e18`)» (§10, candidato 2) | PARCIALMENTE VERIFICADO | Marcar cada delta con su referencia: «PR-AUC 0.8525 (**+0.0363 vs. `e01`**, P = 1.000), recall 0.9038 (**+0.0128 vs. `e18`**)». |

---

## 6. Preguntas críticas pendientes

Ninguna de estas preguntas tiene respuesta en el repositorio con la evidencia
actual. Se enuncian como preguntas, no como acusaciones.

| # | Pregunta | Por qué es crítica | Qué haría falta |
|---|---|---|---|
| P-01 | ¿Se ha **evaluado alguna vez `val_confirm`** antes de diseñar `e16`, `e17` y `e18`? El §2.2 afirma que `val_confirm` «se lee una sola vez por arquitectura y no puede influir en … la elección de modelo», pero las **preguntas** de `e16`–`e18` en `program_confirmation.json` referencian `e06` y `e15`, y el propio §12 admite que «los tres experimentos de la fase `confirmation` **se derivan de los hallazgos anteriores**». | Si `val_confirm`-gun influyó en el diseño de las tres corridas de confirmación, esas tres corridas **no son confirmaciones independientes** sino iteraciones sobre un conjunto ya observado, y el riesgo de sobreajuste es mayor que el que el informe cuantifica. | Bitácora de decisiones anterior a la primera corrida de la fase `confirmation`, o un registro de «hipótesis pre-registradas» por corrida. |
| P-02 | ¿Con cuántas **comparaciones múltiples** se ha de contar? | §5.1/§5.2 presentan ~66 intervalos sin corrección; la palabra «significativa» y la palabra «única» descansan sobre ellos. | Corrección de multiplicidad (Holm/FDR) o una jerarquía de hipótesis pre-registrada; o recorte del lenguaje a «diferencia con IC que excluye 0». |
| P-03 | ¿Por qué el laboratorio evalúa los **pesos de cold start retirados** (0,70/0,30) en lugar de los vigentes (0,85/0,15/0,00)? | `s06` es el candidato con mayor PR-AUC; su parámetro central corresponde a una política que el producto no aplica. Si la justificación es que 0,70/0,30 es *mejor*, hay que decirlo y comprobarlo contra 0,85/0,15; si es que se leyó mal la política vigente, es un error de configuración del laboratorio. | Repetir `s06` con 0,85/0,15 (o documentar por qué no). |
| P-04 | ¿Qué parte del gain de `e17` (y de `e18`) se debe a la **semántica desalineada** de `is_cold_start`? | La bandera que el modelo aprende (temporal, 76,84 % de las filas de train) y la que recibe en `val_confirm` (congelada, 32,88 %) coinciden sólo en un 32,2 % de los usuarios. | Un experimento con la bandera **unificada** (misma semántica en train y en evaluación) y comparación pareada. |
| P-05 | ¿Es el **gain** de `e17`/`e18` por `is_cold_start` un efecto de la *información* de la bandera o de la **desalineación** de su definición? | Lift de la bandera sobre fraude: 1,009× (train) y 1,093× (evaluación). No es predictiva en ninguna partición. | Mismo que P-04, más un test de permutación de la bandera. |
| P-06 | ¿Por qué `e07` (logística) **cambia tres dimensiones** a la vez (modelo + `use_scaler: true` + `es_mode: none` / `es_fraction: 0`)? | El §3 afirma que «cada entrada […] cambia **una** dimensión de diseño». La métrica de `e07` (PR-AUC 0,6917) no es atribuible a la elección del modelo lineal. | Repetir `e07` con `use_scaler: false` y con `es_mode: train_tail` (o con `es_fraction: 0.15`). |
| P-07 | ¿Cómo se comporta `e18` **en producción** con `is_cold_start` calculado sobre el perfil vivo? | En producción la bandera **cambia** con el tiempo (perfil actualizado en `service.py:297`); en el laboratorio es un valor congelado. | Un *backtest* con el perfil recalculado fila a fila, o un perfil de desajuste train/serve por feature. |
| P-08 | ¿Cuál es el **impacto en alertas y coste del despliegue** de e18, dado que el umbral de producción es 0,50 y el seleccionado es 0,1413? | A 0,50, e18 da coste $4.740 y recall 0,8077 (frente a $6.740 y 0,7179 del baseline) — mejora, pero con precision 0,7241 frente a 0,800. La §6.3 publica 6 de las 34 corridas y **omite e18, e15 y e17**. | Publicar la §6.3 completa (34 filas) y la curva coste/alertas de e18 en el tramo 0,05–0,50. |
| P-09 | ¿Qué **causa raíz** tuvo el incidente INC-001 más allá del registro de `incidents.json`? | `incidents.json` afirma que la mutación la causó la suite de `pytest` llamando `save_profiles()`. **No hay log** del intento abortado: `fusion_run.log` sólo contiene la ejecución posterior, con `exit=0`. La atribución es plausible y coherente con el código, pero **no está documentada con traza**. | El log de la ejecución abortada, o una reproducción controlada del efecto `save_profiles()` → digest. |
| P-10 | ¿Por qué **15 de las 34 corridas** se ejecutaron con el árbol de `artifacts/3.0.0` ya mutado (`e3da261d…`)? | El §11 dice que el estado inicial (`e3da261d…`) «ya estaba modificado por una ejecución previa de esas mismas pruebas». Las 15 corridas `e01`–`e15` corrieron con ese estado. El guard sólo verifica que el digest **no cambie durante** la corrida, no que el punto de partida sea el del repositorio. | Un guard que compare el digest inicial contra el del commit (`git ls-tree`) y no sólo consigo mismo. |

---

## 7. Recomendaciones de verificación

Ordenadas por relación esfuerzo/valor. **Ninguna implica aceptar ni rechazar
ninguna de las opciones de arquitectura del informe.**

### V-01 · Añadir la columna «baseline de referencia» a toda tabla incremental — **prioridad alta**

`comparison_all.csv` es engañoso por construcción: `program.py:529` usa
`BASELINE_NAME` (e01) para **todas** las corridas, incluidos los estudios de
fusión sobre e18, y las filas de `s01`–`s08` están **duplicadas** sin columna
que las distinga. Añadir `base_run_id` a `comparison_all.csv`,
`pr_auc_significance.csv` y `cost_significance.csv` elimina de raíz la
ambigüedad que hoy obliga a reconciliar tres fuentes para leer la tabla §7.

### V-02 · Corregir el nombre y el contenido de la columna de FN — **prioridad alta**

`program.py:562` y `report.py:151` deben dejar de llamar «Fraudes perdidos vs
baseline» a los falsos negativos propios. Publicar además el solape real
(ganados/perdidos) para cada par relevante: es la única forma de sostener
afirmaciones como «+7 frauds con 20 FP».

### V-03 · Redactar `P` de forma inequívoca y declarar el número de remuestreos — **prioridad alta**

Renombrar la columna a «P(fracción de remuestreos a favor)» y, en el resumen,
usar «99,7 % de los remuestreos favorecen al candidato». Añadir, junto a la
primera mención, que **no es un p-valor** y que las comparaciones no están
corregidas por multiplicidad (o aplicar la corrección y publicar los resultados).

### V-04 · Publicar la tabla de rango operativo con el alcance explícito — **prioridad alta**

`operating_range.csv` permite la lectura honesta en 5 minutos. Basta con
publicar las 34 filas (no 15) y marcar en el texto si la afirmación de
dominancia se refiere a la familia supervisada o al conjunto del estudio.

### V-05 · Medir y publicar la desalineación OOF→full-fit del encoder — **prioridad alta**

Es la evidencia que realmente justifica eliminar los target encodings, y es
barata: `encoder.fit_transform` vs `encoder.transform` sobre las mismas filas
→ PR-AUC, % de filas que cambian, desviación por tipo de categoría. Con esos
números, el §10 puede apoyarse en una causa medida en lugar de una hipótesis
sobre el generador.

### V-06 · Instrumentar la «desalineación de features» como métrica del laboratorio — **prioridad media**

Un perfil automático que compare, feature a feature, la distribución en train
(OOF / in-sample) frente a la de `val_confirm` (con transformers congelados)
detectaría de forma sistemática las features cuyo comportamiento no se
reproduce en serving — que es exactamente el criterio que el informe usa para
eliminar la velocity. Este mecanismo convertiría el argumento del §3.1 en una
**medición reproducible** en lugar de un razonamiento.

### V-07 · Unificar la semántica de `is_cold_start` entre train, evaluación y serving — **prioridad media**

Hoy la bandera tiene tres semánticas (temporal en train, congelada en
evaluación, viva en producción). Unificar en una sola —y documentarla en
`docs/ml/datos-y-features.md`— elimina una fuente de ruido que el informe
trata como ganancia.

### V-08 · Completar el factorial de `spw=auto` × cold start × target encodings — **prioridad media**

Faltan 3 de las 8 celdas. Con ellas, la afirmación «las tres piezas son
necesarias» dejaría de ser una inferencia post-hoc y pasaría a estar medida;
lo mismo para la explicación causal del §12.

### V-09 · Publicar la §6.3 completa y la reconciliación de umbrales — **prioridad media**

Las 34 filas a umbral 0,50, más una tabla que muestre el coste de e18 en el
tramo 0,05–0,50. El §6.3 actual publica 6 de 34 y omite precisamente las
corridas que sostienen su propia conclusión de recalibración.

### V-10 · Versionar el laboratorio y sus artefactos — **prioridad media**

`src/experiment_lab/`, `experiments/lab_runs/` y `docs/ml/` están **fuera del
control de versiones** (`git status` → `??`). Mientras siga así, el `git_sha`
que registra cada corrida es **informativo pero no reconstructivo**: no permite
reproducir el laboratorio. Commitear el código del laboratorio y, como mínimo,
los CSV de resumen (`comparison_all.csv`, `pr_auc_significance.csv`,
`cost_significance.csv`, `operating_range.csv`) con una nota de versión por
run, convertiría la reproducibilidad proclamada en §2.5 en un hecho.

### V-11 · Endurecer el guard de artefactos — **prioridad baja**

El guard verifica que el digest **no cambie durante** la corrida. No verifica
que el punto de partida sea el del repositorio: 15 de las 34 corridas se
ejecutaron con el árbol ya mutado. Añadir la comparación contra el árbol del
commit convertiría esa condición en detectable.

### V-12 · Separar el digest del árbol del hash del commit — **prioridad baja**

`af180ebe…` es un digest de árbol, no un commit. La redacción de §11 induce a
error. Registrar además `git rev-parse HEAD` y `git status --porcelain` en
`run.json` distinguiría «código» de «estado del árbol».

---

## Anexo A · Comandos de verificación ejecutados (solo lectura)

Todos los scripts se ejecutaron desde `%TEMP%\opencode\` con el intérprete del
venv del proyecto (`fraud_detection_ml/venv/Scripts/python.exe`), sin escribir
nada dentro del repositorio. Resumen de las comprobaciones:

| Comprobación | Resultado |
|---|---|
| `comparison_all.csv` vs tablas 4.1 / 4.2 / 4.3 | 0 diferencias |
| `pr_auc_significance.csv` / `cost_significance.csv` vs tablas 5.1 / 5.2 | 0 diferencias |
| `operating_range.csv` vs tabla 6.1 | 0 diferencias |
| `comparison_all.csv` vs tabla 6.2 y 6.3 | 0 diferencias |
| `confusion_matrix.json` × 34 vs `comparison_all.csv` (TP/FP/FN/TN/coste/recall/precision/FPR) | 0 inconsistencias |
| `average_precision_score` sobre `predictions_val.csv` × 34 vs `metrics.json` | 0 discrepancias |
| `pr_auc_significance` reejecutado (300, seed 42) vs CSV | idéntico |
| `cost_significance_table` reejecutado (400) vs CSV | idéntico |
| `selection_metric` / `selection_partition` × 34 | 34/34 `cost` / `val_select`; 0 con `f1` |
| `test.status` / `test_policy.evaluated` × 34 | 34/34 `sealed` / `false`; 0 `predictions_test*` |
| Digest de `artifacts/3.0.0` recalculado vs `run.json` | 8 ficheros, `af180ebe…`, `git status` limpio |
| `git cat-file -t af180ebe` | *Not a valid object name* → no es un commit |
| `git status --porcelain` del laboratorio | `?? fraud_detection_ml/src/experiment_lab/`, `?? fraud_detection_ml/experiments/`, `?? docs/ml/` |
| Dataset: filas / fraude / usuarios / SHA-256 | 51.058 / 2.808 (5,50 %) / 4.999 / `c031d4b8…` ✓ |
| `D_NEW_*`: filas / % fraude / prevalencia entre frauds | 591 / 100 % / 21,05 % |
| `device_target_enc` (encoder real): PR-AUC train OOF / eval / sólo-dispositivo-visto | 0,2475 / 0,0712 / 0,0469 |
| Encoder: filas cuyo valor cambia OOF→full-fit | 99,74 % |
| `is_cold_start`: cobertura train / eval · lift train / eval · coincidencia | 76,84 % / 32,88 % · 1,009× / 1,093× · 0,322 |
| `MODEL_FEATURES` | 25, **sin `is_cold_start`** |
| Perfil conductual persistido | 4.995 perfiles, 4.995 con historial (1–19 tx, media 7,2) |
| `risk_fusion.yaml` / ADR-001 / `git log` de la config | 0,85/0,15/0,00 vigentes; 0,70/0,30 en `ecf2588`, cambiados en `5666971` |
| `encoder.py` tipo de encoding de `country` | `ORDINAL_COLS = ["country"]` → OrdinalEncoding |
| Búsqueda de corrección por multiplicidad en `program.py`/`report.py` | 0 coincidencias |
| `MODEL_FEATURES` vs `feature_config.json` de e18 | 19 features |

---

## Anexo B · Limitaciones de esta auditoría, declaradas

1. **No se ha reentrenado nada.** Las conclusiones sobre el comportamiento del
   modelo se basan en los artefactos persistidos. Si esos artefactos fueran
   inconsistentes con el código que los produjo, esta auditoría no lo detectaría
   (aunque sí verificaría su coherencia interna, que es completa).
2. **No se ha auditado la suite de pruebas**, por estar fuera del objeto.
3. **No se ha evaluado el `test`**, que sigue sellado. Ninguna afirmación de
   este documento implica que el rendimiento en `test` vaya a ser el de
   `val_confirm`; el propio informe advierte (§2.4, §13) que el coste
   supuesto puede invertir el ranking.
4. **Las afirmaciones sobre «el equipo» o «la intención» se han excluido**
   deliberadamente. Cuando un artefacto contradice una afirmación, este
   documento dice qué contradice y por qué, sin atribuir motivos a las
   personas que escribieron el informe.
5. **La cuantificación de la sobreexplotación por 34 corridas** no se ha
   intentado: no hay forma de estimarla con una única partición de
   confirmación y un único `seed = 42` por corrida. Es una limitación
   inherente al diseño, no del informe.

---

*Auditoría realizada el 2026-11-12 sobre el estado del repositorio en ese momento.
Verificaciones realizadas exclusivamente por lectura de artefactos y código; ninguna
ejecución del laboratorio, ninguna modificación del repositorio salvo la
creación de este documento.*
