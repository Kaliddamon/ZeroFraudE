# Nota 21 — Matriz de remediación: las 25 tarjetas RM como arquitectura final

**Fuente base:** `notas/08` (remediation_roadmap.md, RM-01…RM-25), con las
consecuencias de `notas/05` (arquitectura), `notas/06` (viabilidad productiva) y
`notas/07` (coste y política de riesgo), y las decisiones editoriales del autor
registradas el 2026-11-12: `[AUTOR-DEC-B]` arquitectura final `s08@e18`;
`[AUTOR-DEC-A]` `is_cold_start` entra al vector del modelo base. Ver
`notas/20_genealogia.md`.

**Supuestos de trabajo declarados:**

1. Los autores consideran implementadas las mejores alternativas sugeridas por
   el roadmap.
2. La arquitectura final narrada es la **cascada `s08@e18`** con el contrato
   ampliado (19 features del base, incluida `is_cold_start` como entrada real).
3. **Ninguna cifra se atribuye a la "versión final"** salvo que las notas la
   contengan medida sobre el artefacto correspondiente (e01, e18, s08, etc.);
   donde el resultado post-remediación no está medido, se declara
   `[[FALTA: re-medir RM-xx]]`.
4. Clases: **A** = narrable como adoptada (decisión de diseño o política);
   **B** = narrable solo con cifra re-medida; **C** = no mencionar.

---

## 1. Tarjetas RM-01 a RM-13

| RM | Problema que resuelve | Cómo se narra en el informe (arquitectura final) | Tipo | Evidencia necesaria | Clase |
|---|---|---|---|---|---|
| **RM-01** | La ventana de velocity del serving cuenta solo transacciones retenidas y borra el 78,57 % de las ráfagas (96,43 % del fraude); batch y serving no comparten semántica. | "La ventana de velocity se calcula sobre todas las transacciones y comparte semántica entre entrenamiento y serving; el filtro anti-envenenamiento se limita al perfil agregado de desviación." | Política + código | Nota 06 AR-05/PR-13; nota 08 RM-01. Efecto post-paridad: falta medirlo | **A** (efecto: B) |
| **RM-02** | No hay canal de etiquetas; la única "verdad" es la decisión del analista, sesgada a HIGH/CRITICAL. | "El sistema incorpora un canal de etiquetas con maduración y muestreo aleatorio de LOW/MEDIUM, de modo que el conjunto de evaluación no depende solo de la política de alerta." | Código + proceso | Nota 06 AR-11/PR-31/PR-32; nota 08 RM-02/RM-23 | **A** |
| **RM-03** | Costes $5/$150 literales, sin derivación; semántica de FP contradictoria; infravaloración 7,0×–10,9×. | "El modelo de coste se declara supuesto explícito, versionado y separado de la regla de decisión; la comparación de candidatos no se apoya en él." | Medición + política | Nota 07 CR-01…CR-07; nota 08 RM-03. Valores y ranking reales: faltan | **B** → `[[FALTA: re-medir RM-03]]` |
| **RM-04** | El umbral coste-óptimo cae en MEDIUM y no alerta con `critical=0,50`; circulan tres umbrales; solo 2/4 bandas tienen acción. | "La regla única se calibra sobre el umbral del meta-modelo (0,4802 en el `s08` de laboratorio) y se reconcilia con la banda crítica 0,50; las cuatro bandas tienen acción definida." | Política | Nota 05 A-15; nota 07 CR-14/CR-15/CR-28; nota 08 RM-04. Punto final post-Platt: falta | **A** (cifra: B) |
| **RM-05** | El coste no separa candidatos; `s08` tiene shift OOF↔serving y no persiste meta-modelo. | "Se adopta `s08@e18` como arquitectura final: cascada de dos etapas, meta-modelo logístico sobre OOF temporal, calibración Platt en `val_select`, persistencia del meta-modelo y re-verificación del shift OOF↔serving antes de producción." | Política + código | Nota 03 D-14; nota 05 A-11/A-13/A-14/A-15/§14.E; nota 06 PR-40; nota 08 RM-05. Brier final: falta | **B** → `[[FALTA: re-medir RM-05]]` |
| **RM-06** | Conviven dos juegos de pesos cold start (0,85/0,15/0,00 vigentes vs 0,70/0,30/0,00 de `s06`). | "El cold start se trata una sola vez, como entrada del modelo base; la política de pesos 0,85/0,15/0,00 se retira del camino de decisión o se conserva solo como regla de negocio documentada." | Política/config | Nota 05 A-04/A-06/A-07; nota 08 RM-06 | **A** |
| **RM-07** | El estado vivo (86,8 % del release) comparte directorio, versión y ciclo de vida con los artefactos. | "El release contiene solo artefactos inmutables; el estado se separa a `var/state/<version>`." | Código | Nota 06 AR-01; nota 08 RM-07 | **A** |
| **RM-08** | Escritura no atómica y sin lock; 231/240 lecturas corruptas con cuatro escritores. | "Escritura atómica (temporal + `os.replace` + `fsync`) con sincronización; registro de eventos *append-only* con retención." | Código | Nota 06 AR-02/PR-09/PR-10; nota 08 RM-08 | **A** |
| **RM-09** | La suite de integración muta el release que valida. | No se narra: es QA interno, subsumido por RM-07/RM-08. | Código/QA | Nota 06 AR-16 | **C** |
| **RM-10** | Toda degradación del preprocesado es silenciosa (factor 540 sin encoder; 100 % cold sin perfiles). | "Arranque con contrato verificado: fallo duro si falta el modelo base; degradación declarada y fallback explícito para las entradas del meta-modelo." | Código + política | Nota 06 AR-04; nota 05 A-19; nota 08 RM-10 | **A** |
| **RM-11** | La evidencia del laboratorio no está versionada (0 ficheros de `experiments/`). | "La evidencia (config, hash, métricas, contrato, puntos de operación) se versiona; la reproducibilidad pasa de reejecutable a verificable." | Proceso + código | Nota 06 AR-15/PR-36; nota 08 RM-11 | **A** |
| **RM-12** | El backend falla en abierto ante indisponibilidad del modelo, sin aviso. | "Política explícita de indisponibilidad: la transacción no analizada se marca y se alerta al operador; reintento con presupuesto." | Política + código | Nota 06 AR-09; nota 08 RM-12 | **A** |
| **RM-13** | Tres contratos de features (25/19/21); `is_cold_start` no entra al vector. | "El contrato cubre las dos etapas: 19 features del base, entradas del meta-modelo, scaler, umbral y versión hash; un único `feature_contract.json` por release, validado al arrancar." | Código | Nota 06 AR-12; nota 08 RM-13 | **A** |

## 2. Tarjetas RM-14 a RM-25

| RM | Problema que resuelve | Cómo se narra en el informe (arquitectura final) | Tipo | Evidencia necesaria | Clase |
|---|---|---|---|---|---|
| **RM-14** | `is_cold_start` se calcula y viaja extremo a extremo, pero nunca entra en `predict_proba`. | "`is_cold_start` entra al vector del modelo base; el meta-modelo no lo vuelve a ponderar para evitar doble conteo; contrato y umbrales se re-derivan en el mismo release." [AUTOR-DEC-A] | Código + política | Nota 06 PR-12; nota 08 RM-14; nota 05 A-04/A-06. Efecto sobre PR-AUC/coste: falta | **B** → `[[FALTA: re-medir RM-14]]` |
| **RM-15** | La paridad train↔serving no está probada (historiales sintéticos de 10 filas). | No se narra como arquitectura; si se afirma paridad, se apoya en RM-13 + RM-15. | Código/QA | Nota 08 RM-15 | **C** |
| **RM-16** | Cada réplica mantiene su copia del estado; último-ganador. | "Estado compartido en almacén externo / registro de eventos; una sola fuente de verdad entre réplicas." | Código/arquitectura | Nota 06 AR-03; nota 08 RM-16 | **A** |
| **RM-17** | OOF en entrenamiento vs mapeo completo en inferencia; sin monitoreo de distribuciones por columna. | "Monitoreo PSI por columna sobre las features del base y las entradas del meta; el encoder forma parte del contrato. Con el contrato de 19 features, los target encodings ya no están y la tarjeta se reduce a nota documental." | Código + medición | Nota 04 D-04; nota 08 RM-17 | **A** |
| **RM-18** | El 61,8 % del tiempo es `pandas.to_datetime` elemento a elemento; 78,5 llamadas por predicción. | "El cálculo de features de estado se vectoriza y entra en el presupuesto de latencia." | Código | Nota 06 AR-07; nota 08 RM-18. Latencia post-fix: falta | **B** → `[[FALTA: re-medir RM-18]]` |
| **RM-19** | El Isolation Forest cuesta 7,69 ms (19,5 % del total medido). | "El Isolation Forest permanece en el camino de decisión como entrada del meta-modelo; su normalización y su costo forman parte del contrato." | Política + código | Nota 05 A-21/A-22; nota 06 §B.5.5; nota 08 RM-19. Costo en la cascada final: falta | **B** → `[[FALTA: re-medir RM-19]]` |
| **RM-20** | No existe objetivo de latencia ni prueba de carga. | "Presupuesto de latencia de la cascada completa (base + IF + meta), p50/p95, y prueba de carga en CI que falla si se supera." | Política + medición | Nota 06 AR-07; nota 08 RM-20. Valores: faltan | **B** → `[[FALTA: re-medir RM-20]]` |
| **RM-21** | Trabajo bloqueante en el hilo de petición; 5–8 decisiones/s. | "El trabajo bloqueante se desacopla del hilo de petición y la concurrencia se escala con el estado compartido." | Código | Nota 06 AR-08; nota 08 RM-21. Capacidad post-fix: falta | **B** → `[[FALTA: re-medir RM-21]]` |
| **RM-22** | No existe observabilidad de degradación (cold start, cobertura de señales, score, prevalencia). | "Observabilidad de las dos etapas: score base, score meta, calibración, shift, cold start, cobertura de señales y prevalencia." | Código | Nota 06 AR-10; nota 08 RM-22 | **A** |
| **RM-23** | No existe bucle de etiquetas maduras; el material bruto ya se persiste. | "Bucle de maduración de etiquetas sobre el scheduler existente, con muestreo de LOW/MEDIUM." | Código | Nota 06 AR-11; nota 08 RM-23 | **A** |
| **RM-24** | No se mide ningún tipo de drift (data/concept/calibration/prevalencia). | "Monitoreo de data, concept y calibration drift, y de prevalencia." | Código + medición | Nota 08 RM-24; nota 06 AR-10 | **A** |
| **RM-25** | El volumen de FP y la serie de cold start no se agregan. | "El panel muestra ratio FP/alertas revisadas y serie de cold start, con cobertura y denominador." | Código | Nota 08 RM-25 | **A** |

---

## 3. Distribución resultante

- **17 A**: RM-01, RM-02, RM-04, RM-06, RM-07, RM-08, RM-10, RM-11, RM-12,
  RM-13, RM-16, RM-17, RM-22, RM-23, RM-24, RM-25, y RM-01 con efecto pendiente
  (contada en A por su narrativa de política).
- **6 B**: RM-03, RM-05, RM-14, RM-19, RM-20, RM-21 (todas requieren
  `[[FALTA: re-medir]]` para cualquier cifra).
- **2 C**: RM-09, RM-15 (QA interno; no aportan a la narrativa de arquitectura).

## 4. Notas de dependencia

1. Las filas **RM-05, RM-14 y RM-19** dependen de la decisión editorial
   `[AUTOR-DEC-B]` (arquitectura final `s08@e18`); si se volviera a la opción A
   (`e18` sola), RM-05 y RM-19 volverían a A y RM-19 a su formulación original.
2. La fila **RM-14** depende de `[AUTOR-DEC-A]`: la opción (a) invalida las
   cifras publicadas de `e18` y `s08` (nota 08 RM-14), por lo que toda la
   cascada final requiere re-medición.
3. **RM-01, RM-04, RM-06** admiten narrativa de diseño (A) pero cualquier cifra
   de mejora asociada queda `[[FALTA]]`.

---

**IDs de trazabilidad emitidos en esta nota:** `[RM-NAR-01]`…`[RM-NAR-25]`
(narración de arquitectura final por tarjeta). [INFERIDO] la clasificación
A/B/C y las agrupaciones; los problemas citados son [DOCUMENTADO] en las notas
de origen.
