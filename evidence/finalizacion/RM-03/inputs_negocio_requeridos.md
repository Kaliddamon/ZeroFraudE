# RM-03 — Solicitud única de datos externos para costes de negocio

**Estado:** `BLOQUEADO_INPUT_EXTERNO` [C-039].
**ID de la solicitud:** `RM-03-DATOS-01` (solicitud única; no se abre otra nota paralela).
**Fecha:** 29 de noviembre de 2026.

## 0. Búsqueda única realizada después del cierre anterior

Se ejecutó **una sola pasada** sobre el workspace (1.491 archivos elegibles; se excluyeron `.git`, dependencias y directorios de build). Se buscaron por nombre los extractos `revision_alertas`, `acciones_banda`, `chargebacks_recuperaciones`, `impacto_legitimo` y `capacidad_revision`, y por contenido los campos `hourly_fully_loaded_cost`, `review_started_at`, `review_completed_at`, `review_outcome`, `reviewer_team`, `action_executed`, `action_result`, `chargeback_amount`, `recovered_amount`, `net_loss_amount`, `incremental_margin_lost`, `sale_abandoned`, `staffed_hours`, `backlog_start`, `backlog_end`, `sla_met`, `alerts_reviewed` y sus equivalentes conceptuales en español.

Resultado de esa única pasada [C-039]:

- Coincidencias por nombre: 4 archivos, todos de código o documentación (`docs/decisiones/adr-002-umbrales-operativos.md`, dos DTO de revisión del backend y `fraud-detection-frontend/e2e/alert-review.spec.ts`). Ninguno es un extracto de operación.
- Coincidencias de contenido: 25 archivos de texto, todos en fuentes, notas, código de sensibilidad/pruebas, texto extraído del artículo o la propia plantilla. Ningún CSV/Parquet/JSON con registros operativos.
- No apareció ningún archivo `cost_reassessment_e18s08/analysis.json` en el workspace. En todo caso, sus escenarios son ilustrativos y **no** se usan como datos de negocio.
- No se encontraron: periodo y moneda operativos, coste horario, minutos de revisión por alerta, decisiones maduras con denominador/cobertura, operaciones legítimas bloqueadas con consecuencia económica, pérdidas netas por fraude con recuperaciones reconciliadas, acciones ejecutadas por banda ni capacidad/restricciones de la cola de revisión.

**Esta búsqueda no se repetirá.** No se calculará ningún ranking «provisional» ni se rellenarán los campos faltantes con montos sintéticos o parámetros ilustrativos. [C-039]

## 1. Hallazgo y límite

El repositorio solo contiene montos del generador sintético y valores declarados `FP=$5` / `FN=$150`, además de escenarios de sensibilidad ilustrativos [C-039]. No hay minutos reales de revisión, coste horario, transacciones legítimas realmente bloqueadas, pérdida neta de fraude con chargeback, recuperaciones reconciliadas, acciones aplicadas por banda ni capacidad operativa observada [C-039].

Regla aplicable a toda entrega y a cualquier cálculo posterior [C-039]:

- El monto de una fila sintética **no** equivale a una pérdida financiera; no se le llamará «coste real».
- `$5` y `$150` son supuestos no validados; no se presentarán como valores empresariales validados.
- Los escenarios de `cost_reassessment_e18s08/analysis.json` son ilustrativos; no se usarán como datos de negocio.
- Sin origen, extracción, definición, cobertura, moneda, periodo y transformaciones documentadas, el dato se registra como `[[FALTA: descripción]]` y no entra en ninguna función de coste.

## 2. Solicitud única `RM-03-DATOS-01` — esquema exacto y responsables

Entregar **un único paquete** en `evidence/finalizacion/RM-03/datos_negocio/` con cinco archivos de detalle (`revision_alertas`, `acciones_banda`, `chargebacks_recuperaciones`, `impacto_legitimo`, `capacidad_revision`), más `README.md` y `manifest.json`. Todo dato se reporta a nivel de registro; los agregados se entregan solo como resumen firmado, nunca en sustitución de las filas.

| ID | Archivo | Campos obligatorios (nombres exactos) | Definición, denominador y cobertura | Periodo y sistema de origen | Área responsable |
|---|---|---|---|---|---|
| F-01 | `revision_alertas` | `alert_id`, `review_started_at`, `review_completed_at`, `review_outcome`, `reviewer_team`, `hourly_fully_loaded_cost`, `currency` | Minutos = `review_completed_at − review_started_at`. Informar por separado alertas elegibles, completadas, canceladas y sin revisión. Coste horario con componentes incluidos. Cobertura de todas las bandas y equipos. | Ventana consecutiva representativa acordada con Operaciones; sistema de cola/workforce y Finanzas. | **Operaciones** aporta los eventos; **Finanzas** certifica el coste horario. |
| F-02 / F-03 | `acciones_banda` | `transaction_id_pseudo`, `alert_id`, `score`, `band`, `action_recommended`, `action_executed`, `action_at`, `action_result`, `policy_version`, `currency` | Acción realmente ejecutada por banda y denominador de transacciones por banda. Distinguir recomendación, ejecución, revisión, fricción, bloqueo y reversión. Para operación legítima, declarar abandono/conversión y coste incremental con regla aprobada. | Mismo periodo que F-01; servicio de decisión, pagos y producto. | **Producto** y **Riesgo** validan la política; **Operaciones** confirma la ejecución; **Finanzas** mide el impacto. |
| F-04 | `chargebacks_recuperaciones` | `transaction_id_pseudo`, `fraud_case_id_pseudo`, `transaction_amount`, `chargeback_amount`, `fees`, `recovered_amount`, `net_loss_amount`, `currency`, `chargeback_status`, `matured_at` | Pérdida neta por fraude con regla contable explícita. Denominador de casos elegibles, maduros, sin resolución y cubiertos. Separar monto de compra de pérdida neta. | Cohorte con ventana de maduración acordada; procesador/chargeback y libro contable. | **Riesgo/Fraude** aporta los casos maduros; **Finanzas** concilia pérdida y recuperaciones. |
| F-05 | `impacto_legitimo` | `transaction_id_pseudo`, `legitimacy_outcome`, `action_executed`, `sale_completed`, `sale_abandoned`, `refund_or_reversal`, `incremental_margin_lost`, `currency` | Coste de operación legítima afectada con método causal/contable aprobado. Denominadores de operaciones legítimas expuestas, bloqueadas, abandonadas y observadas. No usar el valor bruto como pérdida sin equivalencia validada. | Cohorte enlazada con pagos/CRM y misma versión de política; declarar retención y cobertura. | **Producto/CRM** aporta conversión; **Finanzas** certifica el margen y la regla. |
| F-06 | `capacidad_revision` | `team`, `period`, `staffed_hours`, `alerts_received`, `alerts_reviewed`, `backlog_start`, `backlog_end`, `sla_target`, `sla_met`, `currency` | Capacidad por equipo y periodo. Denominadores de horas disponibles, alertas recibidas/revisadas y backlog. Separar explícitamente «sin dato» de cero. | Ventana y sistema de workforce/cola alineados con F-01. | **Operaciones** y Workforce Management. |

### 2.1 Formatos obligatorios

1. Archivos en CSV (UTF-8, cabecera en la primera fila, una fila por entidad) o Parquet. Los nombres de columna son los de la tabla anterior, sin renombrados.
2. Fechas y marcas de tiempo en ISO-8601 con zona horaria, p. ej. `2026-11-01T00:00:00+01:00`. El periodo se declara con inicio y fin inclusivos en `README.md` y `manifest.json`.
3. Moneda en ISO-4217 en mayúsculas (`EUR`, `USD`). Importes netos en unidades monetarias, con separador decimal `.` y escala declarada; los importes en céntimos o miles se transforman antes de la entrega y la transformación se documenta.
4. Identificadores seudónimos (`transaction_id_pseudo`, `alert_id`, `fraud_case_id_pseudo`): cadenas estables de 8 a 64 caracteres `[A-Za-z0-9_-]`, sin PII directo y con el mismo significado en los cinco archivos.
5. Valores ausentes, no maduros, desconocidos o no enlazables: `null` (CSV: celda vacía documentada como `null`). **No** se codifican como `0`, `false` ni cadena vacía.
6. Booleanos (`sale_completed`, `sale_abandoned`, `refund_or_reversal`, `sla_met`): `true` / `false` / `null`.
7. `period` usa el formato `YYYY-MM-DD/YYYY-MM-DD` con la zona declarada en el manifiesto.

### 2.2 Criterios de aceptación del extracto

El paquete se acepta solo si cumple todos los criterios siguientes [C-039]:

- **AC-01** — `README.md` identifica propietario, sistema fuente, zona horaria, moneda, consultas y transformaciones, fechas de extracción, criterios de inclusión, cobertura y limitaciones. Sin estos campos, el extracto no se acepta.
- **AC-02** — `manifest.json` declara periodo, filas por archivo, cobertura por banda/equipo y SHA-256 de cada archivo; permite reproducir la extracción.
- **AC-03** — F-01 incluye `hourly_fully_loaded_cost` con desglose de componentes (salario, cargas, herramientas y supervisión) y firma de Finanzas; los minutos se calculan desde los dos timestamps, no desde una estimación.
- **AC-04** — F-01/F-06 informan denominadores de elegibles, completadas, canceladas, sin revisión, recibidas y revisadas. Se documenta qué bandas y equipos están cubiertos y cuáles no.
- **AC-05** — F-04 declara la regla de maduración y `matured_at`; los casos no maduros permanecen como «sin dato» y no se imputan a cero. La regla `net_loss_amount` se reconcilia contra el libro contable con `chargeback_amount`, `fees` y `recovered_amount`.
- **AC-06** — F-02/F-03 separan `action_recommended` de `action_executed`, con `action_at`, `action_result` y `policy_version`; la cobertura de ejecución se reporta por banda.
- **AC-07** — F-05 declara el método causal/contable aprobado para `incremental_margin_lost` y los denominadores de expuestas, bloqueadas, abandonadas y observadas. El importe bruto de la venta no se acepta como pérdida sin equivalencia validada.
- **AC-08** — F-06 distingue horas asignadas de horas disponibles y backlog inicial de final; `sla_target` y `sla_met` se reportan con su definición, sin convertir ausencias en ceros.
- **AC-09** — Las claves seudónimas enlazan F-01…F-06 sin exponer PII; los registros no enlazables se listan en el manifiesto como «sin dato».
- **AC-10** — Finanzas y Riesgo aprueban por escrito la regla que transforma los registros en costes de FP/FN **antes** de cualquier selección de umbral. La aprobación queda en `RM-03/` con fecha y responsables.
- **AC-11** — No se incluyen montos del dataset sintético, `$5`/`$150` como valores validados ni escenarios de `cost_reassessment_e18s08/analysis.json`. Su presencia invalida el extracto.

### 2.3 Reparto de responsables por área

| Área | Debe aportar | Debe firmar |
|---|---|---|
| **Operaciones** | Eventos de revisión F-01 (inicio, fin, desenlace, equipo) y capacidad F-06 (horas, alertas, backlog, SLA). | Cobertura de cola y equipos; denominadores reales. |
| **Finanzas** | `hourly_fully_loaded_cost` desglosado; regla neta de F-04; `incremental_margin_lost` de F-05. | Coste horario, conciliación de pérdidas/recuperaciones y aprobación de la función de coste (AC-10). |
| **Riesgo** | Casos de fraude maduros de F-04 con estado y fecha de maduración; validación de F-02/F-03. | Regla de maduración y política de bandas. |
| **Producto** | Acciones ejecutadas por banda F-02/F-03; conversión, abandono y reembolso en F-05. | Semántica de bandas y método de impacto legítimo. |
| **Data Engineering** | Extracciones seudónimas, `README.md`, `manifest.json` y hashes SHA-256 en el mismo paquete. | Reproducibilidad del extracto y coherencia de claves. |

## 3. Procedimiento posterior a la aceptación (no ejecutado)

Solo después de aceptar `RM-03-DATOS-01` en su totalidad [C-039]:

1. Registrar para cada dato: origen, extracción, definición, cobertura, moneda, periodo y transformaciones.
2. Acordar con Finanzas/Riesgo una única función de coste trazable construida exclusivamente con los campos observados; documentarla en `RM-03/` antes de usarla.
3. Seleccionar el umbral una sola vez en `val_select` y ejecutar una única confirmación en `val_confirm`.
4. Usar el candidato y las predicciones congelados del manifiesto (`s08_meta_logistic_oof__63aa74ef74ed`, configuración `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`, `predictions_val.csv` SHA-256 `295883458ae40183d9b388a00fc579bd74a92f6eed36c78a388dfeec70b175bb`) [manifiesto_candidato.md].
5. Mantener el `test` sellado (`evaluated: false`, 7.659 filas) sin leerlo ni usarlo para ajustar.
6. Publicar ranking, sensibilidad y límites únicamente dentro del periodo, la moneda, las bandas y las acciones observadas. No extrapolar a otros periodos ni a acciones no ejecutadas.

## 4. Siguiente acción única

Esperar el paquete `RM-03-DATOS-01` completo y aceptado según los criterios AC-01…AC-11. Hasta entonces no se repite la búsqueda, no se calcula ningún ranking provisional y no se editan las notas 22/99 ni el artículo [C-039].
