# ANTEPROYECTO: ZeroFraudE

# 

**Programa y modalidad:** Ingeniería de Sistemas – Presencial, Medellín

**Código, asignatura y grupo:** 2508700 PROYECTO INTEGRADOR I (Grupo 3)

**Título:** Pipeline de ML para la Detección Adaptativa de Comportamiento Fraudulento en E-Commerce.

**Tipo:** Desarrollo

**Integrantes:**

- Cristian Sánchez García (cristian.sanchez3@udea.edu.co)

- Juan José Posada Ortega (juan.posada13@udea.edu.co)

**Profesor:** Catalina M. Cespedes Toro

## RESUMEN

## 

El aumento de las transacciones digitales exige detectar oportunamente operaciones potencialmente fraudulentas. Las reglas estáticas pueden quedar limitadas ante patrones cambiantes y generar falsos positivos. Por ello, se propone un sistema web que integre una interfaz, un backend en Java con Spring Boot y un motor de Machine Learning en Python para procesar transacciones, estimar su nivel de riesgo y generar alertas. El dashboard permitirá consultar transacciones, riesgos, alertas e indicadores, integrando en una sola solución el procesamiento, análisis y monitoreo de posibles fraudes, pretendiendo lograrlo de la forma más económica posible, sin dejar de lado la eficiencia del modelo.

## PALABRAS CLAVE

## 

Detección de fraude, Machine Learning, sistemas web, procesamiento transaccional, análisis de riesgo, dashboard.

## PLANTEAMIENTO DEL PROBLEMA

## 

El crecimiento del comercio electrónico y de las finanzas digitales ha aumentado el volumen y la diversidad de transacciones, dificultando distinguir oportunamente entre operaciones legítimas y sospechosas. Una detección tardía puede permitir operaciones fraudulentas, mientras que los falsos positivos incrementan la carga de revisión y afectan la experiencia del usuario.

Las reglas estáticas presentan dificultades para adaptarse a patrones de fraude cambiantes. El Machine Learning permite analizar características de las transacciones y estimar riesgo a partir de patrones en los datos; sin embargo, el modelo debe integrarse al procesamiento transaccional y entregar resultados interpretables para los responsables del monitoreo.

Se requiere, por tanto, una solución que articule recepción y gestión de transacciones, análisis de riesgo y presentación de resultados, buscando el mejor balance entre económico y eficiente, ya que los modelos actuales que abordan este mismo concepto son bastante caros de implementar. El sistema propuesto integrará frontend, backend y motor de Machine Learning para recibir operaciones, evaluar su riesgo, generar alertas y mostrar información útil para su seguimiento mediante un dashboard.

## REVISIÓN BIBLIOGRÁFICA

## 

Diversos proyectos han abordado la detección de fraude en transacciones de comercio electrónico mediante Machine Learning. eFraudCom, desarrollado sobre datos de Taobao, emplea Competitive Graph Neural Networks (CGNN) y grafos heterogéneos para representar relaciones entre usuarios e ítems. El sistema alcanzó un AUC de 0,9983 en uno de sus conjuntos de evaluación y mostró mayor capacidad de recall frente a métodos como Isolation Forest y Autoencoder. Su principal aporte es reducir la dependencia de patrones fraudulentos previamente conocidos; sin embargo, su complejidad y dependencia de estructuras gráficas dificultan su implementación en proyectos pequeños.

En un contexto industrial, eBay ha explorado sistemas como xFraud, BRIGHT y FinDeepBehaviorCluster, combinando GNN, comportamiento de usuarios, clickstreams y detección no supervisada. Estos trabajos buscan resolver problemas de heterogeneidad, escalabilidad, explicabilidad y evolución de los patrones fraudulentos, aunque precisamente estos aspectos continúan siendo desafíos abiertos.

Otro enfoque práctico es el de AWS, que combina Random Cut Forest para detección de anomalías con XGBoost para clasificación supervisada, abordando además el fuerte desbalance de las transacciones fraudulentas.

Finalmente, investigaciones recientes exploran aprendizaje contrastivo sobre grafos, reportando mejoras de 7,5 % en AUROC utilizando únicamente alrededor del 1 % de casos fraudulentos etiquetados, evidenciando el potencial de métodos que requieren menos datos etiquetados.

## OBJETIVOS DEL PROYECTO

## 

**Objetivo General:**

Desarrollar un sistema web con interfaz, backend transaccional y motor de Machine Learning que permita estimar el riesgo de transacciones, generar alertas por comportamientos potencialmente fraudulentos y visualizar los resultados para su monitoreo.

**Objetivos Específicos:**

1.  Diseñar e implementar una API REST en Java con Spring Boot para gestionar transacciones, alertas y datos requeridos por la aplicación web.

2.  Desarrollar y evaluar un modelo de Machine Learning en Python para estimar y clasificar el nivel de riesgo de fraude.

3.  Diseñar e implementar una interfaz web con React y TypeScript para consultar transacciones, riesgos, alertas e indicadores.

4.  Integrar frontend, backend y motor de Machine Learning para asegurar el flujo completo desde la recepción de transacciones hasta la presentación de resultados.

5.  Validar el sistema mediante pruebas de software, métricas del modelo, tiempos de respuesta y correcta visualización de la información.

## 

## METODOLOGÍA

## 

## El proyecto empleará una metodología ágil basada en Kanban por medio de GitHub Projects. El trabajo se gestionará mediante un tablero que permitirá visualizar las tareas en las etapas de por hacer, en progreso, revisión y terminadas, estableciendo un límite de tareas simultáneas. El desarrollo se organizará en fases incrementales correspondientes al análisis de datos, construcción del pipeline de Machine Learning, desarrollo del backend y frontend, integración, pruebas y despliegue. Semanalmente se priorizarán las actividades definidas en el cronograma, se revisarán los avances y se identificarán posibles bloqueos o ajustes de alcance. Cada funcionalidad deberá cumplir criterios de aceptación y pasar por revisión y pruebas antes de considerarse terminada. Se priorizará la construcción temprana de un flujo funcional que conecte el análisis de una transacción con el modelo de ML, la API y su visualización en la aplicación web, para detectar tempranamente problemas de integración.

## 

## CRONOGRAMA

- Semanas 1-4: Anteproyecto, requerimientos y arquitectura. Entregable: documento de anteproyecto.

- Semanas 5-7: API base, persistencia y prototipo del dashboard. Entregable: API funcional y prototipo inicial.

- Semanas 8-10: Entrenamiento y evaluación del modelo, desarrollo del dashboard y conexión inicial con la API. Entregable: modelo evaluado e interfaz funcional.

- Semanas 11-13: Integración Frontend-Backend-ML, lógica de alertas y visualización. Entregable: sistema web integrado.

- Semanas 14-16: Pruebas, rendimiento, optimización, informe final y sustentación. Entregable: versión final del sistema, informe y sustentación

**PRESUPUESTO**

## 

[TABLE]

## 

## BIBLIOGRAFÍA

## 

- Zhang, G., Li, Z., Huang, J., Wu, J., Zhou, C., Yang, J., & Gao, J. (2022). *eFraudCom: An E-commerce Fraud Detection System via Competitive Graph Neural Networks*. *ACM Transactions on Information Systems, 40*(3). [*https://doi.org/10.1145/3474379*](https://doi.org/10.1145/3474379?utm_source=chatgpt.com)

- Rao, S. X., Han, Z., Yin, H., Jiang, J., Zhang, Z., Zhao, Y., & Shan, Y. (2025). *Fraud detection at eBay*. *Emerging Markets Review, 66*, 101277. [*https://doi.org/10.1016/j.ememar.2025.101277*](https://doi.org/10.1016/j.ememar.2025.101277?utm_source=chatgpt.com)

- Amazon Web Services. (2022). *Detect fraudulent transactions using machine learning with Amazon SageMaker*. [*https://aws.amazon.com/blogs/machine-learning/detect-fraudulent-transactions-using-machine-learning-with-amazon-sagemaker/*](https://aws.amazon.com/blogs/machine-learning/detect-fraudulent-transactions-using-machine-learning-with-amazon-sagemaker/?utm_source=chatgpt.com)
