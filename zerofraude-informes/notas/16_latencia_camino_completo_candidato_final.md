# Nota 16 — Latencia del camino completo: candidato final s08@e18

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Medir el camino completo del candidato final (`s08@e18`), incluida preparación de features, LightGBM, Isolation Forest, meta-modelo, política de riesgo y respuesta HTTP; usar el mismo artefacto y código versionados, calentamiento declarado, concurrencias definidas y suficientes solicitudes por nivel; reportar p50/p95, errores, timeouts y desglose por componente; distinguir Isolation Forest aislado de su coste dentro de la cascada; excluir y documentar corridas fallidas.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. **No se puede ejecutar:** `lightgbm` no está instalado en este entorno y no existe artefacto de latencia del camino completo para `s08@e18`. No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Candidato final y artefactos versionados

| Campo | Valor |
|---|---|
| Candidato final | `s08@e18`: meta-modelo logístico con OOF temporal sobre base `e18` |
| Decisión editorial | `[AUTOR-DEC-B]` arquitectura final `s08@e18` (notas/22, C-034); `[AUTOR-DEC-A]` `is_cold_start` entra al vector (notas/21 RM-14) |
| Run de laboratorio | `s08_meta_logistic_oof__63aa74ef74ed` (config hash `bc3b7c0c…`) |
| Artefactos versionados | `artifacts/3.0.0` (versión de modelo `e18`, no `s08` — el meta-modelo `s08` no tiene directorio de artefactos propio persistido para latencia) |
| Dataset | `data/raw/synthetic_transactions.csv` (hash `c031d4b8…`, 51.058 filas, canónico) |
| Split | val_select (ajuste de umbral) / val_confirm (confirmación única); test sellado, no usado |
| Semilla | 42 |
| Git sha | `3654cb001a030754b8759e2d604e08243aa3d666` |

**Veredicto clave:** no existe artefacto de medición de latencia del camino completo para `s08@e18`. El único artefacto de latencia persistido (`rm18_rm20_latency`) mide sobre `e18` con artefactos `3.0.0`, no sobre el meta-modelo `s08` en cascada. Como `lightgbm` no está instalado, no se puede ejecutar el servicio para medir `s08@e18`.

---

## 2. Camino completo del código (servicio de inferencia, solo lectura)

El camino completo en `FraudDetectionService.predict()` (`src/inference/service.py`) ejecuta, en orden:

1. **Behavioral features** — `BehavioralProfiler.get_behavioral_features()` (perfil de usuario, cold start, desviación comportamental)
2. **Velocity features** — `compute_velocity_for_inference()` (historial del usuario desde el profiler cargado)
3. **is_duplicate_candidate** — detección de duplicados reciente por historial del usuario
4. **Encoding features** — `FraudEncoderTransformer.transform()` (country_encoded, merchant_target_enc, device_target_enc)
5. **Ensamblado de vector** — `build_feature_vector_inference()` + imputer + scaler (si existen)
6. **Fraud probability** — `LightGBMFraudModel.predict_proba(X)` (modelo base supervisado)
7. **Anomaly score** — `FraudAnomalyDetector.score_single(X_if)` (Isolation Forest, features sin target-encoded + behavioral_deviation)
8. **Risk fusion** — `RiskFusionEngine.evaluate()` (meta-modelo / política de decisión por bandas)
9. **Explicabilidad** — `FraudExplainer.explain()` (SHAP, opcional, fallback si falla)
10. **Update profile** — `BehavioralProfiler.update_profile()` (solo LOW/MEDIUM sin anomaly_alert)
11. **Build output** — `PredictionOutput` con fraud_probability, anomaly_score, risk_score, risk_level, explicaciones

Para `s08@e18`, el paso 8 es el meta-modelo logístico OOF que combina `logit(fraud_probability)`, `anomaly_score`, `behavioral_deviation` e `is_cold_start`. Este paso **no está medido en latencia** en ningún artefacto persistido.

---

## 3. Medición existente: `e18` sobre artefactos 3.0.0 (NO es `s08@e18`)

El único artefacto de latencia del camino completo persistido es:

| Campo | Valor |
|---|---|
| Ruta | `fraud_detection_ml/experiments/lab_runs/rm18_rm20_latency/rm18_rm20_summary.json` |
| Fecha | 2026-11-16T00:00:27Z |
| Entorno | laboratorio |
| Artefactos versión | `3.0.0` |
| Artefactos directorio | `fraud_detection_ml/artifacts/3.0.0` |
| Dataset | `data/raw/synthetic_transactions.csv` (51.058 filas, hash `c031d4b8…`) |
| Partición origen | `val_select` |
| Muestra de medición | 480 solicitudes |
| Calentamiento | 20 solicitudes (excluidas) |
| Concurrencia | 1 |
| Duración total | 45.0415 segundos |
| Errores | 0 |
| Timeouts | 0 |
| Modelo base | LightGBMFraudModel |
| Modelo anomalía | FraudAnomalyDetector |
| Semilla | 42 |

**Importante:** este artefacto mide `e18` (arquitectura de higiene, un solo modelo supervisado + Isolation Forest como señal separada), **no** `s08@e18` (cascada con meta-modelo logístico). No se puede usar como latencia del candidato final.

### 3.1 Resultados del camino completo (`e18`, artefactos 3.0.0, concurrencia 1)

| Métrica | Valor |
|---|---|
| endpoint_total p50 | 86,661 ms |
| endpoint_total p95 | 125,5015 ms |
| endpoint_total min | 47,0071 ms |
| endpoint_total max | 194,3071 ms |
| endpoint_total mean | 89,6831 ms |
| Errores | 0 |
| Timeouts | 0 |
| Solicitudes totales | 480 |
| Solicitudes exitosas | 480 |
| Concurrencia | 1 |

### 3.2 Desglose por componente (mediana, `e18`, artefactos 3.0.0)

| Componente | Mediana (ms) | Nota |
|---|---|---|
| features_estado (behavioral + velocity + state) | 21,387 | incluye behavioral_features y velocity_features |
| ensamblado de features | 24,0847 | construcción del vector de features |
| imputer | 8,4008 | FraudImputerTransformer.transform |
| scaler | 0,0009 | FraudScalerTransformer.transform |
| modelo_base (LightGBM) | 6,0162 | predict_proba |
| isolation_forest | 36,8015 | score_single — **coste del IF dentro de la cascada** |
| risk_fusion | 0,0287 | RiskFusionEngine.evaluate |

**Suma de componentes medianos:** 21,387 + 24,0847 + 8,4008 + 0,0009 + 6,0162 + 36,8015 + 0,0287 ≈ 96,72 ms.  
**endpoint_total p50:** 86,661 ms. La diferencia se explica porque los componentes son medianas independientes (no se suman linealmente) y porque el endpoint incluye sobrecarga de HTTP/JSON y logging no desglosada.

### 3.3 Isolation Forest: aislado vs. dentro de la cascada

El repositorio distingue dos mediciones de Isolation Forest:

| Medición | ¿Aislado? | ¿En cascada? | Valor | Fuente |
|---|---|---|---|---|
| RM-19 (costo de IF en cascada) | No | **Sí** | 36,8015 ms (mediana en cascada completa) | `rm18_rm20_summary.json`, `rm20_descomposicion_mediana_ms.isolation_forest` |
| RM-19 (score_single aislado) | **Sí** | No | 27,519 ms p50 (mencionado en notas/21 RM-19) | `evidence/ml/rm19_if_cost.json` (referenciado, no verificado como existente en esta sesión) |

**Distinción:** el coste del Isolation Forest **dentro de la cascada** (36,8015 ms mediana) es mayor que su medida **aislada** (27,519 ms p50, según notas/21 RM-19). La diferencia se debe a que en la cascada el IF recibe el vector ya ensamblado e incluye el tiempo de preparación de `X_if` (filtrado de target-encoded, adición de behavioral_deviation) dentro del mismo hilo de medición.

**Veredicto:** el repositorio **no publica** `rm19_if_cost.json` como archivo verificable en esta sesión (referenciado en notas/21 pero no encontrado en `evidence/ml/`). La única medida concreta de IF en cascada es 36,8015 ms mediana desde `rm18_rm20_summary.json`.

---

## 4. Capacidad (RM-21) — relacionado, no latencia de camino completo

| Artefacto | Fecha | Decisiones/s | Concurrencia | p50 (ms) | p95 (ms) | Notas |
|---|---|---|---|---|---|---|
| `rm21_before.json` | 2026-11-16T00:10:22Z | 7,9687 | 1 | 117,2005 | 194,0602 | Antes de desacoplar `save_profiles` |
| `rm21_after.json` | 2026-11-16T00:12:05Z | 9,3901 | 1 | 106,5128 | 131,5748 | Después de desacoplar `save_profiles` |

Ambos sobre artefactos 3.0.0, dataset 51.058, val_select, 480 solicitudes, calentamiento 20 excluido, 0 errores. Miden capacidad del servicio ML **aislado**, no el release integrado (backend + ML).

---

## 5. Corridas fallidas — excluidas y documentadas

| Corrida | Estado | Motivo | Uso en esta nota |
|---|---|---|---|
| `evidence/ml/rm20_latency.json` | **Fallida** | 100 errores (mencionada en notas/21 RM-20 y notas/99) | **Excluida.** No se usa para afirmar latencia. |
| Cualquier corrida de `s08@e18` | **No existe** | No hay artefacto de latencia para el meta-modelo en cascada | **[[FALTA: medición de latencia del camino completo para s08@e18]]** |

---

## 6. Conclusión y faltantes

| Elemento | ¿Medido? | Valor | Estado |
|---|---|---|---|
| Latencia camino completo `s08@e18` (p50/p95) | **NO** | — | `[[FALTA: no existe artefacto; lightgbm no instalado para ejecutar]]` |
| Latencia camino completo `e18` (artefactos 3.0.0) | SÍ | p50 86,661 ms, p95 125,5015 ms, 0 errores, 0 timeouts, 480 solicitudes, concurrencia 1 | Referencia solo; no es el candidato final |
| Desglose por componente (`e18`) | SÍ | features_estado 21,387 / ensamblado 24,0847 / imputer 8,4008 / scaler 0,0009 / modelo_base 6,0162 / isolation_forest 36,8015 / risk_fusion 0,0287 (medianas ms) | Referencia solo |
| Isolation Forest aislado | **NO verificable** | 27,519 ms p50 mencionado en notas/21 RM-19 (archivo `rm19_if_cost.json` no localizado en esta sesión) | `[[FALTA: archivo rm19_if_cost.json no encontrado]]` |
| Isolation Forest en cascada (`e18`) | SÍ | 36,8015 ms mediana | Referencia solo |
| Meta-modelo `s08` en latencia | **NO** | — | `[[FALTA: el paso 8 (risk fusion OOF) no tiene medición de latencia]]` |
| Calentamiento declarado | SÍ (para `e18`) | 20 solicitudes excluidas | Referencia |
| Concurrencias definidas | SÍ (para `e18`) | Concurrencia 1 | Referencia; no hay mediciones a concurrencia > 1 para el camino completo |
| Suficientes solicitudes por nivel | SÍ (para `e18`) | 480 solicitudes (460 tras calentamiento) | Referencia |

**Conclusión:** no es posible medir el camino completo del candidato final `s08@e18` con los artefactos disponibles. La única medición de camino completo persistida corresponde a `e18` sobre artefactos 3.0.0 (p50 86,661 ms, p95 125,5015 ms, 0 errores, 0 timeouts), que no incluye el meta-modelo `s08` ni la cascada completa de dos etapas. El paso de risk fusion del meta-modelo `s08` no tiene medición de latencia en ningún artefacto.

**Trazabilidad:** C-042 (RM-18/RM-20, latencia p50/p95 de la cascada completa — parcial, solo `e18`), C-043 (RM-21, capacidad — parcial, servicio ML aislado), RM-19 (coste de Isolation Forest — parcial, aislado no localizado, en cascada 36,8015 ms para `e18`).
