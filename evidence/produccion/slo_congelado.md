# SLO congelado para el piloto — `s08@e18` / ruta síncrona

**ID:** `SLO-PILOTO-S08-2026-11-29`.
**Estado:** `PROPUESTO`. **No aprobado.** No se emite juicio de «cumple SLO» mientras este campo no pase a `APROBADO` por decisión de `D-SLO-01`.
**Fecha de congelación:** 29 de noviembre de 2026.
**Responsable:** Producto, como dueño registrado de `D-SLO-01` en `evidence/produccion/estado_produccion.md` §3. Nombre de la persona: `[[FALTA: nombre del responsable de Producto]]`. Preparación técnica: este trabajo, sin autoridad de aprobación.
**Interpretación de `PROPUESTO`:** se permite benchmark **diagnóstico**; se prohíbe usarlo como prueba de aceptación o para emitir «cumple SLO».

---

## 1. Precedencia de requisitos y origen de los valores

No existe SLO aprobado. Se conservan, sin reemplazarlos silenciosamente, los requisitos ya documentados:

| ID | Requisito previo | Estado | Trazabilidad |
|---|---|---|---|
| `REQ-25MS` | `p95 < 25 ms` como objetivo de arquitectura; en la model card figura como no medido empíricamente | Objetivo citado, **no** SLO operativo aprobado | `README.md` / `docs/model-card.md` [citados en `estado_produccion.md` §4] |
| `REQ-50MS` | «Presupuesto razonable» de `50 ms`; criterio `p50 ≤ 50 ms` de la tarjeta RM-18 | Referencia de auditoría y criterio de tarjeta, **no** SLO aprobado | `zerofraude-informes/fuentes/production_readiness_audit.md` §B.5.1; `remediation_roadmap.md` RM-18 |
| `E-13` | No hay objetivo de latencia ni pico de tráfico declarado; se exige presupuesto p50/p95 y pico real | Hueco abierto | `remediation_roadmap.md` E-13; `DEPLOYMENT.md` §9.6 |
| `C-042` | `slo: no definido; no se emite juicio de aceptabilidad` | Hecho de la medición aislada; no se reclasifica | `RM-20/medicion_s08/metodo_s08.json` |

Los valores congelados aquí (1.000 ms, 2.000 ms, 0,5 %, 30 min y 2×) proceden de la instrucción de esta tarea y de la propuesta técnica ya asentada en `estado_produccion.md` §4. **No se han elegido ni ajustado a partir de C-042 ni de C-043**; esas cifras pertenecen a otros planos (runtime aislado y release `3.0.0`) y no se trasladan. Si Producto aprueba otros valores, prevalecen los aprobados y este documento pasa a `PROPUESTA NO APROBADA` con nueva fecha de congelación.

## 2. Objetos de la medición

| Objeto | Valor congelado | Trazabilidad |
|---|---|---|
| Candidato | `s08@e18`; SHA-256 del manifiesto `beb2cd7b1426126392370cecd44f2010b23359eabb398c311ec11f62193224a9` | `evidence/finalizacion/manifiesto_candidato.md` |
| Run / `config_hash` | `s08_meta_logistic_oof__63aa74ef74ed` / `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066` | `RM-20/medicion_s08/metodo_s08.json` |
| Base | `e18_conf_full_hygiene__96463c5d184b` | ídem |
| Artefacto aislado | `s08_e18_lab/0.1.0`, `LAB_ONLY_NOT_PRODUCTION_POLICY`, `production_policy_active=false` | `s08_e18_lab_0.1.0/manifest.json` `27512071…` |
| Umbrales | v3.1.1: `0,05 / 0,25 / 0,50`, `anomaly_alert=0,70`; sin cambio por este trabajo | `fraud_detection_ml/configs/thresholds.json` `cf27a9ba…` |
| Ruta SLO | `POST /api/v1/transactions`, ruta productiva con el candidato exacto integrado y manifiesto verificado | `TransactionController.java` líneas 38–57; `estado_produccion.md` §2 |
| Política | `BLOQUEADO_DECISION_PRODUCTO` (`D-POL-01` / ficha C-040); este SLO no decide A ni B | `RM-04/decision_producto_pendiente.md` |

No se mide el runtime aislado de C-042 ni el release `3.0.0` de C-043 como sustituto del camino productivo.

## 3. Objetivos (estado `PROPUESTO`)

| ID | Objetivo | Umbral | Estado |
|---|---|---|---|
| `SLO-01` | p95 de la ruta síncrona | `≤ 1.000 ms` | `PROPUESTO` |
| `SLO-02` | p99 de la ruta síncrona | `≤ 2.000 ms` | `PROPUESTO` |
| `SLO-03` | Errores + timeouts sobre solicitudes admitidas | `≤ 0,5 %` | `PROPUESTO` |
| `SLO-04` | Ventana sostenida a carga prevista | `≥ 30 min` a la carga máxima prevista declarada | `PROPUESTO` |
| `SLO-05` | Prueba separada a `2×` la carga prevista | misma duración `30 min`, métricas separadas | `PROPUESTO` |
| `SLO-06` | Pérdida silenciosa y cola | cero pérdida; sin crecimiento sostenido de cola | `PROPUESTO` |
| `SLO-07` | Memoria y CPU | sin crecimiento continuo ni agotamiento en la ventana | `PROPUESTO` |

No hay objetivo p50 en este congelado: `REQ-50MS` se mantiene citado como referencia previa, pendiente de decisión de `D-SLO-01`.

## 4. Definición exacta de la latencia

- **Inicio:** primer byte de la solicitud HTTP disponible en el socket de la instancia servidora (entrada a la cadena de filtros), **antes** de autenticación, validación, cabeceras, parseo o enrutado. Se registra con `monotonic_ns()` local. No empieza en el generador de carga ni en el cliente.
- **Fin:** último byte del cuerpo de respuesta escrito al socket por esa misma instancia, con `monotonic_ns()` local. No termina en el parseo del cliente.
- **Incluye:** autenticación y cabeceras; validación; preparación de features, velocity y estado; base, Isolation Forest, meta-modelo y calibrador Platt según la configuración congelada; política de bandas y generación de alerta; persistencia; serialización JSON y escritura local al socket.
- **Red:** se incluye únicamente la escritura al buffer/socket del servidor hasta el último byte. Se excluye el tránsito cliente↔servidor, la generación y espera del generador, los reintentos del cliente, el parseo del cliente y el trabajo posterior del `AnalysisReaper`. La latencia observada por el cliente se registra como **diagnóstico separado**, no como métrica del SLO.

## 5. Éxito, errores y casos límite

- **Éxito (`SLO-01`/`SLO-02`):** `201` con `status=ANALYZED` y objeto `analysis` conforme al contrato (`transactionId`, scores en `[0,1]`, `riskLevel ∈ {LOW,MEDIUM,HIGH,CRITICAL}`, `explanations` no vacío, `modelVersion`). Un `200` de replay idempotente con `status=ANALYZED` cuenta como éxito, marcado `replay=true` y reportado por separado.
- **No éxito:** `202` con `status=PENDING_ANALYSIS`, `4xx` no atribuible a entrada inválida, `5xx`, timeouts y respuestas con cuerpo inválido. El `202` es una respuesta de negocio válida del contrato, pero **no** satisface el SLO de análisis síncrono; se contabiliza en el presupuesto de errores de este SLO.
- **Timeouts:** cada timeout cuenta como error y entra en el percentil como valor censurado a derecha igual al deadline del generador; no se descarta ni se sustituye por la mediana. El deadline del generador es `[[FALTA: valor acordado y congelado antes de la prueba; debe ser superior al objetivo p99]]`.
- **Reintentos:** el generador de carga no reintenta; cada intento es una solicitud independiente con su propia latencia. El reintento interno único del `MLInferenceAdapter` ante timeout (2.000 ms conexión, 5.000 ms lectura, 500 ms de espera) forma parte de la misma solicitud y no crea una nueva entrada. Los reintentos asíncronos de `AnalysisReaper` (`MAX_RETRIES=3`, cada 30 s) quedan fuera de la ventana síncrona y se registran aparte. Trazabilidad: `MLInferenceAdapter.java` líneas 50–62; `RestTemplateConfig.java` líneas 21–26; `AnalysisReaper.java` líneas 24–35.
- **Calentamiento:** 20 solicitudes por nivel de concurrencia, solo después de `/ready` y `/actuator/health` correctos; excluidas del denominador y de los percentiles, registradas en el informe. Si falla el calentamiento, no se inicia la medición; se documenta el fallo sin reajustar umbrales. Trazabilidad: método preparado en `RM-20/metodo_y_bloqueo.md`, apartado «Método preparado para reanudar después de integración».
- **Datos inválidos:** las solicitudes rechazadas antes de la admisión (autenticación, esquema o `Idempotency-Key` en conflicto) se excluyen del denominador del SLO y se cuentan en un contador propio; se generan desde una lista de fixtures congelada. Un error de validación causado por el generador invalida la corrida, no cuenta como éxito ni como error de servicio. El tráfico usa `val_select` sin etiquetas; el test sellado permanece sin abrir.

## 6. Carga, concurrencia y distribución

| Parámetro | Definición congelada | Valor |
|---|---|---|
| Carga prevista | Tasa media admitida `λ` en solicitudes/s, declarada por Producto/Ingeniería | `[[FALTA: λ declarada en D-ENV-01]]` |
| Prueba 1 | `λ` sostenida durante 30 min | ver `SLO-04` |
| Prueba 2 | `2×λ` en corrida separada durante 30 min | ver `SLO-05` |
| Concurrencia | Número máximo de solicitudes simultáneas en vuelo permitidas por el generador (lazo abierto con semáforo); se declara antes de la prueba y se registra por instancia | `[[FALTA: concurrencia declarada; no reutilizar 1/5/10 de C-042]]` |
| Tamaño | Cuerpo `CreateTransactionRequest` con `externalUserId`, `amount`, `timestamp`, `country`, `deviceId`, `merchantId`, `currency` opcional y `Idempotency-Key`; bytes y rango declarados antes de la prueba | `[[FALTA: tamaño medio/máximo en bytes]]` |
| Distribución | Llegadas a tasa constante, sin ráfagas; mezcla declarada de perfiles cold/warm y de bandas de riesgo; semilla del generador fijada por escrito | `[[FALTA: proporciones y semilla aprobadas]]` |
| Datos | Fixtures sin etiquetas de `val_select`; sin `val_confirm` para selección; sin test sellado | Congelado |

Los campos `[[FALTA: …]]` son bloqueantes para convertir este documento en `APROBADO`; no se rellenan con la medición previa ni con supuestos del generador.

## 7. Entorno, versiones e instancias

- Identidad del candidato, run, hashes y umbrales: §2.
- Proveedor/entorno (`D-ENV-01`), CPU, RAM, sistema operativo, digest de imagen, versiones de Java/Spring Boot/Python/NumPy/Pandas/scikit-learn/LightGBM/PostgreSQL y número de instancias backend y ML: `[[FALTA: declaración de Ingeniería; congelar antes de la prueba]]`.
- El nodo único y las 240 solicitudes por nivel de C-082/C-043 **no** se usan como sustituto del entorno del piloto.
- Durante una corrida no se cambia imagen, manifiesto, código, umbrales ni configuración; cualquier cambio exige nueva versión de este SLO con nueva fecha.

## 8. Método de percentiles y reloj

- Percentil `p` por **rango más cercano** (`nearest-rank`): con `N` latencias ordenadas, `p = valor[ceil(p·N) − 1]`, índice base 1. Sin interpolación, sin recorte de valores atípicos y sin excluir errores o timeouts.
- Población: todas las solicitudes admitidas durante la ventana, incluidas `202`, `5xx` y timeouts censurados; excluidas solo las entradas inválidas y el calentamiento.
- Se reportan p50, p95, p99, máximo, throughput, error+timeout, cola y series temporales. Los percentiles calculados solo sobre éxitos son diagnóstico adicional, nunca base del juicio.
- Reloj: `monotonic_ns()` del proceso servidor para cada par inicio/fin; `UTC` solo para delimitar la ventana y correlacionar logs. No se comparan valores monotonic de instancias distintas; si hay varias instancias, se agrega la lista cruda de timestamps por `transactionId` y se calculan los percentiles sobre esa lista. Sin ajustes de reloj durante la corrida.

## 9. Criterio de detención

- **Normal:** la ventana termina a los 30 min exactos (o a los 30 min de la prueba a `2×λ`), con el resultado que tenga; no se detiene anticipadamente por buenos resultados.
- **Anticipado obligatorio:** (a) pérdida silenciosa detectada por diferencia entre solicitudes admitidas y respuestas+errores registrados; (b) cola creciente en cada lectura de 1 min durante 10 min consecutivos; (c) memoria RSS o CPU sin volver a la línea base de post-calentamiento durante 5 min consecutivos, o agotamiento; (d) error+timeout por encima del umbral `SLO-03` en dos ventanas móviles consecutivas de 5 min; (e) fallo de infraestructura o cambio de manifiesto/imagen.
- Toda detención anticipada conserva logs y crudos, se documenta con causa y hora UTC, y **no** se reanuda cambiando umbrales. La corrida se declara `DETENIDA`, no `CUMPLE` ni `NO CUMPLE` por ese hecho.

## 10. Alternativa basada en el contrato real (no elegida)

Si el flujo de negocio no puede completar el análisis dentro de 1/2 s, el contrato ya implementado permite separar dos SLO, sin presentarlos como uno solo:

1. **Respuesta síncrona (ack):** `202` con `transactionId` y `status=PENDING_ANALYSIS` cuenta como éxito del SLO de recepción; objetivo propuesto p95 `≤ 1.000 ms`, p99 `≤ 2.000 ms`, con la misma definición de inicio/fin y reloj de §4 y §8. La ruta productiva ya devuelve `202` cuando el estado no es `ANALYZED` (`TransactionController.java` líneas 49–57).
2. **Finalización asíncrona:** SLO separado desde la recepción hasta persistencia de `ANALYZED`/`FAILED` con análisis y alerta correspondiente, medido por marcas de tiempo de `transactionId` en BD y logs del reaper; objetivo `[[FALTA: p95/p99 y plazo aprobados por Producto/Riesgo]]`. El reaper reintenta hasta 3 veces cada 30 s (`AnalysisReaper.java`), por lo que el plazo no se fija mirando la medición previa.

Adoptar esta alternativa requiere decisión explícita de `D-POL-01` y versión de contrato/estado publicada. No se adopta aquí: el SLO congelado en §3 sigue siendo de análisis síncrono completo.

## 11. Gobernanza y trazabilidad

- Congelación: esta versión y `slo_congelado.json` se escriben antes de cualquier nueva medición; no se ejecutó carga, no se inició servidor ni se modificaron servicio, artefactos, umbrales ni informe.
- Mientras `estado = PROPUESTO`: **se permite** benchmark diagnóstico etiquetado como tal; **se prohíbe** emitir «cumple SLO», usar el resultado como puerta de piloto o reescribir criterios después de la prueba.
- Toda decisión de aprobación, cambio de umbral, carga, entorno o criterio crea una versión nueva con responsable y fecha; la anterior queda como registro histórico.
- Fuentes consultadas: `estado_produccion.md` §§2–5 y §7; `RM-04/decision_producto_pendiente.md`; `RM-20/metodo_y_bloqueo.md`; `DEPLOYMENT.md` §§4, 9; `TransactionController.java`; `TransactionService.java`; `MLInferenceAdapter.java`; `RestTemplateConfig.java`; `AnalysisReaper.java`. Ninguna fuente en `zerofraude-informes/fuentes/` fue modificada.
