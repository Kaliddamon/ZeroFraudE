# RM-30 — Método preparado para la prueba de carga integrada de `s08@e18`

**Fecha:** 29 de noviembre de 2026.
**Estado de ejecución:** `NO EJECUTADO`. No se inició servidor, no se construyó imagen de prueba y no se envió tráfico.
**Clasificación:** `DIAGNÓSTICO SIN SLO APROBADO` (sin medición). No se declara `CUMPLE` ni `NO CUMPLE`; no se emite juicio de calidad predictiva.

---

## 1. Puertas comprobadas antes de cualquier ejecución

El prompt solo autorizaba la ejecución si las cuatro condiciones estaban cerradas. Resultado de la comprobación:

| # | Condición | Fuente | Valor encontrado | Cierre |
|---|---|---|---|---|
| 1 | Paridad verificada | `evidence/produccion/paridad/contrato_y_diferencias.md` §§4–7 | «Pendiente de ejecutar» / «Pendiente de decidir» / «Pendiente»; cierre `BLOQUEADO` | **NO** |
| 2 | Candidato exacto integrado y manifiesto coincide con el código desplegado | `evidence/produccion/integracion_bloqueo.md` §§1–3; `estado_produccion.md` §2 | `INTEGRACIÓN NO INICIADA`; sin manifiesto de serving; `service.py` `a7cd7f60…` construye 25 features; `app.py` `6ade9e97…` no registra la ruta aislada | **NO** |
| 3 | Política aplicada corresponde a la decisión registrada | `evidence/finalizacion/RM-04/ficha_decision_C040.md` §§1–3 | `BLOQUEADO_DECISION_PRODUCTO`; cambio de política `NO AUTORIZADO`; opción A/B en `[[FALTA: …]]` | **NO** |
| 4 | Existe SLO congelado | `evidence/produccion/slo_congelado.json` / `.md` | `SLO-PILOTO-S08-2026-11-29`, estado `PROPUESTO`, responsable Producto, 29-11-2026 | **SÍ, pero no aprobado** |

Decisión: al fallar las puertas 1, 2 y 3, **no se ejecuta RM-30**. La puerta 4, al estar `PROPUESTO`, solo permitiría una corrida etiquetada como diagnóstico; tampoco autorizaría «cumple SLO».

## 2. Alcance que se habría medido (no medido)

- Objeto: `FraudDetectionService`/`app.py` con la ruta completa del manifiesto final de `s08@e18`. No se habría medido el runtime aislado de RM-20 ni el release `3.0.0` de C-082/C-043.
- Candidato: `s08@e18`, run `s08_meta_logistic_oof__63aa74ef74ed`, `config_hash` `bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066`; base `e18_conf_full_hygiene__96463c5d184b`; manifiesto aislado `27512071…`.
- Calibración Platt: solo si existiera autorización registrada; en el estado actual está fuera de `serving` (`enabled=false`), por lo que no se habría activado.
- Fixtures: `val_select` sin etiquetas. Test sellado sin abrir. Sin `val_confirm` para selección.

## 3. Protocolo congelado para la corrida futura

1. **Build e imagen inmutables por corrida:** un único digest de imagen, un único commit y un único árbol de artefactos por corrida. Se registran antes de arrancar; cualquier cambio invalida la corrida y crea nueva versión/hash.
2. **Registro previo:** commit, SHA-256 de código, manifiesto de serving, umbrales, configuración, dependencias con versiones, hardware (CPU/RAM/SO), número de instancias y digest de imagen. Los campos no declarados permanecen `[[FALTA: …]]` y bloquean el inicio.
3. **Warmup separado:** 20 solicitudes por nivel después de `/ready` y `/actuator/health`; excluidas del denominador y de los percentiles, conservadas en crudos con etiqueta `warmup`.
4. **Corrida 1:** al menos 30 minutos a la carga máxima prevista declarada por `D-ENV-01`.
5. **Corrida 2:** 30 minutos separados al pico `2×` de esa carga, con resultados y logs separados.
6. **Métricas exigidas:** p50, p95, p99, máximo, throughput, errores, timeouts, saturación, profundidad de cola y edad de cola. Percentiles `nearest-rank` sobre todas las solicitudes admitidas, con timeouts censurados; reloj `monotonic_ns()` del servidor.
7. **Reporte separado:** cliente (diagnóstico) y componentes del servidor: preparación de features, perfiles/velocity, base, Isolation Forest, meta-modelo, calibración solo si autorizada, regla de riesgo, serialización y HTTP.
8. **Conservación de datos:** solicitudes crudas anonimizadas o agregados suficientes para reproducir; sin datos personales innecesarios; sin etiquetas de test sellado.
9. **Restricciones:** no aumentar hardware, no cambiar algoritmo ni excluir solicitudes fallidas durante una corrida.
10. **Reintento por infraestructura:** solo si la causa está identificada, documentada y corregida; máximo un reintento. Los resultados del intento fallido se conservan.
11. **Si excede el SLO aprobado:** declarar `NO CUMPLE` y no repetir hasta implementar una optimización concreta. Toda optimización crea nueva versión/hash y obliga a repetir el protocolo completo.
12. **Juicio:** con SLO `PROPUESTO` toda salida se etiqueta `DIAGNÓSTICO SIN SLO APROBADO`. Esta prueba no mide precisión, recall, coste ni calidad predictiva.

## 4. Estado de los artefactos de esta entrega

- `metodo.md`: este documento (método preparado, no ejecutado).
- `resultados.json`: puertas, contadores en cero y campos de métrica en `null`; sin cifras inventadas.
- `hashes.json`: SHA-256 calculados sobre los archivos consultados, con indicación de los que ya tenían hash documentado.
- `crudos/README.md`: directorio sin archivos de solicitudes; ninguna solicitud fue enviada.
- `logs/README.md`: directorio sin logs de ejecución; ningún servidor fue iniciado.

## 5. Trazabilidad

`estado_produccion.md` §§2–5 y §7; `paridad/contrato_y_diferencias.md` §§1–7; `integracion_bloqueo.md` §§1–3; `ficha_decision_C040.md` §§1–3; `slo_congelado.json` / `.md`. Ninguna fuente en `zerofraude-informes/fuentes/` fue modificada.
