# Nota 10 — Registro de trazabilidad de validación (val_select → val_confirm)

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Registrar, resultado a resultado, la trazabilidad completa de la validación del modelo ZeroFraudE siguiendo el protocolo del laboratorio: umbral/pesos seleccionados únicamente en `val_select` y confirmación **una sola vez** en `val_confirm`; el *test* permanece **sellado** (no materializado, no evaluado).  
**Repositorio:** `C:\Users\CRIST\Desktop\Pipeline 2` (commit `105c515`, HEAD de trabajo).  
**Regla de trabajo:** no se modifica `zerofraude-informes/fuentes/` (solo lectura); no se inventan datos; los costes FP=$5 / FN=$150 se tratan como **supuesto declarado**, nunca como costes reales medidos (véase §2.4 de `fuentes/experimentos-arquitectura-v32.md` y la afirmación C-061, estado NO USAR). Donde falta evidencia, se conserva `[[FALTA: ...]]`.

---

## 1. Protocolo de validación aplicado

| Elemento | Valor observado en los artefactos |
|---|---|
| Partición de ajuste | `val_select`: 4.595 filas (226 fraudes) — única partición para elegir umbral y pesos (mínimo de coste declarado) |
| Partición de confirmación | `val_confirm`: 3.064 filas (156 fraudes, 5,09 %) — leída **una sola vez** por arquitectura; no influye en umbral ni pesos |
| Test | `status = sealed`, `evaluated = false`; 7.659 filas, 423 fraudes; `transaction_ids_sha256 = 6f7756a0...edce2`; **no hay `predictions_test.csv`** |
| Split | Temporal estricta, percentiles 70/85 (train / val). test: todo lo posterior a val_end_date |
| Semilla | 42 (única; no hay repetición por semillas) |
| Selección de umbral | Cada modelo con su propio umbral en `val_select` (mínimo de coste), nunca por F1, nunca en `val_confirm` |
| Test sellado | Los 34 runs del índice registran `test.status = sealed` y `test_policy.evaluated = false` |
| Artefactos productivos | Digest de `artifacts/3.0.0` inalterado antes y después de cada run (guard verificado) |

---

## 2. Proveniencia (común a los runs del estudio principal)

| Campo | Valor |
|---|---|
| Dataset | `fraud_detection_ml/data/raw/synthetic_transactions.csv` |
| Hash del dataset (SHA-256) | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` (MD5 `18d8dbac66c90eee9a31ade4a500c85d`) |
| Filas totales | 51.058 (2.808 fraudes, 5,5 %; 4.999 usuarios) |
| Generador / versión / semilla | `data/generate_synthetic.py`, `generator_version: 1.0.0`, seed 42 |
| Rango de fechas | 2023-01-01 01:37:29 UTC → 2023-05-30 22:55:36 UTC |
| Código / commit de los runs | `git_sha = 3654cb001a030754b8759e2d604e08243aa3d666` (mismo para los runs del estudio principal) |
| Entorno (registrado por run) | Python 3.14.3, Windows-11, lightgbm 4.7.0, scikit-learn 1.9.0, pandas 3.0.5, numpy 2.5.2, joblib 1.5.3 |
| Coste declarado | FP = $5,00 · FN = $150,00 (relación 30:1). **Supuesto declarado, no validado; no es un coste real.** |
| Dirección de los artefactos | `fraud_detection_ml/experiments/lab_runs/<run_id>/` |

**Evidencia faltante:** `[[FALTA: hash del commit de trabajo actual (105c515) no aparece en los run.json; los run.json registran git_sha 3654cb00 de la sesión de experimentación del 11-11-2026, no el HEAD 105c515 del 29-11-2026]]`.

---

## 3. Registro de resultados

Cada fila abajo registra: dataset y hash, configuración y hash, semilla, código/commit, partición, método, limitaciones y ruta del artefacto. Las métricas son de `val_confirm` en el umbral elegido por el modelo en `val_select`.

### 3.1 e01 — baseline (espejo de producción, referencia)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | `lightgbm`, 25 features (incluye target encodings y velocity), `scale_pos_weight_mode=sqrt` · `65184f56f723053b12420d65f467ca5bc2adafedb2885cb8bcc2ebdd034f0859` |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición | `val_select` (ajuste de umbral) → `val_confirm` (confirmación única, 3.064 filas / 156 fraudes) |
| Método | LightGBM producción, umbral seleccionado en `val_select` minimizando coste declarado (FP $5 / FN $150) |
| Resultado en `val_confirm` | threshold 0,0145 · PR-AUC 0,8162 · precisión 0,2706 · recall 0,8846 · FPR 0,1279 · TP 138 · FP 372 · FN 18 · coste $4.560 · Brier 0,0190 |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/e01_lgbm_production_reference__65184f56f723/` (run.json, metrics.json, config.yaml, model.joblib, predictions_val.csv) |
| Limitaciones | Supuesto de coste no real; un solo split y semilla; `val_confirm` pequeño (156 fraudes); test sellado sin evaluar; features de velocity no reproducibles en serving y target encodings presentes |
| Test sellado | Sí (`test_status: sealed`, `evaluated: false`) |

### 3.2 e18 — arquitectura completa de higiene (candidato A)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | LightGBM, 19 features (excluye velocity no reproducible en serving y target encodings; añade `is_cold_start`), `scale_pos_weight_mode=auto` · `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición | `val_select` (ajuste de umbral) → `val_confirm` (confirmación única, 3.064 filas / 156 fraudes) |
| Método | LightGBM con higiene de features + cold start + reweighting auto; umbral en `val_select` minimizando coste declarado |
| Resultado en `val_confirm` | threshold 0,1413 · PR-AUC 0,8515 · precisión 0,5187 · recall 0,8910 · FPR 0,0444 · TP 139 · FP 129 · FN 17 · coste $3.195 · Brier 0,0201 |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/` |
| Limitaciones | Supuesto de coste no real; Brier ligeramente peor que e01 (0,0201 vs 0,0190); umbral de coste más alto (0,1413 vs 0,0145) exige reajuste de política de umbrales si se adopta; test sellado sin evaluar |
| Test sellado | Sí |

### 3.3 s08@e18 — meta-modelo logístico OOF sobre e18 (candidato B)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | Meta-modelo logístico OOF temporal sobre base e18; señales `logit(fraud_probability)`, `anomaly_score`, `behavioral_deviation`, `is_cold_start` · `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición | OOF ajustado sobre `train` (23.820 predicciones OOF, último 40 % como confirmación interna) → umbral en `val_select` → `val_confirm` (una sola vez) |
| Método | Fusión en cascada (2 modelos); umbral seleccionado en `val_select` minimizando coste declarado |
| Resultado en `val_confirm` | threshold 0,4802 · PR-AUC 0,8525 · precisión 0,4930 · recall 0,9038 · FPR 0,0499 · TP 141 · FP 145 · FN 15 · coste $2.975 · Brier 0,0429 |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/` |
| Limitaciones | **Meta-modelo no calibrado** (Brier 0,0429 vs 0,0190–0,0201 de supervisados); requiere ajuste Platt/isotónico monotónico en `val_select` antes de usarse como score de riesgo; dos modelos en serving (mayor coste de integración); supuesto de coste no real; test sellado sin evaluar |
| Test sellado | Sí |

### 3.4 s06@e18 — pesos de cold start 0,70/0,30 sobre e18 (candidato C)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | e18 + pesos cold-start (0,70/0,30) · `c013b177ed283038f315a9c3346eb448769e00a35a1db57c962ff3803bd5d3dd` (run `s06_fusion_cold_start_weights__cd9da3f17547`) |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición | `val_select` → `val_confirm` (una sola vez) |
| Método | LightGBM e18 con política de pesos cold-start; umbral en `val_select` |
| Resultado en `val_confirm` | PR-AUC 0,8588 (máximo del estudio) · precisión 0,3934 · recall 0,9103 (máximo) · FPR 0,0753 · TP 142 · FP 219 · FN 14 · coste $3.195 |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/s06_fusion_cold_start_weights__cd9da3f17547/` |
| Limitaciones | FPR el doble de e18 (más alertas); depende de Isolation Forest en scoring (señal rechazada como destructiva cuando la base es débil en s03/s05); opción más frágil de las tres; supuesto de coste no real; test sellado |
| Test sellado | Sí |

### 3.5 s08@e01 — meta-modelo sobre producción (referencia de fusión)

| Campo | Valor |
|---|---|
| Dataset + hash | `synthetic_transactions.csv` · `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Configuración + hash | Meta-modelo OOF sobre base e01 · `286be247f004dec5719868e11becee8e940315e0a8844c3df39fb2eb2e06fdd0` (run `s08_meta_logistic_oof__9d5583bb78b6`) |
| Semilla | 42 |
| Código / commit | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Partición | `val_select` → `val_confirm` |
| Resultado en `val_confirm` | PR-AUC 0,8224 · coste $3.840 · precisión 0,3501 · recall 0,8910 · FPR 0,0887 · TP 139 · FP 258 · FN 17 · Brier 0,0317 |
| Ruta del artefacto | `fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__9d5583bb78b6/` |
| Limitaciones | Ventaja no separable de e18 (IC jackknife incluye 0); meta-modelo no calibrado; test sellado |
| Test sellado | Sí |

---

## 4. Limitaciones del estudio (declaradas en las fuentes, no inventadas)

1. **Datos sintéticos:** el dataset es generado; conclusiones sobre este generador (en particular `device_target_enc` y el artefacto `D_NEW_*`); en datos reales debe re-evaluarse.
2. **Costes no validados:** FP=$5 y FN=$150 son el **supuesto declarado**; no son costes reales ni proxies medidos. Con un coste de revisión manual real mayor, el ranking por coste cambia (manda la precisión, no el recall).
3. **Tamaño de `val_confirm`:** 3.064 filas y **156 fraudes**; un solo fraude cambia el recall en 0,0064 y el coste en $150. Diferencias de PR-AUC menores a 0,01 no son distinguibles.
4. **Un solo split temporal y una sola semilla** (42): no hay repetición por semillas ni periodos; diferencias ≤ $300 de coste no son un ordenamiento estable.
5. **Meta-modelo no calibrado** (Brier 0,032–0,043): antes de usarlo como score de riesgo, calibrar de forma monotónica en `val_select` (Platt/isotónico no altera el ranking).
6. **Umbral de producción (0,50, ADR-002) no re-tuneado:** solo se reporta su comportamiento a efectos de comparabilidad; cualquier candidata exige recalibrar la política de umbrales antes de desplegar.
7. **Test split no evaluado:** sellado por construcción; ninguna conclusión del estudio está validada fuera de `val_confirm`.
8. **Pesos de fusión con rejilla pequeña** (0,05–0,40): no se ejecutó barrido fino para evitar búsquedas arbitrarias.

---

## 5. Evidencia faltante (conservada como `[[FALTA: ...]]`)

- `[[FALTA: evaluación del test split]]` — el test está sellado y no se ha evaluado (protocolo); no existe `predictions_test.csv` ni métricas de test.
- `[[FALTA: costes reales de operación]]` — FP y FN son supuestos declarados ($5 / $150); no existen costes medidos (importe legítimo bloqueado, importe del fraude omitido) en `val_confirm` (afirmación C-039 / RM-03).
- `[[FALTA: Brier/ECE del s08 tras Platt en val_select, evaluado en val_confirm]]` — calibración diagnosticada, no aplicada (afirmación C-041 / RM-05).
- `[[FALTA: punto de operación y coste finales bajo regla única de decisión en release remediado]]` (afirmación C-040 / RM-04).
- `[[FALTA: efecto de is_cold_start como entrada del base sobre PR-AUC/coste de e18′ en val_confirm]]` (afirmación C-044 / RM-14).
- `[[FALTA: latencia p50/p95 y capacidad de la cascada completa post-remediación]]` (afirmaciones C-042/C-043 / RM-18/RM-20/RM-21).
- `[[FALTA: hash del commit de trabajo actual 105c515 en los run.json; los run.json registran git_sha 3654cb00 de la sesión de experimentación]]`.

---

## 6. Conclusión de trazabilidad

El protocolo se cumple en los 34 runs del estudio principal: el ajuste (umbral y pesos) se realiza únicamente en `val_select`; `val_confirm` se confirma una sola vez por arquitectura; el *test* permanece sellado y no evaluado; los artefactos productivos `artifacts/3.0.0` quedan inalterados (digest `af180ebed6f2ba2435a5ec99407df55d1d02bc0f4db527f91ca40f5550a51484` antes y después). Todos los valores anteriores proceden de `metrics.json` / `index_entry.json` de cada run y de `fuentes/experimentos-arquitectura-v32.md` (solo lectura); ningún dato es inventado y los costes $5/$150 se declaran como supuesto, no como coste real.

**Trazabilidad cruzada:** C-001 (e01→e18), C-008 (s06@e18 PR-AUC máx., s08@e18 coste mín.), C-020/C-067 (calibración Platt diagnóstico), C-038…C-045 (pendientes de re-medición, ver Nota 99).
