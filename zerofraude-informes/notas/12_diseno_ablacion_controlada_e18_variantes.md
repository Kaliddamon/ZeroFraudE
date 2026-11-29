# Nota 12 — Diseño de ablación controlada: e18 y variantes de velocidad / cold start

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Diseñar una ablación controlada de tres variantes (e18; e18 sin las 3 features de velocidad; esa misma variante con `is_cold_start`) usando datos, split y semilla idénticos, reportar el efecto incremental del flag separado del efecto de quitar features, con métricas de `val_confirm` y costes etiquetados como supuestos si no se han validado.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. No se re-entrena (lightgbm no instalado; test sellado, no abrir). No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Resolución del dataset canónico

| Campo | Valor |
|---|---|
| Dataset canónico | `fraud_detection_ml/data/raw/synthetic_transactions.csv` |
| Hash SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| MD5 | `18d8dbac66c90eee9a31ade4a500c85d` |
| Filas | 51.058 (2.808 fraudes, 5,5 %; 4.999 usuarios) |
| Semilla | 42 |
| Split temporal | percentiles 70/85 (train / val). test sellado, no usado. |
| Dataset alternativo (NO canónico) | `data/processed/transactions.csv`: 590.540 filas, hash `82727e3b…`. No se usan sus métricas. |

**El dataset canónico no cambió.** No se entrena sobre un dataset distinto. Como `lightgbm` no está instalado en este entorno, no se puede entrenar ninguna variante nueva; se usan los artefactos existentes y se marca como `[[FALTA]]` lo que falta.

---

## 2. Diseño de las tres variantes (ablación controlada)

Todas comparten: dataset `c031d4b8…`, split temporal 70/85 (train_fit 30.379 / train_tail 5.361 / val_select 4.595 / val_confirm 3.064 / test sellado 7.659), semilla 42, LightGBM, `scale_pos_weight_mode=auto`, sin scaler, umbral por coste en `val_select`, confirmación única en `val_confirm`, coste declarado FP=$5 / FN=$150 (supuesto no validado).

| Variante | Features de velocidad (5min, 1h, 24h, amount_sum_1h, unique_merchants_24h, unique_countries_24h) | `is_cold_start` en vector | Target encodings | Total features | Config hash esperada | Run esperado |
|---|---|---|---|---|---|---|
| **V1 = e18** | Excluidas las 4 no reproducibles en serving (`tx_count_5min`, `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate`); **mantenidas** las 3 de 24h (`tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h`) | Sí | Excluidas | 19 | `96463c5d184b…` | `e18_conf_full_hygiene__96463c5d184b` (EXISTE) |
| **V2 = e18 sin velocidad** | Excluidas las 7 de velocidad (`tx_count_5min`, `tx_count_1h`, `tx_count_24h`, `amount_sum_1h`, `is_duplicate_candidate`, `unique_merchants_24h`, `unique_countries_24h`) | **No** | Excluidas | 16 (sin cold start) | `[[FALTA: no existe run]]` | `[[FALTA: no existe]]` |
| **V3 = e18' (con cold start)** | Excluidas las 7 de velocidad | **Sí** | Excluidas | 16 (con cold start) | `bad94bbcea76…` | `e18_prime_rm14__bad94bbcea76` (EXISTE, `rm14_e18prime.json`) |

**Nota sobre V1 vs V3:** V1 mantiene las 3 features de velocidad de 24h; V3 las elimina y añade `is_cold_start`. V2 es el eslabón intermedio que falta para descomponer el efecto.

---

## 3. Matriz de resultados (val_confirm, 3.064 filas, 156 fraudes)

### 3.1 Variante 1 — e18 (EXISTE)

| Campo | Valor |
|---|---|
| Run | `e18_conf_full_hygiene__96463c5d184b` |
| Config hash | `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` |
| Git sha | `3654cb001a030754b8759e2d604e08243aa3d666` |
| Semilla | 42 |
| Fecha | 2026-11-11T22:31:04+00:00 |
| Partición ajuste (umbral) | `val_select` (4.595 filas, 226 fraudes), threshold 0,1413 |
| Partición confirmación | `val_confirm` (3.064 filas, 156 fraudes), una sola lectura |
| Test sellado | Sí (`test_status: sealed`, `evaluated: false`) |
| PR-AUC | 0,8515 |
| Precisión | 0,5187 |
| Recall | 0,8910 |
| FPR | 0,0444 |
| TP / FP / FN / TN | 139 / 129 / 17 / 2.779 |
| Coste total (supuesto $5/$150) | $3.195 |
| Alertas | 268 |
| Brier | 0,0201 |
| Artefacto | `fraud_detection_ml/experiments/lab_runs/e18_conf_full_hygiene__96463c5d184b/` |

### 3.2 Variante 2 — e18 sin las 3 features de velocidad, SIN cold start (NO EXISTE)

| Campo | Valor |
|---|---|
| Estado | `[[FALTA: run no existente; requiere entrenamiento con dataset c031d4b8…, split 70/85, semilla 42, 16 features sin is_cold_start, sin target encodings, scale_pos_weight_mode=auto]]` |
| PR-AUC | `[[FALTA]]` |
| Coste (supuesto) | `[[FALTA]]` |
| TP / FP / FN | `[[FALTA]]` |
| Artefacto | `[[FALTA]]` |

### 3.3 Variante 3 — e18' (con cold start, EXISTE)

| Campo | Valor |
|---|---|
| Run | `e18_prime_rm14__bad94bbcea76` |
| Config hash | `bad94bbcea762d8cca48dafe4d6e41a1bd6d5599d0709743daaa081a3078cc1b` |
| Git sha | `c4fe202803d975b06721b04df11ef3fc486339c4` |
| Semilla | 42 |
| Fecha | 2026-11-15T04:33:42+00:00 |
| Partición ajuste (umbral) | `val_select`, threshold 0,1460 |
| Partición confirmación | `val_confirm` (3.064 filas, 156 fraudes), una sola lectura |
| Test sellado | Sí (`test_status: sealed`, `evaluated: false`) |
| PR-AUC | 0,8384 |
| Precisión | 0,2517 |
| Recall | 0,9487 |
| FPR | 0,1513 |
| TP / FP / FN / TN | 148 / 440 / 8 / 2.468 |
| Coste total (supuesto $5/$150) | $3.400 |
| Alertas | 588 |
| Brier | 0,0331 |
| Artefacto | `fraud_detection_ml/experiments/lab_runs/e18_prime_rm14__bad94bbcea76/rm14_e18prime.json` |

---

## 4. Efecto incremental (descomposición)

### 4.1 Efecto combinado observable (V1 → V3)

| Métrica | V1 (e18) | V3 (e18') | Delta (V3 − V1) |
|---|---|---|---|
| PR-AUC | 0,8515 | 0,8384 | −0,0131 |
| Coste (supuesto) | $3.195 | $3.400 | +$205 |
| Precisión | 0,5187 | 0,2517 | −0,2670 |
| Recall | 0,8910 | 0,9487 | +0,0577 |
| FPR | 0,0444 | 0,1513 | +0,1069 |
| TP | 139 | 148 | +9 |
| FP | 129 | 440 | +311 |
| FN | 17 | 8 | −9 |

Interpretación del efecto combinado (del propio artefacto `rm14_e18prime.json`): "e18′ no mejora a e18 en PR-AUC ni en coste en val_confirm. Mejora el recall (0,9487 vs 0,8910) pero a costa de mucha mayor FPR (0,1513 vs 0,0444) y precisión menor (0,2517 vs 0,5187)."

### 4.2 Efecto incremental descompuesto (requiere V2)

| Paso | Comparación | Efecto aislado | Estado |
|---|---|---|---|
| A | Quitar las 3 features de velocidad (V1 → V2) | ΔPR-AUC, Δcoste, Δrecall, ΔFPR | `[[FALTA: V2 no existe]]` |
| B | Añadir `is_cold_start` (V2 → V3) | ΔPR-AUC, Δcoste, Δrecall, ΔFPR | `[[FALTA: V2 no existe]]` |
| A + B | Efecto combinado (V1 → V3) | PR-AUC −0,0131; coste +$205 | Medido (artefactos existentes) |

Sin V2 no es posible atribuir cuánto del delta combinado se debe a quitar velocidad y cuánto a añadir cold start.

---

## 5. Costes claramente etiquetados como supuestos

Todos los costes reportados usan el **supuesto declarado** FP=$5,00 y FN=$150,00 (relación 30:1), tomado de `configs/pipeline.yaml` (líneas 78-79) y del primer commit. Este supuesto **no ha sido validado** (afirmación C-061, estado NO USAR en notas/22; §2.4 de `fuentes/experimentos-arquitectura-v32.md`). No son costes reales ni proxies medidos. Con un coste de revisión manual real distinto, el ranking por coste cambia.

| Variante | Coste en `val_confirm` (supuesto) | Etiqueta |
|---|---|---|
| V1 (e18) | $3.195 | Supuesto no validado (artefacto existente) |
| V2 (e18 sin velocidad, sin cold start) | `[[FALTA]]` | — |
| V3 (e18') | $3.400 | Supuesto no validado (artefacto existente) |

---

## 6. Condición del dataset canónico

El dataset canónico **no cambió** (sigue siendo 51.058 filas, hash `c031d4b8…`). Por tanto, no se activa la cláusula "entrenar las tres variantes sobre ese dataset cambiado". No obstante, como `lightgbm` no está instalado, no se puede entrenar V2 sobre el dataset canónico actual tampoco.

---

## 7. Evidencia para cerrar (orden sugerido)

1. Entrenar **V2** (e18 sin las 7 features de velocidad, sin `is_cold_start`, 16 features) sobre `synthetic_transactions.csv` (hash `c031d4b8…`), split temporal 70/85, semilla 42, `scale_pos_weight_mode=auto`, sin target encodings, sin scaler.
2. Seleccionar umbral en `val_select` (mínimo de coste declarado). Confirmar una sola vez en `val_confirm`.
3. Publicar JSON de medición con: dataset hash, config hash, semilla, git sha/commit, partición, umbral, PR-AUC, precisión, recall, FPR, TP/FP/FN/TN, coste (etiquetado como supuesto), Brier, test sellado no usado.
4. Recalcular efectos incrementales A y B y la tabla de descomposición.

**Trazabilidad:** C-044 (RM-14, efecto de `is_cold_start` en e18′) — ahora respaldado por el artefacto `rm14_e18prime.json` (estado completado). La ablación controlada completa (V1/V2/V3) requiere V2, que falta.
