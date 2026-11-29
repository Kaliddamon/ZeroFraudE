# C-042 / RM-20 — Integración de `s08@e18` en ruta aislada de laboratorio

## Resultado obligatorio

**`INTEGRADO_EN_LAB`**

El estimador meta exacto ya estaba persistido, por lo que no aplica
`BLOQUEADO_ARTEFACTO_META`. La ruta aislada carga y reproduce el run original;
no se activó la política productiva, por lo que la integración queda confinada
al laboratorio. Se registra además `SHIFT_OOF_SERVING_GRAVE` como impedimento
de promoción (no de integración en laboratorio), con `BLOQUEADO_CONTRATO` como
estado aplicable **solo** si se intentara servir por `FraudDetectionService`.

## Identidad verificada

| Elemento | Valor |
|---|---|
| Run candidato | `s08_meta_logistic_oof__63aa74ef74ed` |
| `config_hash` candidato | `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` |
| Run base | `e18_conf_full_hygiene__96463c5d184b` |
| `config_hash` base | `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` |
| Dataset SHA-256 | `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2` |
| `run.json` candidato SHA-256 | `3027467b082df5bb68c20b66afacd40cdd099ca69e7d8fe73c69a209abcb7668` |
| Seed | `42` |
| Test sellado | `evaluated: false`, no utilizado |
| `val_confirm` | no utilizado para ajuste ni calibración |

Versiones del entorno (`fraud_detection_ml/venv/Scripts/python.exe`): Python
3.14.3, lightgbm 4.7.0, scikit-learn 1.9.0, pandas 3.0.5, numpy 2.5.2,
joblib 1.5.3, scipy 1.18.1.

## Rutas y hashes

| Artefacto | Ruta | SHA-256 |
|---|---|---|
| Paquete versionado | `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/` | — |
| Manifiesto | `.../s08_e18_lab_0.1.0/manifest.json` | `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` |
| Módulo aislado | `fraud_detection_ml/src/inference/lab_s08_runtime.py` | `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c` |
| Modelo base | `.../s08_e18_lab_0.1.0/fraud_model.joblib` | `a0de9bb0643cf6f2009226d10dc7949c78a43d54541257d0fa89d92155afbd47` |
| Isolation Forest | `.../s08_e18_lab_0.1.0/anomaly_model.joblib` | `7a8e147e1cb12b5cc6069857d16390c46142b85aa498d46d223a0d4823c7a56c` |
| Meta-modelo | `.../s08_e18_lab_0.1.0/meta_model.joblib` | `cc4ddf44fdfaf88492b2d018e4aab6cc86ff56227a8af5f29282451bb9565915` |
| Calibrador Platt | `.../s08_e18_lab_0.1.0/platt_s08_e18.joblib` | `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb` |
| Política inactiva | `.../s08_e18_lab_0.1.0/policy.json` | `68680c92f26d3ab2db08cc65f1ee6e4175fffb55dd48e3708c9e012381ead120` |

Procedencia del meta-modelo:
`fraud_detection_ml/experiments/lab_runs/fusion_studies/e18_conf_full_hygiene__96463c5d184b/meta_model.joblib`
(el mismo hash). El preflight RM-20 lo declaró ausente porque revisó solo la
carpeta del run candidato; `fusion.py` lo persiste en
`runs_root/fusion_studies/<base_run_id>/`.

## Confirmación de carga

- **Base**: cargado (`LightGBMFraudModel`), 19 features.
- **IF**: cargado (`FraudAnomalyDetector`); reconstruido según
  `fusion.py::load_base_signals` sobre 28.668 filas legítimas de `train_fit`,
  sin reentrenar el modelo base. Diferencia máxima contra
  `signals_val.csv`: `1.1102230246251565e-16` (`allclose` a `1e-12`).
- **Meta**: cargado (`Pipeline[StandardScaler, LogisticRegression]`,
  `n_features_in_ = 4`, `refit_on_all_oof = true`). No reentrenado.
- Calibrador Platt: **cargado pero desactivado** (`enabled: false`; `a=5.3678543658746705`,
  `b=-5.303467052034632`, ajustado en `val_select`). Decisión pendiente de
  Producto/Riesgo (Prompt 4).
- Umbrales: sin cambios (`3.1.1`: `0.05 / 0.25 / 0.50`, `anomaly_alert=0.70`).
- Política productiva: inactiva; `app.py` no referencia el módulo aislado.
- `artifacts/3.0.0`: sin cambios; digest `47b9724226527f1039d9d949b1bec0c851a6905de3b3dc572346a9908ddabc15`
  antes y después de todas las operaciones.

## Contratos validados

- 19 features base, en orden: `amount_log`, `hour_sin`, `hour_cos`, `day_of_week`,
  `is_weekend`, `is_night`, `user_avg_amount_30d`, `user_std_amount_30d`,
  `amount_z_score`, `amount_ratio_to_avg`, `is_new_device`, `is_new_country`,
  `is_new_merchant`, `user_tx_count_30d`, `days_since_last_tx`, `tx_count_24h`,
  `unique_merchants_24h`, `unique_countries_24h`, `is_cold_start`.
- 4 entradas del meta, en orden: `logit(fraud_probability)`, `anomaly_score`,
  `behavioral_deviation`, `is_cold_start`.
- Artefactos requeridos: todos presentes; versión `s08_e18_lab/0.1.0` verificada
  en el cargador.

## Verificación con fixtures (sin etiquetas)

- 240 fixtures de `val_select`, sin columnas de etiqueta:
  `evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json`
  (SHA-256 calculado en `verificacion_inferencia_s08.json`).
- Paridad de la ruta aislada contra `predictions_val.csv`: 240/240 filas,
  `max_abs_diff = 1.1102230246251565e-16`, `allclose` a `1e-12 = true`.

## Discrepancias exactas

1. **Vector de features**: el servicio produce 25 y el candidato usa 19.
   Excluidas por el candidato: `tx_count_5min`, `tx_count_1h`, `amount_sum_1h`,
   `is_duplicate_candidate`, `country_encoded`, `merchant_target_enc`,
   `device_target_enc`. `is_cold_start` está en el candidato pero **no** en el
   vector de 25 del servicio (solo se usa como flag interno).
2. **Perfiles velocity**: de 4.995 perfiles servidos, 1 tiene
   `velocity_timestamps` y 4.994 caen al fallback `recent_*` (RM-01).
3. **Señales pareadas sobre las mismas 240 filas** (no efecto de muestreo):
   - `fraud_probability`: 240/240 distintos, `max_abs_diff = 0.9064390182170442`.
   - `anomaly_score`: 240/240 distintos, `max_abs_diff = 0.4945301676945949`.
   - `behavioral_deviation`: 203/240 distintos, `max_abs_diff = 0.4468`.
   - `is_cold_start`: 46/240 distintos.
   - `meta_score`: `max_abs_delta = 0.9995078172378361`; 16 filas con
     `|delta| > 0.20` y 6 con `|delta| > 0.50`.
4. **Distribución estudio ↔ servicio** (`val_select`, sin `val_confirm`):
   `delta_p50 = -0.0023857158138722015`, `delta_p95 = -0.9948854387765437`
   (la distribución RM-05 no guarda p90; se usa p95 como cuantil de cola),
   `delta_frac_bin0 = +0.13203210010881394`. Criterio declarado:
   `|delta_p50|>0.20` o `|delta_p95|>0.20` o `|delta_frac_bin0|>0.30` →
   `severe = true`, `promotion_impediment = SHIFT_OOF_SERVING_GRAVE`.
   La medición de latencia no quedó bloqueada.

No se ajustaron umbrales ni se usó `val_confirm` para reducir estas diferencias.

## Siguiente acción única

Someter a **Producto/Riesgo (Prompt 4)** la decisión de promoción del candidato,
con el calibrador Platt desactivado y el contrato de 25 features sin modificar;
mantener la ruta aislada en laboratorio hasta esa decisión.

## Evidencia

- `verificar_artefacto_meta.py` / `verificacion_artefacto_meta.json`
- `empaquetar_s08_e18.py` / `empaquetado_s08_e18.json`
- `verificar_inferencia_s08.py` / `verificacion_inferencia_s08.json`
- `analisis_pareado_s08.py` / `analisis_pareado_s08.json`
- `fixtures_s08_sin_etiquetas.json`
- `archivos_cambiados_antes.txt` / `archivos_cambiados_despues.txt` /
  `archivos_cambiados_delta.txt`

Delta de archivos: 157 rutas antes, 159 después; únicamente dos rutas nuevas
(`src/inference/lab_s08_runtime.py` y `artifacts/s08_e18_lab_0.1.0/`).
Ningún archivo rastreado fue modificado; no se hizo commit.
