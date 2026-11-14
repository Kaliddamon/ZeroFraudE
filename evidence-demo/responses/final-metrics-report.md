# Reporte de Métricas Finales — Test Set (ML-11)

> Generado automáticamente por `fraud_detection_ml/evaluate.py`
> el 2026-11-14 02:29 UTC. No editar a mano: re-ejecutar el script.

## 1. Protocolo de evaluación

| Elemento | Valor |
|---|---|
| Dataset | `synthetic_transactions.csv` (sintético, seed 42) |
| División | Temporal estricta 70% train / 15% validation / 15% test |
| Filas de test | 7,659 |
| Fraudes en test | 423 (5.52%) |
| Modelo evaluado | `artifacts/3.0.0` |
| Escalado aplicado | No (artefacto sin scaler; consistente con el modelo servido) |
| Política de umbrales | `configs/thresholds.json` v3.1.1 (sin re-tunear) |
| Umbral operativo (CRITICAL) | 0.5000 |
| Costos | FP=$5 · FN=$150 |

**Anti-leakage:** split antes del feature engineering; velocity de test calculada
solo con historial de train; profiler conductual ajustado solo con train y sin
actualizarse con val/test; imputer/encoder cargados desde artefactos sin re-fit;
el Test Set no participó en entrenamiento, tuning ni selección de umbrales.

## 2. Tabla comparativa (Test Set, umbral operativo 0.50)

| Modelo | PR-AUC | ROC-AUC | F1 | Precision | Recall | FPR | Brier | Costo |
|---|---|---|---|---|---|---|---|---|
| Baseline (LogReg) | 0.6385 | 0.8926 | 0.5961 | 0.5538 | 0.6454 | 0.0304 | 0.0509 | $23,600 |
| LightGBM | 0.7860 | 0.9372 | 0.7560 | 0.8610 | 0.6738 | 0.0064 | 0.0209 | $20,930 |
| Híbrido (risk_score) | 0.7859 | 0.9372 | 0.7560 | 0.8610 | 0.6738 | 0.0064 | 0.0209 | $20,930 |

Matriz de confusión del sistema híbrido: TP=285 · FP=46 · FN=138 · TN=7,190

**Nota:** LightGBM e Híbrido coinciden numéricamente porque los pesos vigentes
de Risk Fusion son `fraud_probability=1.00 / anomaly_score=0.00 /
behavioral_deviation=0.00` (ADR-001/ADR-002), por lo que
`risk_score = fraud_probability`. La anomalía se conserva como señal separada
(`anomaly_alert`).

## 3. Distribución operativa de niveles de riesgo

| Nivel | Transacciones | % del Test |
|---|---|---|
| LOW | 6,994 | 91.32% |
| MEDIUM | 259 | 3.38% |
| HIGH | 75 | 0.98% |
| CRITICAL | 331 | 4.32% |

Alertas operativas generadas (HIGH + CRITICAL): **406**
· Señal de anomalía independiente (`anomaly_alert`): **76**.

## 4. Figuras

- `docs/ml/figures/precision_recall_curve.png`
- `docs/ml/figures/roc_curve.png`
- `docs/ml/figures/confusion_matrix.png`
- `docs/ml/figures/cost_vs_threshold.png`

## 5. Conclusiones técnicas

1. **Desbalance severo (5.52% de fraude):** PR-AUC es la
   métrica primaria; ROC-AUC sobreestima el rendimiento porque los verdaderos
   negativos dominan. La comparación debe hacerse sobre PR-AUC y sobre el punto
   operativo, no sobre accuracy.
2. **Baseline vs LightGBM:** el modelo principal mejora el PR-AUC del baseline
   (0.7860 vs 0.6385),
   lo que confirma la utilidad de las features no lineales (velocity, conducta,
   encodings). El baseline mantiene mayor precision a costa de recall.
3. **Trade-off operativo:** con costo FN=$150 frente a
   FP=$5, el umbral CRITICAL prioriza recall. El
   costo del punto operativo es $20,930; la curva
   costo-vs-umbral muestra el mínimo analítico solo como referencia, sin
   reajustar la política aprobada en ADR-002.
4. **Implicaciones de capacidad:** las alertas HIGH+CRITICAL
   (406 de 7,659, es decir
   5.30%) dimensionan la cola de
   revisión del Alert Center; el coste de revisión humana debe considerarse al
   ajustar umbrales en producción.
5. **Anomalía como escalada, no como score:** integrarla con peso >0 duplicaría
   señal (correlación con la probabilidad supervisada) y degradó la ablación;
   se mantiene como `anomaly_alert` para priorización.

## 6. Limitaciones conocidas

- **`scaler.joblib` y `manifest.json` ausentes en `artifacts/3.0.0`:** son
  pasos añadidos recientemente a `train.py` (aún sin commit). El modelo en disco
  se entrenó antes de ese cambio, por lo que esta evaluación reproduce
  correctamente el pipeline servido (sin escalado). Un futuro reentrenamiento
  debe persistir ambos artefactos; `src/inference/service.py` ya los carga si
  existen.
- **Dataset sintético:** las cifras no son extrapolables a un dataset real; la
  reproducibilidad depende de `data/raw/synthetic_transactions.csv` (no
  versionado; el generador con seed 42 está en `data/generate_synthetic.py`).
- **Baseline reutilizado:** se carga `experiments/exp_001_logistic_baseline/baseline_model.joblib`
  (entrenado solo con train en su momento); no se reentrena sobre test.
- **Umbrales no re-tuneados:** decisión operativa vigente (ADR-002). Cualquier
  cambio de umbral requiere una nueva tarjeta/decisión, no este script.
- Todas las features del contrato estaban presentes.
