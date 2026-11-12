# Nota 22 — Estado del arte: pipelines de ML para detección de fraude en e-commerce

> Nota de trabajo. Investigación realizada el 2026-11-12. Objetivo: mapear el estado
> del arte y posicionar ZeroFraudE sin afirmar superioridad de precisión (la
> evaluación propia es sobre datos sintéticos; [notas/01 · H-08], [notas/04 · FE-001]).
>
> **Método de verificación**: cada referencia fue verificada abriendo su DOI o URL
> (doi.org, Crossref, proceedings oficiales, arXiv o blog técnico con URL estable)
> y comprobando título, autores, año y venue. Se descartaron candidatos que no
> abrían o cuyo DOI resolvía a otro trabajo (ver §5). Nada se completó de memoria.
>
> **Nota de alcance (2026-11-12)**: el contenido normativo para el informe está
> consolidado en `notas/30_estado_arte.md` (síntesis por tema, referencias con
> claves BibTeX y matriz resumida). Esta nota conserva el método de verificación
> y el registro de descartes; los IDs `SOTA-001…020` y `MAT-01…09` son los mismos
> en ambas.
>
> **Marcas**: `[VERIFICADO]` = DOI/URL abierto y coincidente. Los IDs de esta nota
> son `SOTA-001…020` (referencias) y `MAT-01…09` (matriz de posicionamiento).

---

## 1. Referencias verificadas (20)

Semillas del anteproyecto: SOTA-001 (eFraudCom), SOTA-002 (eBay), SOTA-005 (AWS).

### Sistemas industriales y grafos (2020-2026)

- **SOTA-001** [VERIFICADO] Zhang, G., Li, Z., Huang, J., Wu, J., Zhou, C., Yang, J., Gao, J. (2022). "eFraudCom: An E-commerce Fraud Detection System via Competitive Graph Neural Networks". *ACM Transactions on Information Systems*, 40(3), 1-29. DOI: https://doi.org/10.1145/3474379
  Aporta: sistema completo (no solo modelo) de detección de fraude en e-commerce sobre grafo heterogéneo usuario-ítem (Taobao), con GNNs competitivas.
  Verificación: doi.org → ACM DL; título, autores, venue y paginación coinciden.

- **SOTA-002** [VERIFICADO] Rao, S. X., Han, Z., Yin, H., Jiang, J., Zhang, Z., Zhao, Y., Shan, Y. (2025). "Fraud detection at eBay". *Emerging Markets Review*, 66, 101277. DOI: https://doi.org/10.1016/j.ememar.2025.101277
  Aporta: revisión de la experiencia industrial de eBay a escala de producción (xFraud, BRIGHT, comportamiento de usuario, clickstream, detección no supervisada).
  Verificación: doi.org → ScienceDirect; título, autores, venue y número de artículo coinciden.

- **SOTA-003** [VERIFICADO] Rao, S. X., Zhang, S., Han, Z., Zhang, Z., Min, W., Chen, Z., Shan, Y., Zhao, Y., Zhang, C. (2022). "xFraud: Explainable Fraud Transaction Detection". *Proceedings of the VLDB Endowment*, 15(3). DOI: https://doi.org/10.14778/3494124.3494128 — URL abierta: https://arxiv.org/abs/2011.12193
  Aporta: detector GNN heterogénea + explainer sobre grafo real de eBay (~1.100 M nodos); referente de explicabilidad por transacción en producción.
  Verificación: arXiv (título, autores, "Related DOI" PVLDB) y DOI PVLDB coinciden.

- **SOTA-004** [VERIFICADO] Lu, M., Han, Z., Rao, S. X., Zhang, Z., Zhao, Y., Shan, Y., Raghunathan, R., Zhang, C., Jiang, J. (2022). "BRIGHT – Graph Neural Networks in Real-Time Fraud Detection". *CIKM 2022*. URL abierta: https://arxiv.org/abs/2205.13084
  Aporta: GNN de producción en tiempo real; acota latencia (P99 reducida > 75 %, speedup 7,8× en inferencia) y el problema de información futura en grafos dinámicos.
  Verificación: arXiv; título, 9 autores y comentario de aceptación en CIKM coinciden. (El DOI de ACM DL no se abrió directamente; se cita por arXiv abierto.)

- **SOTA-005** [VERIFICADO] Shen, X., Jain, V., Huang, X. (2022). "Detect fraudulent transactions using machine learning with Amazon SageMaker". *AWS Machine Learning Blog*, 19 oct. 2022. URL: https://aws.amazon.com/blogs/machine-learning/detect-fraudulent-transactions-using-machine-learning-with-amazon-sagemaker/
  Aporta: arquitectura industrial abierta de referencia: Random Cut Forest (anomalías, no supervisado) + XGBoost (clasificación) con manejo del desbalance; semilla del anteproyecto. (Autores del post: Shen, Jain y Huang, no "AWS" genérico.)
  Verificación: URL abierta; título, autores, fecha (19-10-2022) y contenido coinciden.

- **SOTA-006** [VERIFICADO] Drapeau, R. (Stripe) (2023). "How we built it: Stripe Radar". *Stripe Engineering Blog*, 29 mar. 2023. URL: https://stripe.dev/blog/how-we-built-it-stripe-radar
  Aporta: lecciones de producción de un sistema comercial: evolución de XGBoost+DNN a DNN multi-rama tipo ResNeXt, latencia objetivo < 100 ms, FP ~0,1 % y explicabilidad hacia el usuario final. Fuente industrial abierta (no revisada por pares).
  Verificación: URL abierta; título, autor, fecha y contenido coinciden.

### Modelos tabulares: GBDT vs. deep learning (fundacionales + 2022)

- **SOTA-007** [VERIFICADO] Chen, T., Guestrin, C. (2016). "XGBoost: A Scalable Tree Boosting System". *KDD '16*, 785-794. DOI: https://doi.org/10.1145/2939672.2939785
  Aporta: GBDT con regularización de segundo orden y manejo sparse-aware de faltantes; base práctica del modelado tabular en fraude.

- **SOTA-008** [VERIFICADO] Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., Liu, T.-Y. (2017). "LightGBM: A Highly Efficient Gradient Boosting Decision Tree". *NeurIPS 30 (NIPS 2017)*, 3149-3157. URL: https://proceedings.neurips.cc/paper_files/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html
  Aporta: GOSS y EFB, que aceleran el entrenamiento GBDT manteniendo precisión.
  Nota: el arXiv:1711.07106 a menudo citado como LightGBM NO lo es (resuelve a otro trabajo); se cita por los proceedings oficiales.

- **SOTA-009** [VERIFICADO] Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., Gulin, A. (2018). "CatBoost: unbiased boosting with categorical features". *NeurIPS 31 (NeurIPS 2018)*, 6639-6649. URL: https://proceedings.neurips.cc/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html
  Aporta: ordered boosting y manejo de categóricas que evita el prediction shift por fuga de targets; directamente relevante para los target encodings de ZeroFraudE [notas/04].

- **SOTA-010** [VERIFICADO] Grinsztajn, L., Oyallon, E., Varoquaux, G. (2022). "Why do tree-based models still outperform deep learning on typical (tabular) data?". *NeurIPS 35, Datasets and Benchmarks Track*, 507-520. DOI: https://doi.org/10.52202/068431-0037 — Preprint: https://arxiv.org/abs/2207.08815
  Aporta: benchmark de 45 datasets tabulares: los modelos basados en árboles siguen siendo el estado del arte en datos tabulares de tamaño medio; la brecha se atribuye a sesgos inductivos.

### Features de comportamiento / velocity y señal auxiliar no supervisada

- **SOTA-011** [VERIFICADO] Liu, F. T., Ting, K. M., Zhou, Z.-H. (2008). "Isolation Forest". *ICDM 2008*, 413-422. DOI: https://doi.org/10.1109/ICDM.2008.17
  Aporta: fundamento del detector de anomalías no supervisado lineal en n y con baja memoria; base conceptual de la señal `anomaly_score` del pipeline.

- **SOTA-012** [VERIFICADO] Guha, S., Mishra, N., Roy, G., Schrijvers, O. (2016). "Robust Random Cut Forest Based Anomaly Detection on Streams". *ICML 2016*, PMLR 48:2712-2721. URL: https://proceedings.mlr.press/v48/guha16.html
  Aporta: variante robusta para flujos dinámicos (noción de "externality"); es el algoritmo que AWS usa como señal no supervisada en SOTA-005.

- **SOTA-013** [VERIFICADO] Ling, X., Yan, D., Alsallakh, B., Pandey, A., Bakshi, M., Bhattacharya, P. (2023). "Learned Temporal Aggregations for Fraud Classification on E-Commerce Platforms". *Companion Proceedings of the ACM Web Conference 2023 (WWW '23 Companion)*, 1365-1372. DOI: https://doi.org/10.1145/3543873.3587632
  Aporta: agregaciones temporales de estilo velocity aprendidas (no manuales) y evaluadas sobre datos reales de plataformas de e-commerce (Meta).
  Verificación: Crossref (registro completo: 6 autores, páginas 1365-1372, WWW '23).

- **SOTA-014** [VERIFICADO] Carcillo, F., Le Borgne, Y.-A., Caelen, O., Kessaci, Y., Oblé, F., Bontempi, G. (2021). "Combining unsupervised and supervised learning in credit card fraud detection". *Information Sciences*, 557, 317-331. DOI: https://doi.org/10.1016/j.ins.2019.05.042
  Aporta: combinación explícita de detección no supervisada + supervisada y estudio de la evolución temporal de la distribución (drift) en fraude con tarjetas.
  Nota: el DOI 10.1016/j.ins.2018.07.015 que circula en varias fuentes NO es este paper; el correcto es 10.1016/j.ins.2019.05.042 (volumen 557, 2021).

### Aprendizaje sensible al costo, umbrales y calibración

- **SOTA-015** [VERIFICADO] Höppner, S., Baesens, B., Verbeke, W., Verdonck, T. (2022). "Instance-dependent cost-sensitive learning for detecting transfer fraud". *European Journal of Operational Research*, 297(1), 291-300. DOI: https://doi.org/10.1016/j.ejor.2021.05.028
  Aporta: umbral de decisión instancia-dependiente derivado de la matriz de costes por caso, más los clasificadores cslogit/csboost que minimizan la pérdida financiera directamente.

- **SOTA-016** [VERIFICADO] Rella, J. C., Cao, R., Vilar, J. M. (2024). "Cost-sensitive thresholding over a two-dimensional decision region for fraud detection". *Information Sciences*, 657, 119956. DOI: https://doi.org/10.1016/j.ins.2023.119956
  Aporta: generaliza el umbral escalar a una región 2D (probabilidad estimada + importe) con regla coste-óptima que no exige probabilidades calibradas.

- **SOTA-017** [VERIFICADO] Niculescu-Mizil, A., Caruana, R. (2005). "Predicting good probabilities with supervised learning". *ICML '05*, 625-632. DOI: https://doi.org/10.1145/1102351.1102430
  Aporta: análisis empírico de la mala calibración de boosting y otros modelos y su corrección por Platt/isotónico; base teórica de calibrar antes de fijar umbrales.

### Validación temporal, etiquetas retrasadas, drift y explicabilidad

- **SOTA-018** [VERIFICADO] Jurgovsky, J., Granitzer, M., Ziegler, K., Calabretto, S., Portier, P.-E., He-Guelton, L., Caelen, O. (2018). "Sequence classification for credit-card fraud detection". *Expert Systems with Applications*, 100, 234-245. DOI: https://doi.org/10.1016/j.eswa.2018.01.037
  Aporta: modela el historial de la tarjeta como secuencia (RNN/LSTM) y es referencia clásica del problema de etiquetas que se conocen con retraso.

- **SOTA-019** [VERIFICADO] Hayat, K., Magnier, B. (2025). "Data Leakage and Deceptive Performance: A Critical Examination of Credit Card Fraud Detection Methodologies". *Mathematics*, 13(16), 2563. DOI: https://doi.org/10.3390/math13162563
  Aporta: evidencia experimental de que la fuga de datos y la validación temporal inadecuada en datos de transacciones producen métricas engañosamente altas.

- **SOTA-020** [VERIFICADO] Lundberg, S. M., Lee, S.-I. (2017). "A Unified Approach to Interpreting Model Predictions". *NIPS 2017*. URL: https://arxiv.org/abs/1705.07874
  Aporta: SHAP, marco unificado de valores de Shapley para atribución por predicción individual con garantías de consistencia.

**Distribución temporal**: 12 referencias 2020-2026 (SOTA-001…006, 010, 013…016, 019); 8 fundacionales anteriores a 2020 (SOTA-007…009, 011, 012, 017, 018, 020), incluidas porque el propio estado del arte las cita como base de las familias que ZeroFraudE usa (GBDT, IF, calibración, SHAP). Venues revisados: 17; fuentes industriales abiertas no revisadas por pares: SOTA-005 y SOTA-006 (marcadas como tales).

---

## 2. Lectura del estado del arte (síntesis)

- **Modelos**: el consenso práctico en datos tabulares transaccionales favorece GBDT (XGBoost/LightGBM/CatBoost) [SOTA-007…009]; en benchmarks tabulares medianos los árboles siguen sin ser desplazados por deep learning [SOTA-010]. Las GNN dominan cuando hay estructura de grafo explotable (usuarios-ítems, dispositivos compartidos) y se han desplegado industrialmente (eFraudCom, xFraud, BRIGHT) [SOTA-001, 003, 004], con desafíos abiertos de escalabilidad y evolución de patrones reconocidos en la propia literatura [SOTA-002].
- **Señales**: las features de velocity/agregación temporal y de comportamiento de sesión son estándar; la frontera actual aprende las agregaciones en lugar de definirlas a mano [SOTA-013]. La señal no supervisada opera en producción en paralelo al clasificador (RCF + XGBoost en AWS) [SOTA-005, SOTA-011, SOTA-012], y su fusión con lo supervisado se estudia como marco incremental [SOTA-014].
- **Decisión**: la línea dominante ya no usa umbral global escalar: se pasa a costes instancia-dependientes [SOTA-015] y regiones de decisión 2D con el importe [SOTA-016]; la calibración previa es prerrequisito documentado para umbrales derivados de probabilidades [SOTA-017].
- **Evaluación**: la fuga y la validación temporal inadecuada producen métricas engañosas [SOTA-019]; las etiquetas retrasadas son un problema estructural del dominio [SOTA-018]; la explicabilidad por predicción tiene un estándar de facto (SHAP) [SOTA-020] y precedentes industriales (xFraud, Radar) [SOTA-003, SOTA-006].
- **Infraestructura**: los sistemas industriales abiertos acotan latencia (< 100 ms en Radar [SOTA-006]; P99 en BRIGHT [SOTA-004]) y describen infra de serving madura; la experiencia agregada de eBay documenta heterogeneidad, escalabilidad y evolución de patrones como desafíos permanentes [SOTA-002].

---

## 3. Matriz de posicionamiento ZeroFraudE vs. estado del arte

Escala: VENTAJA DEFENDIBLE / PARIDAD / DESVENTAJA / NO COMPARABLE. Regla del proyecto: la evaluación propia es sobre datos sintéticos, por lo que **ninguna afirmación de superioridad en precisión es admisible** [notas/01 · H-08; notas/04 · FE-001].

| # | Dimensión | Estado | Justificación | Sustento |
|---|---|---|---|---|
| MAT-01 | Modelo de predicción | PARIDAD | ZeroFraudE usa la misma familia GBDT que domina el tabular [SOTA-007…010]; el candidato lineal fue descartado con evidencia (H-06) y no se adoptan GNN/DL. La clase de modelo es equivalente al estándar; el rendimiento no es comparable por datos sintéticos con etiqueta determinista (P(fraude\|firma) = 1,000) [FE-001]. | [notas/01 · H-06, H-08] |
| MAT-02 | Señales de comportamiento y velocity | DESVENTAJA | El concepto existe (velocity, perfiles, cold start), pero la desalineación train↔serving está documentada: el historial de serving difiere del batch y el filtro borra el 78,57 % de las ráfagas, que concentran el 96,43 % del fraude [AR-05]; estado inicial = perfil congelado, cold start efectivo 16,83 % [AR-06]. El estado del arte aprende agregaciones temporales sobre datos reales [SOTA-013]. | [notas/06 · AR-05, AR-06; notas/08 · RM-01] |
| MAT-03 | Costo de inferencia e infraestructura | PARIDAD | Arquitectura ligera y consistente con la referencia industrial abierta de AWS (GBDT + señal no supervisada en paralelo) [SOTA-005]: componentes de CPU baratos (IF ≈ 7,7 ms por decisión; meta-modelo 0,18 ms; release 3,9 MB) [PR-26/27]. Pero brechas de infraestructura documentadas sin remediar: estado no compartido entre réplicas [AR-03], escritura no atómica [AR-02], capacidad 5-8 decisiones/s [AR-08]. | [notas/06 · PR-26, PR-27, AR-02, AR-03, AR-08] |
| MAT-04 | Latencia | DESVENTAJA | p50 121-173 ms y p95 178-252 ms contra un presupuesto declarado de 50 ms [AR-07]; 62 % del tiempo en `pandas.to_datetime` [RM-18]. Referentes industriales: < 100 ms (Radar) [SOTA-006] y P99 acotada (BRIGHT) [SOTA-004]. | [notas/06 · AR-07, AR-08; notas/08 · RM-18, RM-19] |
| MAT-05 | Política de decisión sensible al costo | PARIDAD | La estructura es completa: umbral coste-óptimo + punto fijo de salvaguarda (0,50) + análisis de sensibilidad del ranking ante el supuesto de costes + documentación de la interacción umbral↔calibración [CR-07, CR-10, CR-11/12]. Límites: costes globales declarados no validados [CR-01/02], política de bandas desalineada con la de coste [CR-14], y el estado del arte avanza hacia costes instancia-dependientes [SOTA-015] y regiones 2D [SOTA-016], que ZeroFraudE no implementa. | [notas/07 · CR-01, CR-07, CR-10, CR-11, CR-14; notas/01 · H-07] |
| MAT-06 | Validación temporal y estadística | **VENTAJA DEFENDIBLE** | Protocolo completo y documentado: partición temporal con test sellado, bootstrap pareado, jackknife por usuario y por bloques diarios, control de multiplicidad (max-T), análisis de winner's curse en la selección de arquitectura y límites explícitos de resolución (diferencias < ~0,01 PR-AUC o < ~$300 no resolubles) [D-06…D-12, D-17]. Las propias limitaciones (un split, una semilla, partición pequeña) están declaradas, no ocultas [H-09, H-10]. La literatura revisada documenta que este tipo de validación suele faltar [SOTA-019]; ZeroFraudE la aplica y audita — como rigor de proceso, no como superioridad de métricas. | [notas/03 · D-06, D-07, D-09, D-11, D-12, D-17; notas/01 · H-09, H-10] |
| MAT-07 | Auditabilidad y reproducibilidad | DESVENTAJA | Positivos reales: generador determinista con SHA-256 y MD5 verificados [PR-37], guard de artefactos que detectó y abortó el incidente INC-001 [H-11], 214 pruebas en verde tras restaurar [H-12]. Pero los hallazgos bloqueantes siguen abiertos: la evidencia del laboratorio no está versionada [AR-15], las pruebas de integración mutan el release que validan [AR-16], el estado runtime muta el artefacto publicado (86,8 % del release) [AR-01/02], y el guard detecta pero no previene [AR-14]. Las remediaciones están propuestas [RM-07…RM-11] y priorizadas [notas/21], no implementadas. | [notas/06 · AR-01, AR-02, AR-14, AR-15, AR-16, PR-37; notas/01 · H-11, H-12; notas/08 · RM-07…RM-11; notas/21] |
| MAT-08 | Manejo de etiquetas retrasadas | DESVENTAJA | No existe canal de etiquetas: `transactions` no tiene columna de etiqueta y la única "verdad" es la decisión del analista, sesgada por la política de alertas (solo HIGH/CRITICAL generan alerta) [AR-11]. El material existe (reaper programado, decisiones de alerta persistidas) y la remediación está acotada (1-2 migraciones) [RM-23], pero hoy el proyecto no maneja el retraso de etiquetas que el estado del arte modela explícitamente [SOTA-018]. | [notas/06 · AR-11; notas/08 · RM-23, RM-24] |
| MAT-09 | Señal auxiliar no supervisada (anomalías) | PARIDAD | La estructura coincide con la referencia industrial (señal no supervisada separada del score, AWS RCF + XGBoost) [SOTA-005, SOTA-011, SOTA-012] y con la línea que estudia la combinación [SOTA-014]. ADR-001 (anomalía como señal de escalada, fuera del score) está respaldado por ablation propia: integrar `anomaly_score` al score costó +$1.265 con +343 FP [H-04]; combinar ambas señales empeoró el PR-AUC [H-03]. Decisión de diseño defendible, con evidencia ablativa documentada. | [notas/01 · H-03, H-04] |

No cubierto por las notas 01-09/20-21 (sin sustento trazable): explicabilidad por predicción (SHAP u otro atribuidor no está integrado ni auditado; el material de apoyo en `docs/model-card.md` no tiene ficha en notas). Categoría: NO COMPARABLE, pendiente de evidencia.

---

## 4. Por qué ZeroFraudE se distingue (borrador para el informe; solo VENTAJA DEFENDIBLE)

ZeroFraudE se distingue del estado del arte revisado en una sola dimensión con ventaja defendible: la validación temporal y estadística del proceso de modelado (MAT-06). El proyecto no reporta métricas de precisión comparables — su evaluación usa datos sintéticos, limitación que declara de forma explícita [notas/01 · H-08] — pero documenta un protocolo de incertidumbre completo: partición temporal con test sellado y hueco temporal controlado [notas/03 · D-02], bootstrap pareado, jackknife por usuario y por bloques diarios, control de multiplicidad con max-T y análisis de winner's curse sobre la selección de arquitectura [notas/03 · D-06, D-07, D-11, D-17], con límites de resolución publicados (diferencias menores a ~0,01 de PR-AUC o ~$300 declaradas no distinguibles). Esta cuantificación de incertidumbre, junto con la trazabilidad de cada cifra a notas de auditoría y el rechazo explícito de comparabilidad con datos reales, es consistente con la crítica de la literatura revisada a las evaluaciones con fuga y validación temporal inadecuada [SOTA-019], pero en ZeroFraudE está implementada y verificada, no solo recomendada. La contribución defendible no es un modelo más preciso, sino un proceso de decisión auditable en el que cada resultado publicado lleva acotada su incertidumbre.

---

## 5. Trazabilidad de descartes (para auditoría de la propia investigación)

Candidatos que NO pasaron la verificación (DOI/URL abierta con título coincidente) y su destino:

| Candidato | Motivo del descarte |
|---|---|
| arXiv:1711.07106 como "LightGBM" | Resuelve a otro trabajo (3D-printed skull models); se citan los proceedings oficiales [SOTA-008]. |
| arXiv:1810.11363 como CatBoost (Prokhorenkova) | Es otro paper del equipo (Dorogush et al.); el correcto es arXiv:1706.09516 / proceedings [SOTA-009]. |
| DOI 10.1016/j.asoc.2014.02.002 (Bahnsen, ASOC) | Resuelve a "SVM applications in hydrology" (Raghavendra & Deka). |
| DOI 10.1109/ICDM.2014.63 (Bahnsen, ICDM) | Resuelve a "Online Feature Selection for Big Data" (Yu et al.). |
| DOI 10.1016/j.ins.2018.07.015 (Carcillo) | Resuelve a "Wavelet-denoising multiple echo state networks" (Xu et al.); el correcto es 10.1016/j.ins.2019.05.042 [SOTA-014]. |
| DOI 10.1109/ICDM.2016.0067 (RCF) | Resuelve a otro trabajo (Ye et al., becas estudiantiles); se cita la versión ICML 2016 PMLR [SOTA-012]. |
| "Bergmeir et al., IJCAI 2018, cross-validation time series" | No existe con ese título/venue (verificado en ijcai.org, Crossref, OpenAlex); existe Bergmeir & Benítez 2012 (Info Sciences 191, DOI 10.1016/j.ins.2011.12.028), no incluido por límite de 20. |
| Amekoe et al. 2024 (arXiv:2409.10111, delayed labels streaming) | Existencia verificada, pero solo preprint sin venue revisado; excluido por la regla de priorizar venues revisados (topic cubierto por SOTA-018). |
| Cheng et al. (DOI 10.1007/s11704-024-40474-y, survey GNN fraude, Frontiers of Computer Science) | Existencia verificada; excluido por límite de 20 (GNN ya cubierto por SOTA-001, 003, 004). |
| Onwudebelu et al. 2026 (DOI 10.1016/j.engappai.2026.115641, behavior-aware) | Existencia verificada; excluido por límite de 20 y rol de soporte secundario. |
| Borisov et al., survey DL tabular (IEEE TNNLS, DOI 10.1109/TNNLS.2022.3229161) | Existencia verificada; excluido por límite de 20 (rol equivalente a SOTA-010). |
| Guo et al. 2017 (arXiv:1706.04599, temperature scaling) | Existencia verificada; excluido por límite de 20 (rol equivalente a SOTA-017). |

## 6. Índice de IDs de esta nota

| ID | Contenido | Origen |
|---|---|---|
| SOTA-001…020 | Referencias verificadas (§1) | doi.org/Crossref/proceedings/arXiv/blogs, 2026-11-12 |
| MAT-01…09 | Matriz de posicionamiento (§3) | Referencias §1 + notas/01-09 y notas/20-21 |
| §4 | Párrafo "por qué ZeroFraudE se distingue" | MAT-06 + SOTA-019 |
