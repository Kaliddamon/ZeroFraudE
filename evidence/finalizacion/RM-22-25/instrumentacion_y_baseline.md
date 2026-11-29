# C-045 / RM-22–25 — Instrumentación y baseline operativo

**Fecha de revisión:** 29-11-2026. **Separación del resultado:** se implementó un agregado del backend; no se obtuvo baseline operativo. El código no demuestra despliegue ni existencia de tráfico real.

## Estado

- **Instrumentación: PARCIAL, código compilado.** Nuevo `GET /api/v1/statistics/operational-observability`, con periodo ISO-8601 opcional (por defecto, últimas 24 horas), solo agregado y filtrado a `dataProvenance=LIVE`. La respuesta no incluye IDs, importes, notas ni identificadores de usuarios. Se añadió al esquema de código existente, sin migración de base de datos.
- **Baseline C-045: BLOQUEADO_INPUT_EXTERNO.** La búsqueda puntual en el repositorio encontró corridas sintéticas/de laboratorio, no extractos operativos con etiquetas maduras y cobertura conocida. No se usan las corridas ni la traza E2E para estimar métricas reales.
- Compilación: `mvn -q -DskipTests compile` desde `fraud-detection-backend/`, resultado exitoso. No se ejecutaron pruebas.

## Métricas, periodo y denominadores

La respuesta identifica `period.from`/`period.to`. Los contadores de transacción usan `transactions.timestamp`; los agregados sobre análisis usan `fraud_analyses.analyzed_at`, y filtran el registro relacionado por procedencia LIVE. Esto conserva el evento temporal que cada métrica representa.

| Agregado | Numerador/conteo y denominador | Interpretación y dato faltante |
|---|---|---|
| Recibidas / analizadas / no analizadas | Recibidas LIVE por timestamp de transacción; analizadas LIVE con análisis en el periodo; no analizadas = max(0, recibidas − analizadas) | `analysisCoverage = analizadas/recibidas`; nulo si no hay recibidas. La diferencia por timestamp/eventual consistencia puede afectar ventanas limítrofes. |
| Cold start | true, false y unknown; denominador conocido = true+false | `coldStartRate = true/conocidas`; nulo si no hay conocidas. Unknown incluye nulos del campo; no se presume false. |
| Score de riesgo | Histograma fijo de diez bins [0,1], cuenta observaciones con `risk_score` disponible | `scoreObservations` es denominador; histograma nulo si es cero. Los bins vacíos solo se devuelven como cero cuando hay observaciones. |
| Bandas y versión | Conteos por LOW/MEDIUM/HIGH/CRITICAL y `model_version` entre análisis LIVE | Ceros son conteos del periodo; sin tráfico se devuelven mapas nulos. No equivale a cobertura de señales del modelo.
| Disponibilidad de señal | Conteos no nulos para probabilidad, anomaly score, behavioral deviation y risk score; anomaly alert known/unknown | Denominador contextual: análisis LIVE del periodo. No se infiere cero de una señal faltante. |
| Revisión de alertas | Alertas asociadas a transacciones LIVE; conteos por FRAUD_CONFIRMED, FALSE_POSITIVE, REQUIRES_FOLLOWUP y sin decisión | Cobertura = decisiones conocidas/alertas generadas. Falso positivo = FALSE_POSITIVE/(FALSE_POSITIVE+FRAUD_CONFIRMED), solo decisiones terminales; nulo con denominador cero. Alertas HIGH/CRITICAL son selección del modelo, no muestra de toda la población. |
| Prevalencia, FPR poblacional y etiquetas maduras | Se exponen nulos | No se calcula prevalencia ni FPR poblacional con decisiones selectivas de alertas. No hay política de maduración aprobada ni labels externos representativos; `matureLabelCount` nulo. |
| Drift | Histograma de scores disponible; índice PSI nulo | No hay histograma de referencia aprobado/versionado. Features de entrada no están persistidas para medir data drift; calibration/concept drift requieren etiquetas maduras representativas, incluidas transacciones no alertadas. |

`dataAvailable` indica presencia de transacciones/análisis LIVE en el intervalo, no que exista producción ni cobertura de etiquetas suficiente. La instrumentación no persiste series históricas de las respuestas; la consulta reconstruye agregados desde los registros existentes.

## Insumos externos únicos requeridos

Entregar extracto agregado o seudonimizado (sin PII), con fuente, dueño, periodo UTC, cobertura, regla de inclusión/exclusión, zona/moneda si aplica, numerador y denominador reconciliables:

1. **Data Engineering / Operaciones:** conteo de transacciones recibidas, analizadas, errores y reintentos, en ventana definida, correlacionables por llave seudónima; definir reconciliación cuando recepción y análisis caen en ventanas distintas.
2. **Data/Feature Engineering:** cobertura de `is_cold_start` true/false/desconocido y versiones del contrato/modelo; histogramas operativos de scores y features comparables con baseline de entrenamiento versionado.
3. **Riesgo / Operaciones:** decisiones de revisión y tiempos, cobertura por banda; muestra representativa de transacciones no alertadas o estrategia de muestreo con probabilidades de inclusión para evitar sesgo de selección.
4. **Fuente de verdad de fraude / Finanzas:** resultado maduro con definición aprobada (chargeback/confirmación, plazo, revisiones/cancelaciones y fecha de maduración), enlazado por llave seudónima y con cobertura/ausencias explícitas.
5. **Producto / Riesgo:** política aprobada de ventanas, bandas, acciones y maduración. Las siete jornadas de nota 18 eran propuesta, no regla acordada; no se etiqueta como madura una decisión solo por transcurrir ese plazo.

Tras recibirlo: fijar manifiesto/hash y baseline score/features; calcular prevalencia y matriz de confusión solo en cohortes maduras y representativas; reportar cobertura y fracciones desconocidas junto a cada estimación; definir PSI y umbrales con aprobación. Hasta entonces, mantener los campos no calculables nulos.

## Decisión de estado

La medición del baseline queda bloqueada por falta de insumo externo (no por ausencia total de código). La instrumentación nueva da denominadores y contadores agregados sobre registros futuros/existentes, pero no genera tráfico, etiquetas ni historia operativa. No se altera la regla de alertas, umbrales ni configuración de `/metrics`.
