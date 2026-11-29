# Validación predictiva de producción — `BLOQUEADO_INPUT_EXTERNO`

**ID:** `VAL-PROD-S08-2026-11-29`. **Fecha:** 29 de noviembre de 2026.
**Estado asignado:** `BLOQUEADO_INPUT_EXTERNO`. **No evaluado.**
**Pregunta respondida:** ¿existe un conjunto etiquetado independiente, representativo y temporalmente posterior, con etiquetas maduras y procedencia verificable, para una validación predictiva única del servicio productivo?

**Respuesta:** **No existe evidencia de ese conjunto en el workspace ni en las fichas de entrada únicas.** Por tanto no se ha leído ninguna etiqueta externa, no se ha abierto el test sellado, no se ha reutilizado `val_confirm` para ajustar y no se han recalibrado ni movido umbrales. No se emite `APROBADO` ni `FALLIDO`: no hay medición que sostenga cualquiera de los dos juicios.

---

## 1. Criterios exigidos y resultado de la comprobación

| Criterio del conjunto confirmatorio | Resultado | Evidencia |
|---|---|---|
| Independiente del ajuste, del laboratorio y del dataset sintético | **No satisfecho** | Todo lo disponible es `synthetic_transactions.csv` (`c031d4b8…`), `val_select`/`val_confirm` del mismo dataset o fixtures sin etiquetas. `estado_cierre.md` §C-045; `instrumentacion_y_baseline.md` §6. |
| Representativo de la población objetivo, incluida la no alertada | **No satisfecho** | Las decisiones de `AlertService.reviewAlert` cubren solo HIGH/CRITICAL; no hay muestra probabilística de población no alertada. `ficha_unica_insumo_operativo.md` §§2–3. |
| Temporalmente posterior al ajuste y al candidato congelado | **No satisfecho** | No hay extracto LIVE con periodo aprobado. `ficha_unica_insumo_operativo.md` §1: `[[FALTA: periodo UTC aprobado por Producto/Riesgo]]`. |
| Etiquetas maduras con definición aprobada | **No satisfecho** | No hay regla aprobada de maduración: fuente, plazo, fecha, cancelaciones y exclusiones en `[[FALTA: …]]`. `fraud_analyses` no tiene columna de etiqueta madura. `ficha_unica_insumo_operativo.md` §3; `instrumentacion_y_baseline.md` §§4–5. |
| Procedencia verificable, con fuente, hash, consulta y fecha de extracción | **No satisfecho** | `FICHA-C045-OPERATIVO-UNICO` está `SIN DATOS`; fuente primaria en `[[FALTA: …]]`. Búsqueda única previa: 29 archivos candidatos, todos laboratorio/integración/sintético/migración/configuración; endpoints locales no alcanzables. `instrumentacion_y_baseline.md` §6. |
| Periodo, denominador, cobertura de revisión, definición de fraude, retraso de maduración, exclusiones, prevalencia y hash | **No disponibles** | Todos los campos exigidos por la ficha única permanecen `[[FALTA: …]]`, `null` o `NO_CALCULABLE`. No se han rellenado con cifras de laboratorio ni con la propuesta de siete días. |

La única búsqueda de datos operativos reales ya estaba cerrada antes de esta tarea (`instrumentacion_y_baseline.md` §6). Esta revisión **no la reabre**: se limita a leer los cierres documentados y los resultados de paridad e integración. No hay cambio de fuentes que justifique una nueva pasada.

## 2. Contexto de paridad e integración

- `evidence/produccion/paridad/contrato_y_diferencias.md`: cierre `PENDIENTE`/`BLOQUEADO`; §4–§7 sin ejecutar; no hay `PARIDAD VERIFICADA`. No hay servicio productivo con el candidato exacto integrado ni manifiesto de serving.
- `evidence/produccion/integracion_bloqueo.md`: `INTEGRACIÓN NO INICIADA — BLOQUEADA POR CONDICIONES DE ENTRADA`. Faltan paridad verificada y decisión A/B registrada; Platt y la regla de laboratorio siguen fuera de `serving`.
- `evidence/finalizacion/RM-04/ficha_decision_C040.md`: `BLOQUEADO_DECISION_PRODUCTO`, cambio de política `NO AUTORIZADO`, responsable/firma/fecha/opción en `[[FALTA: …]]`.
- `evidence/produccion/RM-30/resultados.json`: sin corrida, `requests_sent=0`, métricas `null`. No hay tráfico operativo generado por esta ruta.

Esto refuerza el bloqueo: no solo falta el conjunto etiquetado externo; tampoco hay versión desplegada del candidato exacto a la que pueda atribuirse una validación productiva.

## 3. Estado congelado de modelo, calibrador, política y umbral

Se registran los hashes existentes **antes de cualquier lectura de etiquetas externas**, para que una futura confirmación evalúe exactamente esta versión. No implica aprobación operativa.

| Elemento | Valor congelado | SHA-256 / trazabilidad |
|---|---|---|
| Candidato | `s08@e18`, run `s08_meta_logistic_oof__63aa74ef74ed`, `config_hash` `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`, base `e18_conf_full_hygiene__96463c5d184b` | `evidence/finalizacion/manifiesto_candidato.md` `beb2cd7b1426126392370cecd44f2010b23359eabb398c311ec11f62193224a9` |
| Artefacto aislado | `s08_e18_lab/0.1.0`, `LAB_ONLY_NOT_PRODUCTION_POLICY`, `production_policy_active=false` | `fraud_detection_ml/artifacts/s08_e18_lab_0.1.0/manifest.json` `27512071a15fbd88344ee2481dcbaa15bc9ec20db7c7e66f0802bd88ffc9e4b8` |
| Calibrador | Platt `sigmoid(5.3678543658746705·score − 5.303467052034632)`, ajustado en `val_select`, confirmado una sola vez en `val_confirm`; fuera de `serving` | `evidence/finalizacion/RM-05/platt_s08_e18.joblib` `7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb`; `medicion_C041_platt_s08_e18.json` |
| Umbral de laboratorio | `0,06146311185902115`, seleccionado una vez en `val_select` (4.595/226) y congelado antes de leer `val_confirm` | `RM-04/umbral_congelado.json` `fd28a9385d4fbae0d48e94da568d91674b0d174ecf2c71e98daf19640826adf6` |
| Regla de laboratorio y bandas | coste supuesto FP=$5/FN=$150; bandas 0,05/0,25/0,50 con `anomaly_alert=0,70`; política de producción no coincide con la regla de laboratorio | `RM-04/decision_rule.json` `c3562adb91a281d1f72aeb3aa5d610ba6b6ad79f43e371f29f13be808f4c8124`; `fraud_detection_ml/configs/thresholds.json` `cf27a9bad7edce573c7ef186812fca52b3caff329ddf3ce00be9f2e076945af7` |
| Decisión de política | `BLOQUEADO_DECISION_PRODUCTO`; no se decide A ni B | `RM-04/ficha_decision_C040.md` `de762ff58305f6f3c6fb3ce0a38526f800ae2144e1604734eba7bbe2d96d49f7` |

No se han modificado ninguno de estos archivos. No se activó el calibrador, no se cambiaron bandas, umbrales ni acciones.

## 4. Paquete mínimo que debe aportar Data/Operaciones

Debe entregarse como **un único paquete versionado** con manifiesto, SHA-256 por archivo, periodo UTC con inicio y fin inclusivos, procedimiento de exportación, fecha de extracción y responsables. Se reutilizan las fichas existentes; **no se abre una solicitud paralela**.

1. **Población y procedencia** — sistema de origen (`data_provenance=LIVE`), extracción, consulta, fecha, zona horaria, reglas de cruce recepción↔análisis y clave seudónima `transaction_key_pseudo` sin PII. Base: `FICHA-C045-OPERATIVO-UNICO` §1.
2. **Cohorte etiquetada posterior e independiente** — periodo aprobado por Producto/Riesgo, posterior al congelado del candidato; transacciones LIVE elegibles, no solo alertas; muestreo probabilístico documentado o censo de la población no alertada; hash del extracto. Base: ibídem §§1–2.
3. **Definición y madurez de etiqueta** — fuente de verdad (chargeback/confirmación externa), definición aprobada de fraude, plazo y fecha de maduración, cancelaciones/revisiones, exclusiones, fracción no madura y manejo explícito de nulos (nunca imputados a cero). Base: ibídem §3; `RM-03-DATOS-01` F-04.
4. **Denominadores y cobertura** — recibidas, analizadas, no analizadas, candidatas a etiqueta madura, etiquetadas, no etiquetadas, cobertura de revisión, probabilidades de inclusión y conteos por banda/periodo/segmento relevante. Base: `FICHA-C045-OPERATIVO-UNICO` §2.
5. **Score y features por versión** — `risk_score` o score crudo con la escala exacta del modelo congelado, `model_version`, `policy_version`, `transaction_key_pseudo`, marca de tiempo, y los 19 features de entrada o agregados suficientes para comparar distribuciones OOF↔serving↔nuevo periodo. Ausencias documentadas, no rellenadas con cero. Base: ibídem §2; `estado_produccion.md` §2.
6. **Hash y reproducibilidad** — SHA-256 de cada archivo, número de filas, esquema, transformaciones, hash del código/artefacto que produjo los scores y registro de quién aprueba la entrega. Sin estos campos el paquete no se acepta.

Solo con ese paquete se podrían fijar criterios de aceptación **antes** de leer etiquetas y ejecutar **una sola** evaluación confirmatoria. Cualquier recalibración exigiría datos de ajuste separados y otra confirmación independiente; no se haría sobre este conjunto confirmatorio.

## 5. Métricas no calculadas

No se reportan PR-AUC, precisión, recall, FPR, matriz de confusión, Brier, ECE, cobertura, intervalos de incertidumbre ni métricas por periodo/segmento: **no hay conjunto confirmatorio ni etiquetas leídas**. Las cifras de `val_confirm` existentes pertenecen al dataset sintético y a la fase de laboratorio; trasladarlas aquí sería presentar esa partición como validación productiva. El dataset sintético tampoco se presenta como validación real.

No se han detectado shift grave, fuga, soporte insuficiente ni cambio de definición de etiquetas **en un conjunto confirmatorio**, porque ese conjunto no existe. Los diagnósticos ya documentados (`SHIFT_OOF_SERVING_GRAVE`, compressión de scores, techo de resolución de `val_confirm`) permanecen en sus planos originales y no se usan para declarar `FALLIDO`.

## 6. Decisión y registro

- **Estado:** `BLOQUEADO_INPUT_EXTERNO`.
- **Promoción:** detenida. No se declara `APROBADO`; no se declara `FALLIDO`.
- **Siguiente acción única:** entrega y aceptación del paquete mínimo de Data/Operaciones descrito en §4, con responsable real, fecha y hash. Hasta entonces no se reabre la búsqueda, no se simula tráfico etiquetado y no se vuelve a leer `val_confirm` para seleccionar.
- **Archivos de esta entrega:** `bloqueo_input_externo.md`, `criterios.json`, `hashes.json`. No se han modificado fuentes, código, artefactos, umbrales ni el informe.
