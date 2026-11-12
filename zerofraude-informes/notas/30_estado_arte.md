# Nota 30 — Estado del arte para el informe (referencias y matriz de posicionamiento)

> Nota de trabajo. Fecha: 2026-11-12. Propósito: sustentar la redacción de
> `informe/secciones/02-trabajos-relacionados.tex` (y cualquier mención del estado
> del arte en otras secciones) con referencias **verificadas**.
>
> **Método de verificación**: ver `notas/22_estado_del_arte.md` (apertura de cada
> DOI/URL, comprobación de título/autores/año/venue, y registro completo de
> descartes). Esta nota consolida el contenido normativo; `notas/22` es el registro
> de auditoría de la investigación.
>
> **Marcas**: `[V]` = DOI/URL abierto y coincidente el 2026-11-12. Fuente industrial
> abierta = blog técnico de empresa con URL estable (no revisada por pares).
> Clave BibTeX = entrada en `informe/refs.bib`.

---

## 1. Síntesis del estado del arte por tema

### 1.1 Modelos tabulares: GBDT frente a deep learning

El consenso práctico en datos transaccionales tabulares favorece los GBDT:
XGBoost [SOTA-007] aportó el boosting con regularización de segundo orden y manejo
sparse-aware de faltantes; LightGBM [SOTA-008] añadió GOSS y EFB; CatBoost [SOTA-009]
propuso ordered boosting y manejo de categóricas que evita el prediction shift por
fuga de targets (relevante para los target encodings auditados en `notas/04`). En
benchmarks tabulares de tamaño medio, los modelos basados en árboles no fueron
desplazados por deep learning en el estudio comparativo de 45 datasets de
Grinsztajn et al. [SOTA-010].

### 1.2 GNN para fraude en e-commerce

Cuando hay estructura de grafo explotable (usuario-ítem, dispositivos compartidos),
las GNN dominan la literatura aplicada: eFraudCom [SOTA-001] implementa un sistema
completo con GNNs competitivas sobre grafo heterogéneo; eBay desplegó xFraud
[SOTA-003] (detector + explainer sobre ~1.100 M nodos) y BRIGHT [SOTA-004] (GNN en
tiempo real, con latencia P99 acotada y manejo de información futura en grafos
dinámicos). La experiencia agregada de eBay [SOTA-002] documenta heterogeneidad,
escalabilidad, explicabilidad y evolución de patrones como desafíos permanentes.

### 1.3 Features de comportamiento y velocity

Las features de velocidad/agregación temporal y comportamiento de sesión son
estándar del dominio; la frontera actual aprende las agregaciones en lugar de
definirlas manualmente [SOTA-013].

### 1.4 Detección de anomalías no supervisada como señal auxiliar

Isolation Forest [SOTA-011] y su variante para streams, Random Cut Forest
[SOTA-012], son los detectores de referencia. En producción, la arquitectura
industrial abierta de AWS combina RCF (anomalías) y XGBoost (clasificación) como
señales paralelas [SOTA-005]; Carcillo et al. [SOTA-014] estudian la combinación de
ambos mundos como marco incremental.

### 1.5 Aprendizaje sensible al costo y umbrales

La línea dominante abandonó el umbral escalar global: costes instancia-dependientes
con umbral por caso (cslogit/csboost) [SOTA-015] y regiones de decisión 2D
(probabilidad + importe) coste-óptimas que no exigen probabilidades calibradas
[SOTA-016]. Para umbrales derivados de probabilidades, la calibración previa
(Platt/isotónico) es prerrequisito documentado [SOTA-017].

### 1.6 Validación temporal, etiquetas retrasadas y explicabilidad

La fuga de datos y la validación temporal inadecuada producen métricas
engañosamente altas [SOTA-019]; las etiquetas retrasadas son un problema estructural
del dominio, modelado clásicamente como clasificación de secuencias [SOTA-018]. La
explicabilidad por predicción tiene un estándar de facto (SHAP) [SOTA-020] y
precedentes industriales [SOTA-003, SOTA-006]. En infraestructura, los referentes
abiertos acotan latencia: < 100 ms en Stripe Radar [SOTA-006] y P99 acotada en
BRIGHT [SOTA-004].

---

## 2. Referencias verificadas (20) con datos bibliográficos

| ID | Clave BibTeX | Referencia | Aporte (una frase) |
|---|---|---|---|
| SOTA-001 | `zhang2022efraudcom` | Zhang, G., Li, Z., Huang, J., Wu, J., Zhou, C., Yang, J., Gao, J. (2022). "eFraudCom: An E-commerce Fraud Detection System via Competitive Graph Neural Networks". *ACM TOIS*, 40(3), 1-29. DOI 10.1145/3474379 [V] | Sistema completo de detección de fraude en e-commerce sobre grafo heterogéneo usuario-ítem (Taobao), con GNNs competitivas. |
| SOTA-002 | `rao2025ebay` | Rao, S. X., Han, Z., Yin, H., Jiang, J., Zhang, Z., Zhao, Y., Shan, Y. (2025). "Fraud detection at eBay". *Emerging Markets Review*, 66, 101277. DOI 10.1016/j.ememar.2025.101277 [V] | Revisión de la experiencia industrial de eBay a escala de producción (xFraud, BRIGHT, comportamiento, clickstream, no supervisado). |
| SOTA-003 | `rao2022xfraud` | Rao, S. X., Zhang, S., Han, Z., Zhang, Z., Min, W., Chen, Z., Shan, Y., Zhao, Y., Zhang, C. (2022). "xFraud: Explainable Fraud Transaction Detection". *PVLDB*, 15(3). DOI 10.14778/3494124.3494128; arXiv:2011.12193 [V] | Detector GNN heterogénea + explainer sobre grafo real de eBay (~1.100 M nodos); referente de explicabilidad industrial. |
| SOTA-004 | `lu2022bright` | Lu, M., Han, Z., Rao, S. X., Zhang, Z., Zhao, Y., Shan, Y., Raghunathan, R., Zhang, C., Jiang, J. (2022). "BRIGHT – Graph Neural Networks in Real-Time Fraud Detection". *CIKM 2022*. arXiv:2205.13084 [V] | GNN de producción en tiempo real; acota latencia (P99 reducida > 75 %) y el problema de información futura en grafos dinámicos. |
| SOTA-005 | `aws2022sagemaker` | Shen, X., Jain, V., Huang, X. (2022). "Detect fraudulent transactions using machine learning with Amazon SageMaker". *AWS Machine Learning Blog* (fuente industrial abierta). URL: aws.amazon.com/blogs/machine-learning/detect-fraudulent-transactions-using-machine-learning-with-amazon-sagemaker/ [V] | Arquitectura industrial abierta: RCF + XGBoost con manejo del desbalance. (Autores del post: Shen, Jain, Huang.) |
| SOTA-006 | `drapeau2023radar` | Drapeau, R. (Stripe) (2023). "How we built it: Stripe Radar". *Stripe Engineering Blog* (fuente industrial abierta). URL: stripe.dev/blog/how-we-built-it-stripe-radar [V] | Lecciones de producción: DNN multi-rama, latencia objetivo < 100 ms, FP ~0,1 %, explicabilidad al usuario. |
| SOTA-007 | `chen2016xgboost` | Chen, T., Guestrin, C. (2016). "XGBoost: A Scalable Tree Boosting System". *KDD '16*, 785-794. DOI 10.1145/2939672.2939785 [V] | GBDT con regularización de segundo orden y manejo sparse-aware de faltantes. |
| SOTA-008 | `ke2017lightgbm` | Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., Liu, T.-Y. (2017). "LightGBM: A Highly Efficient Gradient Boosting Decision Tree". *NeurIPS 30*, 3149-3157. URL proceedings.neurips.cc [V] | GOSS y EFB: aceleración del entrenamiento GBDT manteniendo precisión. |
| SOTA-009 | `prokhorenkova2018catboost` | Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., Gulin, A. (2018). "CatBoost: unbiased boosting with categorical features". *NeurIPS 31*, 6639-6649. URL proceedings.neurips.cc [V] | Ordered boosting y categóricas sin prediction shift por fuga de targets. |
| SOTA-010 | `grinsztajn2022tree` | Grinsztajn, L., Oyallon, E., Varoquaux, G. (2022). "Why do tree-based models still outperform deep learning on typical (tabular) data?". *NeurIPS 35 (D&B)*, 507-520. DOI 10.52202/068431-0037; arXiv:2207.08815 [V] | Benchmark de 45 datasets tabulares: los árboles siguen siendo el estado del arte en tabular mediano. |
| SOTA-011 | `liu2008isolationforest` | Liu, F. T., Ting, K. M., Zhou, Z.-H. (2008). "Isolation Forest". *ICDM 2008*, 413-422. DOI 10.1109/ICDM.2008.17 [V] | Fundamento del detector de anomalías no supervisado lineal en n; base de la señal `anomaly_score`. |
| SOTA-012 | `guha2016rcf` | Guha, S., Mishra, N., Roy, G., Schrijvers, O. (2016). "Robust Random Cut Forest Based Anomaly Detection on Streams". *ICML 2016*, PMLR 48:2712-2721. URL proceedings.mlr.press/v48/guha16.html [V] | Variante robusta para flujos dinámicos; algoritmo usado por AWS como señal no supervisada. |
| SOTA-013 | `ling2023temporalaggregations` | Ling, X., Yan, D., Alsallakh, B., Pandey, A., Bakshi, M., Bhattacharya, P. (2023). "Learned Temporal Aggregations for Fraud Classification on E-Commerce Platforms". *WWW '23 Companion*, 1365-1372. DOI 10.1145/3543873.3587632 [V] | Agregaciones temporales de estilo velocity aprendidas, evaluadas sobre datos reales de e-commerce (Meta). |
| SOTA-014 | `carcillo2021combining` | Carcillo, F., Le Borgne, Y.-A., Caelen, O., Kessaci, Y., Oblé, F., Bontempi, G. (2021). "Combining unsupervised and supervised learning in credit card fraud detection". *Information Sciences*, 557, 317-331. DOI 10.1016/j.ins.2019.05.042 [V] | Combinación no supervisada + supervisada y estudio del drift en fraude con tarjetas. |
| SOTA-015 | `hoppner2022instance` | Höppner, S., Baesens, B., Verbeke, W., Verdonck, T. (2022). "Instance-dependent cost-sensitive learning for detecting transfer fraud". *EJOR*, 297(1), 291-300. DOI 10.1016/j.ejor.2021.05.028 [V] | Umbral instancia-dependiente y clasificadores cslogit/csboost que minimizan la pérdida financiera. |
| SOTA-016 | `rella2024costsensitive` | Rella, J. C., Cao, R., Vilar, J. M. (2024). "Cost-sensitive thresholding over a two-dimensional decision region for fraud detection". *Information Sciences*, 657, 119956. DOI 10.1016/j.ins.2023.119956 [V] | Región de decisión 2D (probabilidad + importe) coste-óptima sin exigir calibración. |
| SOTA-017 | `niculescumizil2005predicting` | Niculescu-Mizil, A., Caruana, R. (2005). "Predicting good probabilities with supervised learning". *ICML '05*, 625-632. DOI 10.1145/1102351.1102430 [V] | Mala calibración de boosting y otros modelos y su corrección por Platt/isotónico. |
| SOTA-018 | `jurgovsky2018sequence` | Jurgovsky, J., Granitzer, M., Ziegler, K., Calabretto, S., Portier, P.-E., He-Guelton, L., Caelen, O. (2018). "Sequence classification for credit-card fraud detection". *Expert Systems with Applications*, 100, 234-245. DOI 10.1016/j.eswa.2018.01.037 [V] | Clasificación de secuencias del historial de la tarjeta; referencia clásica de etiquetas retrasadas. |
| SOTA-019 | `hayat2025leakage` | Hayat, K., Magnier, B. (2025). "Data Leakage and Deceptive Performance: A Critical Examination of Credit Card Fraud Detection Methodologies". *Mathematics*, 13(16), 2563. DOI 10.3390/math13162563 [V] | Evidencia de que la fuga y la validación temporal inadecuada producen métricas engañosas. |
| SOTA-020 | `lundberg2017shap` | Lundberg, S. M., Lee, S.-I. (2017). "A Unified Approach to Interpreting Model Predictions". *NeurIPS 30 (NIPS 2017)*. arXiv:1705.07874 [V] | SHAP: atribución por predicción individual con garantías de consistencia. |

Distribución: 12 referencias 2020-2026 (SOTA-001…006, 010, 013…016, 019); 8
fundacionales anteriores a 2020 (SOTA-007…009, 011, 012, 017, 018, 020), incluidas
por ser la base de las familias que ZeroFraudE usa. Venues revisados: 17; fuentes
industriales abiertas: 2 (SOTA-005, SOTA-006, marcadas como tales).

---

## 3. Matriz de posicionamiento ZeroFraudE vs. estado del arte

Escala: VENTAJA DEFENDIBLE / PARIDAD / DESVENTAJA / NO COMPARABLE. Regla del
proyecto: la evaluación propia es sobre datos sintéticos, por lo que **ninguna
afirmación de superioridad en precisión es admisible** [notas/01 · H-08;
notas/04 · FE-001]. La justificación completa de cada celda está en
`notas/22_estado_del_arte.md` §3; aquí se resume el estado y el sustento.

| # | Dimensión | Estado | Sustento |
|---|---|---|---|
| MAT-01 | Modelo de predicción | PARIDAD | Misma familia GBDT que el estándar [SOTA-007…010]; lineal descartado con evidencia [notas/01 · H-06]; rendimiento no comparable [notas/01 · H-08, notas/04 · FE-001] |
| MAT-02 | Señales de comportamiento y velocity | DESVENTAJA | El historial de serving borra el 78,57 % de las ráfagas (96,43 % del fraude); cold start efectivo 16,83 % [notas/06 · AR-05, AR-06; notas/08 · RM-01]; el SOTA aprende agregaciones sobre datos reales [SOTA-013] |
| MAT-03 | Costo de inferencia e infraestructura | PARIDAD | Componentes CPU baratos y medidos (IF ≈ 7,7 ms; meta-modelo 0,18 ms) [notas/06 · PR-26, PR-27], consistentes con la referencia AWS [SOTA-005]; brechas de estado/concurrencia documentadas [notas/06 · AR-02, AR-03, AR-08] |
| MAT-04 | Latencia | DESVENTAJA | p50 121-173 ms, p95 178-252 ms vs. presupuesto 50 ms [notas/06 · AR-07; notas/08 · RM-18]; referentes < 100 ms [SOTA-004, SOTA-006] |
| MAT-05 | Política de decisión sensible al costo | PARIDAD | Estructura completa con sensibilidad documentada [notas/07 · CR-07, CR-10, CR-11; notas/01 · H-07]; el SOTA avanza a instancia-dependiente y 2D [SOTA-015, SOTA-016] |
| MAT-06 | Validación temporal y estadística | **VENTAJA DEFENDIBLE** | Test sellado, bootstrap pareado, jackknife por usuario/bloques, max-T, winner's curse, límites de resolución publicados [notas/03 · D-02, D-06, D-07, D-09, D-11, D-12, D-17; notas/01 · H-09, H-10] |
| MAT-07 | Auditabilidad y reproducibilidad | DESVENTAJA | Positivos (SHA-256, guard de INC-001) [notas/06 · PR-37; notas/01 · H-11] frente a hallazgos bloqueantes abiertos [notas/06 · AR-01, AR-02, AR-14, AR-15, AR-16; notas/08 · RM-07…RM-11] |
| MAT-08 | Manejo de etiquetas retrasadas | DESVENTAJA | Sin canal de etiquetas; verdad sesgada por la política de alertas [notas/06 · AR-11; notas/08 · RM-23]; el dominio lo modela explícitamente [SOTA-018] |
| MAT-09 | Señal auxiliar no supervisada | PARIDAD | ADR-001 respaldado por ablation propia [notas/01 · H-03, H-04]; estructura equivalente a la referencia industrial [SOTA-005, SOTA-011, SOTA-012; SOTA-014] |

No cubierto por notas 01-09/20-21: explicabilidad por predicción (SHAP no integrado
ni auditado) → NO COMPARABLE, pendiente de evidencia.

---

## 4. Párrafo de cierre "por qué ZeroFraudE se distingue" (borrador, solo VENTAJA DEFENDIBLE)

ZeroFraudE se distingue del estado del arte revisado en una sola dimensión con
ventaja defendible: la validación temporal y estadística del proceso de modelado
(MAT-06). El proyecto no reporta métricas de precisión comparables — su evaluación
usa datos sintéticos, limitación que declara de forma explícita [notas/01 · H-08] —
pero documenta un protocolo de incertidumbre completo: partición temporal con test
sellado y hueco temporal controlado [notas/03 · D-02], bootstrap pareado, jackknife
por usuario y por bloques diarios, control de multiplicidad con max-T y análisis de
winner's curse sobre la selección de arquitectura [notas/03 · D-06, D-07, D-11,
D-17], con límites de resolución publicados (diferencias menores a ~0,01 de PR-AUC
o ~$300 declaradas no distinguibles). Esta cuantificación de incertidumbre, junto
con la trazabilidad de cada cifra a notas de auditoría y el rechazo explícito de
comparabilidad con datos reales, es consistente con la crítica de la literatura
revisada a las evaluaciones con fuga y validación temporal inadecuada [SOTA-019],
pero en ZeroFraudE está implementada y verificada, no solo recomendada. La
contribución defendible no es un modelo más preciso, sino un proceso de decisión
auditable en el que cada resultado publicado lleva acotada su incertidumbre.

---

## 5. Reglas de uso en el informe

1. Citar únicamente las 20 referencias de §2 (o las incluidas en `refs.bib`).
2. Las fuentes industriales abiertas (SOTA-005, SOTA-006) se citan como tales, no
   como literatura revisada por pares.
3. No afirmar superioridad en precisión: la evaluación propia es sintética
   [notas/01 · H-08]. Vocabulario sin superlativos ("candidato", "consistente
   con", "no distinguible").
4. Para sustentar cifras del proyecto en el `.tex`, citar el ID de la nota de
   origen en comentario LaTeX (p. ej. `% [notas/03 · D-07]`).
5. Los descartes y correcciones de DOI incorrectos están en `notas/22` §5; no
   reintroducirlos.

## 6. Índice de IDs

| ID | Contenido |
|---|---|
| SOTA-001…020 | Referencias verificadas (§2; claves BibTeX en `informe/refs.bib`) |
| MAT-01…09 | Matriz de posicionamiento (§3; justificación completa en `notas/22` §3) |
