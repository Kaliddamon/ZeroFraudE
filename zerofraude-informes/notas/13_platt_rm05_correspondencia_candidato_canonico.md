# Nota 13 — Correspondencia de rm05_platt.json con el candidato y dataset canónicos

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Comprobar si `rm05_platt.json` corresponde al candidato y dataset decididos como canónicos; si sí, conservar la medición y registrar su alcance; si no, ajustar Platt exclusivamente con `val_select` del candidato final y evaluar Brier/ECE en `val_confirm`.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. No se re-entrena (lightgbm no instalado; test sellado, no usar para ajustar ni escoger). No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Dataset canónico (resuelto)

| Campo | Valor |
|---|---|
| Dataset | `fraud_detection_ml/data/raw/synthetic_transactions.csv` |
| Hash SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| MD5 | `18d8dbac66c90eee9a31ade4a500c85d` |
| Filas | 51.058 (2.808 fraudes, 5,5 %; 4.999 usuarios) |
| Semilla | 42 |
| Split temporal | percentiles 70/85 (train_fit 30.379 / train_tail 5.361 / val_select 4.595 / val_confirm 3.064 / test sellado 7.659) |
| Dataset alternativo (NO canónico) | `data/processed/transactions.csv`: 590.540 filas, hash `82727e3b…`. No se usan sus métricas. |

---

## 2. Comprobación de correspondencia de rm05_platt.json

### 2.1 Artefacto inspeccionado (solo lectura)

| Campo | Valor |
|---|---|
| Ruta | `fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__aacc31fd66ba/rm05_platt.json` |
| run_id padre | `s08_meta_logistic_oof__aacc31fd66ba` |
| Config hash (run padre) | `bd24e4756d80f29b63bf0236747b17ad17e9c3428a02d4294c6ef1af8fd5fdff` |
| Config hash (s08) | `bd24e4756d80f29b63bf0236747b17ad17e9c3428a02d4294c6ef1af8fd5fdff` |
| Git sha | `c4fe202803d975b06721b04df11ef3fc486339c4` |
| Semilla | 42 |
| Fecha creación run padre | 2026-11-15T04:45:51+00:00 |
| Estado | `completado` |

### 2.2 Dataset y partición

| Campo | Valor | ¿Canónico? |
|---|---|---|
| Dataset fuente | `data/raw/synthetic_transactions.csv` | SÍ |
| Dataset SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` | SÍ |
| Filas en val_confirm | 3.064 (156 fraudes) | SÍ |
| Partición de ajuste de Platt | `val_select` (4.595 filas, 226 fraudes) — única | SÍ |
| Partición de evaluación | `val_confirm` (3.064 filas, 156 fraudes) — una sola lectura | SÍ |
| Test sellado usado | No (`test_sellado_usado: false`) | SÍ (cumple protocolo) |
| Umbral reajustado mirando val_confirm | No | SÍ |

### 2.3 Candidato base

| Campo | Valor |
|---|---|
| Candidato de fusión | `s08_meta_logistic_oof` (meta-modelo logístico sobre OOF temporal) |
| Base (`rm_14_run_id`) | `e18_prime_rm14__bad94bbcea76` |
| Base config hash | `bad94bbcea762d8cca48dafe4d6e41a1bd6d5599d0709743daaa081a3078cc1b` |
| Base n_features | 16 (incluye `is_cold_start`, excluye `tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h`) |
| Base dataset | `synthetic_transactions.csv` (51.058, canónico) |

### 2.4 Veredicto de correspondencia

| Pregunta | Respuesta |
|---|---|
| ¿Dataset es el canónico (51.058)? | **SÍ** (`c031d4b8…`) |
| ¿Platt ajustado exclusivamente en val_select? | **SÍ** (`fit_partition: val_select`, n_fit=4.595, n_fit_fraud=226) |
| ¿Evaluado solo en val_confirm? | **SÍ** (`partition: val_confirm`, n=3.064, n_fraud=156) |
| ¿Test sellado sin usar? | **SÍ** |
| ¿Corresponde al candidato final `s08@e18`? | **Parcial.** Mide `s08` sobre `e18_prime` (16 features, sin velocidad muerta de 24h, con cold start), no sobre `e18` puro (19 features con velocidad de 24h). Véase §4. |

**Conclusión:** `rm05_platt.json` **se conserva**. Corresponde al dataset canónico y cumple el protocolo de Platt (ajuste solo en val_select, confirmación única en val_confirm, test no usado). Su alcance está limitado a la base `e18_prime` (16 features). Si el candidato final se define estrictamente como `s08@e18` con `e18` = 19 features (tal como se declara en notas/21 C-034), esta medición no cubre ese caso exacto y faltaría reajustar Platt sobre `s08@e18` (19 features).

---

## 3. Medición conservada (Platt sobre s08@e18_prime, val_confirm)

### 3.1 Parámetros de Platt

| Parámetro | Valor |
|---|---|
| Método | Regresión logística de Platt sobre puntuaciones crudas del meta-modelo |
| `a` (pendiente) | 7,1402 |
| `b` (intercepto) | -7,9837 |
| Partición de ajuste | `val_select` |
| Filas de ajuste (n_fit) | 4.595 (226 fraudes) |
| Partición de evaluación | `val_confirm` |
| Filas de evaluación (n) | 3.064 (156 fraudes) |

### 3.2 Métricas de calibración en val_confirm (n=3.064, n_fraud=156)

| Métrica | Before Platt (score crudo) | After Platt (ajuste en val_select) |
|---|---|---|
| Brier | 0,18453532093515276 | **0,033797791619250506** |
| ECE (10 bins, igual anchura [0,1]) | 0,2766274122287862 | **0,04033208372587757** |
| Partición evaluada | val_confirm | val_confirm |

### 3.3 Distribución de scores — ECE con 10 bins (equal-width sobre [0,1])

**Before Platt (score crudo del meta-modelo):**

| Bin | Intervalo | n | Confianza media | Precisión (accuracy) | Peso | Gap | Interpretación |
|---|---|---|---|---|---|---|---|
| 0 | [0,0, 0,1) | 1.325 | 0,0302 | 0,0000 | 0,4324 | 0,0302 | Sobreconfiado (predice bajo, acierta 0) |
| 1 | [0,1, 0,2) | 310 | 0,1503 | 0,0000 | 0,1012 | 0,1503 | Muy sobreconfiado |
| 2 | [0,2, 0,3) | 251 | 0,2466 | 0,0080 | 0,0819 | 0,2387 | Sobreconfiado |
| 3 | [0,3, 0,4) | 154 | 0,3400 | 0,0000 | 0,0503 | 0,3400 | Muy sobreconfiado |
| 4 | [0,4, 0,5) | 120 | 0,4499 | 0,0000 | 0,0392 | 0,4499 | Muy sobreconfiado |
| 5 | [0,5, 0,6) | 123 | 0,5435 | 0,0081 | 0,0401 | 0,5354 | Muy sobreconfiado |
| 6 | [0,6, 0,7) | 121 | 0,6431 | 0,0165 | 0,0395 | 0,6266 | Muy sobreconfiado |
| 7 | [0,7, 0,8) | 92 | 0,7433 | 0,0217 | 0,0300 | 0,7216 | Muy sobreconfiado |
| 8 | [0,8, 0,9) | 157 | 0,8588 | 0,0318 | 0,0512 | 0,8269 | Muy sobreconfiado |
| 9 | [0,9, 1,0] | 411 | 0,9752 | 0,3504 | 0,1341 | 0,6248 | Sobreconfiado (predice ~1, acierta 0,35) |

**After Platt (ajuste en val_select, evaluación en val_confirm):**

| Bin | Intervalo | n | Confianza media | Precisión (accuracy) | Peso | Gap |
|---|---|---|---|---|---|---|
| 0 | [0,0, 0,1) | 2.505 | 0,0064 | 0,0028 | 0,8176 | 0,0036 |
| 1 | [0,1, 0,2) | 204 | 0,1527 | 0,0490 | 0,0666 | 0,1036 |
| 2 | [0,2, 0,3) | 247 | 0,2710 | 0,1619 | 0,0806 | 0,1090 |
| 3 | [0,3, 0,4) | 108 | 0,3006 | 0,9167 | 0,0352 | 0,6161 |
| 4 | [0,4, 0,5) | 0 | — | — | 0,0 | — |
| 5 | [0,5, 0,6) | 0 | — | — | 0,0 | — |
| 6 | [0,6, 0,7) | 0 | — | — | 0,0 | — |
| 7 | [0,7, 0,8) | 0 | — | — | 0,0 | — |
| 8 | [0,8, 0,9) | 0 | — | — | 0,0 | — |
| 9 | [0,9, 1,0] | 0 | — | — | 0,0 | — |

**Observación:** tras Platt, el 81,76 % de las filas caen en el bin 0 (scores muy bajos, bien calibrados: conf 0,0064 vs acc 0,0028). Los bins 4-9 quedan vacíos, lo que indica colapso de la distribución de scores hacia valores bajos. El ECE baja de 0,2766 a 0,0403 y el Brier de 0,1845 a 0,0338.

### 3.4 Shift OOF↔servicio

| Evidencia | Valor |
|---|---|
| Brier crudo (before Platt) en val_confirm | 0,1845 |
| Brier del meta-modelo `s08` sobre `e18` (19 features, run `s08_meta_logistic_oof__63aa74ef74ed`, línea 34 del índice) en val_confirm | 0,0429 |
| Brier crudo de `s08` sobre `e18_prime` (16 features, este run) en val_confirm | 0,1845 |
| ECE crudo (before Platt) | 0,2766 |
| KS D (shift OOF↔servicio reportado en notas/05 A-11 y C-066) | 0,7846 (84,9 % de puntuaciones fuera del rango de entrenamiento) — medido sobre `s08` genérico, no específico de este run |

**Interpretación del shift:** El meta-modelo `s08` sobre `e18_prime` muestra una calibración cruda muy deficiente (Brier 0,1845, ECE 0,2766) frente al `s08` sobre `e18` (19 features, Brier 0,0429). La corrección Platt reduce drásticamente el error de calibración (Brier 0,0338, ECE 0,0403), pero colapsa la distribución de scores hacia el bin 0. Esto es consistente con el shift OOF↔servicio documentado (C-021, C-066): las puntuaciones del meta-modelo no coinciden con el rango de entrenamiento.

---

## 4. Alcance y limitaciones

| Ámbito | Alcance |
|---|---|
| Dataset | Canónico (51.058, `c031d4b8…`) — **aplica** |
| Candidato de fusión | `s08` meta-modelo OOF — **aplica** |
| Base del meta-modelo | `e18_prime` (16 features, sin velocidad muerta de 24h, con cold start) — **limitado** |
| Candidato final declarado (notas/21 C-034) | `s08@e18` (con `e18` = 19 features) — **no es exactamente este run** |
| Protocolo Platt (ajuste val_select / eval val_confirm / test no usado) | **Cumple** |
| Coste (FP $5 / FN $150) | Supuesto no validado — no usado en Platt (Platt es calibración, no coste) |

**Limitación clave:** `rm05_platt.json` mide Platt sobre `s08@e18_prime` (16 features), no sobre `s08@e18` (19 features, el candidato final declarado en notas/21). Las dos bases difieren en 3 features de velocidad de 24h (`tx_count_24h`, `unique_merchants_24h`, `unique_countries_24h`, eliminadas por FE-011 D-11 como "velocidad muerta"). Si el informe requiere la calibración de `s08@e18` estricto (19 features), falta ejecutar Platt sobre ese candidato.

**Evidencia para cerrar la limitación:**
- `[[FALTA: ajustar Platt exclusivamente en val_select sobre s08@e18 (19 features) y evaluar Brier/ECE en val_confirm]]` — requiere lightgbm (no instalado en este entorno) y re-entrenamiento del meta-modelo OOF sobre la base e18 de 19 features.

---

## 5. Hashes de entrada y salida

### Entrada
| Elemento | Hash / Valor |
|---|---|
| Dataset SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| Run padre config hash | `bd24e4756d80f29b63bf0236747b17ad17e9c3428a02d4294c6ef1af8fd5fdff` |
| Base (e18_prime) config hash | `bad94bbcea762d8cca48dafe4d6e41a1bd6d5599d0709743daaa081a3078cc1b` |
| Git sha | `c4fe202803d975b06721b04df11ef3fc486339c4` |
| Semilla | 42 |

### Salida
| Elemento | Valor |
|---|---|
| Brier after Platt (val_confirm) | 0,033797791619250506 |
| ECE after Platt (val_confirm, 10 bins) | 0,04033208372587757 |
| Brier before Platt (val_confirm) | 0,18453532093515276 |
| ECE before Platt (val_confirm, 10 bins) | 0,2766274122287862 |
| Platt a | 7,140163503733047 |
| Platt b | -7,98369652005669 |
| Artefacto | `lab_runs/s08_meta_logistic_oof__aacc31fd66ba/rm05_platt.json` |

---

## 6. Conclusión

`rm05_platt.json` **se conserva**: corresponde al dataset canónico (51.058 filas, hash `c031d4b8…`), Platt ajustado exclusivamente en `val_select`, evaluación única en `val_confirm`, test sellado no usado. La medición es válida pero su alcance está limitado a la base `e18_prime` (16 features). Para `s08@e18` estricto (19 features, candidato final declarado en notas/21), falta ajustar Platt y evaluar en `val_confirm` — marcado como `[[FALTA]]` por falta de lightgbm en este entorno.

**Trazabilidad cruzada:** C-020/C-067 (calibración Platt diagnóstico, no aplicado originalmente — ahora sí existe medición pero sobre e18_prime), C-041 (RM-05, Brier/ECE del s08 tras Platt sobre e18′).
