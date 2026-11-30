# Nota 31 — Estado operativo consolidado: laboratorio, integración, ensayo, piloto y operación general

> Fecha: 2026-11-30. Propósito: cerrar la consolidación técnica después de
> comprobar si existe evidencia nueva de piloto. No reabre la evaluación de los
> diez criterios ni sustituye autorizaciones externas. `fuentes/` es solo lectura.
> Regla: toda cifra lleva ID de trazabilidad; donde no hay evidencia se conserva
> `[[FALTA: …]]`.

## 1. Resultado de la comprobación

No se encontró evidencia de piloto ejecutado en la búsqueda acotada del
30-11-2026 sobre `evidence/` y `zerofraude-informes/`: no hay periodo, volumen,
bitácora ni resultados operativos atribuibles a un piloto. El estado consolidado
es `PILOTO NO EJECUTADO / OPERACIÓN GENERAL AÚN NO DEMOSTRADA`. No es un fracaso
técnico ni una declaración de disponibilidad; la consolidación técnica se cierra
sin condicionarla a que llegue la autorización externa. % [EO-04] [EO-06]

| Etapa | Estado | Evidencia y cifras | Límite de la afirmación |
|---|---|---|---|
| Laboratorio | MEDIDO | 51.058 transacciones, 2.808 fraudulentas, semilla 42 y coste supuesto FP=USD~5/FN=USD~150. % [PR-37] [C-061] [EO-01] | Etiqueta determinista; no generalizable a tráfico real. % [FE-001] |
| Integración | `INTEGRADO EN SERVICIO (NO PILOTO)` | Paridad 240/240 fixtures sin etiquetas, `current` por defecto, candidato explícito `s08@e18` y hashes vigentes. % [EO-02] | Sin tráfico real ni aprobación operativa `D-PROM-01`. |
| Ensayo | `ENSAYO LOCAL APROBADO` (v2) | 13/13 escenarios, 52/52 comprobaciones de instalación limpia, kill switch bajo carga verificado (32,3 s), 0 incidencias de arnés, hashes invariantes. % [EO-03] | Loopback, H2 de archivo y funciones sintéticas; sin SLO aprobado ni efectos externos. |
| Piloto | NO EJECUTADO; paquete sombra preparado | Paquete `SHADOW-PKG-S08-2026-11-30` en `evidence/produccion/cierre_modelo_s08/shadow/`: alcance, periodo, hashes, capacidad, métricas, recolección de etiquetas, detención, confirmación de no efecto y datos permitidos. Autorización pendiente. % [EO-04] | No se ejecuta tráfico real sin autorización explícita; no hay bitácora de piloto. |
| Operación general | NO DEMOSTRADA | Puertas abiertas `D-SLO-01`, `D-ENV-01`, `D-POL-01`, `D-PROM-01`, `D-REL-01`, `D-DAT-01`, `D-BASE-01`, `RM-31` y `RM-32`. % [EO-05] | No se declara disponibilidad operativa. |

## 2. Comprobación específica del piloto

| Verificación | Resultado |
|---|---|
| Periodo y volumen real | `[[FALTA: periodo, volumen, entorno y origen de tráfico autorizados]]`. `D-ENV-01` sigue abierto y `SLO-PILOTO-S08-2026-11-29` es `PROPUESTO`. % [EO-04] [EO-05] |
| Cobertura de decisiones y etiquetas maduras | `[[FALTA: cobertura de decisiones, regla de maduración y etiquetas maduras representativas]]`. C-045 y RM-31 permanecen `BLOQUEADO_INPUT_EXTERNO`. % [C-045] [EO-04] |
| Latencia, errores, drift y distribución por banda | Solo hay diagnóstico local sin SLO aprobado (`MET-BENCH-S08-LOCAL-2026-11-30`) y hallazgos `HAL-01`–`HAL-03`. `[[FALTA: latencia, errores, timeouts, drift y bandas sobre tráfico real]]`. % [EO-03] [EO-04] |
| Carga de revisión y consecuencias | Las 286 alertas de `val_confirm` son laboratorio con coste supuesto, no operación. `[[FALTA: minutos por revisión, acciones por banda, bloqueos legítimos y consecuencias]]`. % [C-040] [C-061] [EO-01] [EO-04] |
| Incidentes, pausas y reversiones | Hay incidencias del arnés `INC-01`–`INC-09` y reversión verificada en copias temporales (12/12); no hay bitácora de piloto. `[[FALTA: incidentes, pausas y reversiones en operación]]`. % [EO-03] [EO-04] |
| Costes reales | FP=USD~5/FN=USD~150 son supuestos no validados. `[[FALTA: costes reales de revisión, bloqueo y pérdida]]`. % [C-039] [C-061] [EO-04] |
| Diferencias frente a criterios congelados | `CINI-01`…`CINI-09` quedaron `CONGELADO; NO APROBADO`; la corrida local es diagnóstica, no de aceptación. `[[FALTA: corrida de aceptación con criterios vigentes y SLO aprobado]]`. % [EO-03] [EO-05] |

Los diagnósticos ya cerrados no se reabren: C-038…C-045, `HAL-01`…`HAL-03` e
`INC-01`…`INC-09` conservan su alcance y no se reutilizan como evidencia de
piloto. % [C-038] [C-045] [EO-03] [EO-04]

## 3. Puertas concretas para operación general

1. **Evidencia sostenida**: `[[FALTA: periodo, volumen y versión desplegados con tráfico real]]`; declarar `D-ENV-01`. % [EO-05]
2. **Capacidad y SLO**: `[[FALTA: SLO aprobado y corrida de aceptación con criterios vigentes]]`; resolver `D-SLO-01` y la semántica de respuesta síncrona antes de medir. % [EO-05]
3. **Datos representativos**: `[[FALTA: conjunto etiquetado externo, posterior y con etiquetas maduras]]`; cerrar `D-BASE-01` y RM-31 sin usar sintético ni `val_confirm` como sustituto. % [C-045] [EO-05]
4. **Acciones y costes aprobados**: `[[FALTA: decisión A/B de C-040, costes reales y acciones por banda]]`; resolver `D-POL-01`, `D-PROM-01` y `D-DAT-01`. % [C-039] [C-040] [C-061] [EO-05]
5. **Monitoreo operativo**: `[[FALTA: secretos, red, retención, agregación multi-instancia y dueños]]`; RM-32 sigue `NO LISTO` y `D-REL-01` no está aprobada. % [EO-05]
6. **Responsables asignados**: `[[FALTA: responsables nominales de Producto, Riesgo, Operaciones, Datos, Seguridad y Legal]]`. % [EO-05]

Esta lista no sustituye a los dueños ni concede permisos: solo identifica las
puertas que faltan para pasar de preparación técnica a operación general. % [EO-06]

## 4. Trazabilidad

| ID | Fuente | Sustento |
|---|---|---|
| EO-01 | `notas/22_registro_afirmaciones.md`, `notas/04.md`, `evidence/finalizacion/estado_cierre.md` | Métricas de laboratorio sobre dataset sintético y coste supuesto. |
| EO-02 | `evidence/produccion/plan_estado.md`, `evidence/produccion/paridad/`, `evidence/produccion/reproducibilidad/manifiesto_servicio_s08_e18.json` | Integración en servicio, paridad 240/240 y hashes vigentes; sin piloto. |
| EO-03 | `evidence/produccion/ensayo_local_20261130/informe_ensayo_local.md`, `evidence/produccion/controles/resultados_controles.json`, `evidence/produccion/perfiles_reversion/procedimiento_activacion_reversion.md` | Ensayo local aprobado, controles y reversión en copias; sin tráfico real. |
| EO-04 | `evidence/produccion/estado_produccion.md` §§5.2 y 7, `evidence/produccion/RM-30/resultados.json`, `evidence/produccion/verificacion_unica_fuentes_operativas.md`, `evidence/produccion/slo_piloto.md` | Ausencia de periodo, volumen, etiquetas, bitácora y SLO aprobado; piloto no ejecutado. |
| EO-05 | `evidence/produccion/plan_estado.md` §6, `evidence/produccion/RM-32/metodo.md`, `evidence/produccion/RM-31/bloqueo_input_externo.md`, `evidence/finalizacion/RM-04/decision_producto_pendiente.md` | Puertas abiertas para operación general. |
| EO-06 | Esta nota | Decisión de consolidar el estado sin inventar autorización, responsables ni permisos. |
