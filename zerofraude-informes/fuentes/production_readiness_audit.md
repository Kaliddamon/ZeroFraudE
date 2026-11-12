# Auditoría de viabilidad productiva de ZeroFraudE

**Tipo de documento:** auditoría independiente de viabilidad productiva
(inmutabilidad de artefactos, consistencia entre entornos, persistencia del
estado, semántica de velocity, coste de integración de candidatos,
monitorización y garantía de las pruebas).

**Objeto auditado:** el servicio de inferencia de `fraud_detection_ml`
(`src/inference/`), el pipeline de entrenamiento (`train.py`), el laboratorio
(`src/experiment_lab/`), el release `artifacts/3.0.0` y su integración con el
backend Spring Boot (`fraud-detection-backend/`).

**Informe de origen:** `docs/ml/experimentos-arquitectura-v32.md` (§2.5
garantías, §11 incidente `INC-001`).

**Auditorías previas relacionadas:**
`docs/ml/independent_architecture_audit.md`,
`docs/ml/feature_engineering_and_leakage_audit.md`,
`docs/ml/statistical_validation_audit.md`,
`docs/ml/model_architecture_critical_comparison.md`,
`docs/ml/cost_and_risk_policy_audit.md`.

**Fecha:** 2026-11-12.

> **Postura del auditor.** Se audita como lo que es: un servicio de inferencia
> para un sistema financiero con estado. **No se presume que el laboratorio
> experimental represente las condiciones de serving.** Cada equivalencia
> entre entrenamiento, validación, evaluación y servicio se verifica contra el
> código y contra los artefactos; donde la equivalencia no existe, se dice que
> no existe.

> **Convención de importes.** Igual que en el informe de origen: el punto
> separa los miles ($3.195 = 3.195 USD).

---

## 0. Método, alcance y autolimitaciones

### 0.1 Qué se hizo

1. **Inmutabilidad y estado**: verificación del digest del release con la
   propia función de fingerprint del laboratorio (`fingerprint_tree`), cotejo con
   los cuatro digests registrados en `experiments/lab_runs/incidents.json`,
   contraste con el estado de Git, e inventario de qué fichero es modelo y
   cuál es estado.
2. **Demostración del mecanismo de mutación**: carga del servicio sobre una
   **copia temporal** del release y observación del digest antes de una
   predicción, después de la predicción y después de `save_profiles()`.
3. **Estrés de concurrencia**: cuatro procesos escribiendo el mismo fichero de
   estado, con lectura y validación del pickle entre escrituras.
4. **Consistencia entre entornos**: comparación del contrato de features del
   release, de `MODEL_FEATURES` en el código, de la lista de features de `e18`
   y de los artefactos que cada directorio de corrida persiste.
5. **Persistencia y estado**: conteos del perfil de comportamiento, cobertura
   frente a la población del dataset, comportamiento tras reinicio limpio,
   tras pickle corrupto y tras truncado, y divergencia entre dos instancias
   del servicio.
6. **Semántica de velocity**: distribución real de las seis features de
   velocidad en el dataset, ventana temporal por usuario, efecto del filtrado
   por riesgo sobre el historial y comportamiento tras pérdida de estado.
7. **Latencia y memoria**: perfilado con `cProfile` de 60 predicciones,
   descomposición por componente, escalado del coste del profiler con el
   historial retenido y coste aislado del Isolation Forest, de SHAP y de un
   meta-modelo logístico.
8. **Matriz de recuperación**: arranque del servicio con cada artefacto
   ausente por separado y observación del resultado.
9. **Candidatos**: inventario de artefactos serializables por directorio de
   corrida para `e18`, `s06` y `s08`, y contraste con lo que el servicio
   necesita.
10. **Monitorización**: inventario de lo que el backend persiste, de lo que
    expone el endpoint `/metrics`, de la política de fallo del backend ante
    indisponibilidad del servicio ML, y de la existencia o inexistencia de un
    canal de etiquetas.
11. **Pruebas y reproducibilidad**: lectura de la suite de integración,
    verificación del versionado de `experiments/`, verificación del checksum
    del dataset y del generador.

### 0.2 Qué NO se hizo (restricciones respetadas)

| Restricción | Cumplimiento |
|---|---|
| No modificar `save_profiles()` | El método no fue editado. Se ejercitó sobre copias temporales en `%TEMP%`. |
| No mover artefactos | Ningún artefacto fue movido, copiado dentro del repo ni renombrado. Las copias se hicieron en `%TEMP%\opencode\`. |
| No refactorizar | No se modificó ningún archivo del repositorio salvo este documento. |
| No ejecutar cambios de serving | No se arrancó el servicio HTTP, no se desplegó nada, no se modificó `configs/` ni `artifacts/`. |
| No alterar `artifacts/3.0.0` | El digest final del release es `af180ebe...`, **idéntico** al estado del commit y al registrado como `after_restore_from_git` en `INC-001`. Verificado por `fingerprint_tree` al terminar. |
| No usar el test | 0 filas del test split leídas. Todo el análisis se limita a `val_select`, `val_confirm` y al dataset completo, que no es el test split. |
| No tocar el working tree preexistente | Los ficheros ya modificados antes de esta auditoría (`train.py`, `service.py`, `profiler.py`, backend, frontend) siguen exactamente como estaban. |

### 0.3 Reproducibilidad de esta auditoría

| Script | Objeto | Salida |
|---|---|---|
| `pr1_immutability.py` | Digest del release frente a `INC-001`, estado de Git, clasificación de ficheros, conteos del estado, demostración de mutación, mecanismo de escritura, cobertura del guard, pickle corrupto | `pr1_results.json` |
| `pr2_parity.py` | Contrato de features del release frente al código y frente a `e18`, estructura de artefactos, semántica de velocity, divergencia entre instancias, fallbacks | `pr2_results.json` |
| `pr3_state_velocity.py` | Latencia y memoria, reinicio limpio, multi-instancia, concurrencia, semántica de velocity y requisitos de arquitectura | `pr3_results.json` |
| `pr4_latencia_concurrencia.py` | Desglose de latencia por componente, estrés de concurrencia con lectura concurrente, truncado | `pr4_results.json` |
| `pr5_perfil_latencia.py` | `cProfile` de 60 predicciones, coste del encoder y del bucle de duplicados, escalado del profiler, divergencia entre instancias | `pr5_results.json` |
| `pr6_artefactos_candidatos.py` | Metadatos de `s06`, `s08` y `e18`; inventario de artefactos serializables por directorio | `pr6_results.json` |
| `pr7_candidatos.py` | Matriz de recuperación por artefacto ausente, latencia por candidato, artefactos y cambios exigidos por cada candidato | `pr7_results.json` |
| `pr8_tamano_estado.py` | Determinismo de la reescritura del pickle y crecimiento del fichero de estado | `pr8_results.json` |
| `pr9_rafagas.py` | Riesgo y tasa de fraude de las ráfagas, y efecto del filtro por riesgo sobre el historial de velocity | `pr9_results.json` |

Todos los scripts son de **solo lectura** sobre el repositorio y trabajan sobre
copias en `%TEMP%\opencode\`.

### 0.4 Clasificaciones

- **VERIFICADO** — el código y la medición coinciden; el dato es reproducible.
- **PARCIALMENTE VERIFICADO** — el mecanismo existe; la magnitud no se acota con
  lo disponible.
- **NO VERIFICABLE** — requiere una medición o un dato que no existe.
- **CONTRADICHO** — la afirmación auditada se opone al código o a los datos.

### 0.5 Mapa de las siete preguntas del encargo

| # | Pregunta | Sección | Veredicto en una línea |
|---|---|---|---|
| 1 | Inmutabilidad de artefactos y fingerprints | A, B.1 | **No hay inmutabilidad**: el release mezcla modelo y estado, y el estado se reescribe in situ. |
| 2 | Consistencia entre entornos | A, B.2 | **Rota**: 25 features en el release, 19 en el candidato recomendado, y 5 de las 25 no son reproducibles en serving. |
| 3 | Persistencia del estado | A, B.3 | **No hay estado compartido**: cada réplica tiene la suya; el fichero único no es un almacén de estado. |
| 4 | Velocity: ¿eliminar es la única opción? | A, B.4 | **No**: es una opción dados los datos sintéticos actuales; una arquitectura con estado persistente la reproduciría, y `e18` conserva 3 features de velocity. |
| 5 | Coste de integración de candidatos | D | `e18` exige cambios de código; `s06` es casi gratis; `s08` no es un artefacto desplegable. |
| 6 | Monitoreo | A, C, E | **No existe**: hay conteos de volumen y latencia, y nada de drift, calibración, prevalencia ni salud de señales. |
| 7 | Pruebas y reproducibilidad | A, B.6 | Las pruebas **no aíslan el estado**: mutan el release; y el laboratorio no está versionado. |

---

## 1. Resumen ejecutivo

La auditoría confirma que el incidente `INC-001` **no fue un accidente
puntual**: es la manifestación visible de un defecto estructural. El release
`artifacts/3.0.0` **no es un artefacto inmutable**, porque mezcla dos cosas de
naturaleza distinta (un modelo y el estado conductual vivo) en el mismo
directorio versionado, con el mismo versionado, el mismo ciclo de vida y el
mismo mecanismo de escritura. Consecuencias medidas:

- El digest del release **cambia cada vez que el servicio sirve 100
  transacciones** o termina el proceso (`atexit`), porque `save_profiles()`
  reescribe el pickle de estado en el mismo directorio versionado.
- Bajo **cuatro escritores concurrentes**, **231 de 240 lecturas del fichero de
  estado fallaron** con `UnpicklingError`, `EOFError` y `UnicodeDecodeError`:
  la escritura in situ, sin lock y sin atomicidad, es una carrera que corrompe
  el estado de forma reproducible.
- Un estado corrupto o truncado **no detiene el servicio**: `service.py:84-86`
  captura la excepción, avisa por consola y arranca con **el 100 % de los
  usuarios en cold start**. La degradación es silenciosa y no aparece en
  ninguna métrica.

A esto se suman tres hallazgos que sí son propios del diseño y no del
incidente:

1. **El servicio no implementa la decisión que el laboratorio optimizó.**
   `train.py` evalúa con las bandas operativas (`medium`/`high`/`critical`) y su
   importación de `find_optimal_threshold` está muerta, mientras el
   laboratorio minimiza coste. El punto de operación coste-óptimo de `e18` y
   `s06` **no genera ninguna alerta** bajo las bandas vigentes.
2. **El contrato de features del release (25) no es el del candidato
   recomendado (19).** `e18` elimina cuatro features de velocity, el duplicado
   y las tres target encodings, e introduce `is_cold_start`, que hoy **no
   entra en el vector del modelo**. Desplegar `e18` exige modificar el código
   de serving, no solo publicar un artefacto.
3. **La latencia de la decisión antifraude es de 121 a 173 ms de mediana**, y
   el **62 % de ese coste es `pandas.to_datetime` llamado una vez por
   elemento del historial**. El coste escala linealmente con el historial
   retenido (9,2 ms con 10 transacciones; 153,5 ms con 200). El cuello de
   botella no es el modelo: es el estado.

**Respuesta corta a la pregunta final:** el sistema es **reproducible como
laboratorio experimental** —con una salvedad grave sobre el versionado de la
evidencia— y **no presenta garantías suficientes para una operación antifraude
real**. Las dos condiciones son ortogonales y la segunda no se deduce de la
primera: el laboratorio demuestra que un modelo *puede* discriminar; no
demuestra que el sistema *decide* de la misma forma, con la misma latencia,
sobre el mismo estado y con degradaciones detectables.

---

## A. Riesgos de arquitectura

### AR-01 — Modelo y estado runtime comparten directorio, versión y ciclo de vida

**El release no es una unidad desplegable.** `artifacts/3.0.0/` contiene ocho
ficheros, siete de los cuales son modelo o configuración (inmutables por
definición) y uno es **estado vivo** (`behavior_profiles.pkl`, 3.403.042
bytes, el **86,8 %** del release). El estado muta; el modelo no. Versionarlos
juntos obliga a que cualquier cambio de estado se perciba como un cambio de
versión del modelo: es exactamente el mecanismo que produjo `INC-001` y lo que
impide un rollback limpio (restaurar el modelo arrastra el estado, y
restaurar el estado pierde el aprendizaje acumulado).

### AR-02 — El estado se persiste con un mecanismo no atómico y sin sincronización

`BehavioralProfiler.save()` abre el fichero de destino en modo `"wb"` y
escribe el pickle encima (`profiler.py:309-310`). No hay fichero temporal,
no hay `os.replace`, no hay lock, no hay journal y no hay número de versión.
Consecuencias medidas: una terminación abrupta durante el `dump` deja un
fichero truncado **que ya ha destruido el original**, y dos escritores
simultáneos producen un fichero ilegible (ver B.1.5).

### AR-03 — El estado no se comparte entre réplicas: no hay arquitectura multi-instancia

El servicio mantiene el estado en un diccionario en memoria
(`self._behavioral_profiler._profiles`) y solo lo persiste a un fichero. Con
dos o más réplicas hay **dos fuentes de verdad** que se sobrescriben entre sí
(último-ganador) y cuyo resultado depende de qué réplica atendió la
transacción. El modelo de fraude es determinista, pero **el contexto del
modelo no lo es**. En un pipeline distribuido, un almacén en memoria por
proceso no es un almacén de estado: es una caché sin invalidación.

### AR-04 — Toda degradación del preprocesado es silenciosa

Nueve `except Exception` en `service.py`. Cada artefacto ausente o ilegible
tiene un camino de degradación: sin Isolation Forest, `anomaly_score = 0.0`
(`service.py:256`); sin encoder, las tres target encodings valen `0.0`; sin
imputer, identidad; sin escalador, se salta el escalado; sin perfiles,
cold start total. **Ninguna de esas degradaciones deja rastro en la
respuesta ni en `/metrics`**, y dos de ellas cambian la decisión (ver B.1.4).

### AR-05 — Las features de velocity dependen de un estado que no es el del entrenamiento

Las seis features de velocity son función del historial del usuario. En
entrenamiento ese historial es **todo** el dataset; en serving es un subconjunto
filtrado por riesgo y truncado a 200 entradas. La feature que el modelo
aprendió y la feature que el servicio calcula **no son la misma variable**
(ver B.2). Y la diferencia no es aleatoria: el filtro elimina el **78,57 %**
de las ráfagas, que son el **96,43 %** del fraude (ver PR-42).

### AR-06 — El estado de partida del release es el perfil congelado del entrenamiento

El `behavior_profiles.pkl` publicado contiene los perfiles construidos sobre
el *training set* (35.740 transacciones legítimas, 4.995 usuarios, 20 países,
5.613 dispositivos, 500 comercios). En el primer segundo de vida del servicio,
**el 16,74 % de los usuarios está en cold start** (`tx_count < 5`) y las seis
features de velocity valen `0` para todo el mundo. El modelo no se despliega
en el régimen en que se entrenó.

### AR-07 — La decisión antifraude tiene una latencia dominada por el estado

La mediana medida por predicción es de **121 a 173 ms** (p95 de 178 a
252 ms) en la misma máquina, y el 62 % del tiempo total es
`pandas.to_datetime` invocado elemento a elemento sobre el historial del
usuario. Un usuario con el buffer de 200 entradas lleno añade **153,5 ms** a
cada decisión que le concierne.

### AR-08 — El endpoint es asíncrono pero el trabajo es bloqueante y síncrono

`predict` es `async def` y llama a un método **síncrono** que hace
`predict_proba`, `score_samples` de un Isolation Forest de 100 árboles,
`TreeExplainer` de SHAP y una serialización completa de 3,4 MB cada 100
llamadas. Eso **bloquea el bucle de eventos**: el proceso sirve una
predicción a la vez. `MetricsCollector` se documenta como «thread-safe para
múltiples workers de uvicorn», pero `uvicorn.run(...)` arranca un solo worker
y el servicio no tiene worker asíncrono. La capacidad del proceso es
aproximadamente `1 / latencia` = **6 a 8 decisiones por segundo**, con independencia
de how many cores are available.

### AR-09 — El backend falla en abierto ante indisponibilidad del modelo

`TransactionService` captura `MLServiceException`, marca la transacción como
`FAILED`, **no genera alerta** y devuelve `PENDING_ANALYSIS` con
`alertGenerated(false)` (`TransactionService.java:180-190`). Si el servicio ML
está caído, lento o corrupto, **las transacciones pasan sin detección y sin
alerta y no queda ningún aviso al equipo antifraude**. El reintento es único
(500 ms) y los timeouts son de 2.000 ms de conexión y 5.000 ms de lectura.

### AR-10 — No existe observabilidad de degradación

`/metrics` expone cuatro contadores y cinco percentiles de latencia en una
ventana deslizante de 1.000 muestras. **No expone** cold start, cobertura de
señales auxiliares, distribución continua del score, prevalencia, ni ninguna
magnitud de drift o calibración. El backend persiste por análisis los valores
`fraud_probability`, `anomaly_score`, `behavioral_deviation`, `risk_score`,
`risk_level`, `anomaly_alert`, `is_cold_start` y `model_version`: **el material
bruto existe**, pero no hay ningún proceso que lo agregue, compare ni alerte.

### AR-11 — No existe canal de etiquetas: la única "verdad" es la decisión del analista

`transactions` **no tiene columna de etiqueta de fraude**. La única fuente de
verdad es `alerts.decision = FRAUD_CONFIRMED`, y las alertas **solo se crean
para HIGH y CRITICAL** (`AlertService.java:70`). Por tanto el conjunto
etiquetado disponible está **condicionado por la propia política de alerta**:
las transacciones MEDIUM y LOW no reciben nunca etiqueta. Cualquier métrica de
calibración, prevalencia o concept drift calculada sobre ese conjunto mide la
política, no la realidad.

### AR-12 — El candidato recomendado no es servible con el código actual

`e18` usa 19 features; el release usa 25; el código de serving construye
siempre las 25 y el Isolation Forest está entrenado sobre ellas. `e18` elimina
`tx_count_5min`, `tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate` y
las tres target encodings, e introduce `is_cold_start`, que hoy se calcula en
serving pero **no entra en el vector del modelo**. Publicar `e18` exige
cambios de código de serving, no un simple despliegue de artefactos.

### AR-13 — Las tres decisiones del producto no son la decisión que el laboratorio optimizó

El laboratorio maximiza cobertura bajo un coste de revisión. El producto
entra en la cola de revisión cuando el score supera 0,25 y **detecta** el
fraude cuando el score supera 0,50; además, el laboratorio fija el umbral en
`val_select` minimizando coste y el producto fija umbrales de banda. El
resultado operativo no es «el modelo con el mejor F1»: es «el modelo con el
mejor F1, con un umbral que el laboratorio eligió para otro objetivo y con una
cobertura de cola de revisión que nadie ha medido».

### AR-14 — El guard de artefactos detecta el daño, pero no lo evita

`production_artifacts_fingerprint()` es un `fingerprint_tree` sobre
`artifacts/3.0.0`: es una **pragma posterior a la ejecución**, no un control de
acceso. Cuando el guard aborta una corrida, el release **ya ha quedado
modificado**: el laboratorio protegió sus resultados, no el producto. El guard
tampoco cubre `artifacts/1.0.0`, `1.1.0`, `2.0.0` ni `v1.0.0`, ni verifica el
digest en el momento de cargar el servicio.

### AR-15 — La evidencia del laboratorio no está versionada

`experiments/` está ignorado por `.gitignore` y **la excepción prevista para
`lab_configs/` no surte efecto**: la regla `experiments/*` excluye el
directorio completo, de modo que Git nunca desciende a él y la negación
`!experiments/lab_configs/` queda sin efecto sobre el contenido. Resultado
verificado: **cero ficheros de `experiments/` están versionados**. Las 34
corridas, sus predicciones, sus métricas y sus configuraciones no están en el
repositorio. Un clon nuevo no puede verificar el estudio: solo puede
reejecutarlo.

### AR-16 — La suite de integración muta el release que se supone que valida

Los tests de integración cargan `FraudDetectionService.load(version="3.0.0")`,
que registra `atexit.register(svc.save_profiles)` (`service.py:93`). Al
terminar el proceso, pytest **escribe el perfil mutado en el release
versionado**. La comprobación de integridad que el laboratorio sí ejecuta
(`production_artifacts_fingerprint`) no la ejecuta la suite. Es el mismo
camino que produjo `INC-001`.

---

## B. Problemas comprobados

### B.1 Inmutabilidad de artefactos y fingerprints

#### B.1.1 El release se puede reescribir desde cualquier proceso que lo cargue

**VERIFICADO.** `service.py:93` registra el hook de apagado en **cada** llamada
a `load()`. En consecuencia, no solo las pruebas mutan el release: lo muta
**cualquier proceso** que cargue el servicio y termine, incluidos un CLI, un
script de diagnóstico o un contenedor que recibe `SIGTERM` y hace un apagado
gracioso.

Medición sobre copia temporal (el release real no se tocó):

| Momento | Digest del árbol |
|---|---|
| Copia intacta | `af180ebe...` |
| Tras una predicción | `af180ebe...` (**sin cambios**) |
| Tras `save_profiles()` | `47522e8f...` (**cambiado**) |

El único fichero afectado es `behavior_profiles.pkl`. La mutación no la causa
la predicción: la causa la periodicidad de guardado (cada 100 predicciones) y
el hook de apagado.

Los cuatro digests registrados en `experiments/lab_runs/incidents.json`
explican el incidente y acotan su alcance:

| Digest | Momento | Lectura |
|---|---|---|
| `e3da261d...` | Estado del working tree al inicio de la sesión | **Ya estaba modificado** por una ejecución previa de las mismas pruebas |
| `5a29de49...` | Durante el incidente | El guard abortó el estudio y **ningún resultado se aceptó** |
| `af180ebe...` | Tras restaurar con `git checkout` | Estado exacto del commit |
| `5317d108...` | Reejecución de las pruebas | Distinto del anterior: **la mutación no es determinista** |

La auditoría verificó el cuarto valor por comparación directa: el digest
actual del release es `af180ebe...`, es decir, **el estado del commit**. El
release está hoy exactamente donde lo dejó la remediación.

#### B.1.2 El estado runtime es el 86,8 % del release y no es modelo

**VERIFICADO.** Composición de `artifacts/3.0.0` (8 ficheros, 3.920.905
bytes):

| Fichero | Bytes | Naturaleza | ¿Debe ser inmutable? |
|---|---|---|---|
| `behavior_profiles.pkl` | 3.403.042 | **Estado runtime** | No: muta por diseño |
| `anomaly_model.joblib` | 274.731 | Modelo | Sí |
| `fraud_model.joblib` | 208.967 | Modelo | Sí |
| `encoder.joblib` | 29.200 | Modelo (transformador) | Sí |
| `imputer.joblib` | 3.144 | Modelo (transformador) | Sí |
| `thresholds.json` | 734 | Configuración del release | Sí |
| `metrics.json` | 544 | Evidencia del run | Sí |
| `feature_config.json` | 543 | Contrato de features | Sí |

El estado runtime es el **86,8 %** del release y comparte directorio con el
modelo. Es la causa raíz de `INC-001`.

#### B.1.3 Git no protege el release, porque `gitignore` no protege lo ya trackeado

**VERIFICADO.** `fraud_detection_ml/.gitignore` declara `artifacts/**/*.pkl` y
`artifacts/**/*.joblib`, pero los ocho ficheros de `artifacts/3.0.0/` **están
versionados** (commit `c1b7742`, «include v3.0.0 model artifacts for
production deployment»). `gitignore` no aplica a ficheros ya versionados: la
regla no protege nada aquí, y su presencia genera una **falsa sensación de
protección**. Consecuencia: cuando `save_profiles()` muta el perfil,
`git status` muestra el release como modificado — lo que es exactamente lo que
ocurrió en `INC-001`.

#### B.1.4 La ausencia de un artefacto no detiene el servicio y puede cambiar la decisión

**VERIFICADO.** Matriz de recuperación, arrancando el servicio con cada
artefacto ausente por separado (copia temporal) y prediciendo la misma
transacción:

| Artefacto ausente | Arranca | `fraud_probability` | `risk_level` | `anomaly_score` | `is_cold_start` |
|---|---|---|---|---|---|
| Ninguno | Sí | 0,0003 | LOW | 0,3466 | No |
| `anomaly_model.joblib` | Sí | 0,0003 | LOW | **0,0000** | No |
| `behavior_profiles.pkl` | Sí | **0,0015** | LOW | 0,0688 | **Sí (100 %)** |
| `encoder.joblib` | Sí | **0,1616** | **MEDIUM** | 0,3466 | No |
| `imputer.joblib` | Sí | 0,0003 | LOW | 0,3466 | No |
| `fraud_model.joblib` | **No** | — | — | — | — |

Dos filas son operacionalmente críticas:

- **Sin encoder**: las tres target encodings valen `0,0` y el score pasa de
  0,0003 a **0,1616**, con el cambio de banda de **LOW a MEDIUM**. Es un
  factor de cambio de **540** en la probabilidad con la misma transacción. El
  `except Exception` de `service.py:216` se traga el error y el servicio sigue.
- **Sin perfiles**: el 100 % de los usuarios pasa a cold start, el
  `behavioral_deviation` vale `0` para todos y la señal conductual desaparece
  sin que nada lo indique fuera de un `print`.

La única ausencia fatal es la del modelo supervisado.

#### B.1.5 La escritura concurrente corrompe el estado de forma reproducible

**VERIFICADO.** Cuatro procesos, cada uno cargando el servicio, prediciendo y
llamando a `save_profiles()` sobre el **mismo** fichero, con lectura y
validación del pickle entre escrituras:

| Magnitud | Valor |
|---|---|
| Escrituras concurrentes | 240 |
| Lecturas fallidas del fichero de estado | **231 (96,3 %)** |
| Excepciones observadas | `UnpicklingError`, `EOFError`, `UnicodeDecodeError` |
| Duración | 49,9 s |

No es una posibilidad teórica: es una corrupción reproducible. Y el fichero
que se corrompe es **el release versionado**.

#### B.1.6 Un estado corrupto degrada el servicio al 100 % de cold start, en silencio

**VERIFICADO.** Con un pickle truncado al 90 %, `BehavioralProfiler.load()`
lanza `UnpicklingError: pickle data was truncated`. `service.py:84-86` captura
la excepción, imprime «WARNING: Failed to load profiles (...). Starting with
empty profiles» y **continúa sirviendo**. El resultado: todos los usuarios en
cold start, `behavioral_deviation = 0` para todos, features de velocity a `0`
para todos, y el modelo recibiendo una distribución de entrada que no ha visto
en entrenamiento. El único rastro es una línea por consola.

### B.2 Consistencia entre entornos

#### B.2.1 El release, el código y el candidato recomendado tienen tres contratos de features distintos

**VERIFICADO.**

| Origen | Nº de features | Contenido |
|---|---|---|
| `artifacts/3.0.0/feature_config.json` y `MODEL_FEATURES` | 25 | Contrato del release y del código de serving |
| `e18` (`feature_config.json` de la corrida) | 19 | Contrato del candidato recomendado |
| `e13` (ablación «drop dead velocity») | 21 | Abicación de velocity |

Diferencias entre el release y `e18`:

| `e18` elimina | `e18` introduce |
|---|---|
| `tx_count_5min`, `tx_count_1h`, `amount_sum_1h` | `is_cold_start` |
| `is_duplicate_candidate` | |
| `country_encoded`, `merchant_target_enc`, `device_target_enc` | |

**Consecuencia directa**: `e18` **no es servible** con `build_feature_vector_inference`,
que construye siempre las 25 columnas y en ese orden; con el Isolation Forest
publicado, entrenado sobre las 25; ni con el encoder publicado, que produce
las tres columnas que `e18` ya no quiere.

#### B.2.2 `is_cold_start` se calcula en serving pero no llega al modelo

**VERIFICADO.** `service.py:160` extrae `is_cold_start` del resultado del
profiler y lo usa para (a) la fusión de riesgo y (b) la decisión de no
actualizar el perfil. **Nunca se añade al vector de features** que se pasa a
`predict_proba`. El release publicado ni siquiera lo incluye entre las 25
features. Es decir: la variable que el laboratorio identificó como la pieza
que hace funcionar la arquitectura (`e17`: +0,0359 de PR-AUC) **no es una
entrada del modelo desplegado**.

#### B.2.3 El historial de velocity de serving es un subconjunto filtrado por riesgo del historial de entrenamiento

**VERIFICADO.** En entrenamiento, `add_velocity_features_batch` cuenta **toda**
transacción previa del usuario. En serving, `service.py:164-172` construye el
historial con `profile.recent_timestamps`, y ese buffer solo contiene
transacciones que el servicio clasificó **LOW o MEDIUM y sin `anomaly_alert`**
(`service.py:296` y `profiler.py:280-283`).

Medido sobre `val_confirm` (3.064 filas): el **6,79 %** de las transacciones
queda fuera del historial que el servicio usaría para la velocity siguiente. Y
el filtro **no es neutro**: elimina precisamente las **ráfagas**, que son las de
riesgo alto y las que la ventana de 5 minutos existe para detectar.

Medición directa (se define ráfaga como una transacción del mismo usuario
precedida por otra suya en menos de 300 segundos), sobre las 3.064 filas de
`val_confirm` con score de `e18`:

| Magnitud | Valor |
|---|---|
| Filas que son ráfaga | 56 (1,83 %) |
| Ráfagas con riesgo alto (score >= 0,25) | **78,57 %** |
| No ráfagas con riesgo alto | 5,45 % |
| Razón ráfaga / no ráfaga | **14,4×** |
| Score medio de las ráfagas | 0,6775 |
| Score medio del resto | 0,0676 |
| Ráfagas dentro de la cola de riesgo alto | 44 de 208 (**21,15 %**) |
| Tasa de fraude de las ráfagas | **96,43 %** |
| Tasa de fraude del resto | 3,39 % |

La lectura es inequívoca y es la más grave de esta sección: **la protección
contra el envenenamiento del perfil (no actualizar con transacciones de riesgo
alto) borra del historial de velocity el 78,6 % de las ráfagas**, y las ráfagas
son el 96,4 % de fraude y la cuarta parte de la cola de riesgo alto. Es decir:
**la velocity que el servicio calcula es selectivamente ciega al escenario que
las ráfagas describen**, precisamente en el subconjunto donde la señal tiene
todo su valor. No es un desajuste estadístico menor: es una supresión
sistemática y direccional.

#### B.2.4 El historial de serving está truncado a 200 entradas por usuario

**VERIFICADO.** `UserProfile._max_recent = 200`. El batch no tiene ese tope.
Con el dataset actual la truncación no se activa (0 usuarios en el tope;
longitud media 7,16), pero es un **límite duro** que se alcanza en cuanto un
usuario activo satura su buffer, y entonces la ventana de 24 h de serving
puede no coincidir con la de entrenamiento.

#### B.2.5 La velocidad no es reproducible en la evaluación del laboratorio, pero sí lo es en el servicio: el problema es la selección de features, no la posibilidad

**VERIFICADO.** En `val_select`/`val_confirm` del laboratorio, la velocidad se
calcula con **solo el training set como historial** (`train.py:126-127`), de
modo que las seis features valen cero en casi toda la validación: solo **10 de
15.318** filas (0,065 %) tienen `tx_count_24h` distinto de cero, frente al
**8,39 %** del dataset completo. El hueco temporal entre el fin del training y
el inicio de la validación (15,77 días en la partición del laboratorio) hace
que la ventana de 24 h no pueda contener dos transacciones.

Eso significa que **la decisión de eliminar velocity se tomó sobre features que
eran constantes cero en el conjunto de evaluación**, no sobre features
midiendo mal. El servicio, en cambio, **sí** puede calcular velocity real
sobre tráfico vivo. El defecto está en el diseño de la evaluación y en la
selección de la ablación, no en la arquitectura de datos.

#### B.2.6 `e18` no elimina la familia velocity: conserva tres features de 24 horas

**VERIFICADO.** La configuración de `e18` excluye `tx_count_5min`,
`tx_count_1h`, `amount_sum_1h`, `is_duplicate_candidate` y las tres target
encodings. **Conserva** `tx_count_24h`, `unique_merchants_24h` y
`unique_countries_24h`: tres features que dependen del mismo historial vivo
de 24 horas. La caracterización de `e18` como «arquitectura sin velocity» es
inexacta: es «arquitectura sin velocity de corto horizons». En el servicio,
esas tres features siguen requiriendo el historial que el estado persistente
no tiene tras un reinicio.

### B.3 Persistencia del estado

#### B.3.1 El estado publicado es el perfil congelado del training set

**VERIFICADO.** `behavior_profiles.pkl` contiene 4.995 perfiles con
`tx_count` entre 1 y 19 (media 7,16, mediana 7) y un perfil global con 35.740
transacciones, 20 países, 5.613 dispositivos y 500 comercios. Son los perfiles
del *training set*: es estado de entrenamiento publicado como si fuera estado
de servicio.

#### B.3.2 El 16,7 % de los usuarios está en cold start desde el primer segundo

**VERIFICADO.**

| Magnitud | Valor |
|---|---|
| Usuarios en el artefacto | 4.995 |
| Usuarios con `tx_count < 5` (cold start) | **836 (16,74 %)** |
| Usuarios en el dataset sin ningún perfil | 4 de 4.999 (0,08 %) |
| Cold start efectivo en `val_test` | **801 de 4.759 (16,83 %)** |
| Bytes de estado por usuario | 681,3 |

El modelo se despliega con **uno de cada seis usuarios** en el régimen
`cold_start` que el propio laboratoriofia que degrada la decisión (auditoría #2,
`D-09`; auditoría #4, shift de cold start).

#### B.3.3 Tras un reinicio limpio el servicio arranca y responde, pero sin estado

**VERIFICADO.** Con el release sin `behavior_profiles.pkl`, el servicio arranca
y responde: `is_cold_start` pasa a `True`, `behavioral_deviation` a `0,0` y la
`fraud_probability` de la transacción de prueba cambia de 0,0130 a 0,0163. **El
re reinicio no es detectable desde fuera**: el único síntoma es una línea de
consola.

#### B.3.4 Con dos réplicas, el estado diverge y el fichero no lo resuelve

**VERIFICADO.** Cada instancia mantiene su propio diccionario en memoria. La
última escritura gana: lo que una réplica aprendió y la otra no, se pierde al
releer el fichero. No existe versionado optimistic, niCompare-and-swap, ni
registro de eventos que permita recomponer el estado. En un despliegue con
replicación, la misma transacción del mismo usuario recibe un contexto
distinto según la réplica que la atienda.

#### B.3.5 El estado crece con el uso y se reescribe entero en cada guardado

**VERIFICADO.** La reescritura es **determinista en contenido**: recargar y
volver a guardar sin cambios produce un fichero byte a byte idéntico
(delta 0). Pero el tamaño crece con el historial retenido: tras 500
predicciones concentradas en un usuario (buffer de 200 entradas saturado), el
fichero pasa de 3.403.042 a 3.535.808 bytes (+132.766). Con la media actual de
7,16 entradas por usuario y el tope de 200, el estado de un despliegue maduro
es de un orden de magnitud mayor que el publicado. Cada guardado serializa
**todo** el estado: **62,9 ms** medidos con el release actual, y el coste
crece con el número de usuarios.

### B.4 Velocity: eliminación frente a estado persistente

#### B.4.1 ¿Es eliminar la velocity la única opción viable?

**No, y la pregunta está mal planteada.** Con **los datos sintéticos
actuales** y **la arquitectura de evaluación actual**, eliminar velocity es la
única opción *barata*: las features son constantes cero en la validación, así
que medirlas no aporta señal. Pero la afirmación «la velocity no es
reproducible en serving» es **falsa**: `service.py:164-180` la calcula a partir
de `profile.recent_timestamps`, y el estado persiste. Lo que no es reproducible
es (a) la **semántica exacta** —el historial filtrado por riesgo— y (b) la
**ventana de 24 h** cuando el estado no existe o está truncado.

#### B.4.2 Qué arquitectura sí reproduciría la velocity

**VERIFICADO por análisis del código.** La estructura actual
(`UserProfile.recent_timestamps`, tope 200, dentro del pickle de perfiles) no
basta, por cinco razones independientes:

1. El perfil solo guarda transacciones LOW/MEDIUM; el batch guarda todas.
2. El perfil se trunca a 200 entradas.
3. El perfil se pierde al reiniciar, o se persiste en el directorio
   versionado, que es el defecto de fondo.
4. Con varias réplicas, cada una tiene su propio perfil.
5. **No hay registro de eventos**: al perder el estado no hay forma de
   reconstruir una ventana de 24 h exacta.

La arquitectura que sí reproduciría la ventana de velocity es un **registro de
eventos por usuario, append-only y con marca de tiempo, separado del perfil
conductual agregado**, consultable por ventana y con retención de al menos 24
horas (preferiblemente 7 días). El perfil conductual seguiría siendo un
agregado; el registro de eventos sería el substrate de la velocity. Con ese
registro, la semántica de batch (contar todas las transacciones previas) y la
de serving (contar las que el servicio retiene) se pueden **igualar
explícitamente**, que es la decisión que hoy no está tomada.

#### B.4.3 Lo que sí se pierde al eliminar velocity

**VERIFICADO.** En el dataset, las features de velocity no son constantes: en
el conjunto completo, `tx_count_24h` es distinto de cero en el **8,39 %** de
las transacciones y `tx_count_5min` en el **2,12 %**; los valores llegan hasta
6 y 5 respectivamente. La auditoría #2 ya había medido que la semántica online
de `tx_count_5min` alcanza PR-AUC 0,4012 en el servicio. Eliminar velocity
por el hecho de que sea constante **en la partición de evaluación** descarta
una señal con capacidad discriminante real.

### B.5 Latencia, capacidad y recuperación operativa

#### B.5.1 La decisión antifraude cuesta 121 a 173 ms de mediana

**VERIFICADO.** Tres mediciones independientes sobre copias del release, en la
misma máquina:

| Medición | p50 | p95 | máximo |
|---|---|---|---|
| Corrida 1 (300 predicciones) | 172,98 ms | 198,53 ms | 288,98 ms |
| Corrida 2 (300 predicciones) | 170,98 ms | 252,49 ms | 337,51 ms |
| Corrida 3 (150 predicciones) | 121,44 ms | 178,40 ms | — |

El presupuesto razonable para una decisión antifraude en línea es de **50 ms**.
El servicio lo supera por un factor de 2,4 a 3,5 en la mediana.

#### B.5.2 El 62 % de la latencia es `pandas.to_datetime` elemento a elemento

**VERIFICADO.** `cProfile` sobre 60 predicciones (13,697 s acumulados):

| Función | Tiempo acumulado | % del total | Observaciones |
|---|---|---|---|
| `pandas.to_datetime` | 8,466 s | **61,8 %** | **4.710 llamadas = 78,5 por predicción** |
| `_count_recent_transactions` (`deviation.py:155`) | 7,276 s | **53,1 %** | Un `to_datetime` por entrada del historial |
| `get_behavioral_features` | 7,410 s | 54,1 % | Envuelve al anterior |
| `IsolationForest.score_samples` | 2,678 s | 19,6 % | 100 árboles sobre 1 fila, con sobrecarga de `joblib` |
| `FraudExplainer.explain` (SHAP) | — | ~5 % | `TreeExplainer` por llamada |
| `fraud_model.predict_proba` | — | ~5 % | |
| `build_feature_vector_inference` | — | ~5 % | |

El patrón es inequívoco: el código convierte **una a una** las cadenas ISO-8601
del historial. Con un solo `pd.to_datetime(lista)` o con timestamps ya nativos
en el perfil, esa fracción desaparece.

#### B.5.3 El coste del profiler es lineal en el historial retenido

**VERIFICADO.** Coste de un cálculo de features conductuales según el número de
entradas retenidas:

| Entradas en el buffer | Coste por cálculo |
|---|---|
| 10 | 9,24 ms |
| 50 | 41,06 ms |
| 100 | 83,16 ms |
| 200 | **153,49 ms** |

Un usuario activo satura las 200 entradas y multiplica por 16 el coste de esa
parte de la decisión. El mismo perfil es, a la vez, la fuente de las features
y el principal coste del servicio.

#### B.5.4 Otros costes de la ruta de decisión

**VERIFICADO.** `encoder.transform` sobre **una fila**: **6,42 ms** de
sobrecoste de `pandas`. Bucle de `is_duplicate_candidate`: **6,64 ms** con 97
entradas (un `pd.to_datetime` por elemento). Carga del servicio desde el
release: **2,17 a 2,23 s**. Guardado periódico del estado: **62,9 ms** en el
hilo de la petición.

#### B.5.5 La fusión de riesgo no es el cuello de botella

**VERIFICADO.** Coste aislado por componente: el Isolation Forest aporta
**7,69 ms** de mediana; un meta-modelo logístico de tres entradas,
**0,177 ms**. Cualquier candidato de fusión (s06 o s08) añade un coste
**marginal** frente a los 121-173 ms del servicio. **Elegir `s06` o `s08` no
resuelve el problema de latencia**; resolverlo requiere atacar el estado.

#### B.5.6 El servicio es de un solo proceso y bloquea el bucle de eventos

**VERIFICADO por lectura del código.** `predict` es `async def` y ejecuta
trabajo síncrono y bloqueante. `uvicorn.run(...)` se invoca sin `workers`, de
modo que hay un solo proceso y un solo bucle de eventos: **una predicción a la
vez**. Con una mediana de 121-173 ms, la capacidad máxima del proceso es de
**entre 5 y 8 decisiones por segundo**, con independencia de los núcleos
disponibles. Una ráfaga de 100 transacciones se sirve en 12 a 17 segundos.

#### B.5.7 El backend falla en abierto y el modelo no es el único punto de fallo

**VERIFICADO.** Timeouts: 2.000 ms de conexión, 5.000 ms de lectura, un
reintento con 500 ms de espera. Ante `MLServiceException`, la transacción se
guarda con `analysis_status = FAILED`, **sin análisis y sin alerta**, y se
devuelve `PENDING_ANALYSIS`. La detección de fraude y la generación de alerta
dependen por completo de la disponibilidad del servicio ML, sin control
compensatorio.

### B.6 Pruebas, reproducibilidad y trazabilidad

#### B.6.1 La suite de integración no aísla el estado: muta el release que valida

**VERIFICADO.** `tests/conftest.py` solo manipula `sys.path`: no hay ninguna
fixture que copie los artefactos a un directorio temporal, ni que redirija la
ruta de persistencia. `test_train_serve_parity.py` y
`test_normal_transaction.py` cargan `FraudDetectionService.load(version="3.0.0")`
sobre el release real, lo que registra el hook `atexit` que escribe el estado
mutado en `artifacts/3.0.0/behavior_profiles.pkl` al terminar el proceso.

Dos consecuencias, ambas registradas en `INC-001`:

1. **El resultado de las pruebas depende del orden de ejecución.** Con el
   artefacto restaurado, la suite pasa (214 en verde); con el profiler
   contaminado, fallan pruebas por `behavioral_deviation = 0,125` e
   `is_cold_start = False`. El defecto no estaba en el código: estaba en el
   estado.
2. **La suite no es idempotente**: ejecutarla deja el repositorio en un
   estado distinto del de partida, y el digest resultante no es determinista
   (registrado en `INC-001` como `5317d108...`).

#### B.6.2 Los tests de paridad no verifican la paridad que dice verificar

**VERIFICADO.** `test_train_serve_parity.py` comprueba la paridad de velocity
sobre un **historial sintético de 10 transacciones** y la paridad
conductual sobre las mismas 10. Comprueba que `compute_behavioral_features` y
`compute_velocity_for_inference` coinciden **con la misma fuente de datos**;
no comprueba que el servicio y el entrenamiento produzcan el mismo vector a
partir del **estado real**. La clase `TestDeterminism` compara dos instancias
del servicio cargadas del mismo release, lo que trivially produce el mismo
resultado. **Ninguna prueba compara la salida del servicio con la salida de
`train.py` sobre las mismas transacciones**, que es la definición operativa de
paridad.

#### B.6.3 El laboratorio no está versionado

**VERIFICADO.** `git ls-files fraud_detection_ml/experiments/` devuelve **cero**
ficheros. La regla `experiments/*` en `.gitignore` excluye el directorio
completo y hace inoperante la excepción `!experiments/lab_configs/`. Las 34
corridas, sus predicciones, sus métricas y sus configuraciones **no están en
el repositorio**. `docs/ml/` solo tiene versionados tres documentos
(`datos-y-features.md`, `entrenamiento-y-evaluacion.md`,
`inferencia-y-scoring.md`); los informes de estudio no lo están.

#### B.6.4 Lo que sí está versionado y sí es reproducible

**VERIFICADO.** El dataset tiene integridad comprobable:
`synthetic_transactions.csv.md5` = `18d8dbac66c90eee9a31ade4a500c85d`, que
**coincide** con el MD5 real del fichero, y `metadata.json` registra además
el SHA-256, la semilla (42), la versión del generador (1.0.0) y la versión de
numpy. El generador es determinista (`np.random.RandomState(seed)` con
semilla 42). El release publicado está versionado y su digest coincide con el
estado del commit. **El insumo de datos es reproducible y está verificado; la
evidencia del estudio, no.**

---

## C. Problemas potenciales que necesitan verificación

Estos puntos **no** están comprobados: son hipótesis con una prueba concreta
asignada. Se listan con su método de verificación para que puedan cerrarse.

| Id | Hipótesis | Por qué puede importar | Cómo verificarla |
|---|---|---|---|
| PV-01 | El `anomaly_score` publicado no es comparable con el que consumió el estudio de fusión | `FraudAnomalyDetector` normaliza con el rango del training (`score_min`/`score_max`); el detector del estudio se reentrenó dentro del laboratorio | Recargar el `anomaly_model.joblib` publicado y comparar su distribución con la de `signals_val.csv` del estudio |
| PV-02 | El Isolation Forest publicado está entrenado sobre un vector de features distinto del que el servicio le entrega | `service.py:250-252` reconstruye el subconjunto de columnas por nombre, no por contrato versionado | Comparar `anomaly_model.feature_names_in_` con el subconjunto que el servicio construye en runtime |
| PV-03 | Las explicaciones (SHAP) del release describen el modelo base y no el modelo efectivo en `e18`/`s08` | El explicador se inicializa con `self._fraud_model` y `MODEL_FEATURES` (25) | Instalar `e18` y verificar que `explanation_source` cambia o que las explicaciones siguen nombrando features inexistentes |
| PV-04 | El encoder publicado aplica target encodings OOF en entrenamiento y media global en inferencia, con una diferencia de escala no medida | `FraudEncoderTransformer.fit_transform` usa `StratifiedKFold`, mientras `transform` usa el mapeo completo | Comparar la distribución de las tres columnas codificadas entre train e inferencia |
| PV-05 | El `behavioral_deviation` publicado se calculó con una ventana de 30 días que el código no implementa | `deviation.py:127` cuenta con `days=30` sobre `recent_timestamps`, no sobre una ventana temporal real | Reconstruir el feature sobre un historial conocido y comparar con el valor persistido |
| PV-06 | El perfil global publicado tiene 5.613 dispositivos y puede marcar como «nuevo» un dispositivo real | El perfil global se usa en cold start, donde las banderas se fuerzan a 0 | Contar cuántos dispositivos del dataset están ausentes del perfil global |
| PV-07 | El truncamiento a 200 entradas es alcanzable en usuarios activos reales | En el dataset actual la media es 7,16 y el máximo 19 | Medir la distribución de transacciones por usuario en 24 h sobre tráfico real |
| PV-08 | El modelo desplegado no está calibrado en el régimen de servicio | `metrics.json` declara PR-AUC 0,8061 con `threshold_used` 0,1474, valor que **no** es el umbral operativo vigente (0,50) | Recalcular Brier y ECE sobre tráfico real con etiquetas maduras |
| PV-09 | El comportamiento ante reloj skew o transacciones fuera de orden rompe la ventana de velocity | `compute_velocity_for_inference` filtra por `timestamp < current_timestamp`; el buffer no se ordena | Inyectar transacciones con timestamp futuro y medir el efecto en el score |
| PV-10 | El `is_duplicate_candidate` en serving solo mira la última coincidencia dentro de 60 segundos, mientras el training lo define sobre otra ventana | `service.py:185-193` frente a la definición de la feature en entrenamiento | Comparar ambos criterios sobre el dataset |
| PV-11 | El fallo silencioso ante artefacto ausente no es detectable por los consumidores | El DTO no transporta el estado de degradación | Revisar el contrato `PredictionOutput` y el adaptador del backend |
| PV-12 | El modelo del `pipeline.yaml` publicado (25 features con target encodings) no es el mismo que el de `artifacts/3.0.0` | `metrics.json` del release declara Brier/PR-AUC distintos de los de `e01` | Comparar `fraud_model.joblib` con el modelo de `e01` y con `config.yaml` |
| PV-13 | La ausencia de `scaler.joblib` implica que el modelo publicado se entrenó sin escalar, pero el `train.py` actual escala | `service.py:120-121` imprime «Scaler not found. Skipping scaling.» | Comparar el `train.py` del commit que generó el release con el del working tree |
| PV-14 | El proceso de revisión genera etiquetas solo para HIGH/CRITICAL, lo que sesga cualquier métrica de calibración | `AlertService.java:70` | Construir el sesgo cuantitativo sobre un mes de datos de revisión reales |

---

## D. Dependencias de cada candidato

### D.1 `e18` (modelo base, sin fusión)

| Dimensión | Coste de integración |
|---|---|
| **Artefactos** | `model.joblib` (LightGBM, 19 features), `encoder.joblib`, `imputer.joblib`, `behavior_profiles.pkl`, `train_velocity_history.csv`, `feature_config.json`, `thresholds.json`. **7 ficheros**, de los cuales el estado vivo es el mayor |
| **Dependencias de código** | `build_feature_vector_inference` debe producir 19 columnas; el camino de encoding debe dejar de emitir las tres target encodings; `is_cold_start` debe entrar en el vector; el Isolation Forest debe reentrenarse sobre las 19 o retirarse del camino de decisión |
| **Latencia** | **Reduce** la latencia: el modelo es más pequeño y desaparecen las tres target encodings (6,42 ms de encoder) y el bucle de duplicados (6,64 ms) |
| **Memoria** | Reduce: sin encoder de target encodings, sin `is_duplicate_candidate` |
| **Recuperación ante fallos** | Se mantiene el problema de fondo: el estado sigue siendo un fichero único reescrito in situ |
| **Versionado** | Exige un release nuevo con su propio contrato de features; el actual `artifacts/3.0.0` es incompatible |
| **Trazabilidad** | Favorable: las features eliminadas son las que la auditoría #2 marcó como/degradas o no reproducibles |
| **Complejidad operativa** | Media: un contrato de features nuevo que el código de serving debe conocer y versionar |
| **Bloqueante** | **El umbral de coste de `e18` (0,141314) cae en la banda MEDIUM y no genera ninguna alerta** bajo `critical = 0,50`. Con los umbrales vigentes, `e18` no produce alertas |

### D.2 `e18 + s06` (pesos de cold start)

| Dimensión | Coste de integración |
|---|---|
| **Artefactos** | **Ninguno adicional.** La fusión es un conjunto de constantes: `w_fraud_cold = 0,70`, `w_anomaly_cold = 0,30`, `w_behavioral_cold = 0,00` |
| **Dependencias de código** | Ninguna nueva: `RiskFusionEngine` ya tiene pesos diferenciados de cold start |
| **Latencia** | **Ninguna**: el Isolation Forest ya se computa en producción para `anomaly_alert` (7,69 ms). `s06` no añade trabajo |
| **Memoria** | Ninguna |
| **Recuperación ante fallos** | Empeora: `s06` depende del Isolation Forest **sin fallback**. Si el detector falta, `anomaly_score` vale 0,0 y el peso de cold start de esa señal desaparece en silencio |
| **Versionado** | Trivial: son constantes en `configs/risk_fusion.yaml` |
| **Trazabilidad** | **Favorable**: las constantes son audibles y explicables. **Advertencia**: los pesos de cold start de producción (`configs/risk_fusion.yaml:26-28`) son **0,85/0,15/0,00**, mientras `s06` usa **0,70/0,30/0,00**: no son la misma arquitectura y la diferencia no está documentada |
| **Complejidad operativa** | **La más baja de las tres** |
| **Nota de auditoría** | El run de `s06` **no persiste ningún artefacto serializable** (solo métricas y predicciones). Es un estudio de pesos, no un modelo: eso es una ventaja (es trivialmente desplegable) y una limitación (no hay artefacto que versionar) |

### D.3 `e18 + s08` (meta-modelo logístico sobre predicciones OOF)

| Dimensión | Coste de integración |
|---|---|
| **Artefactos** | `meta_model` (coeficientes del meta-modelo), `anomaly_model.joblib` del estudio, predicciones OOF del modelo base. **El directorio de `s08` no contiene ningún `.joblib` ni `.pkl`**: los coeficientes **no están persistidos en ningún sitio** |
| **Dependencias de código** | Un meta-modelo en la ruta de serving, con su propio versionado de contrato; y la reconstrucción del OOF (3 plegues, 3 entrenamientos del modelo base) |
| **Latencia** | **Marginal**: 0,177 ms para un meta-modelo de tres entradas. No es el problema |
| **Memoria** | Marginal (los coeficientes); el coste relevante es el del Isolation Forest, ya presente |
| **Recuperación ante fallos** | **La peor**: tres entradas, ninguna con fallback. Si el Isolation Forest falta, el meta-modelo recibe un 0,0 donde esperaba una señal |
| **Versionado** | El meta-modelo debe persistirse y versionarse junto al modelo base, o el despliegue no es reproducible |
| **Trazabilidad** | **La peor de las tres**: la decisión final no la toma el modelo que se puede explicar con SHAP, sino un meta-modelo_lineal sobre tres señales. La auditoría #4 ya documentó el shift entre el régimen OOF y el de servicio (KS D = 0,7846; 84,9 % de las puntuaciones fuera del rango de entrenamiento; lift de cold start invertido de 1,091 a 0,856) y que la calibración de `s08` es la peor de los cuatro candidatos (Brier 0,04294; pendiente 0,3388) |
| **Complejidad operativa** | **La más alta**: dos niveles de modelo, un contrato de tres señales, y una dependencia del Isolation Forest que hoy no se persiste |

### D.4 Tabla comparativa

| Dimensión | `e18` | `e18 + s06` | `e18 + s08` |
|---|---|---|---|
| Artefactos nuevos | 7 (release completo) | 0 | 3 (y ninguno persistido hoy) |
| Cambios en código de serving | **Sí, obligatorios** | No | Sí |
| Latencia añadida | Negativa (menos columnas) | 0 ms | 0,177 ms |
| Memoria añadida | Negativa | 0 | Marginal |
| Fallback si falta una señal | Heredado del release | **No** | **No** |
| Persistencia del estado | Heredada (defectuosa) | Heredada | Heredada |
| Umbral compatible con `critical = 0,50` | **No** | **No** | **Sí** (único) |
| Reproducible desde el run | Sí | Sí (son constantes) | **No** (meta-modelo no persistido) |
| Explicabilidad post-hoc | Directa (SHAP del modelo) | Directa + regla de pesos | **Indirecta** (meta-modelo) |
| Complejidad operativa | Media | **Baja** | **Alta** |

### D.5 Veredicto de la Fase 5

**El coste de integración de la fusión es marginal en todos los sentidos
medibles; el coste de integración del estado es el dominante.** Añadir `s06`
o `s08` no cuesta latencia, memoria ni artefactos significativos. Lo que
cuesta es la **modificación del contrato de features** que exige `e18` y la
**persistencia del estado**, que es común a los tres.

La decisión entre los tres candidatos **no debe tomarse con el criterio de
coste de la auditoría #5**, porque esa auditoría concluyó que las diferencias entre
ellos no son separables estadísticamente (márgenes de $0 a $360 frente a una
resolución de $419). Debe tomarse con criterios de arquitectura: complejidad,
trazabilidad, acoplamiento con el OOF y compatibilidad con el umbral operativo.

---

## E. Medidas necesarias antes del despliegue

Ordenadas por criticidad. **E-1 a E-4 son bloqueantes**: sin ellas, el
sistema no debe recibir tráfico real de antifraude.

### E.1 Separación de modelo y estado (bloqueante)

| Id | Medida | Justificación |
|---|---|---|
| **E-01** | Mover la persistencia del estado a un directorio **fuera** del release versionado (por ejemplo `var/state/<version>/`) y hacer que `save_profiles()` deje de escribir en `artifacts/<version>/` | Es la causa raíz de `INC-001` y de la corrupción concurrente. Convierte el release en inmutable de hecho |
| **E-02** | Sustituir el pickle por una escritura **atómica** (fichero temporal + `os.replace`) con número de versión, y añadir un lock entre procesos para el caso multi-réplica | Elimina la corrupción por escritura concurrente y el truncado por terminación abrupta |
| **E-03** | Añadir un **registro de eventos** por usuario (append-only, con marca de tiempo, retención >= 7 días) separado del perfil agregado | Sin registro de eventos no hay estado compartido entre réplicas ni reconstrucción de la ventana de 24 h. Es la pieza que hace posible la velocity y la estado multi-instancia |
| **E-04** | Decidir y documentar la **semántica del historial**: si la velocity cuenta todas las transacciones o solo las retenidas por riesgo | Hoy batch y serving cuentan cosas distintas (6,79 % de diferencia). Es una decisión de producto, no un detalle de implementación |

### E.2 Contrato de features y paridad

| Id | Medida | Justificación |
|---|---|---|
| **E-05** | Publicar un **contrato de features versionado** (`feature_contract.json`) que sea la única fuente de verdad del vector del modelo, del Isolation Forest y de las explicaciones; el código lo lee y valida al arrancar | Hoy el contrato está implícito en tres sitios (código, `feature_config.json`, `MODEL_FEATURES`) y ya divergen |
| **E-06** | Añadir una prueba de **paridad real**: la misma transacción, procesada por `train.py` y por el servicio, debe producir el mismo vector y el mismo score | Las pruebas actuales comparan funciones, no sistemas |
| **E-07** | Convertir `is_cold_start` en una entrada real del modelo o **dejar de usarlo como criterio de selección de modelo** | `e17` lo identificó como la pieza que hace funcionar la arquitectura; hoy no llega al modelo desplegado |
| **E-08** | Ejecutar las pruebas de integración sobre una **copia temporal** de los artefactos, con el digest del release verificado antes y después de la suite | La suite no debe poder mutar el release; es lo que desapareció en `INC-001` |
| **E-09** | Versionar `experiments/` (al menos `lab_configs/` y las métricas de las corridas), corrigiendo la regla de `.gitignore` para que la excepción surta efecto | Sin la evidencia versionada, «reproducible» significa «reejecutable», no «verificable» |

### E.3 Latencia y capacidad

| Id | Medida | Justificación |
|---|---|---|
| **E-10** | Eliminar las conversiones `pd.to_datetime` elemento a elemento (convertir el historial a `numpy.datetime64` en el perfil y vectorizar `_count_recent_transactions` y el bucle de duplicados) | Elimina el 62 % de la latencia |
| **E-11** | Sustituir la llamada por fila al Isolation Forest por un **scoring por lotes** o un detector de coste reducido | 19,5 % de la latencia actual |
| **E-12** | Sustituir el `encoder.transform` sobre una fila por una **consulta directa a los mapas de encodings** | 6,42 ms por decisión |
| **E-13** | Fijar un **objetivo de latencia medido** (p50 y p95) y un test de carga que lo verifique en CI | Hoy no existe ningún presupuesto de latencia ni prueba de carga |
| **E-14** | Ejecutar el trabajo bloqueante en un **pool de hilos** o desacoplar el endpoint con una cola, y definir la política de concurrencia | El servicio sirve una predicción a la vez |

### E.4 Operación, observabilidad y etiquetas

| Id | Medida | Justificación |
|---|---|---|
| **E-15** | Exponer en `/metrics` (o en un endpoint de observabilidad) cold start, cobertura de señales, distribución continua del score y **contadores de degradación** (artefacto ausente, fallback aplicado) | Hoy una degradación silenciosa es indistinguible del funcionamiento normal |
| **E-16** | Implementar el **ciclo de monitorización** con etiquetas tardías: ventana de madurez, unión transacción-etiqueta por cohorte temporal y recálculo de Brier, ECE y prevalencia | Sin esto no hay forma de saber si el modelo se degrada |
| **E-17** | Definir la **fuente de la etiqueta** (chargeback, decisión de analista, o ambas) y su cobertura, sabiendo que la decisión de analista solo existe para HIGH/CRITICAL | Sin fuente de etiquetas no hay calibración ni prevalencia fiables |
| **E-18** | Implementar las cuatro detecciones de drift solicitadas: data drift sobre las features de entrada, concept drift sobre la distribución de scores, calibration drift sobre Brier/ECE por cohorte, y cambio de prevalencia | Es la Fase 6 del encargo |
| **E-19** | Definir la **política de fallo**: hoy el backend falla en abierto y sin alerta | Un despliegue antifraude necesita saber qué ocurre cuando el modelo no está |
| **E-20** | Medir el **volumen de falsos positivos** con la definición acordada (decisiones `FALSE_POSITIVE` sobre el total de alertas revisadas) y publicarlo junto al volumen de alertas | Es el indicador que la auditoría #5 identificó como el que decide el valor del sistema |
| **E-21** | Instrumentar la **degradación de las señales auxiliares**: fracción de transactions con `anomaly_score` a 0 por falta de detector, distribución de `behavioral_deviation`, y fraction de cold start | Una señal auxiliar que deja de contribute cambia la decisión sin aviso |
| **E-22** | Validar el **cold start** de forma operativa: tasa real, comparación con el 16,74 % del release, y transición a warm start | El 16,7 % de cold start es el mayor desacuerdo entre entrenamiento y servicio |

### E.5 Decisiones de producto pendientes

| Id | Medida | Justificación |
|---|---|---|
| **E-23** | Reconciliar la **regla de decisión de producción** con la del laboratorio: los umbrales de banda o el umbral de coste | El punto de operación coste-óptimo de `e18` y `s06` no genera ninguna alerta |
| **E-24** | Medir la **relación de costos real** (tiempo de revisión por alerta, montos de fraude) antes de fijar umbrales | La auditoría #5 concluyó que el orden entre candidatos depende de constantes sin origen |
| **E-25** | Decidir el **candidato** con criterios no económicos (complejidad, trazabilidad, acoplamiento con el OOF) | Las diferencias de coste no son separables estadísticamente |

---

## F. Checklist de preparación productiva

Estado a 2026-11-12 sobre el estado real del repositorio.

### F.1 Inmutabilidad y despliegue

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 1 | El release se valida por digest contra una fuente de verdad externa | **Ausente** | `fingerprint_tree` existe pero solo se usa como pragma de laboratorio |
| 2 | El release no contiene estado runtime | **Ausente** | `behavior_profiles.pkl` (86,8 % del release) es estado |
| 3 | El estado se persiste fuera del directorio versionado | **Ausente** | `service.py:79` apunta a `artifacts/<version>/` |
| 4 | La escritura del estado es atómica | **Ausente** | `profiler.py:309-310` escribe in situ |
| 5 | La escritura del estado está serializada entre procesos | **Ausente** | No hay lock; 231/240 lecturas corruptas medidas |
| 6 | La carga del servicio verifica la integridad de lo que carga | **Ausente** | `load()` no comprueba ningún digest |
| 7 | Un artefacto ausente o corrupto detiene el servicio o se hace visible | **Ausente** | Matriz de B.1.4: el servicio arranca siempre salvo que falte el modelo |
| 8 | Existe rollback de versión sin arrastrar estado | **Ausente** | Estado y modelo comparten versión |
| 9 | La suite de integración no puede mutar los artefactos | **Ausente** | `atexit` + `conftest.py` sin fixtures de aislamiento |
| 10 | El versionado cubre los artefactos reales | **Parcial** | `.gitignore` declara `*.pkl`/`*.joblib` ignorados, pero los 8 ficheros de 3.0.0 están trackeados: la regla no protege lo ya versionado |

### F.2 Consistencia entre entornos

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 11 | Existe un contrato de features único y versionado | **Ausente** | Tres contratos divergentes: 25 (release), 19 (`e18`), 21 (`e13`) |
| 12 | Entrenamiento y serving construyen el mismo vector | **Parcial** | El historial de velocity difiere (filtrado por riesgo) |
| 13 | Las features dependientes de estado tienen la misma semántica en ambos | **Ausente** | 6,79 % de diferencia medida en el historial |
| 14 | Existe una prueba de paridad de extremo a extremo | **Ausente** | Las pruebas comparan funciones sobre historiales sintéticos de 10 filas |
| 15 | Las features de estado sobreviven a un reinicio | **Ausente** | Sin estado: velocity = 0 y 100 % de cold start |
| 16 | El modelo desplegado y el evaluado comparten contrato | **Ausente** | `e18` no es servible con el código actual |

### F.3 Persistencia y escalado

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 17 | El estado es compartido entre réplicas | **Ausente** | Cada proceso tiene su copia en memoria |
| 18 | El estado sobrevive al reinicio sin pérdida de historial | **Parcial** | Se persiste, pero en el directorio versionado y con corrupción demostrada |
| 19 | El estado tiene control de versión | **Ausente** | `profile_version` existe por usuario, no para el conjunto |
| 20 | El estado está acotado en tamaño | **Parcial** | Tope de 200 por usuario; el conjunto crece sin límite |
| 21 | El servicio escala horizontalmente | **Ausente** | Un proceso, un bucle de eventos, una predicción a la vez |
| 22 | Existe una política de concurrencia definida | **Ausente** | El `MetricsCollector` se documenta para varios workers que no existen |
| 23 | La carga del estado es viable a escala | **Parcial** | 2,2 s con 4.995 usuarios; 681,3 bytes por usuario |

### F.4 Rendimiento

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 24 | Existe un objetivo de latencia de la decisión | **Ausente** | No hay presupuesto definido ni prueba de carga |
| 25 | La latencia medida cumple el presupuesto antifraude en línea | **No** | p50 de 121 a 173 ms frente a 50 ms de objetivo |
| 26 | El guardado del estado no está en el camino crítico | **No** | 62,9 ms cada 100 peticiones, en el hilo de la petición |
| 27 | El trabajo de la decisión no bloquea el bucle de eventos | **No** | `async def` con trabajo síncrono |
| 28 | Existe un presupuesto de memoria y su medida | **Parcial** | El estado es lineal en usuarios; el resto del release es marginal |

### F.5 Observabilidad

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 29 | Se mide data drift | **Ausente** | Ningún proceso |
| 30 | Se mide concept drift | **Ausente** | Ningún proceso |
| 31 | Se mide calibration drift | **Ausente** | Ningún proceso |
| 32 | Se mide el cambio de prevalencia | **Ausente** | No hay etiquetas de fraude |
| 33 | Se mide la distribución de `risk_score` | **Parcial** | Solo la distribución por banda en `/metrics` |
| 34 | Se mide el volumen de falsos positivos | **Ausente** | El dato existe en `alerts.decision` y no se agrega |
| 35 | Se mide el cambio en cold start | **Parcial** | `is_cold_start` se persiste por análisis; no se agrega ni se publica |
| 36 | Se mide la degradación de las señales auxiliares | **Ausente** | Los fallbacks no se cuentan |
| 37 | Las etiquetas llegan tarde y hay un mecanismo para reevaluar | **Ausente** | No hay columna de etiqueta ni proceso de ingesta |
| 38 | Hay alertas sobre degradación | **Ausente** | Ninguna |
| 39 | Existe trazabilidad de la decisión por transacción | **Parcial** | `fraud_analyses` persiste el análisis; SHAP explica el modelo base, no el meta-modelo |

### F.6 Pruebas y reproducibilidad

| # | Ítem | Estado | Evidencia |
|---|---|---|---|
| 40 | Las pruebas son aisladas del estado | **No** | Mutan el release |
| 41 | Las pruebas son idempotentes | **No** | El digest tras la suite no es determinista (`INC-001`) |
| 42 | Existe una prueba de que los artefactos no cambian durante la suite | **Ausente** | El laboratorio sí la tiene; la suite no |
| 43 | La evidencia del laboratorio está versionada | **No** | 0 ficheros de `experiments/` en Git |
| 44 | El insumo de datos tiene integridad verificable | **Sí** | MD5 y SHA-256 coinciden con `metadata.json` |
| 45 | El generador de datos es determinista | **Sí** | `RandomState(42)` |
| 46 | El test split está sellado y no se ha materializado | **Sí** | 34 corridas con `test.status = sealed`; 0 filas leídas por esta auditoría |

### F.7 Resultado del checklist

| Bloque | Ítems | Cumplidos | Parciales | No cumplidos |
|---|---|---|---|---|
| Inmutabilidad y despliegue | 10 | 0 | 1 | 9 |
| Consistencia entre entornos | 6 | 0 | 1 | 5 |
| Persistencia y escalado | 7 | 0 | 3 | 4 |
| Rendimiento | 5 | 0 | 1 | 4 |
| Observabilidad | 11 | 0 | 3 | 8 |
| Pruebas y reproducibilidad | 7 | 3 | 0 | 4 |
| **Total** | **46** | **3 (6,5 %)** | **9 (19,6 %)** | **34 (73,9 %)** |

Los tres ítems cumplidos son precisamente los tres que no dependen del
servicio: integridad del dataset, determinismo del generador y sellado del
test split. **Todos los ítems que dependen del servicio de inferencia están
sin cumplir o parcialmente cumplidos.**

---

## 2. Conclusión: ¿laboratorio reproducible u operación antifraude real?

### 2.1 Eje 1 — Reproducibilidad como laboratorio experimental

**Veredicto: reproducible, con una salvedad grave sobre la evidencia.**

Lo que el laboratorio hace bien y esta auditoría confirma:

- **Reproducibilidad del insumo**: dataset determinista (semilla 42), con MD5 y
  SHA-256 verificados y coincidentes, generador versionado.
- **Reproducibilidad del protocolo**: semilla única y declarada (42), división
  temporal fijada, `val_select` para selección y `val_confirm` para
  confirmación, test split sellado con tres tokens de acceso
  (`require_test_access`), y 0 filas de test materializadas.
- **Reproducibilidad de la evidencia de decisión**: cada corrida persiste
  configuración, hash de configuración, entorno, SHA de Git y el digest de los
  artefactos de producción antes y después; el guard **detectó** la mutación y
  **abortó** el estudio, de modo que **ningún resultado contaminado fue
  aceptado**.
- **Trazabilidad del análisis**: la decisión `s08` sobre OOF, la calibración y
  las métricas de cada corrida son verificables contra artefactos persistidos.

La salvedad es la de B.6.3: **las 34 corridas, sus predicciones, sus métricas
y sus configuraciones no están versionadas**. Un clon nuevo del repositorio no
puede verificar el estudio: solo puede reejecutarlo y confiar en el resultado.
En sentido estricto, el laboratorio es **reproducible pero no auditable a
posteriori**.

Y hay una segunda salvedad, más incómoda: el laboratorio protege su propio
release con un guard que el producto no tiene. La disciplina de no mutar los
artefactos existe en `src/experiment_lab/` y **no existe en
`src/inference/`**. El laboratorio es más seguro que el producto.

### 2.2 Eje 2 — Garantías para una operación antifraude real

**Veredicto: no las hay. La lista de la sección F es la respuesta.**

Los cinco argumentos que sostienen el veredicto, en orden de peso:

1. **El release no es inmutable y el estado se corrompe de forma reproducible.**
   231 de 240 lecturas corruptas bajo escritura concurrente; truncado que
   destruye el original; degradación silenciosa al 100 % de cold start. Un
   detector antifraude cuyo estado se corrompe no falla: **falla de forma
   invisible**, y falla en la dirección de menos detección.

2. **El servicio no implementa la decisión que el laboratorio optimizó.** El
   laboratorio minimiza coste; `train.py` evalúa con umbrales de banda y su
   `find_optimal_threshold` está muerto; el backend solo alerta en
   HIGH/CRITICAL. El punto de operación coste-óptimo de `e18` y `s06` no
   genera ninguna alerta. La arquitectura de producción y la del estudio toman
   **decisiones distintas sobre la misma distribución**.

3. **El estado de partida es el del entrenamiento, no el del servicio.** El
   16,74 % de los usuarios está en cold start desde el primer segundo, y las
   features de velocity valen cero hasta que el tráfico vivo reconstruye el
   historial. El modelo se despliega fuera de su régimen de entrenamiento.

4. **No hay observabilidad de degradación.** No hay drift, ni calibración, ni
   prevalencia, ni volumen de falsos positivos, ni salud de señales. No hay
   canal de etiquetas y la única fuente de verdad posible está sesgada por la
   política de alerta. **Un sistema antifraude que no puede detectar su propia
   degradación no puede operarse antifraude.**

5. **El servicio no escala ni reparte.** Un proceso, una predicción a la vez,
   estado por réplica, y un backend que falla en abierto sin generar alerta
   cuando el modelo no está.

### 2.3 Por qué las dos condiciones no se confunden

**Reproducibilidad y operatividad son propiedades de objetos distintos.**

- La **reproducibilidad** es una propiedad del *procedimiento experimental*:
  «si alguien repite el estudio con la misma semilla y el mismo código,
  obtiene los mismos números». Y eso es cierto: el estudio de 34 corridas es
  reproducible, su protocolo es auditable y sus límites están documentados
  con honestidad (el propio informe declara los costes como «no validados» y
  el test como «sellado»).
- La **operatividad** es una propiedad del *sistema desplegado*: «este proceso,
  con este estado, en esta topología, toma esta decisión en este tiempo y es
  capaz de avisar cuando deja de funcionar bien». Y eso no se sigue de la
  reproducibilidad en absoluto: un laboratorio perfectamente reproducible puede
  coexistir con un servicio que muta sus propios artefactos, que opera con
  bandas en lugar del punto optimizado, y que no puede observar su propia
  degradación.

Por eso la respuesta no es «sí o no», sino **las dos cosas, y solo una**:

> El sistema **es** reproducible como laboratorio experimental.
> El sistema **no** presenta garantías suficientes para una operación antifraude
> real.

### 2.4 La Pirámide de Despliegue

La auditoría anterior (nº 5) construyó una pirámide de despliegue en tres
niveles: *decisión adyacente* (mantener la revisión manual de la cola y no
bloquear), *decisión de riesgo* (automatizar la cola de revisión) y *decisión
de pérdida* (bloquear y actuar). La auditoría que aquí se cierra extiende esa
pirámide con un cuarto nivel, por debajo de todos: **poder desplegar el propio
servicio**. Hoy el sistema está en el primer nivel y tiene problemas en el
segundo; pero no puede pasar al segundo nivel mientras el release sea
escribible por el propio servicio que lo sirve.

### 2.5 Qué cambiaría el veredicto

El veredicto no depende de mejorar los modelos. Depende de **cinco decisiones
de ingeniería**, todas en la sección E:

1. Que la persistencia del estado salga del release y sea atómica y
   versionada (E-01, E-02).
2. Que exista un registro de eventos por usuario, con lo que el estado deja de
   ser un fichero local de un proceso (E-03).
3. Que exista un contrato de features único y una paridad de extremo a
   extremo verificada (E-05, E-06).
4. Que exista observabilidad de degradación y un canal de etiquetas (E-15 a
   E-22).
5. Que la regla de decisión de producción se reconcile con la del laboratorio
   (E-23).

Sin ellas, la respuesta a la pregunta del encargo es la del apartado 2.3: es
un laboratorio reproducible y verificable, y **no** un sistema preparado para
operar antifraude real.

---

## Anexo A — Índice de hallazgos

### A.1 Riesgos de arquitectura

| Id | Riesgo | Clasificación |
|---|---|---|
| AR-01 | Modelo y estado runtime comparten directorio, versión y ciclo de vida | VERIFICADO |
| AR-02 | El estado se persiste con un mecanismo no atómico y sin sincronización | VERIFICADO |
| AR-03 | El estado no se comparte entre réplicas | VERIFICADO |
| AR-04 | Toda degradación del preprocesado es silenciosa | VERIFICADO |
| AR-05 | Las features de velocity dependen de un estado distinto del de entrenamiento | VERIFICADO |
| AR-06 | El estado de partida del release es el perfil congelado del entrenamiento | VERIFICADO |
| AR-07 | La decisión antifraude tiene una latencia dominada por el estado | VERIFICADO |
| AR-08 | El endpoint es asíncrono pero el trabajo es bloqueante y síncrono | VERIFICADO |
| AR-09 | El backend falla en abierto ante indisponibilidad del modelo | VERIFICADO |
| AR-10 | No existe observabilidad de degradación | VERIFICADO |
| AR-11 | No existe canal de etiquetas; la única fuente de verdad está sesgada por la política de alerta | VERIFICADO |
| AR-12 | El candidato recomendado no es servible con el código actual | VERIFICADO |
| AR-13 | La regla de decisión de producción no es la que el laboratorio optimizó | VERIFICADO |
| AR-14 | El guard de artefactos detecta el daño, pero no lo evita | VERIFICADO |
| AR-15 | La evidencia del laboratorio no está versionada | VERIFICADO |
| AR-16 | La suite de integración muta el release que se supone que valida | VERIFICADO |

### A.2 Problemas comprobados

| Id | Problema | Clasificación |
|---|---|---|
| PR-01 | Cualquier proceso que cargue el servicio reescribe el release al terminar | VERIFICADO |
| PR-02 | `save_profiles()` es el único mecanismo que muta el release; la predicción no | VERIFICADO |
| PR-03 | El estado runtime es el 86,8 % del release | VERIFICADO |
| PR-04 | `gitignore` declara ignorados los `.pkl` y `.joblib` que ya están versionados | VERIFICADO |
| PR-05 | Sin encoder, el score cambia de 0,0003 a 0,1616 y la banda de LOW a MEDIUM | VERIFICADO |
| PR-06 | Sin Isolation Forest, `anomaly_score` pasa a 0,0 sin aviso | VERIFICADO |
| PR-07 | Sin perfiles, el 100 % de los usuarios pasa a cold start en silencio | VERIFICADO |
| PR-08 | Solo la ausencia del modelo supervisado detiene el servicio | VERIFICADO |
| PR-09 | Cuatro escritores concurrentes corrompen el estado: 231 de 240 lecturas fallidas | VERIFICADO |
| PR-10 | Un pickle truncado destruye el original y degrada el servicio al 100 % de cold start | VERIFICADO |
| PR-11 | El release, el código y `e18` tienen tres contratos de features distintos (25/19/21) | VERIFICADO |
| PR-12 | `is_cold_start` se calcula en serving pero no entra en el vector del modelo | VERIFICADO |
| PR-13 | El historial de velocity de serving excluye el 6,79 % de las transacciones por filtro de riesgo | VERIFICADO |
| PR-14 | El historial de serving está truncado a 200 entradas; el batch no | VERIFICADO |
| PR-15 | En la evaluación del laboratorio la velocity es casi siempre cero: 10 de 15.318 filas | VERIFICADO |
| PR-16 | `e18` conserva tres features de velocity de 24 horas | VERIFICADO |
| PR-17 | El estado publicado es el perfil congelado del training set | VERIFICADO |
| PR-18 | El 16,74 % de los usuarios está en cold start desde el primer segundo | VERIFICADO |
| PR-19 | Tras un reinicio limpio el servicio responde sin estado y sin señal visible | VERIFICADO |
| PR-20 | Con dos réplicas el estado diverge y el fichero no lo reconcilia | VERIFICADO |
| PR-21 | El estado se reescribe entero en cada guardado: 62,9 ms con 4.995 usuarios | VERIFICADO |
| PR-22 | La reescritura del estado es determinista en contenido (delta 0) | VERIFICADO |
| PR-23 | La latencia de la decisión es de 121 a 173 ms de mediana | VERIFICADO |
| PR-24 | El 62 % de la latencia es `pd.to_datetime` elemento a elemento (78,5 llamadas por predicción) | VERIFICADO |
| PR-25 | El coste del profiler es lineal en el historial retenido: 9,24 ms con 10, 153,49 ms con 200 | VERIFICADO |
| PR-26 | `encoder.transform` sobre una fila cuesta 6,42 ms; el bucle de duplicados, 6,64 ms | VERIFICADO |
| PR-27 | El Isolation Forest añade 7,69 ms y un meta-modelo logístico 0,177 ms | VERIFICADO |
| PR-28 | El servicio sirve una predicción a la vez y bloquea el bucle de eventos | VERIFICADO |
| PR-29 | El backend falla en abierto: sin análisis, sin alerta, sin aviso al equipo | VERIFICADO |
| PR-30 | `/metrics` no expone cold start, degradación, prevalencia ni distribución continua del score | VERIFICADO |
| PR-31 | `transactions` no tiene columna de etiqueta; la única fuente es la decisión del analista | VERIFICADO |
| PR-32 | Las alertas solo se crean para HIGH/CRITICAL: el conjunto etiquetado está sesgado por la política | VERIFICADO |
| PR-33 | `fraud_analyses` persiste todo el material de monitorización y nadie lo agrega | VERIFICADO |
| PR-34 | Las pruebas de integración mutan el release y no son idempotentes | VERIFICADO |
| PR-35 | Las pruebas de paridad no comparan servicio y entrenamiento sobre el estado real | VERIFICADO |
| PR-36 | `experiments/` no está versionado y la excepción de `.gitignore` no surte efecto | VERIFICADO |
| PR-37 | El dataset tiene integridad verificable y el generador es determinista | VERIFICADO |
| PR-38 | `e18` y `s06` no generan alerta en su punto de operación coste-óptimo | VERIFICADO |
| PR-39 | `s06` y `s08` no persisten ningún artefacto serializable | VERIFICADO |
| PR-40 | El meta-modelo de `s08` no está persistido: desplegarlo exige reejecutar el estudio | VERIFICADO |
| PR-41 | La auditoría #4 ya documentó el shift OOF-servicio de `s08` (KS D = 0,7846) | VERIFICADO |
| PR-42 | El filtro que protege al perfil borra del historial de velocity el **78,57 %** de las ráfagas (14,4× el resto), que son el **96,43 %** de fraude y el 21,15 % de la cola de riesgo alto | VERIFICADO |

### A.3 Problemas potenciales que necesitan verificación

| Id | Hipótesis | Clasificación |
|---|---|---|
| PV-01 | El `anomaly_score` publicado no es comparable con el del estudio de fusión | NO VERIFICABLE |
| PV-02 | El Isolation Forest publicado espera un vector distinto del que el servicio construye | NO VERIFICABLE |
| PV-03 | Las explicaciones describen el modelo base, no el modelo efectivo | PARCIALMENTE VERIFICADO |
| PV-04 | El encoder published usa media global en inferencia y OOF en entrenamiento | NO VERIFICABLE |
| PV-05 | `behavioral_deviation` usa una ventana de 30 días que el código no implementa | PARCIALMENTE VERIFICADO |
| PV-06 | El perfil global puede marcar como nuevo un dispositivo real | NO VERIFICABLE |
| PV-07 | El tope de 200 entradas es alcanzable en usuarios activos reales | NO VERIFICABLE |
| PV-08 | El modelo publicado no está calibrado en el régimen de servicio | NO VERIFICABLE |
| PV-09 | El reloj skew rompe la ventana de velocity | NO VERIFICABLE |
| PV-10 | `is_duplicate_candidate` usa otra ventana en serving que en entrenamiento | NO VERIFICABLE |
| PV-11 | La degradación silenciosa no es detectable por los consumidores | PARCIALMENTE VERIFICADO |
| PV-12 | El modelo publicado puede no ser el de `pipeline.yaml` ni el de `e01` | NO VERIFICABLE |
| PV-13 | El release se entrenó sin escalador y el `train.py` actual escala | PARCIALMENTE VERIFICADO |
| PV-14 | El sesgo de etiquetado cuantificable sobre la decisión del analista | NO VERIFICABLE |

---

## Anexo B — Verificaciones de cierre

| Verificación | Resultado |
|---|---|
| `artifacts/3.0.0` alterado | **No.** Digest final `af180ebed6f2ba2435a5ec99407df55d1d02bc0f4db527f91ca40f5550a51484`, idéntico al estado del commit y al `after_restore_from_git` de `INC-001`. |
| `save_profiles()` modificado | **No.** El método no fue editado; se ejercitó sobre copias en `%TEMP%`. |
| Artefactos movidos | **No.** Ningún fichero del repositorio fue movido, copiado ni renombrado. |
| Refactorizaciones | **Ninguna.** |
| Cambios de serving ejecutados | **Ninguno.** No se arrancó el servicio HTTP ni se desplegó nada. |
| `configs/` modificado | **No.** `pipeline.yaml`, `thresholds.json` y `risk_fusion.yaml` intactos. |
| Test split utilizado | **No.** 0 filas leídas. |
| Modelos entrenados, reentrenados o calibrados | **Ninguno.** Solo lectura de artefactos persistidos. |
| Umbrales modificados | **Ninguno.** Los escenarios se derivan en memoria, sin escribir nada. |
| Informes auditados modificados | **Ninguno.** Los cinco informes previos y el informe de origen siguen intactos. |
| Working tree preexistente | **Intacto.** Los cambios previos en `train.py`, `service.py`, `profiler.py`, backend y frontend siguen como estaban. |
| Archivos creados | **Solo este documento.** Scripts y resultados en `%TEMP%\opencode\`. |
| Estado del release al terminar | `git status --porcelain -- fraud_detection_ml/artifacts/` **vacío**. |
