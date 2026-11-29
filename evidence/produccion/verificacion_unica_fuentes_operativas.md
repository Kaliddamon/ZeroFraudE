# Verificación única de fuentes operativas autorizadas — C-039 / C-045

**Fecha:** 29 de noviembre de 2026.
**ID de registro:** `VERIF-OPER-UNICA-20261129`.
**Estado:** `SIN FUENTES OPERATIVAS NUEVAS`. C-039 y C-045 permanecen `BLOQUEADO_INPUT_EXTERNO`.
**Regla cumplida:** una sola pasada de búsqueda. No se repite la búsqueda, no se calcula ningún ranking provisional, no se define función de coste y no se inventa estimación alguna.

---

## 1. Insumos leídos antes de la búsqueda

| Insumo | SHA-256 | Uso |
|---|---|---|
| `evidence/produccion/estado_produccion.md` | `b11e2d49daa9e624510092327565fe5ad2f51e1565de235a0779266e58b8430d` | Estado de puertas, `D-POL-01`, `D-DAT-01`, `D-BASE-01`. |
| `evidence/finalizacion/RM-03/inputs_negocio_requeridos.md` | `9de8754090be56ee7920a2274e7773f77c64f98f4c671887309054f0e9bcb665` | Solicitud única `RM-03-DATOS-01`, F-01…F-06, AC-01…AC-11. |
| `evidence/finalizacion/RM-04/decision_producto_pendiente.md` | `296e555576137c73e90f1d88356ebaaf2f7b026920e5025c8bdcf50b289a77b2` | Ficha A/B de política; sigue `BLOQUEADO_DECISION_PRODUCTO`. |
| `evidence/finalizacion/RM-22-25/ficha_unica_insumo_operativo.md` | `26b22c7261abbe6f6f4ca925de05a94b32748827a2dd8c1b4bf7e0c8f3ad936a` | Solicitud única `FICHA-C045-OPERATIVO-UNICO`. |
| `zerofraude-informes/informe/secciones/politica.tex` | `a3c0d3b0cceb9b0f8358f31aff51ec66e2fe75c2e473d0dc4c27f4f9f3205fcb` | Texto publicado; no editado en esta tarea. |

**Política citada y no modificada:** ADR-002 / `thresholds.json` v3.1.1 opera sobre `risk_score` crudo con `medium=0,05`, `high=0,25`, `critical=0,50`; `AlertService` alerta solo HIGH/CRITICAL, sin bloqueo automático [ADR-002] [C-040]. La ficha C-040 conserva su respuesta A/B pendiente. **No se cambió ningún umbral, banda, acción ni contrato.** Si en el futuro se requiere seleccionar un umbral nuevo, la selección debe hacerse una sola vez en un conjunto de selección y confirmarse una sola vez en un conjunto de confirmación temporal independiente; `val_confirm` no se usa para seleccionar y el test sellado permanece sin leer [C-040] [RM-03-DATOS-01 §3].

---

## 2. Búsqueda única ejecutada

**Ámbito:** workspace local, incluidas las fuentes autorizadas de `zerofraude-informes/fuentes/` (solo lectura) y `evidence/`. No se consultaron fuentes externas no autorizadas.

- **Patrones de nombre:** `revision_alertas`, `acciones_banda`, `chargebacks_recuperaciones`, `impacto_legitimo`, `capacidad_revision`, `datos_negocio`, `chargeback`, `recuperac`, `review_started`, `review_completed`, `hourly`, `backlog`, `staffed`, `sla_met`, `net_loss`, `incremental_margin`.
- **Patrones de contenido:** `hourly_fully_loaded_cost`, `review_started_at`, `review_completed_at`, `review_outcome`, `reviewer_team`, `action_executed`, `action_result`, `chargeback_amount`, `recovered_amount`, `net_loss_amount`, `incremental_margin_lost`, `sale_abandoned`, `staffed_hours`, `backlog_start`, `backlog_end`, `sla_met`, `alerts_reviewed`, `fraud_case_id_pseudo`, `transaction_id_pseudo`, `matured_at`, `net_loss`, `recovered`, `denominator`, `cobertura`, `etiqueta madura`, `bloqueo legítimo`, `capacidad de cola`, `tiempo de atención`, `moneda`, `periodo`.
- **Exclusiones declaradas:** `.git`, `node_modules`, `target`, `dist`, `build`, `__pycache__`, `.venv`. Extensiones revisadas: `.md`, `.txt`, `.csv`, `.json`, `.jsonl`, `.yaml`, `.yml`, `.py`, `.java`, `.ts`, `.tsx`, `.sql`, `.tex`, `.log`, `.xml`, `.parquet`, `.xlsx`.

**Resultados de la única pasada:**

| Métrico | Valor |
|---|---|
| Archivos elegibles recorridos | 9.300 |
| Coincidencias por nombre de extracto operativo | **0** |
| Archivos con extensión de datos (`.csv`/`.parquet`/`.json`/`.jsonl`/`.xlsx`) | 974 |
| Archivos con coincidencia de contenido | 189 (documentación, código, laboratorio y dependencias) |
| `evidence/finalizacion/RM-03/datos_negocio/` | **No existe** |

**Limitación de la pasada, declarada sin repetirla:** la expresión de exclusión no cubrió `fraud_detection_ml\venv`, por lo que parte de los 9.300 archivos y de las 189 coincidencias son bibliotecas de terceros (`numpy`, `scipy`, `sklearn`, `pandas`, etc.). Esas coincidencias son ruido de librería (`denominator`, `recovered`, `periodogram`) y **no** son fuentes operativas autorizadas. No se relanza la búsqueda para corregirlo; el resultado sustantivo —cero extractos operativos— no cambia.

---

## 3. Fuentes candidatas detectadas: ninguna aceptada

Para cada fuente se registran procedencia, dueño, periodo, transformación y limitación. Ninguna entra en la función de coste ni en la línea base.

|Fuente detectada|Procedencia|Dueño|Periodo|Transformación|Limitación / decisión|
|---|---|---|---|---|---|
|`evidence/finalizacion/RM-03/inputs_negocio_requeridos.md`|Solicitud interna `RM-03-DATOS-01`|Operaciones, Finanzas, Riesgo, Producto, Data Engineering|Emisión 29-11-2026; sin periodo operativo|Ninguna: define esquema y AC|Es la plantilla de entrega, no contiene registros. No es fuente de datos. [C-039]|
|`evidence/finalizacion/RM-22-25/ficha_unica_insumo_operativo.md`|Solicitud interna `FICHA-C045-OPERATIVO-UNICO`|Data Engineering/Operaciones con Producto/Riesgo y Finanzas|Emisión 29-11-2026; `[[FALTA: periodo UTC aprobado]]`|Ninguna: define denominadores y madurez|Plantilla vacía. No es línea base. [C-045]|
|`docs/decisiones/adr-002-umbrales-operativos.md`, `zerofraude-informes/informe/secciones/politica.tex`|Decisión ADR-002 v3.1.1 y texto del artículo|Arquitectura / autor del informe|Versión 3.1.1; sin periodo operativo|Umbrales sobre score crudo|Documento de política; los `$5/$150` que cita son supuestos. No aporta minutos, coste horario ni pérdidas. [ADR-002] [C-039] [C-040]|
|`evidence/finalizacion/RM-04/decision_producto_pendiente.md`, `decision_rule.json`, `umbral_congelado.json`|Ficha y artefactos de laboratorio C-040|Producto/Riesgo con Finanzas (destinatarios)|`val_select`/`val_confirm`; sin periodo operativo|Score Platt congelado y matriz de confusión|Decisión A/B pendiente; costes `USD~2.975/$4.935` calculados con supuestos. No es coste de negocio. [C-039] [C-040]|
|`fraud-detection-backend/.../OperationalObservabilityService.java`, `OperationalObservabilityResponse.java`|Código del agregado LIVE|Ingeniería|Ventana de consulta por defecto `[now-24 h, now]`, no periodo aprobado|Agregados sin PII sobre tráfico persistido|Etiqueta madura y cobertura de features `NO_CALCULABLE`; tasas sin denominador se devuelven nulas. Es código, no extracto. [C-045]|
|`evidence/e2e_v3_0_0_cierre/*.json`, `evidence/release_unico/*.json`|Traza E2E del release `3.0.0`|Ingeniería|Corridas de cierre locales|Registros sintéticos de prueba|No son operación real; excluidos como sustituto de línea base y de datos de coste. [C-039] [C-045]|
|`fraud_detection_ml/experiments/lab_runs/cost_reassessment_e18s08/analysis.json`, `experiments/cost_configs/cost_scenarios_e18s08_v1.yaml`|Escenarios ilustrativos de laboratorio|ML|Sin periodo operativo|Coste a partir de `amount` del dataset|AC-11 los invalida: el dataset no declara moneda ni unidad de cuenta. No se usan. [C-039]|
|`fraud_detection_ml/data/raw/synthetic_transactions.csv`, `metadata.json`|Generador sintético canónico|ML|Semilla 42; particiones sintéticas|Filas generadas con campo `amount`|El importe bruto no es pérdida sin regla aprobada; sin moneda declarada. [C-039]|
|`zerofraude-informes/notas/18_referencias_operativas_drift_prevalencia_fp_cold_start.md`|Nota de huecos de medición|Autor del informe|29-11-2026|Ninguna|Concluye que no existe línea base operativa con etiquetas maduras y cobertura conocida. No es fuente de datos. [C-045]|
|`docs/backend/api-y-contratos.md`, `src/validation/schemas.py` (`currency`)|Contrato de API/esquema|Ingeniería|Sin periodo|`currency` con valor por defecto `"USD"` en el esquema|Default de serialización, no moneda operativa certificada. `[[FALTA: moneda operativa ISO-4217 aprobada]]`. [C-039]|
|`fraud-detection-frontend/.../AlertCenter.tsx`, DTOs de revisión del backend|Interfaz y contratos de revisión|Ingeniería|Sin periodo|Campos de revisión en el tipo/controlador|Declaran la posibilidad de revisar, no eventos `review_started_at`/`review_completed_at` reales. [C-039]|
|Bibliotecas bajo `fraud_detection_ml\venv\...`|Dependencias de terceros|No aplica|No aplica|No aplica|Ruido de la pasada (`denominator`, `recovered`, `periodogram`). Excluidas por definición.|

---

## 4. Cierre parcial de partes respaldadas por datos

**Ninguna parte dependiente de datos operativos se cierra.** En concreto:

- **Función de coste:** `[[FALTA: regla de FP/FN aprobada por escrito por Finanzas y Riesgo, AC-10]]`. No se define. `FP=$5` / `FN=$150` siguen siendo **supuestos experimentales** y no se usan como coste real.
- **Carga de alertas y capacidad de revisión bajo la política aprobada:** `[[FALTA: volumen por banda, cobertura de análisis, etiquetas maduras, minutos por revisión, coste horario y capacidad de cola]]`. No se estima. Las 286 alertas / TP-FP-FN-TN 141-145-15-2763 de `val_confirm` son una **medición de laboratorio** con umbral calibrado no desplegado [C-040], no una carga operativa.
- **Pérdidas netas y recuperaciones:** `[[FALTA: chargeback_amount, fees, recovered_amount, net_loss_amount con regla contable conciliada y periodo de maduración]]`. El importe bruto de la transacción no se convierte en pérdida.
- **Bloqueos legítimos:** `[[FALTA: incrementos de margen con método causal/contable aprobado]]`. La política servida no tiene bloqueo automático [C-040]; no se afirma consecuencia económica alguna.
- **Moneda, periodo, denominadores, cobertura y reglas contables:** `[[FALTA: todos ellos en fuente operativa autorizada]]`. El `USD` del JSON es la codificación del proyecto, no moneda de negocio validada [C-039].
- **Resultados medidos / supuestos / sensibilidad:** medidos = solo las mediciones de laboratorio ya cerradas y citadas arriba; supuestos = `$5/$150` y escenarios ilustrativos, explícitamente excluidos; sensibilidad = no se produce ninguna nueva. La calidad técnica de esas mediciones **no sustituye** la aprobación de negocio [C-039] [C-040].

### Estado que se conserva

| Ítem | Estado | Responsable de desbloqueo |
|---|---|---|
| C-039 — costes de negocio | `BLOQUEADO_INPUT_EXTERNO` | Finanzas y Riesgo (AC-10), con Operaciones, Producto y Data Engineering |
| C-045 — línea base operativa | `BLOQUEADO_INPUT_EXTERNO` | Data Engineering/Operaciones con Producto/Riesgo y Finanzas |
| D-POL-01 — decisión A/B de política | `BLOQUEADO_DECISION_PRODUCTO` | Producto y Riesgo; Finanzas si se evalúa A |
| ADR-002 v3.1.1 | Vigente, sin cambios | No aplica en esta tarea |

---

## 5. Solicitud única (campos y formato)

No se abre una tercera solicitud. La solicitud única es la ya publicada `RM-03-DATOS-01` (`evidence/finalizacion/RM-03/inputs_negocio_requeridos.md`), con la ficha `FICHA-C045-OPERATIVO-UNICO` (`evidence/finalizacion/RM-22-25/ficha_unica_insumo_operativo.md`) como su parte de línea base. Un único paquete, en `evidence/finalizacion/RM-03/datos_negocio/`, con cinco archivos de detalle más `README.md` y `manifest.json`. Todo se entrega **a nivel de registro**; los agregados solo como resumen firmado, nunca en sustitución de las filas.

### 5.1 Campos obligatorios (nombres exactos)

| ID | Archivo | Campos obligatorios | Definición / denominador / cobertura | Responsable |
|---|---|---|---|---|
| F-01 | `revision_alertas` | `alert_id`, `review_started_at`, `review_completed_at`, `review_outcome`, `reviewer_team`, `hourly_fully_loaded_cost`, `currency` | Minutos = `review_completed_at − review_started_at`. Separar elegibles, completadas, canceladas y sin revisión. Coste horario con componentes. Cubrir todas las bandas y equipos. | Operaciones (eventos); Finanzas (coste horario) |
| F-02 / F-03 | `acciones_banda` | `transaction_id_pseudo`, `alert_id`, `score`, `band`, `action_recommended`, `action_executed`, `action_at`, `action_result`, `policy_version`, `currency` | Acción ejecutada por banda; denominador de transacciones por banda. Distinguir recomendación, ejecución, revisión, fricción, bloqueo y reversión. | Producto y Riesgo; Operaciones; Finanzas |
| F-04 | `chargebacks_recuperaciones` | `transaction_id_pseudo`, `fraud_case_id_pseudo`, `transaction_amount`, `chargeback_amount`, `fees`, `recovered_amount`, `net_loss_amount`, `currency`, `chargeback_status`, `matured_at` | Regla contable explícita de pérdida neta. Denominador de casos elegibles, maduros, sin resolución y cubiertos. Separar monto de compra de pérdida neta. | Riesgo/Fraude; Finanzas |
| F-05 | `impacto_legitimo` | `transaction_id_pseudo`, `legitimacy_outcome`, `action_executed`, `sale_completed`, `sale_abandoned`, `refund_or_reversal`, `incremental_margin_lost`, `currency` | Método causal/contable aprobado. Denominadores de expuestas, bloqueadas, abandonadas y observadas. El valor bruto no es pérdida sin equivalencia validada. | Producto/CRM; Finanzas |
| F-06 | `capacidad_revision` | `team`, `period`, `staffed_hours`, `alerts_received`, `alerts_reviewed`, `backlog_start`, `backlog_end`, `sla_target`, `sla_met`, `currency` | Capacidad por equipo y periodo; horas asignadas frente a disponibles; backlog inicial y final; SLA con definición. «Sin dato» nunca `0`. | Operaciones y Workforce Management |
| C-045 (A) | `trafico_live` (CSV/JSON por dominio) | `transaction_key_pseudo`, `data_provenance`, `received_at`, `analyzed_at`, `risk_score`, `model_version`, `band`, `is_cold_start`, `features_coverage`, `label_status`, `matured_at` | Numerador/denominador y cobertura para recepción, análisis, cold start, prevalencia, FP, FPR poblacional, drift de score/entradas y calibración. Unidad `filas` o `alertas`; fracción desconocida explícita. | Data Engineering/Operaciones; Producto/Riesgo; Finanzas |

### 5.2 Formato y reglas de entrega

1. CSV (UTF-8, cabecera en primera fila, una fila por entidad) o Parquet. Nombres de columna exactos, sin renombrados.
2. Fechas ISO-8601 con zona horaria, p. ej. `2026-11-01T00:00:00+01:00`. El periodo se declara con inicio y fin inclusivos en `README.md` y `manifest.json`; en C-045 la zona aprobada es UTC.
3. Moneda ISO-4217 en mayúsculas (`EUR`, `USD`). Importes netos en unidades monetarias, separador decimal `.` y escala declarada; céntimos o miles se transforman antes de la entrega y la transformación se documenta.
4. Identificadores seudónimos: cadenas estables de 8–64 caracteres `[A-Za-z0-9_-]`, sin PII directo y con el mismo significado en todos los archivos.
5. Valores ausentes, no maduros, desconocidos o no enlazables: `null` (CSV: celda vacía documentada como `null`). **No** `0`, `false` ni cadena vacía.
6. Booleanos (`sale_completed`, `sale_abandoned`, `refund_or_reversal`, `sla_met`): `true` / `false` / `null`.
7. `period`: `YYYY-MM-DD/YYYY-MM-DD` con la zona declarada en el manifiesto.
8. `README.md`: propietario, sistema fuente, zona horaria, moneda, consultas y transformaciones, fechas de extracción, criterios de inclusión, cobertura y limitaciones (AC-01).
9. `manifest.json`: periodo, filas por archivo, cobertura por banda/equipo y SHA-256 de cada archivo; permite reproducir la extracción (AC-02).
10. La regla de maduración de etiqueta y la regla `net_loss_amount` deben estar aprobadas y reconciliadas; hasta entonces los casos no maduros permanecen como «sin dato» (AC-05 y C-045 §3).

### 5.3 Criterios de aceptación

AC-01 a AC-11 del `RM-03-DATOS-01` en su totalidad, más los denominadores, cobertura y regla de maduración de `FICHA-C045-OPERATIVO-UNICO` §2–§3. En particular, AC-10 exige la aprobación escrita de Finanzas y Riesgo **antes** de cualquier selección de umbral, y AC-11 invalida el paquete si incluye montos sintéticos, `$5`/`$150` como valores validados o escenarios de `cost_reassessment_e18s08/analysis.json`.

---

## 6. Registro de ejecución de esta tarea

- Se ejecutó **una sola** pasada de búsqueda; sus resultados quedan en §2 y no se repetirán.
- No se modificaron `zerofraude-informes/fuentes/`, notas ni informe; no se cambió política, umbral, acción ni contrato.
- No se definió función de coste, no se estimó carga/capacidad, no se calculó ranking y no se abrió el test sellado.
- No se envió tráfico, no se reentrenó ni recalibró modelo ni calibrador.
- Los cambios preexistentes del árbol de trabajo se dejaron intactos; este archivo es el único creado para esta tarea.
- Siguiente acción única: entregar y aceptar el paquete único de §5. La respuesta A/B de `D-POL-01` sigue siendo una decisión separada.
