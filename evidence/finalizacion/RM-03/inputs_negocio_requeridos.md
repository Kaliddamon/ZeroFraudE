# RM-03 — Datos externos necesarios para costes de negocio

**Estado:** `BLOQUEADO_INPUT_EXTERNO` [C-039]. Búsqueda única en el repositorio realizada el 29-11-2026. Se encontraron montos y etiquetas del dataset sintético y supuestos de laboratorio, no registros de operación o contabilidad verificables.

## Hallazgo y límite

El repositorio contiene montos del generador sintético y valores declarados FP=$5/FN=$150, además de escenarios de sensibilidad ilustrativos. No hay minutos reales de revisión, coste horario, transacciones legítimas realmente bloqueadas, pérdida neta de fraude con chargeback, recuperaciones reconciliadas, acciones aplicadas por banda ni capacidad operativa observada. El monto de una fila sintética no equivale a una pérdida financiera. No se recalculó ranking ni se llamaron costes reales a los importes sintéticos. [C-039]

## Entrega mínima requerida

Entregar extractos en CSV o Parquet con diccionario de datos y un resumen firmado por el responsable. Fechas en ISO-8601 con zona horaria; moneda ISO-4217; importes netos en unidades monetarias, indicando la escala. Usar IDs seudónimos consistentes; excluir datos personales directos.

| ID | Datos/campos mínimos | Definición, denominador y cobertura | Periodo y sistema de origen | Responsable |
|---|---|---|---|---|
| F-01 | `alert_id`, `review_started_at`, `review_completed_at`, `review_outcome`, `reviewer_team`, `hourly_fully_loaded_cost`, `currency` | Minutos = diferencia entre inicio y cierre; informar alertas elegibles, completadas, canceladas y sin revisión por separado. Coste horario con componentes incluidos. Cobertura de todas las bandas y equipos. | Ventana consecutiva representativa acordada por Operaciones; sistema de cola/workforce y Finanzas. | Operaciones aporta eventos; Finanzas certifica coste horario. |
| F-02/F-03 | `transaction_id_pseudo`, `alert_id`, `score`, `band`, `action_recommended`, `action_executed`, `action_at`, `action_result`, `policy_version`, `currency` | Acción real por banda y denominador de transacciones por banda; distinguir recomendación, ejecución, revisión, fricción, bloqueo y reversión. Para operación legítima: abandono/conversión y coste incremental con regla aprobada. | Mismo periodo que F-01; servicio de decisión, pagos y producto. | Producto y Riesgo validan política; Operaciones confirma ejecución; Finanzas mide impacto. |
| F-04 | `transaction_id_pseudo`, `fraud_case_id_pseudo`, `transaction_amount`, `chargeback_amount`, `fees`, `recovered_amount`, `net_loss_amount`, `currency`, `chargeback_status`, `matured_at` | Pérdida neta por fraude con regla contable explícita; denominador de casos elegibles, maduros, sin resolución y cubiertos. Separar monto de compra de pérdida neta. | Cohorte con ventana de maduración acordada; procesador/chargeback y libro contable. | Riesgo/Fraude aporta casos; Finanzas concilia pérdida y recuperaciones. |
| F-05 | `transaction_id_pseudo`, `legitimacy_outcome`, `action_executed`, `sale_completed`, `sale_abandoned`, `refund_or_reversal`, `incremental_margin_lost`, `currency` | Coste de operación legítima afectada, con método causal/contable aprobado; denominadores de operaciones legítimas expuestas, bloqueadas, abandonadas y observadas. No usar valor bruto como pérdida sin equivalencia validada. | Cohorte enlazada con pagos/CRM y misma versión de política; declarar retención y cobertura. | Producto/CRM aporta conversión; Finanzas certifica margen y regla. |
| F-06 | `team`, `period`, `staffed_hours`, `alerts_received`, `alerts_reviewed`, `backlog_start`, `backlog_end`, `sla_target`, `sla_met`, `currency` | Capacidad por equipo y periodo; denominadores de horas disponibles, alertas recibidas/revisadas y backlog; separar faltantes de cero. | Ventana y sistema de workforce/cola alineados con F-01. | Operaciones y Workforce Management. |

## Formato de entrega

1. `README.md` con propietario, sistema fuente, zona horaria, moneda, consultas/transformaciones, fechas de extracción, criterios de inclusión, cobertura y limitaciones.
2. Un archivo por dominio (`revision_alertas`, `acciones_banda`, `chargebacks_recuperaciones`, `impacto_legitimo`, `capacidad_revision`) con esquema de arriba y claves seudónimas para enlazar registros.
3. `manifest.json` con periodo, extracción, filas por archivo, cobertura y SHA-256; documentar registros no maduros, no revisados, desconocidos y no enlazables. Mantenerlos como “sin dato”, no convertirlos en cero.
4. Aprobación de Finanzas/Riesgo sobre la regla que transforma registros en coste FP/FN. Después, seleccionar en `val_select` y confirmar una vez en `val_confirm`, conservando el test sellado. [C-039]

**Siguiente responsable:** Operaciones entrega F-01/F-06; Finanzas valida costes horarios, F-04/F-05 y la regla neta; Riesgo aporta chargebacks y recuperaciones maduros; Producto/Riesgo determina acciones por banda; Data Engineering prepara extractos seudónimos y el manifiesto. No volver a buscar ni estimar hasta que se aporten fuentes nuevas. [C-039]
