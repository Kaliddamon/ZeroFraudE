# Nota 20 — Genealogía de decisiones: del baseline a la arquitectura final

**Naturaleza:** documento de síntesis para el informe. Reconstruye la cadena de
decisiones desde el baseline (`e01`) hasta la arquitectura final, a partir de
`notas/01`–`notas/09` (fichas de las fuentes), y la contrasta con las
**respuestas del autor** registradas el 2026-11-12 en sesión de trabajo
(citadas como `[AUTOR-01]`…`[AUTOR-08]`).

**Convención de marcas de esta nota:**

- `[DOCUMENTADO]`: está en las fuentes, con ID de la ficha correspondiente.
- `[INFERIDO]`: deducción propia de esta nota.
- `[RECONSTRUIDA-PLAUSIBLE]`: razón no documentada; se redacta como consistente
  con la evidencia, sin presentarla como hecho.
- `[NO SOSTENIBLE]`: refutada por las auditorías o por medición directa.
- `[CONFIRMADO-AUTOR]`: declaración del autor en esta sesión (2026-11-12); sin
  respaldo documental independiente, pero con rango de evidencia para la
  genealogía. En el `.tex` se cita como `% [AUTOR-xx]` además del ID de la
  evidencia.
- `[PENDIENTE]`: sin resolver.

---

## 1. Respuestas del autor y su efecto

| ID | Pregunta | Respuesta | Efecto en la clasificación |
|---|---|---|---|
| [AUTOR-01] | ¿LightGBM fue una elección deliberada frente a XGBoost? | "La condición de partida del primer commit." | La elección inicial pasa de [RECONSTRUIDA-PLAUSIBLE] a [CONFIRMADO-AUTOR]: condición heredada, no decisión del estudio. |
| [AUTOR-02] | ¿Qué motivó el Isolation Forest (`anomaly_score`)? | "Cubrir el cold start." | Nacimiento de la señal [CONFIRMADO-AUTOR]. |
| [AUTOR-03] | ¿Qué diseño perseguían los perfiles de comportamiento? | "Lidiar con la adaptatividad presumida en el anteproyecto." | Nacimiento de los perfiles [CONFIRMADO-AUTOR]. |
| [AUTOR-04] | ¿Se sabía que las features de velocity medían cero en validación al decidir excluirlas? | "No sé." | Queda [PENDIENTE]; la exclusión conserva decisión [DOCUMENTADO] y razón declarada [NO SOSTENIBLE]. |
| [AUTOR-05] | ¿Se conocía la inestabilidad OOF↔full-fit al eliminar los target encodings? | "Se desconocía." | La razón de decisión fue el artefacto del generador; la causa estructural es un hallazgo posterior de auditoría. |
| [AUTOR-06] | ¿Por qué un flag binario de cold start y no un vector de "perfil no informativo"? | "Primeramente sólo se consideró que iban a haber muchos falsos positivos con respecto a los usuarios nuevos." | Nacimiento como mecanismo de gestión de falsos positivos [CONFIRMADO-AUTOR]; consistente con el lift medido ≈ 1. |
| [AUTOR-07] | ¿Por qué producción quedó en `sqrt` y `e18` en `auto`? | "No sé." | Queda [PENDIENTE]; la causalidad declarada sigue [NO SOSTENIBLE]. |
| [AUTOR-08] | ¿Hay datos de negocio detrás de $5/$150? | "Fueron placeholders del primer commit. Probablemente sí" (se pretendía calibrarlos antes de la decisión final). | Origen [CONFIRMADO-AUTOR]; su uso como base de ranking sigue [NO SOSTENIBLE] hasta re-medición. |

Además de estas ocho respuestas, el autor tomó en la misma sesión dos
**decisiones editoriales** para el informe (no históricas): narrar como
arquitectura final la **opción B** (`s08@e18`) y adoptar la **opción A** de
RM-14 (`is_cold_start` entra al vector del modelo base). Se citan como
`[AUTOR-DEC-B]` y `[AUTOR-DEC-A]`. Ver `notas/21` y `notas/22`.

---

## 2. Cadena de decisiones

### (a) LightGBM como modelo supervisado

- **Problema**: puntuar transacciones tabulares (montos, comercios, dispositivos,
  países, historial por usuario) con desbalance ~5,5 %, inferencia económica en
  CPU y resultados interpretables para los responsables del monitoreo.
- **Alternativas**: regresión logística (probada, `e07`); XGBoost (citado en el
  anteproyecto vía el referente AWS RCF+XGBoost, sin prueba en el estudio); GNN
  y redes (eFraudCom/eBay, descartadas por complejidad en el anteproyecto);
  reglas estáticas (la motivación declarada del proyecto es superarlas).
- **Criterios (ponderados por el objetivo económico)**: soporte de desbalance
  nativo, costo de inferencia, categóricas y faltantes, SHAP, simplicidad
  operativa de un solo artefacto.
- **Evidencia**: nota 09 H-06 (descarte de GNN por complejidad); nota 02
  AUD-R13 (`e01` espejo del modelo productivo); nota 03 D-03 (logística peor,
  ΔPR-AUC −0,1245, con la salvedad de que `e07` se entrenó con 17,6 % más
  filas).
- **Clasificación**: elección inicial **[CONFIRMADO-AUTOR]** como condición de
  partida del primer commit (`ecf2588`, 2026-09-05; nota 07 CR-01); la
  **permanencia** frente a la logística es **[DOCUMENTADA]**.
- **Autor**: [AUTOR-01].

### (b) Nacimiento de `anomaly_score` (Isolation Forest)

- **Problema**: cubrir el cold start — usuarios sin historial sobre los que el
  supervisado no tiene señal — con un complemento no supervisado.
- **Alternativas**: Autoencoder y Random Cut Forest (citados en el anteproyecto,
  nota 09); reglas por umbral; no usar señal no supervisada.
- **Criterios**: no requiere etiquetas; costo de inferencia moderado (7,69 ms de
  mediana, nota 06 §B.5.5); operable como señal de escalada separada.
- **Evidencia**: nota 09 (IF/RCF en la revisión bibliográfica); nota 02 AUD-I08
  (pesos vigentes 0,85/0,15/0,00 y `anomaly_alert` 0,70); nota 01 H-04 (`s03`
  añade +343 FP; ADR-001: señal de escalada separada).
- **Clasificación**: nacimiento **[CONFIRMADO-AUTOR]**; rol operativo (ADR-001)
  **[DOCUMENTADO]**.
- **Autor**: [AUTOR-02].

### (c) Nacimiento de `behavioral_profiles` y `behavioral_deviation`

- **Problema**: dar soporte a la **adaptatividad** presumida en el anteproyecto
  ("Detección Adaptativa de Comportamiento Fraudulento"): comparar cada
  transacción contra el patrón propio del usuario.
- **Alternativas**: solo features de velocity sin perfil agregado; reglas por
  usuario; no mantener estado.
- **Criterios**: el estado por usuario habilita señales que un GBDT por fila no
  puede derivar; el costo es el estado (el pickle de perfiles es el 86,8 % del
  release, nota 06 AR-01).
- **Evidencia**: nota 09 (título y motivación del anteproyecto); nota 04 D-13
  (lift ≈ 1: no es factor de riesgo; es marcador de fiabilidad del perfil);
  nota 05 A-06 (en cold, la desviación es forzada a 0,0, no medida); nota 05
  §2.3 (añadir `+behavioral` degrada PR-AUC 0,8515→0,8461).
- **Clasificación**: nacimiento **[CONFIRMADO-AUTOR]**; rol real medido
  **[DOCUMENTADO]** (marcador de fiabilidad; señal débil por sí sola).
- **Autor**: [AUTOR-03].

### (d) Velocity

- **Problema**: el patrón de ráfaga — 48,05 % del fraude con ratio de monto
  mediano 3,06 (nota 04 D-09) — requiere ventanas de corto horizonte.
- **Alternativas**: solo ventanas de 24 h; `is_duplicate_candidate` (inerte: 0
  activaciones en 43.399 filas, nota 04 FE-003).
- **Criterios**: relevancia económica directa (la ráfaga concentra el fraude)
  frente al costo train/serve del estado temporal.
- **Evidencia**: nota 04 D-09 (velocity constante cero en la validación por el
  hueco de 15,77 días; con semántica online PR-AUC 0,4012); nota 04 D-10 (la
  premisa "no reproducible en serving" es falsa: el perfil se persiste con
  4.995 usuarios); nota 06 AR-05 (el filtro del historial borra el 78,57 % de
  las ráfagas, que son el 96,43 % del fraude).
- **Clasificación**: nacimiento **[RECONSTRUIDA-PLAUSIBLE]** (señal clásica
  coherente con el patrón de ráfaga). La **exclusión en e18** es **[DOCUMENTADA]
  como decisión**, pero su razón declarada es **[NO SOSTENIBLE]** (decidida
  sobre features que medían cero; premisa de serving refutada). La
  reconstrucción vigente: la exclusión fue la única opción *barata* dada la
  arquitectura de evaluación, no una conclusión sobre la señal.
- **Autor**: [AUTOR-04] — no recuerda si se conocía el comportamiento constante
  cero al decidir; la pregunta queda **[PENDIENTE]**.

### (e) Target encoding

- **Problema**: categóricas de alta cardinalidad (5.491 dispositivos, 500
  comercios, 20 países) en un GBDT.
- **Alternativas**: categórica nativa de LightGBM; frecuencia/hashing; ordinal
  (lo que de hecho es `country_encoded`, nota 02 AUD-I09); one-hot
  (inabarcable para dispositivos).
- **Criterios**: potencia predictiva frente a estabilidad train/serve y riesgo
  de fuga.
- **Evidencia**: nota 01 §12 (los TE llegan al 31 % del gain en `e06`; `e16`
  mostró que el beneficio del reweighting completo dependía de ellos); nota 04
  D-04/D-05/D-06 (causa real: el 100 % de las filas cambia de valor entre OOF y
  full-fit; fuga en singletons; el OOF barajado introduce información futura en
  el 81,2 % de las filas); nota 02 AUD-I09 (el mecanismo declarado — artefacto
  `D_NEW_*` — refutado como explicación del gain).
- **Clasificación**: adopción inicial **[RECONSTRUIDA-PLAUSIBLE]** (elección
  estándar para alta cardinalidad, no documentada). La **eliminación en e18**
  es **[DOCUMENTADA]**; la **razón de decisión** (artefacto del generador) es
  ahora **[CONFIRMADO-AUTOR]** como lo que se creía al decidir, pero
  **[NO SOSTENIBLE]** como mecanismo; la **razón real** (inestabilidad
  estructural y fuga por OOF barajado) es **[DOCUMENTADA]** por la auditoría de
  feature engineering y era desconocida en el momento de decidir.
- **Autor**: [AUTOR-05] — se desconocía la inestabilidad OOF↔full-fit al
  decidir.

### (f) Manejo del cold start

- **Problema**: usuarios sin perfil (16,74 % del release; 41,65 % de las filas
  de enero 2023 son de usuarios nuevos, nota 05 A-24); sin historial no hay
  `behavioral_deviation` y el profiler fuerza `is_new_* = 0`.
- **Alternativas**: tratarlo solo como regla de pesos de fusión (`s06`); usar la
  señal no supervisada; sustituir el flag por un vector "perfil no informativo";
  ignorarlo.
- **Criterios**: el cold concentra el 66,5 % del coste de `e18` (nota 04 D-14);
  el objetivo económico (cada FN = $150) pesa ahí.
- **Evidencia**: nota 01 (e09/e17 añaden `is_cold_start`; e17 0,8522); nota 04
  D-12 (tres semánticas del flag; ninguna coincide con la del informe); nota 04
  D-13 (lift ≈ 1: no identifica usuarios más arriesgados; marcador de
  fiabilidad del perfil); nota 06 PR-12 (se calcula y viaja, pero nunca entra
  en `predict_proba` del release).
- **Clasificación**: el **nacimiento como mecanismo de gestión de falsos
  positivos en usuarios nuevos** es **[CONFIRMADO-AUTOR]** y es consistente con
  la medición posterior (lift ≈ 1; el modelo es peor en cold). Su
  **interpretación como factor de riesgo** es **[NO SOSTENIBLE]**. El flag como
  feature de `e18` está **[DOCUMENTADO]**.
- **Autor**: [AUTOR-06].

### (g) Escalado de clases (`scale_pos_weight`)

- **Problema**: prevalencia 5,5 % (16,755 negativos por positivo en
  `train_fit`); sin reweighting el GBDT pierde recall económico.
- **Alternativas**: sin reweighting (`e05`, spw=1); `sqrt` (4,09, producción);
  `auto` (16,76); submuestreo; calibración posterior.
- **Criterios**: el ranking — no solo la escala — determina el coste: el
  reweighting cambia el orden en 18,05 % de los pares y desplaza el umbral ×17
  (nota 04 D-16/D-18), y empeora la calibración (nota 04 D-17).
- **Evidencia**: nota 01 (`e05` sin reweighting peor: −0,0204, +$1.050); nota 04
  D-17 (`e05` es el mejor calibrado, Brier 0,0189 — refuta la explicación del
  informe §9); nota 02 AUD-D06 (la causalidad "auto depende de los TE y solo
  funciona con cold start" es post-hoc sobre un factorial incompleto, 5 de 8
  celdas).
- **Clasificación**: la **cadena experimental** (ninguno → `sqrt` → `auto`) está
  **[DOCUMENTADA]**; la **explicación causal** y la discrepancia
  producción-`sqrt` / estudio-`auto` quedan **[NO SOSTENIBLE]** / **[PENDIENTE]**.
- **Autor**: [AUTOR-07] — no recuerda la razón de la discrepancia.

### (h) La elección entre los candidatos finales

- **Problema**: elegir entre A (`e18`), B (`e18`+`s08`), C (`e18`+`s06`), D
  (`e15`) y E (baseline).
- **Razones medidas**: los tres candidatos finales son estadísticamente
  indistinguibles (6/6 IC pareados incluyen el cero, nota 03 D-14); el coste no
  separa (márgenes $0–$360 frente a semianchura jackknife $419, nota 07 CR-08);
  con ~66 comparaciones sin corrección, "significativa" no queda protegida
  (nota 02 AUD-D09; nota 03 D-07: con max-T sobreviven 0/33).
- **Evidencia**: nota 01 §15 (opciones A–E, decisión pendiente); nota 05 §14.E
  (`e18` referencia, `s08` condicionado, `s06` no promover); nota 07 RM-1
  (no cambiar de modelo por razones de coste); nota 08 RM-05 (elegir por
  complejidad, trazabilidad, acoplamiento con el OOF y compatibilidad con la
  regla de decisión).
- **Clasificación (histórica)**: que la decisión quedó pendiente y que las
  auditorías recomiendan criterios no económicos está **[DOCUMENTADO]**. La
  formulación del informe ("`e18` es el mejor resultado del estudio", "única
  opción que mejora significativamente") es **[NO SOSTENIBLE]** (AUD-D01,
  AUD-D09, D-06). La reconstrucción: la preferencia por `e18` plausiblemente
  reflejaba robustez operativa y costo de integración.
- **Decisión editorial (presente)**: los autores narran como arquitectura final
  la **opción B (`s08@e18`)** con `is_cold_start` como entrada del vector
  (opción A de RM-14) — `[AUTOR-DEC-B]`, `[AUTOR-DEC-A]`. Consecuencias en
  `notas/21` y `notas/22`.

### Otras decisiones de la cadena (resumen)

- **Costes FP=$5 / FN=$150**: literales del primer commit sin derivación
  (nota 07 CR-01); el claim de $150 como monto medio es falso (media $233,26,
  CR-03); el ganador por coste cambia con el supuesto (CR-07). **[CONFIRMADO-
  AUTOR]** su origen como placeholders, con intención declarada de calibrarlos
  ([AUTOR-08]); su uso como base de ranking es **[NO SOSTENIBLE]** hasta
  re-medición.
- **Umbral por coste en `val_select`** (nunca F1 ni PR-AUC): **[DOCUMENTADO]**
  (nota 02 AUD-R08; nota 07 §4.10).
- **ADR-002 (bandas 0,05/0,25/0,50)**: **[DOCUMENTADO]**; su desalineación con
  el umbral coste-óptimo es bloqueante de despliegue (nota 07 CR-14; nota 08
  RM-04).
- **Logística `e07` y fusión ECDF `s07`**: descartadas con evidencia adversa
  publicada — **[DOCUMENTADO]** (nota 01 §9; nota 03 D-03/§5).
- **Reducción 25→19 features**: decisión en dirección correcta, mal cuantificada
  en el informe (dice 21; es 19) y sin resolver el contrato de serving —
  **[DOCUMENTADO]** (nota 04 D-19/D-20; nota 08 RM-13).
- **Protocolo experimental** (test sellado, `val_confirm`, bootstrap pareado,
  guard): **[DOCUMENTADO]** y verificado, con los matices D-05, D-09 y D-11 de
  la nota 03.

---

## 3. Línea de tiempo v0 → v3.2 (12 hitos)

1. **Fase 1 (semanas 1–4)** — Anteproyecto: motivación, stack, restricción
   económica, descarte de GNN por complejidad. [nota 09]
2. **2026-09-05, commit `ecf2588`** — Primer commit: LightGBM como condición de
   partida [AUTOR-01], costes $5/$150 como placeholders [AUTOR-08], pesos de
   fusión 0,70/0,30. [nota 07 CR-01; nota 02 AUD-I08]
3. **Baseline `e01`** — Espejo del modelo productivo: LightGBM, 25 features,
   PR-AUC 0,8162 (productivo: 0,8061 con umbral 0,1474 ya retirado). [nota 02
   AUD-R13]
4. **Señales auxiliares y ADR-001 v3.1.1 / ADR-002** — Isolation Forest para
   cubrir el cold start [AUTOR-02]; perfiles de comportamiento para la
   adaptatividad [AUTOR-03]; pesos vigentes 0,85/0,15/0,00 (commit `5666971`,
   24-10-2026); bandas 0,05/0,25/0,50. [nota 02 AUD-I08; nota 07 §5.1]
5. **Laboratorio** — 34 corridas, protocolo temporal 70/85, `val_select`/
   `val_confirm`/test sellado, guard de artefactos, bootstrap pareado. [nota 01
   §2; nota 02 AUD-R09–R12]
6. **Exploración supervisada `e05`–`e14`** — sin reweighting peor; logística
   descartada; señales auxiliares como features neutras por separado y
   destructivas combinadas (`e10`); ablaciones (`e11`, `e13`, `e14`). [nota 01
   §3–§4; nota 03 D-03]
7. **Confirmación `e15`–`e18`** — higiene: sin target encodings, spw=auto +
   cold start, full hygiene → `e18` candidato (PR-AUC 0,8515, coste $3.195,
   FPR −65 %). [nota 01 H-01; nota 04 §5.1]
8. **INC-001** — el guard detecta la mutación de `artifacts/3.0.0`
   (`save_profiles()`), se restaura y repite el estudio; 214 pruebas en verde.
   [nota 01 H-11/H-12; nota 06 AR-16]
9. **Fusiones `s01`–`s08`** — `s06`@e18 PR-AUC máximo (0,8588), `s08`@e18 coste
   mínimo ($2.975); ADR-001 confirmada. [nota 01 §4.3/§8; nota 05]
10. **Recomendación del laboratorio: opción A (`e18`), decisión pendiente.**
    [nota 01 §15]
11. **2026-11-12, auditorías #1–#6** — verificación numérica, estadística, de
    variables, de arquitectura, de coste y de viabilidad productiva; `e18` no
    servible tal cual. [notas 02–07]
12. **Roadmap + decisión editorial** — 25 tarjetas RM-01…RM-25 con 4 olas y 5
    gates (nota 08); los autores narran como arquitectura final `s08@e18` con
    `is_cold_start` como entrada del base [AUTOR-DEC-B, AUTOR-DEC-A].

---

## 4. Preguntas que siguen abiertas

1. **[PENDIENTE]** ¿Se conocía el comportamiento constante cero de las features
   de velocity al decidir su exclusión en `e18`? ([AUTOR-04]: "No sé").
2. **[PENDIENTE]** ¿Por qué producción quedó en `sqrt` y el estudio usó `auto`
   para `e18`? ([AUTOR-07]: "No sé").
3. **[PENDIENTE]** ¿Por qué el estudio evaluó `s06` con los pesos retirados
   0,70/0,30 en lugar de los vigentes 0,85/0,15? (nota 02 P-03; sin respuesta
   del autor).
4. **[PENDIENTE]** ¿Se calibraron alguna vez los placeholders $5/$150 contra
   datos de negocio? ([AUTOR-08]: "probablemente sí" se pretendía; no consta
   que se hiciera).

---

## 5. Implicaciones para la redacción del informe

Frases que el informe ya puede escribir con respaldo combinado
(evidencia + declaración del autor):

1. "El modelo supervisado de partida era LightGBM, condición del primer commit
   y no una decisión del estudio; el estudio la conservó y la contrastó frente
   a una alternativa lineal, que resultó peor con la salvedad de que se
   entrenó con más filas." `% [AUTOR-01] [SV-001]`
2. "El Isolation Forest se introdujo para cubrir el cold start; el perfil de
   comportamiento, para dar soporte a la adaptatividad declarada en el
   anteproyecto." `% [AUTOR-02] [AUTOR-03]`
3. "El flag de cold start nació como mecanismo de gestión de falsos positivos
   en usuarios nuevos; la medición posterior lo reclasifica como marcador de
   fiabilidad del perfil (lift ≈ 0,86–1,00), consistente con esa intención." 
   `% [AUTOR-06] [FE-013]`
4. "La eliminación de los target encodings se decidió por el artefacto del
   generador; las auditorías posteriores la justificaron además por una causa
   estructural (inestabilidad OOF↔full-fit y OOF barajado) no conocida en el
   momento de la decisión." `% [AUTOR-05] [FE-004] [FE-006]`
5. "Los costes $5/$150 fueron placeholders del primer commit, con intención
   declarada de calibrarlos antes de la decisión final; ninguna cifra de coste
   del informe debe presentarse como validada." `% [AUTOR-08] [CR-01] [CR-03]`

Y las que **no** debe escribir (ver `notas/22`, sección "NO USAR").

---

**IDs de trazabilidad emitidos en esta nota:** `[AUTOR-01]`…`[AUTOR-08]`
(respuestas del autor) y `[AUTOR-DEC-A]`, `[AUTOR-DEC-B]` (decisiones
editoriales). [INFERIDO] la numeración y la agrupación.
