# Paridad `s08@e18`: contrato congelado y diferencias frente a la ruta productiva

**Fecha:** 29 de noviembre de 2026.
**Pregunta:** ¿puede la ruta real `FraudDetectionService`/`app.py` reproducir de forma determinista la ruta aislada `lab_s08_runtime.py` sin benchmarks, entrenamiento ni cambios de política?
**Regla de lectura:** la ruta aislada es la referencia contractual; la ruta productiva es el objeto comparado. Ninguna cifra de latencia, coste o métrica de otro plano se traslada aquí como evidencia actual.
**Estado antes de ejecutar verificaciones:** contratos incompatibles por código; comparación pendiente. El cierre final se escribe al terminar.

## 1. Tolerancias congeladas antes de comparar

Estas tolerancias se fijan aquí **antes** de ejecutar cualquier verificación de salida. No se ajustarán después de observar resultados.

| Magnitud | Tolerancia congelada | Justificación |
|---|---|---|
| Cantidad y orden de features base | Igualdad exacta (19, en el orden del manifiesto) | LightGBM e IF consumen columnas posicionalmente; no hay equivalencia aproximada. |
| Cantidad y orden de entradas del meta | Igualdad exacta (4, en el orden del manifiesto) | El estimador fue ajustado con ese orden. |
| Nombres, tipos y valores ausentes/cold start | Igualdad exacta | No hay donde redondear una bandera o un nombre. |
| Ventanas velocity, exclusión de la transacción actual y timestamps iguales | Igualdad exacta de conteos, importes y cardinalidades | La semántica es discreta; un solo evento cambia la ventana. |
| Perfiles persistidos tras reinicio | Igualdad exacta de SHA-256 y de valores recuperados | Un perfil distinto cambia desviación y cold start. |
| Scores y señales calculados en proceso, sin serializar | `abs(diff) <= 1e-12` | Tolerancia ya declarada en el manifiesto congelado para la reproducción del meta. |
| Scores y señales leídos de la respuesta HTTP | `abs(diff) <= 5e-5` | `PredictionOutput` redondea `fraud_probability`, `anomaly_score` y `behavioral_deviation` a 4 decimales; media unidad de último decimal es `5e-5`. |
| Meta reconstruido a partir de señales ya serializadas | `abs(diff) <= 5e-5` | La ruta real no expone `meta_score`; la verificación alimenta el meta con los valores que el cliente recibe, por lo que hereda el redondeo anterior. |
| Banda, acción y banderas de política | Igualdad exacta | No se admite tolerancia para categorías ni decisiones. |
| Artefacto ausente o hash distinto del manifiesto | `BLOQUEADO` inmediato | La ruta aislada exige verificación de todos los archivos declarados. |

`PARIDAD VERIFICADA` solo si: (a) entradas, features intermedias y scores coinciden dentro de estas tolerancias; (b) cada excepción está justificada aquí; y (c) no queda ninguna diferencia grave ni decisión pendiente. En caso contrario el cierre es `BLOQUEADO`.

## 2. Identidad y hashes congelados al inicio

| Elemento | SHA-256 |
|---|---|
| `fraud_detection_ml/src/inference/lab_s08_runtime.py` | `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c` |
| `fraud_detection_ml/src/inference/service.py` | `a7cd7f60318ae1c009b0a80e8ed98d9a83a1502986c57fb0cae466fbf2411305` |
| `fraud_detection_ml/src/inference/app.py` | `6ade9e97dcf6eb3349f51b3320ee53f228c8d4917e2e9b5e5854fabddea784be` |
| `fraud_detection_ml/src/features/feature_pipeline.py` | `3c5d00136719bbf0ed7aa7fd995e9470aa335f2f902eca97743eafa03b46917a` |
| `fraud_detection_ml/src/features/temporal_features.py` | `0a97243773fd1a727a7e0f10d786f0a688d33c38aa504fb1dd77c3933349cac4` |
| `fraud_detection_ml/src/behavioral/profiler.py` | `2f15265312d4527f6f2072333c40898d59158fd3937288698e9bb145ff9736b0` |
| `fraud_detection_ml/src/behavioral/profile.py` | `e6e1381749cb5648e8d9809b947cde1431b0b820e7dd12eab5cc545c39f3eccb` |
| `fraud_detection_ml/src/behavioral/deviation.py` | `ee95cac75a4c730afe0c4c1ff0be4db346c1b2d5be78dfdc061c0ba37cbc9604` |
| `fraud_detection_ml/src/risk/fusion.py` | `2479f841f80f14b91061a0721e2bb0138afb3cc34cdce6371853020c59db3089` |
| `fraud_detection_ml/src/validation/schemas.py` | `5c228064b84b2fc14599852935c73f20ab6559312e89e6ea96a270499b20d3b1` |
| `fraud_detection_ml/configs/thresholds.json` | `cf27a9bad7edce573c7ef186812fca52b3caff329ddf3ce00be9f2e076945af7` |
| `fraud_detection_ml/configs/risk_fusion.yaml` | `b4890383f747718b6f7144c2d2a39eccd17e9b3a7702d2365f9c9e7a1b9460a9` |
| `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/manifest.json` | `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` |
| `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/feature_config.json` | `f885e03e5e24d0c2fe04b0590c770c11ac118b48292aabe6b2b98f87db6c1ac7` |
| `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/behavior_profiles.pkl` | `1ab558e35f9a71472204759241d2c82961558cc2cc93c322ed9a6cb3135c0c14` |
| `fraud_detection_ml/artifacts/3.0.0/behavior_profiles.pkl` | `6cacf472a966e78bf2e3c9a135a2534b36eedcdbd4f0fd8d5cdbc85102b82380` |
| `evidence/finalizacion/RM-20/integracion_s08/fixtures_s08_sin_etiquetas.json` | `afa104373d8338927fb8b6776f7764c4d12717666507bd8ca5d6b961e1522036` |
| `evidence/produccion/estado_produccion.md` (entrada) | `23899b16525451432b7900f94b48e3e94ed2b3128095b1062b10d871332f5819` |
| `evidence/finalizacion/estado_cierre.md` (entrada) | `ec3dd7131de2a277a2a35b5ccb27490697f4cac9e2888bdc70bdb996a746689c` |

Los dos registros son documentos vivos que se actualizan al cierre; por eso no forman parte de `FROZEN_HASHES` en `verificar_paridad.py`. Los valores de arriba son los observados antes de escribir este cierre. El resto de entradas de la tabla sí se controlan antes y después de la corrida.

Candidato: `s08@e18`, run `s08_meta_logistic_oof__63aa74ef74ed`, `config_hash` `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`; base `e18_conf_full_hygiene__96463c5d184b`. La adopción editorial y la inclusión de `is_cold_start` son decisiones del autor (`[AUTOR-DEC-B]`, `[AUTOR-DEC-A]`), no aprobación operativa.

## 3. Contratos declarados

### 3.1 Ruta aislada (referencia)

`lab_s08_runtime.py` exige manifiesto `s08_e18_lab/0.1.0`, `production_policy_active=false`, calibrador desactivado, 19 features base en el orden del manifiesto, 4 entradas del meta en el orden del manifiesto y coincidencia de SHA-256 de todos los artefactos declarados. Calcula la desviación y el cold start con el `FeatureBundle` congelado; construye la matriz base con transformadores congelados e historial de velocity de entrenamiento; aplica IF sobre esa misma matriz; alimenta el meta con `logit(fraud_probability)`, `anomaly_score`, `behavioral_deviation` e `is_cold_start`. No aplica Platt ni política productiva.

### 3.2 Ruta productiva (objeto comparado)

`FraudDetectionService.load()` carga artefactos por `MODEL_VERSION`/`artifacts_dir`, sin manifiesto `s08_e18_lab/0.1.0`, sin verificación de hashes y sin registro de la ruta aislada en `app.py`. `predict()` construye `MODEL_FEATURES` de 25 columnas, consulta perfiles de `artifacts/3.0.0` o del directorio indicado, calcula velocity con `compute_velocity_for_inference`, fusiona el riesgo con pesos de `risk_fusion.yaml` y bandas de `thresholds.json`, y devuelve `PredictionOutput` con redondeo a 4 decimales en varias señales. No carga `meta_model.joblib`, no calcula `logit(fraud_probability)` y no expone `meta_score`.

## 4. Verificaciones y resultados

Comando ejecutado desde la raíz del repositorio, con tolerancias ya congeladas en §1:

```text
fraud_detection_ml\venv\Scripts\python.exe evidence\produccion\paridad\verificar_paridad.py --out evidence\produccion\paridad\resultados_paridad.json
```

Resultado completo: `evidence/produccion/paridad/resultados_paridad.json`. No se entrenó, recalibró ni abrió el test sellado; solo se usaron los 240 fixtures sin etiquetas y artefactos persistidos. Para la ruta productiva se empleó una copia temporal de `artifacts/3.0.0`, de modo que no se modificaron perfiles versionados.

| Verificación | Resultado observado |
|---|---|
| Hashes congelados antes / después | 0 diferencias / 0 diferencias |
| Orden y cantidad de features base | Laboratorio: 19 en el orden del manifiesto. Servicio: 25 (`MODEL_FEATURES`) → `serving_feature_count`, `serving_feature_order`. `is_cold_start` está en el vector congelado y ausente en el productivo. |
| Cantidad y orden de entradas del meta | Laboratorio: 4 en el orden del manifiesto. Servicio: no carga `meta_model.joblib`, no calcula `logit(fraud_probability)` y `PredictionOutput` no expone `meta_score`. |
| Ausentes y cold start | Caso controlado de usuario/dispositivo/comercio desconocido: ambos entregan `is_cold_start=1` y `behavioral_deviation=0.0`. Sobre los 240 fixtures, `is_cold_start` difiere en **46/240**. |
| Timestamps iguales y exclusión de la transacción actual | Control con dos eventos previos y dos eventos simultáneos: esperado = inferencia = lote (`tx_count_5min=2`, `tx_count_1h=2`, `tx_count_24h=2`, `amount_sum_1h=70.0`, `unique_merchants_24h=2`, `unique_countries_24h=1`). |
| Perfiles velocity persistidos | El servicio carga 4.995 perfiles de `3.0.0` con `velocity_timestamps` vacío en el primer perfil y usa el fallback `recent_*`; el laboratorio usa el historial congelado del bundle. No son el mismo estado, aunque la persistencia controlada sea estable. |
| Serialización HTTP | `PredictionOutput` redondea tres señales a 4 decimales y no incluye `base_feature_order` ni `meta_input_order`; verificado en `test_serializacion_http_no_expone_senales_internas`. |
| Carga tras reiniciar proceso | Hijo nuevo: mismo hash del archivo de perfiles (`9d02aa9266459d0efec90122de09a1093b49d98ed82c44f85a9b30dec8c97ab0`) y mismo digest de valores (`8ac53060f59a06f6ad565e006b1467a5391de31fee0c9727a3cd079acd422a7b`); la ruta aislada vuelve a cargar 19 features y 4 entradas del meta. |

Comparación de señales sobre las 240 fixtures. La tolerancia de `5e-5` aplica a las señales leídas de la respuesta/producto; bandas y banderas son exactas. El meta productivo se reconstruye con las señales ya serializadas que devuelve el servicio, por lo que hereda su redondeo.

| Señal | Diferencia máxima | Fuera de tolerancia | Tolerancia |
|---|---:|---:|---:|
| `fraud_probability` | 0,9064390182170442 | 236/240 filas | 5e-5 |
| `anomaly_score` | 0,4945301676945949 | 240/240 filas | 5e-5 |
| `behavioral_deviation` | 0,4468 | 163/240 filas | 5e-5 |
| `meta_score` (reconstruido) | 0,9995078172378361 | 188/240 filas | 5e-5 |
| `is_cold_start` | — | 46/240 filas | exacta |
| Banda de referencia vs. `risk_level` | — | 49/240 filas | exacta |

No hay excepción justificable por redondeo o serialización: una diferencia de 0,9064 en la probabilidad base y 46 banderas de cold start distintas no se explican por 4 decimales ni por la conversión HTTP. Tampoco hay una tolerancia alternativa acordada que permita declarar equivalencia.

Verificaciones rápidas adicionales: `fraud_detection_ml\venv\Scripts\python.exe -m pytest tests\integration\test_s08_paridad_contrato.py -q` desde `fraud_detection_ml/` → **7 passed**. Cubren hashes, contrato del laboratorio, contrato productivo, ausencia de etiquetas en los fixtures, velocity con timestamps iguales, ausentes/cold start y campos de serialización.

## 5. Diff estructurado

`evidence/produccion/paridad/diff_estructurado.csv` contiene 21 filas con las columnas exigidas: `campo`, `valor esperado`, `valor observado`, `ruta de código`, `severidad`, `efecto posible`, `forma de verificación`. Se genera desde el JSON de resultados, no a mano:

```text
fraud_detection_ml\venv\Scripts\python.exe evidence\produccion\paridad\generar_diff_estructurado.py --result evidence\produccion\paridad\resultados_paridad.json --out evidence\produccion\paridad\diff_estructurado.csv
```

## 6. Correcciones deterministas aplicadas

Ninguna sobre la ruta productiva. No se modificaron `service.py`, `app.py`, `configs/thresholds.json`, `configs/risk_fusion.yaml`, artefactos ni perfiles versionados.

La igualdad exigiría que `FraudDetectionService` cargara el manifiesto `s08_e18_lab/0.1.0`, sustituyera el vector de 25 features por el de 19, cargara el bundle y el meta-modelo congelados y decidiera qué política y calibrador se activan. Eso cambia la arquitectura de inferencia y la política declarada, no es una corrección determinista de serialización o de orden. Requiere `D-PROM-01` y, para cualquier cambio de bandas, acciones o Platt, `D-POL-01`/`D-CAL-01`. Por tanto no se aplicó: hacerlo sería tomar una decisión de diseño ajena a esta verificación.

## 7. Cierre

**`BLOQUEADO`.** No se cumple la condición de `PARIDAD VERIFICADA`: las entradas, las features intermedias y los scores no coinciden dentro de las tolerancias congeladas y quedan diferencias graves sin excepción justificada.

Motivos registrados por `verificar_paridad.py`: `contrato_incompatible`, `salida_abs_anomaly_score`, `salida_abs_behavioral_deviation`, `salida_abs_fraud_probability`, `salida_abs_meta_score`, `salida_is_cold_start_mismatch`, `salida_reference_band_mismatch`. Los hashes congelados no cambiaron; por tanto el bloqueo no se atribuye a una corrida sobre artefactos alterados.

La decisión necesaria no es de forma sino de arquitectura y política: hay que decidir si `FraudDetectionService`/`app.py` pasan a servir el candidato congelado con su manifiesto, sus 19 features, su bundle, su IF y su meta-modelo (`D-PROM-01`), y qué política, bandas, acciones y calibrador se aplican (`D-POL-01`/`D-CAL-01`). C-040 sigue en `BLOQUEADO_DECISION_PRODUCTO`. Esta verificación no toma esa decisión, no modifica la ruta productiva y no declara integración, disposición para piloto ni operación general.

