# Decisión del autor: candidato `s08@e18` para el piloto

**Fecha:** 29 de noviembre de 2026.
**Alcance:** decisión de alcance académico del autor del proyecto. No es aprobación de Producto, Riesgo ni Finanzas, y no autoriza el uso del sistema con transacciones reales.
**Estado:** `REGISTRADA; NO EJECUTADA EN ESTA TAREA`. La integración técnica queda como trabajo posterior con su propio manifiesto, verificación de hashes y nueva comprobación de paridad.

---

## 1. Registro de la decisión

| Campo | Valor |
|---|---|
| Opción | **A** — el candidato para el piloto será `s08@e18`; se autoriza integrar su contrato de 19 features, Isolation Forest y meta-modelo en `FraudDetectionService`. |
| Responsable | Autor del proyecto ZeroFraudE, en calidad de decisión académica/editorial. Nombre personal: `[[FALTA: nombre del autor]]`. |
| Fecha | 29-11-2026. |
| Naturaleza | Decisión de selección de candidato y de alcance de integración. No constituye la respuesta A o B de la ficha C-040. |
| Ejecución | No se integró nada en esta tarea. No se modificaron modelo, código de serving, umbrales, calibrador ni acciones. |

La opción A de este registro **no es** la opción A de `evidence/finalizacion/RM-04/decision_producto_pendiente.md`. Aquella propone integrar Platt y alertar en MEDIUM; esta solo fija el candidato y autoriza la integración de su contrato de inferencia. La ficha C-040 permanece `BLOQUEADO_DECISION_PRODUCTO` y su campo `Opción` sigue sin completarse; no se rellena por inferencia ni se edita aquí.

## 2. Artefactos alcanzados por la decisión

La autorización se refiere al conjunto congelado verificado en el manifiesto `s08_e18_lab/0.1.0`, SHA-256 `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` (`status=LAB_ONLY_NOT_PRODUCTION_POLICY`, `production_policy_active=false`). Cualquier integración posterior debe conservar identidad y hashes, y declarar la versión resultante.

| Elemento | Identidad / SHA-256 |
|---|---|
| Candidato | `s08@e18`, run `s08_meta_logistic_oof__63aa74ef74ed`, `config_hash` `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` |
| Base | `e18_conf_full_hygiene__96463c5d184b`, `config_hash` `96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c` |
| Dataset y semilla | `synthetic_transactions.csv` `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2`; seed `42` |
| Contrato base | 19 features en el orden del manifiesto, con `is_cold_start` como última columna; `feature_config.json` `f885e03e5e24d0c2fe04b0590c770c11ac118b48292aabe6b2b98f87db6c1ac7` |
| Entradas del meta | `logit(fraud_probability)`, `anomaly_score`, `behavioral_deviation`, `is_cold_start` (4, en ese orden) |
| Modelo base | `fraud_model.joblib` `a0de9bb0643cf6f2009226d10dc7949c78a43d54541257d0fa89d92155afbd47` |
| Isolation Forest | `anomaly_model.joblib` `7a8e147e1cb12b5cc6069857d16390c46142b85aa498d46d223a0d4823c7a56c` |
| Meta-modelo | `meta_model.joblib` `cc4ddf44fdfaf88492b2d018e4aab6cc86ff56227a8af5f29282451bb9565915`; `meta_model.json` `9ef23cd4cd9c47d676783d267a0cd4e372fa624840cc33dd23d4f17e06550563` |
| Transformadores y estado | `imputer.joblib` `505e8bb84152fa331aa3ede2f0f011b70ffaf648adb94cb14aba77c8dd3c9a4e`; `encoder.joblib` `773cfa42b5f5589c746f0de3b98d5bf881668401ad05b9a88d23f11659a7d294`; `behavior_profiles.pkl` `1ab558e35f9a71472204759241d2c82961558cc2cc93c322ed9a6cb3135c0c14`; `train_velocity_history.csv` `4959a213ceb5bf23d10601e3dd8ca3c760a67c5a06546b251683161bb359fb7e` |
| Referencia de implementación | `fraud_detection_ml/src/inference/lab_s08_runtime.py` `8cc5cd4eac95e8d4249d8fbc6a6551da26e6558138ad892e295e96ad116ac69c` |
| Política y calibrador | `policy.json` `68680c92f26d3ab2db08cc65f1ee6e4175fffb55dd48e3708c9e012381ead120` con `production_policy_active=false`; `platt_s08_e18.joblib` `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb`, presente con `enabled=false`. Ninguno se activa por esta decisión. |
| Evidencia de la brecha | `paridad/contrato_y_diferencias.md` `ffaad1ef4ef5519403edf253197417466ac181cbe290a99de3e3df7a9f822853`; `paridad/diff_estructurado.csv` `269650eca70bca52c4df4d32be99a1a5c24c9373e3298f2c997d6428c2c0ede7`; `paridad/resultados_paridad.json` `8037bcf5cbc5d4c6d45dedc584b9367e1c09cb07bb0909d9a565f62517c55ea5`. El cierre de paridad sigue siendo `BLOQUEADO`. |

## 3. Limitaciones y decisiones que no se toman

- Autorización académica: no hay aprobación de Producto/Riesgo ni de Finanzas. El estado global de `estado_produccion.md` sigue siendo `SIN DECISIÓN OPERATIVA`; no se declara piloto listo ni operación general.
- No se autoriza tráfico ni transacciones reales. No se ha ejecutado piloto, benchmark ni carga; no se han reutilizado mediciones de otros planos como evidencia del servicio integrado.
- No se modifica umbral, banda, acción ni calibrador. Platt permanece con `enabled=false`; C-041 sigue sin promoción a runtime y C-040 sin respuesta A/B.
- No se cambia el modelo: no se reentrena, no se recalibra y no se ajusta ningún peso. No se abre el test sellado ni se relee `val_confirm` para seleccionar.
- La paridad entre la ruta productiva y la aislada continúa `BLOQUEADO` (`paridad/contrato_y_diferencias.md` §§4–7). La decisión no la convierte en `PARIDAD VERIFICADA`: hace falta implementar la integración en una tarea separada y verificarla con los mismos criterios congelados.
- Siguen pendientes `D-SLO-01` (SLO `PROPUESTO`), `D-ENV-01`, `D-REL-01` (reversión y separación estado/versión), `D-PERF-01` (perfiles con `velocity_*`), `D-DAT-01` y `D-BASE-01`. La puerta `INTEGRACIÓN TÉCNICA` no se da por cerrada.
- El responsable nominal de la decisión del autor no consta en la evidencia y se deja como `[[FALTA: nombre del autor]]`; no se inventa una identidad ni una firma.

## 4. Verificación de que esta tarea no modifica el sistema

Hashes comprobados antes y después de redactar este registro; idénticos en ambos momentos:

| Archivo | SHA-256 antes = después |
|---|---|
| `fraud_detection_ml/src/inference/service.py` | `a7cd7f60318ae1c009b0a80e8ed98d9a83a1502986c57fb0cae466fbf2411305` |
| `fraud_detection_ml/src/inference/app.py` | `6ade9e97dcf6eb3349f51b3320ee53f228c8d4917e2e9b5e5854fabddea784be` |
| `fraud_detection_ml/configs/thresholds.json` | `cf27a9bad7edce573c7ef186812fca52b3caff329ddf3ce00be9f2e076945af7` |
| `fraud_detection_ml/configs/risk_fusion.yaml` | `b4890383f747718b6f7144c2d2a39eccd17e9b3a7702d2365f9c9e7a1b9460a9` |
| `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/platt_s08_e18.joblib` | `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb` |

Únicos cambios de esta tarea: creación de este archivo y actualización de la fila `D-PROM-01` de `evidence/produccion/estado_produccion.md`, con su nota de registro. No se repitió la comparación de paridad ni se regeneró el diff.
