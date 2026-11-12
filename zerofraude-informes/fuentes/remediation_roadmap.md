# Plan de remediación priorizado de ZeroFraudE

**Tipo de documento:** plan de remediación derivado de la auditoría de
viabilidad productiva.

**Documento de origen:** `docs/ml/production_readiness_audit.md` (medidas
E-01…E-25 y checklist F.1…F.6).

**Auditorías de referencia:** `docs/ml/independent_architecture_audit.md`,
`docs/ml/feature_engineering_and_leakage_audit.md`,
`docs/ml/statistical_validation_audit.md`,
`docs/ml/model_architecture_critical_comparison.md`,
`docs/ml/cost_and_risk_policy_audit.md`.

**Fecha:** 2026-11-12.

> **Naturaleza de este documento.** Un plan, no una implementación. Ninguna de
> las tarjetas se ha ejecutado: no se modificó código, no se movió ningún
> artefacto, no se desplegó nada y no se cambió ninguna regla de negocio. El
> repositorio queda exactamente como estaba, salvo este fichero.

> **Regla de honestidad del dimensionamiento.** Los tamaños de las tarjetas se
> expresan como **superficie de cambio medida** (número de ficheros, de
> funciones y de contratos afectados), nunca como horas o puntos de historia.
> No existe en el repositorio ninguna base de velocidad de entrega que
> permitiera traducir superficie a esfuerzo sin inventar la traducción. Cuando
> una tarjeta necesita un dato que no está medido —por ejemplo el pico real
> de tráfico—, eso se declara como hueco explícito y se convierte en tarea de
> la tarjeta, no en una estimación.

---

## 0. Método

### 0.1 Qué cubre y qué no cubre

| Cubre | No cubre |
|---|---|
| Las 25 medidas E de la auditoría #6, agrupadas en tarjetas con dependencias y criterios de aceptación | Decisiones de negocio que no pueden derivarse de la evidencia disponible (se aislamiento como RM-01, RM-02, RM-04, RM-05) |
| Los 41 problemas comprobados (PR-01…PR-42) y los 16 riesgos de arquitectura (AR-01…AR-16) | La corrección de los 14 problemas potenciales (PV-01…PV-14): son hipótesis, y se priorizan con una tarjeta específica solo donde la hipótesis puede cerrarse |
| Los 46 ítems del checklist F, con la tarjeta que lo cierra | Cambios de modelo: ninguna evidencia auditada exige reentrenar |
| Los defectos que la sustentación académica dejó como NO DEFENDIBLE | El diseño del sistema: las tarjetas cambian la implementación, no la arquitectura de features ni la hipótesis de fraude |

### 0.2 Criterios de priorización

El orden de las tarjetas no es una intuición. Cada tarjeta se ordena por los
cuatro criterios siguientes, en este orden de peso, y cada criterio tiene una
razón documentada:

1. **Severidad de la consecuencia en producción.** Se prioriza lo que puede
   hacer que el sistema **falle hacia menos detección** o **hacia una decisión
   distinta de la que el laboratorio optimizó**, por encima de lo que solo
   degrada el rendimiento o la comodidad. Fundamento: la auditoría #6 B.1.6 y
   B.1.4 (degradación silenciosa que multiplica el score por 540) y B.4.
2. **Inmutabilidad del defecto ya verificado.** Un defecto medido y
   reproducible genera un criterio de aceptación verificable (por ejemplo,
   «0 lecturas corruptas» frente a las 231 medidas). Un defecto hipotético
   exige primero una medición, y por tanto empieza por una tarjeta de
   investigación, no por una de corrección. Fundamento: PR-09 (231 de 240
   lecturas corruptas) frente a PV-01…PV-14, todos NO VERIFICABLES.
3. **Capacidad de bloquear trabajo posterior.** Una decisión o un contrato que
   otros cambios deben respetar va antes: rehacerlo cuesta más que
   hacerlo bien la primera vez. Fundamento: RM-01 (semántica del historial)
   condiciona RM-16 (registro de eventos) y RM-18 (formato del estado).
4. **Reversibilidad.** Un cambio de contrato de servicio o de esquema de
   estado se retrasa respecto a un cambio interno, salvo que sea bloqueante.
   Fundamento: RM-13 (contrato de features) invalida el release 3.0.0.

### 0.3 Bandas de superficie

| Banda | Definición operativa | Consecuencia de planificación |
|---|---|---|
| **S** | 1–2 ficheros, una función, sin contrato nuevo | Encaja en una iteración; se puede revisar como un cambio único |
| **M** | 3–8 ficheros, o un contrato/serialización nuevo | Encaja en una iteración con pruebas asociadas |
| **L** | Subsistema nuevo (registro de eventos, almacén compartido, pipeline de métricas) o cambio de contrato de servicio | Requiere diseño previo (spike) y varias iteraciones |

### 0.4 Instrumentos de medición usados

| Script | Objeto | Salida |
|---|---|---|
| `rm1_radio_impacto.py` | Radio de impacto de los 8 frentes: llamadas, ficheros, contratos, dependencias de backend/frontend, infraestructura de scheduler y de estadísticas ya existente | `rm1_results.json` |
| `rm2_evidencia_versionable.py` | Tamaño del subconjunto versionable de la evidencia del laboratorio frente al excluido | `rm2_results.json` |

Ambos son de **solo lectura** sobre el repositorio y se ejecutaron desde
`%TEMP%\opencode\`.

### 0.5 Hallazgos de medición que condicionan el plan

Cinco resultados de la medición cambian el dimensionamiento respecto a lo que
se habría supuesto leyendo la auditoría:

| Hallazgo de medición | Consecuencia para el plan |
|---|---|
| `save_profiles()` tiene **3 llamadas, todas en `service.py`**; `pickle.dump` aparece **una vez** en todo `src/` | LaBlindaje del estado (RM-07, RM-08) es un cambio de **superficie S-M**, no una refactorización |
| `pd.to_datetime` aparece 45 veces en 18 ficheros, pero **solo 2 dentro de bucles** (`deviation.py`, `service.py`) | La eliminación del 62 % de la latencia (RM-18) es un cambio de **superficie S**, no un proyecto de refactor |
| El backend **ya tiene** `@EnableScheduling` y un `AnalysisReaper` con `@Scheduled(fixedDelay = 30_000)` | El bucle de etiquetas y drift (RM-23, RM-24) se engancha a infraestructura existente |
| El backend **ya tiene** `StatisticsController /api/v1/statistics/dashboard` con `DashboardStatisticsResponse` (incluye `fraudConfirmed`, `alertRate`, `riskDistribution`) y `AlertDecision.FALSE_POSITIVE` | El volumen de FP y el cold start (RM-25) no necesitan new surface: necesitan agregación |
| `model_contract_version` **ya existe** en 9 ficheros y 15 ocurrencias (de `train.py:338` a la columna `V14` y la respuesta REST), pero su valor es la cadena literal `"1"` y **no se valida contra nada** | El contrato de features (RM-13) tiene el fontanero instalado y la tubería sin conectar: es un cierre, no una construcción |

---

## 1. Mapa de prioridad

### 1.1 Resumen de las 25 tarjetas

| Id | Tarjeta | Medida E | Hallazgos que la motivan | Superficie | Depende de | Gate |
|---|---|---|---|---|---|---|
| RM-01 | Semántica del historial de velocity | E-04 | PR-13, PR-42 | S | — | 0 |
| RM-02 | Fuente y cobertura de la etiqueta | E-17 | AR-11, PR-31, PR-32 | S | — | 0 |
| RM-03 | Coste real de la decisión | E-24 | CR-01…CR-07 (auditoría #5) | M | RM-02 | 0 |
| RM-04 | Regla de decisión de producción | E-23 | PR-38 | S | RM-03 | 0 |
| RM-05 | Elección de candidato | E-25 | PR-39, PR-40, PR-41 | S | RM-04 | 0 |
| RM-06 | Fuente única de los pesos de cold start | — | Auditoría #4 (s06 obsoleta) | S | — | 0 |
| RM-07 | Estado fuera del release | E-01 | AR-01, PR-01…PR-03 | M | — | 1 |
| RM-08 | Escritura atómica y lock entre procesos | E-02 | AR-02, PR-09, PR-10 | S | RM-07 | 1 |
| RM-09 | Integración aislada del estado | E-08 | AR-16, PR-34 | M | RM-07 | 1 |
| RM-10 | Verificación de integridad en la carga | E-01 | AR-04, PR-05…PR-08 | M | RM-07 | 1 |
| RM-11 | Versionado de la evidencia del laboratorio | E-09 | PR-36 | S | — | 1 |
| RM-12 | Política de fallo del backend | E-19 | AR-09, PR-29 | M | RM-10 | 1 |
| RM-13 | Contrato de features único y validado | E-05 | PR-11, PR-12 | L | RM-05, RM-01 | 2 |
| RM-14 | `is_cold_start`: entrada real o criterio retirado | E-07 | PR-12 | M | RM-05, RM-13 | 2 |
| RM-15 | Paridad real de extremo a extremo | E-06 | PR-35 | M | RM-13 | 2 |
| RM-16 | Estado compartido entre réplicas | E-03 | AR-03, PR-20 | L | RM-01, RM-08 | 2 |
| RM-17 | Alineación del encoder train/inferencia | — | PV-04 | M | RM-13 | 2 |
| RM-18 | Vectorización del historial | E-10 | AR-07, PR-24, PR-25 | S | RM-01, RM-08 | 3 |
| RM-19 | Scoring del IF y lookup del encoder | E-11, E-12 | PR-26, PR-27 | M | — | 3 |
| RM-20 | Objetivo de latencia y prueba de carga | E-13 | F.4 (24, 25) | M | RM-18, RM-19 | 3 |
| RM-21 | Concurrencia del servicio y guardado fuera del hilo | E-14 | AR-08, PR-21, PR-28 | M | RM-08 | 3 |
| RM-22 | Telemetría de degradación y salud de señales | E-15, E-21 | AR-04, AR-10, PR-30 | M | RM-10 | 4 |
| RM-23 | Ciclo de etiquetas maduras | E-16 | AR-11, PR-31 | M | RM-02, RM-22 | 4 |
| RM-24 | Detección de drift | E-18 | AR-10, F.5 (29–32) | L | RM-23 | 4 |
| RM-25 | Volumen de FP y cold start en el panel | E-20, E-22 | PR-32, F.5 (34, 35) | M | RM-22, RM-23 | 4 |

### 1.2 Camino crítico

La cadena que realmente ordena el programa es esta, y es corta:

```
RM-01 (semántica del historial)
  └─> RM-16 (estado compartido / registro de eventos)  [L]
RM-02 (fuente de etiqueta) ─> RM-03 (costes) ─> RM-04 (regla de decisión) ─> RM-05 (candidato)
                                                                                  │
                                                                                  v
                                                                    RM-13 (contrato de features) [L]
                                                                                  │
                                            ┌─────────────────────────────────────┼──────────────┐
                                            v                                     v              v
                                  RM-14 (cold start)                    RM-15 (paridad)   RM-17 (encoder)
RM-07 (estado fuera del release) ─> RM-08 (escritura atómica) ─> RM-21 (concurrencia)
                                   └─> RM-09 (tests aislados)
                                   └─> RM-10 (integridad en carga) ─> RM-12 (política de fallo)
                                                                                  │
                                                                                  v
                                                                    RM-22 (telemetría) ─> RM-23 (etiquetas) ─> RM-24 (drift)
```

**Las dos cadenas largas son RM-13 y RM-16, ambas de superficie L y ambas
bloqueantes.** Todo lo demás son cadenas de tres o cuatro eslabones. La
implicación de planificación es directa: **RM-01, RM-02, RM-03, RM-04, RM-05,
RM-07, RM-08 y RM-11 son la ruta de menor coste hacia el gate 1**, y ninguno
depende de una decisión de producto.

### 1.3 Qué se puede paralelizar

| Grupo | Tarjetas paralelas | Condición |
|---|---|---|
| Sin dependencias | RM-01, RM-02, RM-06, RM-11 | Ninguna |
| Tras cerrar Ola 0 | RM-07, RM-13 (diseño), RM-19 | RM-07 es requisito de RM-08/RM-09/RM-10 |
| Tras RM-13 | RM-14, RM-15, RM-17 | Requieren el contrato estable |
| Tras RM-22 | RM-23 y RM-25 | RM-24 espera a RM-23 |

### 1.4 Huecos de medición explícitos

Cinco datos que el plan necesita y que **no están medidos**. No se estiman:
se declaran como tareas dentro de las tarjetas correspondientes.

| Hueco | Por qué importa | Dónde se resuelve |
|---|---|---|
| Pico real de transacciones por segundo | Sin él no hay cifra de capacidad exigible | RM-20 |
| Tiempo medio de revisión por alerta | Es el parámetro `cost_fp` real | RM-03 |
| Distribución de montos de fraude confirmado | Es el parámetro `cost_fn` real | RM-03, RM-02 |
| Cobertura actual de etiquetado (fracción de alertas revisadas) | Mide el sesgo de selección | RM-02 |
| Distribución de transactions por usuario en 24 h sobre tráfico real | Decide si el tope de 200 entradas es alcanzable (PV-07) | RM-16 |

---

## 2. Ola 0 — Decisiones previas (sin tocar código)

> Ninguna tarjeta de esta ola escribe código. Bloquean el resto porque el
> resultado de cada una cambia lo que el código debe hacer.

### RM-01 · Semántica del historial de velocity

| Campo | Contenido |
|---|---|
| **Medida** | E-04 |
| **Hallazgos** | PR-13 (6,79 % de las transacciones fuera del historial de serving), PR-42 (el filtro borra el 78,57 % de las ráfagas, que son el 96,43 % del fraude y el 21,15 % de la cola de riesgo alto) |
| **Por qué es lo primero** | La semántica del historial decide el diseño del registro de eventos (RM-16), el formato del estado (RM-07) y la definición de la feature en el contrato (RM-13). Tomarla después significa rehacer tres cosas |
| **Decisión a tomar** | Si la ventana de velocity cuenta **todas** las transacciones del usuario en la ventana, o **solo las retenidas por la política anti-envenenamiento**. La primera reproduce el batch; la segunda es lo que hoy hace el servicio |
| **Alternativa a descartar** | Un tercer hybrids: contar todas para las ventanas de **detección** (ráfaga) y usar el perfil agregado (sin ráfagas) solo para las features de **desviación** de monto. Es la opción que separa la señal que no debe contaminarse de la que sí debe observarse |
| **Criterio de aceptación** | Documento de semántica versionado, con: la definición de cada ventana, qué transacciones entran, qué se hace con las de riesgo alto, y **el ejemplo numérico verificado** de al menos 20 casos (con y sin ráfaga) sobre el dataset, mostrando la diferencia entre la semántica de batch y la de serving |
| **Métrica que se cierra** | PR-13, PR-42, ítem F.2-13 |
| **Superficie** | S (un documento y un script de verificación) |
| **Riesgo de la propia tarjeta** | Elegir «contar todas» cambia el significado de la protection anti-envenenamiento: obliga a que el perfil agregado y el registro de eventos sean cosas separadas. Es la razón por la que esta tarjeta precede a RM-16 |
| **Gate** | 0 |

### RM-02 · Fuente y cobertura de la etiqueta

| Campo | Contenido |
|---|---|
| **Medida** | E-17 |
| **Hallazgos** | AR-11 (no hay canal de etiquetas), PR-31 (`transactions` no tiene columna de etiqueta), PR-32 (las alertas solo se crean para HIGH/CRITICAL, luego el conjunto etiquetado está sesgado por la política de alerta), PV-14 |
| **Decisión a tomar** | (a) ¿La etiqueta es la decisión del analista, un chargeback, o ambas? (b) ¿Se añade revisión aleatoria de LOW/MEDIUM para corregir el sesgo de selección, y con qué tasa? (c) ¿Cuál es la ventana de madurez? |
| **Evidencia medida que la motiva** | `transactions` no tiene columna de etiqueta; las 14 migraciones del backend no crean ninguna. `AlertDecision` tiene `FRAUD_CONFIRMED`, `FALSE_POSITIVE`, `REQUIRES_FOLLOWUP`, y `AlertService` exige decisión en toda revisión. `fraud_analyses` ya persiste 14 campos por análisis, incluidos `isColdStart`, `modelContractVersion` y `explanationSource` |
| **Criterio de aceptación** | (1) Política de etiquetas escrita y versionada. (2) Medición de la cobertura actual: alertas creadas / alertas revisadas / decisiones por tipo, sobre el histórico disponible. (3) Decisión explícita sobre si se introduce muestreo aleatorio de LOW/MEDIUM, con la tasa elegida y su justification. (4) Ventana de madurez fijada en días |
| **Hueco que cierra** | El «hueco de cobertura» de RM-23 |
| **Superficie** | S (decisión + un informe de agregación sobre datos ya existentes) |
| **Dependencia crítica** | RM-03 depende de RM-02: sin etiquetas no hay montos de fraude confirmado |
| **Gate** | 0 |

### RM-03 · Coste real de la decisión

| Campo | Contenido |
|---|---|
| **Medida** | E-24 |
| **Hallazgos** | Auditoría #5 (CR-01…CR-07): los costes nacen en el commit `ecf2588` sin justificación; el claim «$150 = monto promedio» es falso (media real $233,26, +55,5 %); la semántica de FP es contradictoria (revisión vs bloqueo); el coste por monto varía 7,0×–10,9× |
| **Evidencia adicional** | Los costes están codificados como **valores por defecto en 13 ficheros** (`src/config.py`, `src/evaluation/metrics.py`, `src/experiment_lab/{config,fusion,metrics,reporting,runner}.py`, `train.py` y 5 ficheros de test: `tests/lab_utils.py`, `tests/integration/test_experiment_lab_runner.py` y `tests/unit/test_experiment_lab_{ablation_config,metrics,reporting}.py`). Cambiarlos no es editar un YAML: es cambiar el default de todo el código de métricas |
| **Decisión a tomar** | Sustituir los costes por defecto por valores **derivados de medición**, o declararlos explícitamente como parámetros **conjeturales** con su uso limitado a ordenación relativa |
| **Criterio de aceptación** | (1) `cost_fp` documentado con su unidad real (minutos de revisión → coste por revisión → coste por alerta) y su fuente. (2) `cost_fn` documentado con la distribución real de montos de fraude confirmado, no con un promedio declarado. (3) Si no hay datos suficientes: los defaults pasan a un único módulo de parámetros con un aviso explícito de que son conjeturales, y ningún informe los presenta como medidos |
| **Riesgo de la propia tarjeta** | Escalar el cambio a 15 ficheros puede contaminar el laboratorio; por eso conviene hacerlo **después** de RM-05 (candidato), para no invalidar dos veces las comparaciones |
| **Superficie** | M |
| **Depende de** | RM-02 |
| **Gate** | 0 |

### RM-04 · Regla de decisión de producción

| Campo | Contenido |
|---|---|
| **Medida** | E-23 |
| **Hallazgos** | PR-38 (el umbral coste-óptimo de e18, 0,141314, y el de s06 caen en la banda MEDIUM y **no generan ninguna alerta** con `critical = 0,50`); auditoría #5 (el backend solo alerta HIGH/CRITICAL; MEDIUM sin implementar; CRITICAL = HIGH; la decisión del analista no altera la transacción, luego el FN no se materializa) |
| **Decisión a tomar** | Una regla única: **o** bandas (0,05/0,25/0,50), **o** punto de operación coste-óptimo, **o** una tercera regla (por ejemplo, bloqueo por encima de un umbral de coste y revisión por encima de otro). La decisión debe declarar qué ocurre con MEDIUM y si el modelo puede bloquear |
| **Consecuencia medida que la motiva** | `thresholds.json` declara `version: 3.1.1` dentro del directorio `3.0.0`, y `metrics.json` declara `threshold_used: 0,1474` — un umbral que **no es** el operativo. Hay tres umbrales distintos circulando en el repositorio |
| **Criterio de aceptación** | (1) Un único documento con la regla vigente y su justificación. (2) Los tres umbrales en circulation reconciliados o marcados explícitamente como históricos. (3) Una tabla de cobertura operativa de la regla elegida (alertas/día y precisión sobre `val_confirm`) con IC. (4) El `find_optimal_threshold` de `train.py` (import muerto, línea 53) reactivado **o** eliminado, según la regla elegida |
| **Superficie** | S |
| **Depende de** | RM-03 |
| **Condición de reapertura** | Si el candidato elegido (RM-05) no es compatible con la regla decidida, RM-04 **se reabre** de forma explícita y registrada. No es una dependencia circular: el grafo va RM-03 → RM-04 → RM-05, y la reapertura es un evento posterior y documentado, no una arista previa |
| **Gate** | 0 |

### RM-05 · Elección de candidato

| Campo | Contenido |
|---|---|
| **Medida** | E-25 |
| **Hallazgos** | PR-39 y PR-40 (ni s06 ni s08 persisten artefacto serializable; el meta-modelo de s08 solo se reconstruye reejecutando 3 pliegues OOF), PR-41 (shift OOF↔serving de s08: KS D = 0,7846), auditoría #3 (6 de 6 IC pareados incluyen el cero; jackknife del Δcoste e18 vs s08 = [−$199; +$639]), auditoría #4 (s08 es el único compatible con umbral 0,50) |
| **Decisión a tomar** | Elegir el candidato con criterios **no económicos** — complejidad, trazabilidad de la explicación, acoplamiento con el OOF, compatibilidad con la regla de decisión de RM-04 — y dejar constancia escrita de que la preferencia **no** se apoya en el coste, porque el coste no separa |
| **Criterio de aceptación** | (1) Documento de decisión con la matriz de la auditoría #6 §D completada y el criterio que decide. (2) Declaración explícita de que la diferencia de coste no es estadísticamente separable, con la cita del IC. (3) Si se elige s08: requisito de persistir el meta-modelo y el IF del estudio, y plan de recálibración (Platt sobre `val_select`, vía identificada en la auditoría #4) |
| **Superficie** | S |
| **Depende de** | RM-04 |
| **Gate** | 0 |

### RM-06 · Fuente única de los pesos de cold start

| Campo | Contenido |
|---|---|
| **Medida** | — (medida transversal; cierra una observación de la auditoría #4) |
| **Hallazgo** | Dos juegos de pesos de cold start conviven: `configs/risk_fusion.yaml` declara `fraud_probability 0,85 / anomaly_score 0,15 / behavioral 0,00`, y el estudio s06 usa `0,70 / 0,30 / 0,00` (`w_anomaly_cold: 0.3` en `s06/run.json`). La auditoría #4 ya marcó la constante de s06 como obsoleta respecto a producción |
| **Decisión a tomar** | Cuál de los dos juegos es el vigente, de dónde sale el número, y qué se hace con el otro |
| **Criterio de aceptación** | (1) Un único juego de pesos en el repositorio, con la procedencia escrita (derivado de measurement o declarado como priori). (2) El otro juego, si se conserva, marcado como histórico y no usado por ningún código. (3) Análisis de sensibilidad: qué cambia en la decisión al pasar de un juego al otro sobre `val_confirm` |
| **Superficie** | S |
| **Gate** | 0 |

---

## 3. Ola 1 — Blindaje del estado y del release

> Esta ola es la que separa «laboratorio» de «sistema desplegable». Cierra el
> gate 1 y, con ello, **el bloque F.1 completo (10 de 10 ítems)** y el bloque
> F.6 de pruebas (7 de 7): es la ola que más ítems del checklist resuelve por
> unidad de superficie de cambio, porque la mayoría de sus tarjetas son de
> banda S o M y ninguna requiere una decisión de producto.

### RM-07 · Estado fuera del release

| Campo | Contenido |
|---|---|
| **Medida** | E-01 |
| **Hallazgos** | AR-01 (modelo y estado comparten directorio, versión y ciclo de vida), PR-01 (cualquier proceso que cargue el servicio reescribe el release al terminar), PR-02 (`save_profiles()` es el único mecanismo que muta; la predicción no), PR-03 (el estado es el 86,8 % del release: 3.403.042 de 3.920.905 bytes) |
| **Evidencia medida del alcance** | `save_profiles()` tiene **3 llamadas, todas en `src/inference/service.py`**; `profiles_path` aparece 6 veces en ese mismo fichero; `BehavioralProfiler.save/load` se usa en 4 ficheros (`profiler.py`, `experiment_lab/features.py`, `inference/service.py`, `tests/unit/test_behavioral.py`); `train.py` escribe el perfil al entrenar y referencia `artifacts_dir` 24 veces. En total, **6 ficheros** quedan implicadas |
| **Decisión de diseño** | Destino del estado: `var/state/<version>/` (ruta fuera de `artifacts/`, ignorada por Git). Debe decidirse también si el estado **se versiona como artefacto** (checkpoint por fecha) o **solo se opera** (se pierde al desplegar). La segunda opción es la coherente con un modelo inmutable, pero obliga a RM-16 para reconstruir |
| **Criterio de aceptación** | (1) `artifacts/<version>/` contiene **cero** ficheros de estado. (2) El digest del release es idéntico antes y después de una hora de tráfico simulado (medible con `production_artifacts_fingerprint`). (3) `git status --porcelain -- artifacts/` vacío tras ejecutar la suite de integración completa. (4) Un reinicio del servicio **no** degrada a 100 % de cold start si el estado persiste en su nueva ubicación |
| **Superficie** | M |
| **Depende de** | — |
| **Riesgo de la propia tarjeta** | Cambiar la ruta de persistencia invalida el release 3.0.0 publicado (que contiene el estado). Requiere una migración explícita del perfil actual al nuevo directorio, y decidir si el release 3.0.0 pasa a ser «modelo sin estado», lo que obliga a una versión nueva |
| **Gate** | 1 |

### RM-08 · Escritura atómica y lock entre procesos

| Campo | Contenido |
|---|---|
| **Medida** | E-02 |
| **Hallazgos** | AR-02 (mecanismo no atómico y sin sincronización), PR-09 (231 de 240 lecturas corruptas bajo 4 escritores concurrentes; `UnpicklingError`, `EOFError`, `UnicodeDecodeError`), PR-10 (un truncado destruye el original y degrada al 100 % de cold start) |
| **Evidencia medida del alcance** | `pickle.dump` aparece **una sola vez** en todo `src/` (`src/behavioral/profiler.py`); `pickle.load`, una vez, en el mismo fichero. Ya existe un precedente de escritura atómica en el repositorio: `os.replace` en `src/experiment_lab/registry.py`. No hay ningún lock entre procesos: las dos únicas apariciones de `threading.Lock` están en `src/inference/app.py` y son del `MetricsCollector` |
| **Criterio de aceptación** | (1) La escritura usa fichero temporal + `os.replace` + `fsync`, y el fichero original queda intacto ante una interrupción simulada en mitad del `dump`. (2) Con un **lock entre procesos** (o con el directorio de estado bajo control de acceso), el estrés medido de 4 escritores × 240 escrituras arroja **0 lecturas corruptas** (base medida: 231). (3) El fichero de estado lleva **número de versión** y un checksum, y la carga detecta la corrupción en lugar de degradar en silencio |
| **Superficie** | S |
| **Depende de** | RM-07 (necesita la ruta definitiva) |
| **Riesgo de la propia tarjeta** | El lock entre procesos tiene coste y puede convertirse en un punto de serialización; con RM-16 (estado compartido) el lock local deja de ser la respuesta correcta. Se documenta como solución de transición, no como destino |
| **Gate** | 1 |

### RM-09 · Integración aislada del estado

| Campo | Contenido |
|---|---|
| **Medida** | E-08 |
| **Hallazgos** | AR-16 (la suite muta el release que valida), PR-34 (las pruebas mutan el release y no son idempotentes: el digest tras la suite es `5317d108…`, distinto del estado del commit `af180ebe…`) |
| **Evidencia medida del alcance** | `tests/conftest.py` tiene **13 líneas** y solo manipula `sys.path`: no hay ninguna fixture de aislamiento. Hay **28 ficheros de test** (3.973 líneas, **217 funciones de test**) y **8 de ellos cargan artefactos**: `test_experiment_lab_fusion.py`, `test_experiment_lab_runner.py`, `test_manifest.py`, `test_normal_transaction.py`, `test_pipeline_inference_parity.py`, `test_train_serve_parity.py`, `test_experiment_lab_guards.py`, `test_experiment_lab_reporting.py` |
| **Criterio de aceptación** | (1) Una fixture de sesión que sirve los artefactos desde un directorio temporal (copia o overlay) y que redirija la ruta de persistencia del estado. (2) Digest del release **idéntico** antes y después de `pytest`. (3) **Idempotencia**: dos ejecuciones consecutivas de la suite dejan el mismo digest, y ese digest es el del commit. (4) Ningún test escribe en `artifacts/`; se verifica con `git status` y con un digest por separado |
| **Superficie** | M |
| **Depende de** | RM-07 |
| **Riesgo de la propia tarjeta** | Los 8 ficheros afectados asumen hoy que el release es el real; algunos asserts (por ejemplo `behavioral_deviation = 0,125` e `is_cold_start = False`) dependen del estado congelado. La fixture exige revisar esas aserciones: es una mejora, porque delata tests que comprobaban el estado en vez de la lógica |
| **Gate** | 1 |

### RM-10 · Verificación de integridad en la carga

| Campo | Contenido |
|---|---|
| **Medida** | E-01 (complemento), AR-04 |
| **Hallazgos** | PR-05 (sin encoder, el score pasa de 0,0003 a 0,1616 y la banda de LOW a MEDIUM: factor 540), PR-06 (sin Isolation Forest, `anomaly_score` = 0,0 sin aviso), PR-07 (sin perfiles, 100 % de cold start en silencio), PR-08 (solo la ausencia del modelo supervisado detiene el servicio) |
| **Evidencia medida** | Matriz de recuperación: con cada artefacto ausente por separado, el servicio **arranca en 5 de 6 casos**. `FraudDetectionService.load()` no comprueba ningún digest. `service.py` contiene 9 `except Exception` |
| **Decisión a tomar** | Política por artefacto: **fallar duro** (el servicio no arranca) o **arrancar degradado pero declarado** (el estado de degradación viaja en la respuesta y se contabiliza). La auditoría #6 recomienda la segunda para el detector de anomalías y la primera para el modelo supervisado |
| **Criterio de aceptación** | (1) La carga verifica el digest de los artefactos contra un manifiesto del release y rechaza un artefacto corrupto. (2) Cada degradación posible produce un **contador** y un **flag en la respuesta**, no solo un `print`. (3) El comportamiento por artefacto queda en un documento de política, y la matriz de recuperación deja de ser «todo arranca» |
| **Superficie** | M |
| **Depende de** | RM-07 |
| **Gate** | 1 |

### RM-11 · Versionado de la evidencia del laboratorio

| Campo | Contenido |
|---|---|
| **Medida** | E-09 |
| **Hallazgos** | PR-36 (0 ficheros de `experiments/` versionados; la excepción `!experiments/lab_configs/` no surte efecto porque `experiments/*` excluye el directorio completo) |
| **Evidencia medida del alcance** | `experiments/lab_runs` contiene **35 directorios de corrida** y **177,4 MB** en total. El subconjunto realmente versionable —`config.yaml`, `run.json`, `metrics.json`, `feature_config.json`, `operating_points.json`, `index_entry.json`, `confusion_matrix.json`— son **206 ficheros y 0,86 MB**; lo excluido (modelos, perfiles, predicciones, PNG) son 278 ficheros y 113,91 MB. `experiments/lab_configs/` tiene 2 ficheros (3,2 KB) |
| **Decisión de diseño** | Versionar la **evidencia** (configuración, hash de configuración, métricas, contrato de features, puntos de operación) y **no** los binarios ni las predicciones. La reproducibilidad deja de significar «reejecutable» y pasa a significar «verificable» |
| **Criterio de aceptación** | (1) `git ls-files fraud_detection_ml/experiments/` devuelve un número > 0. (2) Un clon nuevo del repositorio puede **verificar** (no reejecutar) el resultado de cada corrida: config + `config_hash` + métricas + digest de artefactos. (3) La regla de `.gitignore` queda corregida y documentada. (4) El peso añadido al repositorio está en el orden de 1 MB |
| **Superficie** | S |
| **Depende de** | — |
| **Riesgo de la propia tarjeta** | Versionar `run.json` incluye el `git_sha` y el entorno de cada corrida: es evidencia, pero también expone rutas absolutas del entorno original; hay que revisarlo antes de publicar |
| **Gate** | 1 |

### RM-12 · Política de fallo del backend

| Campo | Contenido |
|---|---|
| **Medida** | E-19 |
| **Hallazgos** | AR-09 (el backend falla en abierto), PR-29 (sin análisis, sin alerta, sin aviso al equipo antifraude; `TransactionService.java:180-190` marca `analysis_status = FAILED` y devuelve `PENDING_ANALYSIS` con `alertGenerated(false)`) |
| **Evidencia medida del alcance** | Timeouts: 2.000 ms de conexión, 5.000 ms de lectura, un reintento con 500 ms de espera (`MLInferenceAdapter`). El backend **ya tiene** infraestructura de reintento: `AnalysisReaper` (`@Scheduled(fixedDelay = 30_000)`, `MAX_RETRIES = 3`, lease de 60 s) recupera transacciones en PENDING/PROCESSING. El fallo que no se recupera es el de `MLServiceException` |
| **Decisión a tomar** | Qué ocurre con una transacción no analizada: (a) se acepta con una marca de «no analizada» y una alerta de indisponibilidad agregada, (b) se bloquea, (c) se encola para reintento con presupuesto. Y cómo se comunica al operador: **hoy no se comunica** |
| **Criterio de aceptación** | (1) Existe una política escrita y una ruta de escalado verificable. (2) El fallo del servicio ML produce una señal observable (contador y alerta de servicio, no de fraude) en `/api/v1/statistics/dashboard`. (3) La transacción no analizada conserva la marca y puede consultarse por tasa de no-analisis. (4) Un ejercicio de fallo (servicio ML caído) demuestra que el comportamiento es el documentado |
| **Superficie** | M |
| **Depende de** | RM-10 (necesita distinguir «degradado» de «fallido») |
| **Gate** | 1 |

---

## 4. Ola 2 — Contrato, paridad y semántica del historial

### RM-13 · Contrato de features único y validado

| Campo | Contenido |
|---|---|
| **Medida** | E-05 |
| **Hallazgos** | PR-11 (tres contratos divergentes: 25 en el release y en `MODEL_FEATURES`, 19 en e18, 21 en e13), PR-12 (`is_cold_start` no entra en el vector del modelo) |
| **Evidencia medida del alcance** | `MODEL_FEATURES` se cita **35 veces en 7 ficheros**: `train.py` (10), `src/features/feature_pipeline.py` (7), `tests/integration/test_pipeline_inference_parity.py` (7), `src/experiment_lab/config.py` (5), `src/inference/service.py` (3), `tests/unit/test_experiment_lab_config.py` (2) y `tests/integration/test_train_serve_parity.py` (1). `build_feature_vector_inference` tiene 6 llamadas en 4 ficheros. El concept de **contrato ya existe parcialmente**: `model_contract_version` aparece en **9 ficheros y 15 ocurrencias** (`train.py:338` lo fija a la cadena literal `"1"`; llega al backend por `MLPredictionResult`, se persiste en la columna `model_contract_version` de la migración `V14`, y sale en `FraudAnalysisResponse`) — pero **nadie lo valida** |
| **Decisión de diseño** | Un único `feature_contract.json` por release, que declare: la lista ordenada de features, su tipo, su origen (estado o no), su contrato de versión y su checksum. El servicio lo **lee al arrancar y valida** contra: `MODEL_FEATURES`, `feature_names` del modelo, las columnas que espera el Isolation Forest, y las features que el explicador nombra. `model_contract_version` pasa a ser el hash del contrato, con lo que el valor que ya viaja por el backend empieza a tener significado |
| **Criterio de aceptación** | (1) Una única fuente de verdad: eliminar la duplicación entre `MODEL_FEATURES`, `feature_config.json` y `configs/`. (2) La carga del servicio **falla** si el contrato no coincide con el modelo, con el IF o con el explicador. (3) `model_contract_version` transportado es el hash del contrato, y el backend lo persiste y lo muestra. (4) Un test que cambie el contrato y compruebe que el arranque falla. (5) Publicar un release nuevo (3.1.0) con el contrato incluido; el 3.0.0 queda como está, con su contrato declarado |
| **Superficie** | L |
| **Depende de** | RM-05 (qué feature set), RM-01 (qué features dependen del estado) |
| **Riesgo de la propia tarjeta** | Invalidar el release 3.0.0. Es la tarjeta con mayor coste de reversibilidad del programa y la razón por la que está en el gate 2, después de haber blindado el estado |
| **Gate** | 2 |

### RM-14 · `is_cold_start`: entrada real del modelo o criterio retirado

| Campo | Contenido |
|---|---|
| **Medida** | E-07 |
| **Hallazgos** | PR-12 (se calcula en serving, se usa en la fusión, y **nunca entra** en el vector que se pasa a `predict_proba`) |
| **Evidencia medida del alcance** | `is_cold_start` aparece en **39 ficheros y 120 ocurrencias** en Python, Java, TypeScript y SQL: ya viaja de extremo a extremo (backend: `FraudAnalysis.isColdStart`, `MLPredictionResult`, migración `V14`; frontend: `ExplainabilityPanel`, `TransactionDetailDrawer`, `ModelScoreBar`). **El fontanero está instalado**: el trabajo es decidir qué significa la variable, no transportarla |
| **Decisión a tomar** | Dos opciones excluyentes: (a) `is_cold_start` entra en el vector del modelo, lo que obliga a reentrenar el modelo sobre el feature set final (y a re-derivar umbrales y contrato); (b) `is_cold_start` deja de ser criterio de selección de modelo —e17/e18 no pueden seguir citándolo como pieza de la arquitectura— y la fusión de cold start se declara como regla de pesos, no como feature |
| **Criterio de aceptación** | (1) Una decisión escrita, con su justificación y su coste. (2) Si es (a): el vector del modelo incluye `is_cold_start`, el release se reentrena, el contrato (RM-13) lo declara y los umbrales se re-derivan. (3) Si es (b): los informes de estudio dejan de atribuir a `is_cold_start` un papel en la arquitectura, y la afirmación queda alineada con lo que el sistema hace |
| **Superficie** | M con reentreno / S si es documental |
| **Depende de** | RM-05, RM-13 |
| **Riesgo de la propia tarjeta** | Reentrenar invalida todos los números publicados de e18 y s08. Es la razón por la que RM-05 (candidato) precede a esta tarjeta |
| **Gate** | 2 |

### RM-15 · Paridad real de extremo a extremo

| Campo | Contenido |
|---|---|
| **Medida** | E-06 |
| **Hallazgos** | PR-35 (las pruebas comparan funciones sobre historiales sintéticos de 10 filas, no servicio contra entrenamiento; `TestDeterminism` compara dos instancias del mismo release, lo que trivialmente da el mismo resultado) |
| **Evidencia medida del alcance** | Las dos pruebas de paridad existentes son `tests/integration/test_train_serve_parity.py` y `tests/integration/test_pipeline_inference_parity.py`. La suite tiene 217 funciones de test en 28 ficheros; el trabajo es **añadir** un test, no reescribir la suite |
| **Criterio de aceptación** | (1) Un test que toma N transacciones del dataset (N declarado, con al menos cold start, ráfaga y usuario establecido), las procesa **por la ruta de entrenamiento** y **por el servicio**, y exige **igualdad del vector de features y del score**, con tolerancia declarada y justificada. (2) El test cubre explícitamente el caso «estado perdido»: el servicio sin estado produce un vector **diferente**, y el test documenta la diferencia esperada en lugar de ocultarla. (3) El test se ejecuta en CI y falla si el contrato (RM-13) y el servicio divergen |
| **Superficie** | M |
| **Depende de** | RM-13 |
| **Gate** | 2 |

### RM-16 · Estado compartido entre réplicas

| Campo | Contenido |
|---|---|
| **Medida** | E-03 |
| **Hallazgos** | AR-03 (cada réplica tiene su copia en memoria; dos fuentes de verdad que se sobrescriben, último-ganador), PR-20 (el fichero no reconcilia; el modelo es determinista pero **el contexto del modelo no lo es**) |
| **Por qué es superficie L** | Requiere un **subsistema nuevo**: un registro de eventos por usuario, append-only, con marca de tiempo, retención ≥ 7 días, consultable por ventana y separado del perfil agregado. No existe ninguna infraestructura de este tipo en el repositorio: `var/state` aparece **0 veces** en todo el código |
| **Decisión de diseño** | (a) ¿Almacén compartido externo (base de datos, Redis, almacén de eventos) o (b) estado compartido por sistema de ficheros? La segunda es más simple pero no escala y tiene semántica de último-ganador. La primera es la correcta para antifraude en línea y es la que hace posible RM-24 |
| **Criterio de aceptación** | (1) Dos réplicas que procesan tráfico del mismo usuario producen **el mismo score** para la misma transacción, independientemente de cuál réplica la atienda. (2) La ventana de 24 h de velocity es **reconstruible** tras perder el estado agregado. (3) El historial disponible para velocity incluye la semántica decidida en RM-01, con la medición del efecto sobre el caso de la ráfaga (PR-42): el objetivo es que la ráfaga **sí** aparezca en la ventana |
| **Hueco que cierra** | PV-07 (alcanzabilidad del tope de 200 entradas) y el ítem F.3-17 |
| **Superficie** | L |
| **Depende de** | RM-01 (semántica), RM-08 (dónde y cómo se persiste) |
| **Riesgo de la propia tarjeta** | Añade una dependencia operativa (el almacén) y un coste de escritura por transacción. Si se pospone, el sistema solo puede operar con **una réplica**, y eso debe declararse como límite explícito en el runbook |
| **Gate** | 2 |

### RM-17 · Alineación del encoder entre entrenamiento e inferencia

| Campo | Contenido |
|---|---|
| **Medida** | — (cierra PV-04) |
| **Hallazgo** | PV-04: `FraudEncoderTransformer.fit_transform` usa `StratifiedKFold` (OOF) en entrenamiento, mientras `transform` aplica el mapeo **completo** ajustado con media global en inferencia. La auditoría #2 documentó la desalineación train↔serving del encoder |
| **Por qué entra aquí y no antes** | Depende del contrato (RM-13): hasta que no exista un contrato único, no se puede afirmar qué columnas deben coincidir. Y RM-05 decide si el modelo final conserva target encodings: `e18` ya los elimina, y en ese caso RM-17 se reduce a una nota documental |
| **Criterio de aceptación** | (1) La distribución de las tres columnas codificadas en entrenamiento y en inferencia se compara y se publica (PSI por columna), con umbral. (2) Si la diferencia supera el umbral, se sustituye el esquema (por ejemplo, codificación sin target encoding, o encoding de frecuencia con smoothing) y se reentrena. (3) El encoder pasa a ser parte del contrato (RM-13) |
| **Superficie** | M |
| **Depende de** | RM-13 |
| **Gate** | 2 |

---

## 5. Ola 3 — Latencia, capacidad y disponibilidad

> Objetivo: p50 de decisión ≤ 50 ms (auditoría #6 B.5.1), sin cambiar el modelo.

### RM-18 · Vectorización del historial

| Campo | Contenido |
|---|---|
| **Medida** | E-10 |
| **Hallazgos** | AR-07 (latencia dominada por el estado), PR-24 (el 62 % del tiempo es `pandas.to_datetime` elemento a elemento: 78,5 llamadas por predicción), PR-25 (coste lineal en el historial: 9,24 ms con 10 entradas, 153,49 ms con 200) |
| **Evidencia medida del alcance** | `pd.to_datetime` aparece **45 veces en 18 ficheros**, pero **solo 2 dentro de bucles**: `src/behavioral/deviation.py` (`_count_recent_transactions`, línea 155) y el bucle de duplicados de `src/inference/service.py`. El resto son usos puntuales, sin impacto |
| **Decisión de diseño** | (a) Guardar el historial como `numpy.datetime64` en el perfil y vectorizar ambos bucles; (b) o precalcular en el perfil los contadores por ventana al escribir, en vez de recalcularlos en cada lectura. La segunda es más rápida pero pierde la ventana exacta |
| **Criterio de aceptación** | (1) `pd.to_datetime` deja de aparecer dentro de bucles y su coste en `cProfile` baja del 61,8 % a menos del 5 %. (2) El coste del cálculo conductual con 200 entradas retenidas baja de 153,49 ms a **≤ 20 ms**. (3) p50 de decisión ≤ 50 ms. (4) El perfil de usuario **no cambia de semántica**: los resultados de `compute_behavioral_features` y de `compute_velocity_for_inference` son idénticos antes y después, verificado sobre el dataset |
| **Superficie** | S en código, M en formato de estado |
| **Depende de** | RM-01 (la semántica de qué entra en la ventana), RM-08 (el formato del pickle cambia → hay que versionar el formato de estado y el release) |
| **Riesgo de la propia tarjeta** | **Cambiar el formato del estado invalida el `behavior_profiles.pkl` publicado.** Exige versión de formato y una ruta de migración; por eso va después de RM-07 y RM-08 |
| **Gate** | 3 |

### RM-19 · Scoring del Isolation Forest y lookup del encoder

| Campo | Contenido |
|---|---|
| **Medida** | E-11, E-12 |
| **Hallazgos** | PR-26 (`encoder.transform` sobre una fila: 6,42 ms; bucle de duplicados: 6,64 ms con 97 entradas), PR-27 (el Isolation Forest aporta 7,69 ms; un meta-modelo logístico de tres entradas, 0,177 ms) |
| **Evidencia medida del alcance** | `score_samples`/`score_single` aparecen en **5 sitios**: 4 en `src/anomaly/isolation_forest.py` y **1** en `src/inference/service.py` (el que está en el camino de decisión). `encoder.transform` se llama **3 veces** en `service.py`. El coste del IF por fila (100 árboles, 1 fila, con sobrecarga de `joblib`) es el 19,5 % del total medido |
| **Criterio de aceptación** | (1) Coste aislado del IF ≤ 3 ms por decisión. (2) Coste del lookup del encoder ≤ 1 ms por decisión. (3) El Isolation Forest pasa a scoring por lotes o se sustituye por un detector de coste reducido, **con la decisión de RM-05 resuelta** (si el candidato final no usa anomalía, el IF sale del camino de decisión) |
| **Superficie** | M |
| **Depende de** | — |
| **Riesgo de la propia tarjeta** | Cambiar el detector de anomalías cambia `anomaly_score`, que es la señal de escalada (`anomaly_alert_threshold = 0,70`) y una de las tres entradas de s08. Obliga a re-derivar esa señal y a revisar la calibración de la fusión |
| **Gate** | 3 |

### RM-20 · Objetivo de latencia y prueba de carga

| Campo | Contenido |
|---|---|
| **Medida** | E-13 |
| **Hallazgos** | F.4 (ítems 24 y 25: no existe objetivo de latencia ni prueba de carga; p50 medido de 121 a 173 ms) |
| **Evidencia medida del alcance** | `src/inference/app.py` tiene 354 líneas y 5 endpoints (`/predict`, `/health`, `/ready`, `/model-info`, `/metrics`). No hay ningún test de carga en la suite (217 funciones, ninguna de rendimiento) |
| **Criterio de aceptación** | (1) Un presupuesto de latencia **declarado** (p50 y p95) con su justificación, y **el pico de tráfico real declarado por el equipo de producto** — este es el hueco de medición que esta tarjeta debe cerrar. (2) Una prueba de carga automatizada que mida p50/p95 y capacidad bajo el pico declarado. (3) La prueba se ejecuta en CI y **falla** si se supera el presupuesto. (4) El informe de la prueba registra capacidad (decisiones/s) y el perfil de recurso |
| **Superficie** | M |
| **Depende de** | RM-18, RM-19 |
| **Riesgo de la propia tarjeta** | Una prueba de carga en CI es lenta y puede ser inestable; conviene ejecutarla en una nightly y mantener en CI un presupuesto laxo sobre una carga reducida |
| **Gate** | 3 |

### RM-21 · Concurrencia del servicio y guardado fuera del hilo de petición

| Campo | Contenido |
|---|---|
| **Medida** | E-14 |
| **Hallazgos** | AR-08 (el endpoint es `async def` pero el trabajo es bloqueante y síncrono; `MetricsCollector` se documenta como thread-safe para varios workers que no existen), PR-21 (el guardado del estado serializa 3,4 MB en el hilo de la petición: 62,9 ms cada 100 peticiones), PR-28 (una predicción a la vez: capacidad de 5 a 8 decisiones/s) |
| **Evidencia medida del alcance** | `uvicorn.run` aparece **1 vez** y **sin `workers=`**; `run_in_executor`, `to_thread` y `ThreadPoolExecutor` aparecen **0 veces**; hay **1** `async def predict`. `save_profiles()` tiene 3 llamadas en `service.py`: dos explícitas y una por `atexit` |
| **Decisión de diseño** | (a) Ejecutar el trabajo bloqueante en un pool de hilos; (b) varios workers de uvicorn; (c) desacoplar con cola. La opción (c) es incompatible con una decisión antifraude síncrona si el llamador espera el score, salvo que la decisión se tome en dos fases |
| **Criterio de aceptación** | (1) El guardado del estado **no** ocurre en el hilo de la petición: se mide el p95 antes y después. (2) El servicio alcanza una capacidad ≥ el pico declarado en RM-20. (3) La política de concurrencia (procesos, hilos, réplicas) está **escrita**, y `MetricsCollector` se documenta de acuerdo con la realidad. (4) Con dos réplicas, el estado no se corrompe (prueba de estrés de RM-08) |
| **Superficie** | M |
| **Depende de** | RM-08 |
| **Riesgo de la propia tarjeta** | Varios workers **multiplican** el número de escritores del estado: sin RM-08 y RM-16, subir concurrencia amplifica la corrupción. Por eso la dependencia es dura |
| **Gate** | 3 |

---

## 6. Ola 4 — Observabilidad, etiquetas y bucle de mejora

### RM-22 · Telemetría de degradación y salud de señales

| Campo | Contenido |
|---|---|
| **Medida** | E-15, E-21 |
| **Hallazgos** | AR-04 (toda degradación del preprocesado es silenciosa), AR-10 (no existe observabilidad de degradación), PR-30 (`/metrics` expone 4 contadores y 5 percentiles; ni cold start, ni cobertura de señales, ni distribución continua del score, ni prevalencia, ni degradación) |
| **Evidencia medida del alcance** | El material bruto **ya se persiste**: `fraud_analyses` guarda 14 campos por análisis, incluidos `fraudProbability`, `anomalyScore`, `behavioralDeviation`, `riskScore`, `riskLevel`, `anomalyAlert`, `isColdStart`, `modelContractVersion` y `explanationSource`. El trabajo es agregar y publicar, no collectar |
| **Criterio de aceptación** | (1) `/metrics` expone: cold start (fracción y tendencia), cobertura de cada señal auxiliar, distribución continua del score (histograma, no solo bandas), y **contadores de degradación** (artefacto ausente, fallback aplicado, reintentos). (2) Cada degradación es consultable **por transacción** en la respuesta y en el registro. (3) Un test verifica que, al quitar un artefacto, el contador correspondiente se incrementa |
| **Superficie** | M |
| **Depende de** | RM-10 |
| **Gate** | 4 |

### RM-23 · Ciclo de etiquetas maduras

| Campo | Contenido |
|---|---|
| **Medida** | E-16 |
| **Hallazgos** | AR-11 (no hay canal de etiquetas), PR-31, PR-32, PR-33 (el material de monitorización existe y nadie lo agrega) |
| **Evidencia medida del alcance** | El backend **ya tiene** `@EnableScheduling` en `FraudDetectionApplication` y un scheduler en `src/main/java/com/frauddetection/scheduler/AnalysisReaper.java` con `@Scheduled(fixedDelay = 30_000)`. El job de monitorización se engancha ahí. Las 14 migraciones no crean columna de etiqueta: hacen falta 1 o 2 (etiqueta y fecha de madurez) |
| **Criterio de aceptación** | (1) Una vista o tabla que una la transacción con su etiqueta por **cohorte temporal**, con la ventana de madurez de RM-02. (2) Recálculo periódico de Brier, ECE y prevalencia por cohorte, con la serie histórica. (3) **La cobertura de etiquetado se publica** como métrica, con su sesgo documentado. (4) El proceso es determinista y reejecutable: el mismo corte temporal produce los mismos números |
| **Superficie** | M |
| **Depende de** | RM-02 (la política y la cobertura), RM-22 (la telemetría) |
| **Riesgo de la propia tarjeta** | Con el etiquetado sesgado por la política de alerta (solo HIGH/CRITICAL), las métricas de calibración **miden la política**. RM-23 no arregla eso; RM-02 debe mitigarlo con muestreo. La tarjeta debe publicar el sesgo junto a la métrica, no oculto |
| **Gate** | 4 |

### RM-24 · Detección de drift

| Campo | Contenido |
|---|---|
| **Medida** | E-18 |
| **Hallazgos** | AR-10, F.5 (ítems 29–32: no se mide data drift, concept drift, calibration drift ni cambio de prevalencia) |
| **Evidencia medida del alcance** | La medición da el punto de partida: `drift` aparece **1 vez** en todo el código (como término, no como detector), `prevalencia` **0 veces**, y las 102 apariciones de «calibración» están en el **código del laboratorio** (`src/experiment_lab/metrics.py`, `src/evaluation/metrics.py`), no en el servicio. Es decir: **las métricas existen como código, pero no como proceso** |
| **Criterio de aceptación** | Los cuatro detectores, ejecutándose sobre datos de producción y con alerta: (1) **data drift**: PSI por feature de entrada contra la referencia de entrenamiento; (2) **concept drift**: distribución del score frente a la referencia; (3) **calibration drift**: Brier/ECE por cohorte (se apoya en RM-23); (4) **cambio de prevalencia**: prevalencia de fraude confirmado por periodo. Cada uno con **umbral, referencia y periodicidad** declarados, y con una prueba que demuestre que se disparan ante una degradación inyectada |
| **Superficie** | L (un proceso nuevo con 4 detectores y su almacenamiento de referencias) |
| **Depende de** | RM-23 |
| **Gate** | 4 |

### RM-25 · Volumen de falsos positivos y cold start en el panel

| Campo | Contenido |
|---|---|
| **Medida** | E-20, E-22 |
| **Hallazgos** | PR-32 (el FP está disponible y no se agrega), F.5 (ítems 34: no se mide el volumen de FP; ítem 35: el cambio en cold start solo se persiste, no se agrega) |
| **Evidencia medida del alcance** | El backend ya tiene el ancla: `StatisticsController` expone `/api/v1/statistics/dashboard` con `DashboardStatisticsResponse`, que ya incluye `fraudConfirmed`, `fraudRate`, `alertRate`, `riskDistribution`, `analysisCoverage` y `openAlerts`. `AlertDecision.FALSE_POSITIVE` ya existe y se registra en `AlertService.reviewAlert` (línea 132). Falta: el **ratio** de FP sobre alertas revisadas, y la serie de cold start |
| **Criterio de aceptación** | (1) El panel expone **FP / alertas revisadas** por periodo, con la definición escrita (decisiones `FALSE_POSITIVE` sobre el total de alertas revisadas, no sobre el total de alertas creadas). (2) Expone la **tasa de cold start** con serie temporal, comparable con el 16,74 % del release. (3) Expone la **transición cold → warm** de una cohorte. (4) El panel distingue cobertura de análisis de cobertura de etiquetado: si el modelo no analiza, el FP no es 0, es desconocido |
| **Superficie** | M |
| **Depende de** | RM-22, RM-23 |
| **Riesgo de la propia tarjeta** | Publicar el FP con una cobertura baja puede leerse como «el sistema no produce falsos positivos». El panel debe mostrar **cobertura y denominador** junto al ratio; es la traps de la auditoría #5 |
| **Gate** | 4 |

---

## 7. Tarjetas deliberadamente diferidas

Decisiones explícitas de **no hacer ahora**, con su motivo. Cada una es
reversible: nada impide retomarlas.

| Diferido | Motivo | Condición de retomabilidad |
|---|---|---|
| Recalibrar s08 con Platt sobre `val_select` | La vía está identificada (auditoría #4) pero **s08 no es el candidato elegido** hasta RM-05 | Tras RM-05 |
| Persistir el meta-modelo de s08 y el IF del estudio | Es un artefacto que solo tiene sentido si s08 es el candidato | Tras RM-05 |
| Reentrenar el modelo por mejoras de features | Ninguna auditoría ha demostrado que el modelo actual tenga un defecto de capacidad; los problemas son de **integración y de operación**, no de modelo | Solo si RM-14 opta por (a) |
| Estandarizar el dataset (eliminar las ráfagas sin transacción base, ajustar la prevalencia al 3,5 % declarado) | Es investigación de datos, no remediación de producción; y cambiar el dataset invalidaría las 35 corridas | outright: nuevo ciclo de experiments |
| Revisar el frontend más allá del panel de estadísticas | El frontend ya consume `DashboardStatisticsResponse` y `isColdStart`; el plan no requiere cambios de UI | Si RM-25 revela un hueco de visualización |
| Migrar el estado a `datetime64` antes de resolver el contrato | RM-18 y RM-13 se interferirían: el formato del estado depende de qué features se guardan | Tras RM-13 |
| Sustituir el almacenamiento del estado por uno compartido (RM-16) sin decidir la semántica | RM-16 sin RM-01 implementaría una decisión que nadie ha tomado | Tras RM-01 |
| Normalizar el versionado de `thresholds.json` (que dice `version: 3.1.1` dentro de `3.0.0`) | Es una inconsistencia menor frente a las bloqueantes; se resuelve de paso en RM-13 al emitir el release 3.1.0 | Con RM-13 |

---

## 8. Gates de salida

Un gate se cierra cuando **todas** sus tarjetas están cerradas. Cada gate tiene
una condición de salida verificable, no una valoración.

| Gate | Tarjetas | Condición de salida verificable | Ítems F que cierra |
|---|---|---|---|
| **0** | RM-01…RM-06 | Las 6 decisiones están escritas, con su justificación, y cada una tiene un criterio de aceptaciónChecklist | — (desbloquea) |
| **1** | RM-07…RM-12 | (a) El release **no contiene estado** y su digest es estable frente a tráfico simulado y a la suite completa. (b) 0 lecturas corruptas en el estrés medido. (c) La suite es idempotente. (d) La carga detecta la corrupción. (e) El fallo del ML es visible. (f) La evidencia del laboratorio está versionada | F.1: 1–10 (10 de 10) |
| **2** | RM-13…RM-17 | (a) Existe un contrato único y validado en el arranque. (b) `is_cold_start` tiene destino decidido y aplicado. (c) El test de paridad de extremo a extremo pasa. (d) El estado es compartido o la operación de una sola réplica es un límite declarado. (e) El encoder está alineado o sustituido | F.2: 11–16 (6 de 6), F.3: 17, 19, 20 (3 de 7) |
| **3** | RM-18…RM-21 | (a) p50 ≤ 50 ms y p95 dentro del presupuesto declarado. (b) El presupuesto y el pico de tráfico están declarados y verificados en CI. (c) El guardado no está en el hilo de petición. (d) La capacidad supera el pico declarado | F.4: 24–28 (5 de 5) |
| **4** | RM-22…RM-25 | (a) Las 4 detecciones de drift están activas con umbral y alerta. (b) El ciclo de etiquetas produce Brier, ECE y prevalencia por cohorte. (c) El FP y el cold start se publican con su denominador. (d) Las degradaciones son visibles y contadas | F.5: 29–39 (11 de 11) |

**F.6 (pruebas y reproducibilidad)** se cierra en el gate 1: RM-09 cierra los
ítems 40, 41 y 42, y RM-11 cierra el 43. Los ítems 44, 45 y 46 ya estaban
cumplidos.

### 8.1 Resultado esperado del checklist

| Bloque | Ítems | Ahora | Tras el gate 1 | Tras el gate 4 |
|---|---|---|---|---|
| F.1 Inmutabilidad y despliegue | 10 | 0 / 1 / 9 | **10 / 0 / 0** | 10 / 0 / 0 |
| F.2 Consistencia entre entornos | 6 | 0 / 1 / 5 | 0 / 1 / 5 | **6 / 0 / 0** |
| F.3 Persistencia y escalado | 7 | 0 / 3 / 4 | 2 / 1 / 4 | **7 / 0 / 0** |
| F.4 Rendimiento | 5 | 0 / 1 / 4 | 0 / 1 / 4 | **5 / 0 / 0** |
| F.5 Observabilidad | 11 | 0 / 3 / 8 | 0 / 3 / 8 | **11 / 0 / 0** |
| F.6 Pruebas y reproducibilidad | 7 | 3 / 0 / 4 | **7 / 0 / 0** | 7 / 0 / 0 |
| **Total** | **46** | **3 / 9 / 34** | **19 / 6 / 21** | **46 / 0 / 0** |

La notación es `cumplidos / parciales / no cumplidos`. La columna «Tras el gate
4» asume que **RM-16 se ejecuta**: si se difiere, el resultado es 45 cumplidos
y 1 no cumplido (el ítem F.3-17, estado compartido entre réplicas), y la
operación de una sola réplica pasa a ser un límite explícito del diseño,
documentado y asumido en el runbook.

El salto del gate 1 (19 cumplidos) al gate 4 (46) no es lineal en esfuerzo:
entre medias se ejecuta el trabajo de superficie **L** (RM-13 y RM-16), que es
justo el que no puede empezar por la vía barata.

---

## 9. Métricas de cierre del programa

No se inventan métricas de calidad del diseño. Las seis que se usan son todas
medibles con lo que ya existe en el repositorio:

| Métrica | Valor actual (medido) | Valor objetivo | Cómo se mide |
|---|---|---|---|
| Ítems del checklist F cumplidos | 3 de 46 | ≥ 43 de 46 | Recuento desde las tablas F.1–F.6 del propio documento |
| Lecturas corruptas del estado bajo 4 escritores | 231 de 240 | 0 de 240 | Estrés de concurrencia (mismo guion que la auditoría #6) |
| p50 de decisión | 121–173 ms | ≤ 50 ms | `cProfile` y prueba de carga |
| Coste del cálculo conductual con 200 entradas | 153,49 ms | ≤ 20 ms | Script de escalado de `pr5` |
| Digests del release tras la suite de integración | distinto del commit (`5317d108…`) | idéntico al commit | `production_artifacts_fingerprint` antes y después |
| Ficheros de `experiments/` versionados | 0 | ≥ 206 | `git ls-files` |

---

## Anexo A — Índice de tarjetas

| Id | Tarjeta | Superficie | Depende de | Gate | Cierra |
|---|---|---|---|---|---|
| RM-01 | Semántica del historial de velocity | S | — | 0 | E-04, PR-13, PR-42, F.2-13 |
| RM-02 | Fuente y cobertura de la etiqueta | S | — | 0 | E-17, AR-11, PR-31, PR-32, PV-14 |
| RM-03 | Coste real de la decisión | M | RM-02 | 0 | E-24, CR-01…CR-07 |
| RM-04 | Regla de decisión de producción | S | RM-03, RM-05 | 0 | E-23, PR-38 |
| RM-05 | Elección de candidato | S | RM-04 | 0 | E-25, PR-39, PR-40, PR-41 |
| RM-06 | Fuente única de los pesos de cold start | S | — | 0 | Auditoría #4 (s06) |
| RM-07 | Estado fuera del release | M | — | 1 | E-01, AR-01, PR-01…PR-03, F.1-2/3/8 |
| RM-08 | Escritura atómica y lock entre procesos | S | RM-07 | 1 | E-02, AR-02, PR-09, PR-10, F.1-4/5/19 |
| RM-09 | Integración aislada del estado | M | RM-07 | 1 | E-08, AR-16, PR-34, F.6-40/41/42 |
| RM-10 | Verificación de integridad en la carga | M | RM-07 | 1 | AR-04, PR-05…PR-08, F.1-6/7 |
| RM-11 | Versionado de la evidencia del laboratorio | S | — | 1 | E-09, PR-36, F.6-43, F.1-10 |
| RM-12 | Política de fallo del backend | M | RM-10 | 1 | E-19, AR-09, PR-29 |
| RM-13 | Contrato de features único y validado | L | RM-05, RM-01 | 2 | E-05, PR-11, F.2-11/16 |
| RM-14 | `is_cold_start`: entrada real o criterio retirado | M | RM-05, RM-13 | 2 | E-07, PR-12 |
| RM-15 | Paridad real de extremo a extremo | M | RM-13 | 2 | E-06, PR-35, F.2-12/14 |
| RM-16 | Estado compartido entre réplicas | L | RM-01, RM-08 | 2 | E-03, AR-03, PR-20, F.3-17/18/20/23 |
| RM-17 | Alineación del encoder train/inferencia | M | RM-13 | 2 | PV-04 |
| RM-18 | Vectorización del historial | S/M | RM-01, RM-08 | 3 | E-10, AR-07, PR-24, PR-25, F.4-25/28 |
| RM-19 | Scoring del IF y lookup del encoder | M | — | 3 | E-11, E-12, PR-26, PR-27 |
| RM-20 | Objetivo de latencia y prueba de carga | M | RM-18, RM-19 | 3 | E-13, F.4-24/25 |
| RM-21 | Concurrencia y guardado fuera del hilo | M | RM-08 | 3 | E-14, AR-08, PR-21, PR-28, F.3-21/22, F.4-26/27 |
| RM-22 | Telemetría de degradación y salud de señales | M | RM-10 | 4 | E-15, E-21, AR-04, AR-10, PR-30, F.5-33/36/38/39 |
| RM-23 | Ciclo de etiquetas maduras | M | RM-02, RM-22 | 4 | E-16, AR-11, PR-31/33, F.5-37 |
| RM-24 | Detección de drift | L | RM-23 | 4 | E-18, F.5-29/30/31/32 |
| RM-25 | Volumen de FP y cold start en el panel | M | RM-22, RM-23 | 4 | E-20, E-22, PR-32, F.5-34/35 |

---

## Anexo B — Trazabilidad con la auditoría de origen

| Medida E de la auditoría #6 | Tarjeta que la ejecuta |
|---|---|
| E-01 Separación de modelo y estado | RM-07, RM-10 |
| E-02 Escritura atómica y lock | RM-08 |
| E-03 Registro de eventos / estado compartido | RM-16 |
| E-04 Semántica del historial | RM-01 |
| E-05 Contrato de features | RM-13 |
| E-06 Paridad real | RM-15 |
| E-07 `is_cold_start` | RM-14 |
| E-08 Pruebas aisladas | RM-09 |
| E-09 Versionar la evidencia | RM-11 |
| E-10 Vectorizar `to_datetime` | RM-18 |
| E-11 Scoring del IF | RM-19 |
| E-12 Lookup del encoder | RM-19 |
| E-13 Objetivo de latencia y prueba de carga | RM-20 |
| E-14 Concurrencia | RM-21 |
| E-15 Telemetría de degradación | RM-22 |
| E-16 Ciclo de etiquetas tardías | RM-23 |
| E-17 Fuente de la etiqueta | RM-02 |
| E-18 Detección de drift | RM-24 |
| E-19 Política de fallo | RM-12 |
| E-20 Volumen de FP | RM-25 |
| E-21 Degradación de señales auxiliares | RM-22 |
| E-22 Cold start operativo | RM-25 |
| E-23 Reconciliar la regla de decisión | RM-04 |
| E-24 Coste real | RM-03 |
| E-25 Decidir el candidato | RM-05 |

Las 25 medidas quedan cubiertas. Las tarjetas RM-06, RM-16 y RM-17 cubren
además hallazgos que **no** tenían medida asignada en la auditoría #6 (los
pesos de cold start divergentes, la ausencia de infraestructura de estado
compartido y la desalineación del encoder).

---

## Anexo C — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| Código modificado | **No.** Ningún fichero de `fraud_detection_ml/`, `fraud-detection-backend/` o `fraud-detection-frontend/` fue alterado |
| Artefactos de `artifacts/3.0.0` alterados | **No.** Digest verificado antes y después: `af180ebed6f2ba2435a5ec99407df55d1d02bc0f4db527f91ca40f5550a51484`, idéntico al estado del commit |
| `save_profiles()` modificado | **No** |
| Artefactos movidos, copiados o renombrados | **No** |
| Cambios de serving ejecutados | **Ninguno.** No se arrancó el servicio HTTP, no se entrenó ni se desplegó ningún modelo |
| Configuración de negocio modificada | **No.** `configs/`, `artifacts/3.0.0/thresholds.json` y `artifacts/3.0.0/metrics.json` intactos |
| Test split utilizado | **No.** 0 filas leídas |
| Informes auditados modificados | **Ninguno.** Los siete documentos de entrada siguen intactos |
| Working tree preexistente | **Intacto.** Los 116 cambios previos del árbol siguen exactamente como estaban |
| Ficheros creados | **Solo este documento.** Scripts y resultados de medición en `%TEMP%\opencode\` |
| Umbrales, pesos o costes modificados | **Ninguno.** El plan los propone como decisiones pendientes (RM-04, RM-06, RM-03), no los aplica |
