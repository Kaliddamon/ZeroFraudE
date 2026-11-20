# Verificación de referencias bibliográficas

Fecha: 2026-11-19/20. Método: resolución de DOI mediante `doi.org` y
confirmación de metadatos (título, autores, revista) con la API abierta de
Crossref (`api.crossref.org/works/<doi>`); para las entradas sin DOI, petición
HTTP directa a la URL y lectura del elemento `<title>`. Un `403` de MDPI/ACM al
seguir el DOI es bloqueo anti-bot del editorial, no ausencia de la referencia;
la resolución del DOI y Crossref confirman la entrada.

| ID | Entrada | DOI / URL | Resultado |
|----|---------|-----------|-----------|
| SOTA-008 | ke2017lightgbm | proceedings.neurips.cc/.../6449f44a... | HTTP 200, título «LightGBM: A Highly Efficient Gradient Boosting Decision Tree» |
| SOTA-010 | grinsztajn2022tree | 10.52202/068431-0037 | Crossref OK, NeurIPS 35, «Why Do Tree-Based Models Still Outperform Deep Learning on Typical Tabular Data?», Grinsztajn/Oyallon/Varoquaux |
| SOTA-002 | rao2025ebay | 10.1016/j.ememar.2025.101277 | Crossref OK, Emerging Markets Review, «Fraud detection at eBay», Rao/Han/Yin |
| SOTA-011 | liu2008isolationforest | 10.1109/ICDM.2008.17 | Crossref OK, ICDM 2008, «Isolation Forest», Liu/Ting/Zhou |
| SOTA-015 | hoppner2022instance | 10.1016/j.ejor.2021.05.028 | Crossref OK, EJOR, «Instance-dependent cost-sensitive learning for detecting transfer fraud», Höppner/Baesens/Verbeke |
| SOTA-019 | hayat2025leakage | 10.3390/math13162563 | Crossref OK, Mathematics, «Data Leakage and Deceptive Performance: ...», Hayat/Magnier |
| SOTA-017 | niculescumizil2005predicting | 10.1145/1102351.1102430 | Crossref OK, ICML '05, «Predicting good probabilities with supervised learning», Niculescu-Mizil/Caruana |
| SOTA-020 | lundberg2017shap | arxiv.org/abs/1705.07874 | HTTP 200, «A Unified Approach to Interpreting Model Predictions» |
| SOTA-005 | aws2022sagemaker | aws.amazon.com/blogs/.../detect-fraudulent-transactions... | HTTP 200, «Detect fraudulent transactions using machine learning with Amazon SageMaker» |

Las 9 entradas de `refs.bib` están verificadas: ninguna lleva `[[NO VERIFICADA]]`.
