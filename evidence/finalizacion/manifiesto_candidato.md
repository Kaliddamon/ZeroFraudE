# Manifiesto breve del candidato canónico — ZeroFraudE

**Estado:** verificado contra artefactos del repositorio (no inferido por carpeta ni por conteo de nota).
**Fecha:** 29 de noviembre de 2026.
**Regla:** toda cifra lleva su ID de trazabilidad entre corchetes. No se usa el test sellado.

---

## 1. Identidad del candidato

| Campo | Valor | Trazabilidad |
|---|---|---|
| Arquitectura declarada | `s08@e18` (meta-modelo logístico con OOF temporal sobre base `e18`) | [AUTOR-DEC-B], [C-034] |
| Run del candidato | `s08_meta_logistic_oof__63aa74ef74ed` | [C-040] |
| Config hash del candidato | `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` | [C-040] |
| Run base | `e18_conf_full_hygiene__96463c5d184b` | [C-038] |
| Config hash de la base | `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` | [C-038] |
| Tipo de modelo base | LightGBM, 19 features, sin target encodings, sin velocity muerta en serving, `+is_cold_start`, `scale_pos_weight_mode=auto` | [C-038], [RM-14] |
| Semilla | 42 | [C-038] |
| Git sha registrado | `3654cb001a030754b8759e2d604e08243aa3d666` | [C-038] |
| Entorno registrado | Python 3.14.3, lightgbm 4.7.0, scikit-learn 1.9.0, pandas 3.0.5, numpy 2.5.2 | `run.json` del candidato |

## 2. Vector de features (19, orden exacto)

Confirmado en `s08_meta_logistic_oof__63aa74ef74ed/run.json` (bloque `features.feature_list`) y en `e18_conf_full_hygiene__96463c5d184b/feature_config.json`. [C-038]

1. `amount_log`
2. `hour_sin`
3. `hour_cos`
4. `day_of_week`
5. `is_weekend`
6. `is_night`
7. `user_avg_amount_30d`
8. `user_std_amount_30d`
9. `amount_z_score`
10. `amount_ratio_to_avg`
11. `is_new_device`
12. `is_new_country`
13. `is_new_merchant`
14. `user_tx_count_30d`
15. `days_since_last_tx`
16. `tx_count_24h`
17. `unique_merchants_24h`
18. `unique_countries_24h`
19. `is_cold_start`

Excluidas: `tx_count_5min`, `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate`, `country_encoded`, `merchant_target_enc`, `device_target_enc`. [C-038]

**No confundir:** `artifacts/3.0.0/feature_config.json` contiene 25 features y `thresholds.json` declara versión 3.1.1; ese directorio es el release servido, no el vector del candidato de laboratorio. [C-042]

## 3. Dataset y particiones

| Campo | Valor | Trazabilidad |
|---|---|---|
| Dataset | `fraud_detection_ml/data/raw/synthetic_transactions.csv` | [C-038] |
| SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` | [C-038] |
| Filas | 51.058 (2.808 fraudes) | [C-038] |
| Split temporal | percentiles 70/85 | [C-038] |
| `train` / `train_fit` / `train_tail` | 35.740 / 30.379 / 5.361 | `run.json` |
| `val_select` (ajuste) | 4.595 filas, 226 fraudes | [C-040] |
| `val_confirm` (confirmación única) | 3.064 filas, 156 fraudes | [C-040] |
| `test` | 7.659 filas, `evaluated: false`, sin usar | [C-038] |
| Dataset NO canónico | `data/processed/transactions.csv` (590.540 filas, `82727e3b…`) — métricas no mezcladas | [C-038] |

## 4. Punto de operación y calibración

| Campo | Valor | Trazabilidad |
|---|---|---|
| Umbral seleccionado en `val_select` | `0.48018852661657657` | [C-040] |
| Coste usado en la selección | supuesto FP=$5 / FN=$150, no validado | [C-039], [C-061] |
| `val_confirm`: TP / FP / FN / TN | 141 / 145 / 15 / 2.763 | [C-040] |
| Alertas / precisión / recall / FPR | 286 / 0,4930 / 0,9038 / 0,0499 | [C-040] |
| Coste en `val_confirm` (supuesto) | $2.975 | [C-040] |
| Brier / ECE antes de Platt | 0,042935624679956444 / 0,054433687575846545 | [C-041] |
| Brier / ECE tras Platt (ajuste en `val_select`) | 0,02390566059000845 / 0,016014060556363924 | [C-041] |
| PR-AUC (invariante a Platt) | 0,8525123091244563 | [C-041] |
| Medición Platt ejecutada | `evidence/finalizacion/medicion_C041_platt_s08_e18.json` | [C-041] |

## 5. Hashes de los artefactos de entrada

| Archivo | SHA-256 |
|---|---|
| `lab_runs/s08_meta_logistic_oof__63aa74ef74ed/predictions_val.csv` | `295883458ae40183d9b388a00fc579bd74a92f6eed36c78a388dfeec70b175bb` |
| `lab_runs/s08_meta_logistic_oof__63aa74ef74ed/run.json` | `3027467b082df5bb68c20b66afacd40cdd099ca69e7d8fe73c69a209abcb7668` |
| `lab_runs/e18_conf_full_hygiene__96463c5d184b/run.json` | `1179c790db39e3b75385febc66eb7731b618ef61bef326b15e0bc9144738c9ce` |
| `evidence/finalizacion/medicion_C041_platt_s08_e18.json` | `494671f51822558691369fbde8b3d7cec61cfddd21fd0bb8932bfbb66199cb5d` |

Hashes verificados con `Get-FileHash -Algorithm SHA256` sobre los archivos del repositorio. [VERIFICADO]

## 6. Alcance declarado

Este manifiesto describe el candidato de **laboratorio**. No describe el release `3.0.0` servido ni una cascada post-remediación; C-042 y C-043 permanecen con alcance parcial por esa distinción. [C-042], [C-043]
