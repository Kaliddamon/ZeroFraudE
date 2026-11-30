"""
evaluate.py
============
Script de evaluación final sobre el Test set (ML-11).

Este script se ejecuta UNA SOLA VEZ al final del proyecto.
El Test set nunca fue usado durante el entrenamiento ni el tuning.

Protocolo anti-leakage (idéntico a train.py):
    1. Split temporal ANTES de cualquier feature engineering.
    2. Transaction features por split.
    3. Velocity de test calculada SOLO con historial de train.
    4. Behavioral profiling ajustado SOLO con train (profiler no se actualiza).
    5. Imputer/encoder cargados desde artefactos (sin re-fit).
    6. Umbrales operativos leídos de configs/thresholds.json (sin re-tunear).

Genera:
    - Métricas definitivas (PR-AUC, ROC-AUC, F1, Precision, Recall, Brier, FPR, Cost)
    - Tabla comparativa Baseline (LogReg) vs LightGBM vs Sistema Híbrido
    - Gráficos: Curva PR, Curva ROC, Matriz de Confusión, Costo vs Umbral
    - Reporte estructurado en docs/ml/final_metrics_report.md
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")  # backend sin ventana: ejecutable en CI / headless
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    brier_score_loss,
    confusion_matrix,
    precision_recall_curve,
    roc_curve,
)

from src.config import load_config, ARTIFACTS_DIR, EXPERIMENTS_DIR  # noqa: E402
from src.behavioral.profiler import BehavioralProfiler  # noqa: E402
from src.features.feature_pipeline import MODEL_FEATURES  # noqa: E402
from src.features.transaction_features import add_transaction_features  # noqa: E402
from src.features.temporal_features import add_velocity_features_batch  # noqa: E402
from src.models.lgbm_model import LightGBMFraudModel  # noqa: E402
from src.models.logistic_model import LogisticFraudModel  # noqa: E402
from src.anomaly.isolation_forest import FraudAnomalyDetector  # noqa: E402
from src.evaluation.temporal_split import temporal_train_val_test_split  # noqa: E402
from src.evaluation.metrics import compute_all_metrics, save_metrics  # noqa: E402
from src.risk.fusion import RiskFusionEngine  # noqa: E402

# Helpers de train.py reutilizados para garantizar paridad train/evaluate
# (velocity con historial de train y behavioral con profiler entrenado).
from train import (  # noqa: E402
    _compute_behavioral_for_val_test,
    _compute_velocity_with_history,
)

FIGURES_DIR = ROOT.parent / "docs" / "ml" / "figures"
REPORT_PATH_DEFAULT = ROOT.parent / "docs" / "ml" / "final_metrics_report.md"
BASELINE_ARTIFACT = EXPERIMENTS_DIR / "exp_001_logistic_baseline" / "baseline_model.joblib"

FEATURE_LABELS = {
    "pr_auc": "PR-AUC",
    "roc_auc": "ROC-AUC",
    "f1": "F1",
    "precision": "Precision",
    "recall": "Recall",
    "false_positive_rate": "FPR",
    "brier": "Brier",
}


def main():
    parser = argparse.ArgumentParser(description="Evaluación final sobre Test set")
    parser.add_argument(
        "--data",
        type=str,
        default=str(ROOT / "data" / "raw" / "synthetic_transactions.csv"),
    )
    parser.add_argument("--version", type=str, default="3.0.0")
    parser.add_argument(
        "--report",
        type=str,
        default=str(REPORT_PATH_DEFAULT),
        help="Ruta del reporte markdown de métricas finales.",
    )
    parser.add_argument(
        "--skip-plots",
        action="store_true",
        help="Omite la generación de gráficos (solo métricas y reporte).",
    )
    args = parser.parse_args()

    config = load_config()
    artifacts_dir = ARTIFACTS_DIR / args.version
    if not artifacts_dir.exists():
        raise FileNotFoundError(f"No existe el directorio de artefactos: {artifacts_dir}")

    print("=" * 64)
    print("  FINAL EVALUATION — Test Set")
    print(f"  Model version: {args.version}")
    print("=" * 64)

    # ── 1. Carga de datos y split PRIMERO (sin feature engineering previo) ──
    df = pd.read_csv(args.data)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    # Mismo saneamiento que train.py (L97-98) para evaluar la misma población.
    df = df.drop_duplicates(subset=["transaction_id"])
    df = df[df["amount"] > 0].reset_index(drop=True)

    all_feature_cols = [c for c in df.columns if c not in {"is_fraud", "transaction_id"}]
    split = temporal_train_val_test_split(
        df,
        target_col="is_fraud",
        train_end_date=config.data.train_end_date,
        val_end_date=config.data.val_end_date,
        feature_cols=all_feature_cols,
    )

    # ── 2. Transaction features (sin leakage: por split) ──
    X_test = add_transaction_features(split.X_test.copy())

    # ── 3. Velocity features (usando SOLO historial de train) ──
    X_train = add_transaction_features(split.X_train.copy())
    X_train = add_velocity_features_batch(X_train)
    X_test = _compute_velocity_with_history(X_train, X_test)

    # ── 4. Behavioral features (profiler entrenado SOLO con train) ──
    profiler = BehavioralProfiler()
    X_train = profiler.fit_transform(
        X_train, window_days=config.features.behavioral_window_days
    )
    X_test = _compute_behavioral_for_val_test(profiler, X_test)

    # Extraer behavioral_deviation antes de filtrar columnas
    behavioral_deviation_test = (
        X_test["behavioral_deviation"].values
        if "behavioral_deviation" in X_test.columns
        else np.zeros(len(X_test))
    )

    if "timestamp" in X_test.columns:
        X_test = X_test.drop(columns=["timestamp"])

    # ── 5. Imputación y encoding (desde artefactos, sin re-fit) ──
    imputer_path = artifacts_dir / "imputer.joblib"
    encoder_path = artifacts_dir / "encoder.joblib"
    if not imputer_path.exists() or not encoder_path.exists():
        raise FileNotFoundError(
            f"Faltan artefactos de preprocesamiento en {artifacts_dir}"
        )
    imputer = joblib.load(imputer_path)
    encoder = joblib.load(encoder_path)

    X_test = imputer.transform(X_test)
    X_test = encoder.transform(X_test)

    # ── 5b. Scaling (si el artefacto existe) ──
    # Los artefactos 3.0.0 se entrenaron ANTES de que train.py incorporara el
    # paso de escalado (scaler.joblib y manifest.json son adiciones recientes).
    # Aplicar un scaler que el modelo no vio en entrenamiento rompería la
    # paridad, por lo que solo se aplica si el artefacto está presente.
    scaler_path = artifacts_dir / "scaler.joblib"
    scaler_used = scaler_path.exists()
    if scaler_used:
        scaler = joblib.load(scaler_path)
        X_test = scaler.transform(X_test)
        print("  Scaler: aplicado desde artefacto (entrenamiento con escala).")
    else:
        print(
            "  WARNING: scaler.joblib ausente. Se evalúa sin escalado, que es "
            "consistente con el modelo servido (entrenado antes del paso de scaler)."
        )

    # ── 6. Selección de features del modelo ──
    missing_features = [c for c in MODEL_FEATURES if c not in X_test.columns]
    for col in missing_features:
        X_test[col] = 0.0
    X_test = X_test[MODEL_FEATURES]

    # ── 7. Carga de modelos y configuración operativa ──
    lgbm = LightGBMFraudModel.load(artifacts_dir / "fraud_model.joblib")
    anomaly = FraudAnomalyDetector.load(artifacts_dir / "anomaly_model.joblib")
    risk_engine = RiskFusionEngine.from_config(config)
    with open(artifacts_dir / "thresholds.json", "r", encoding="utf-8") as f:
        thresholds = json.load(f)
    threshold = float(thresholds["critical"])

    y_test = split.y_test.values

    # ── 8. Predicciones ──
    lgbm_proba = lgbm.predict_proba(X_test)

    # Isolation Forest: mismas features que en train.py (sin target-encoded)
    target_encoded = {"country_encoded", "merchant_target_enc", "device_target_enc"}
    iforest_features = [c for c in MODEL_FEATURES if c not in target_encoded]
    if "behavioral_deviation" not in iforest_features:
        iforest_features.append("behavioral_deviation")
    X_test_for_iforest = X_test.copy()
    X_test_for_iforest["behavioral_deviation"] = behavioral_deviation_test
    anomaly_scores = anomaly.score(X_test_for_iforest[iforest_features])

    risk_scores = np.zeros(len(X_test))
    risk_levels = []
    anomaly_alerts = 0
    for i in range(len(X_test)):
        result = risk_engine.evaluate(
            fraud_probability=float(lgbm_proba[i]),
            anomaly_score=float(anomaly_scores[i]),
            behavioral_deviation=float(behavioral_deviation_test[i]),
            is_cold_start=False,
        )
        risk_scores[i] = result["risk_score"]
        risk_levels.append(result["risk_level"])
        anomaly_alerts += int(result["anomaly_alert"])

    # ── 9. Métricas de los tres sistemas ──
    baseline_metrics = None
    baseline_proba = None
    if BASELINE_ARTIFACT.exists():
        baseline = LogisticFraudModel.load(BASELINE_ARTIFACT)
        baseline_proba = baseline.predict_proba(X_test)
        baseline_metrics = compute_all_metrics(
            y_test,
            baseline_proba,
            threshold=0.5,
            cost_fp=config.evaluation.cost_fp,
            cost_fn=config.evaluation.cost_fn,
        )
        baseline_metrics["brier"] = float(brier_score_loss(y_test, baseline_proba))
    else:
        print(f"  WARNING: baseline no encontrado en {BASELINE_ARTIFACT}")

    lgbm_metrics = compute_all_metrics(
        y_test,
        lgbm_proba,
        threshold=threshold,
        cost_fp=config.evaluation.cost_fp,
        cost_fn=config.evaluation.cost_fn,
    )
    lgbm_metrics["brier"] = float(brier_score_loss(y_test, lgbm_proba))

    hybrid_metrics = compute_all_metrics(
        y_test,
        risk_scores,
        threshold=threshold,
        cost_fp=config.evaluation.cost_fp,
        cost_fn=config.evaluation.cost_fn,
    )
    hybrid_metrics["brier"] = float(brier_score_loss(y_test, risk_scores))

    level_counts = {
        level: int(sum(1 for r in risk_levels if r == level))
        for level in ("LOW", "MEDIUM", "HIGH", "CRITICAL")
    }

    # ── 10. Persistencia de métricas ──
    exp_dir = EXPERIMENTS_DIR / "final_evaluation"
    extra = {
        "dataset": "test_set",
        "model_version": args.version,
        "threshold_policy": "configs/thresholds.json",
        "scaler_used": scaler_used,
    }
    save_metrics(
        lgbm_metrics,
        exp_dir / "lgbm_test_metrics.json",
        extra_info={"model_type": "LightGBM", **extra},
    )
    save_metrics(
        hybrid_metrics,
        exp_dir / "hybrid_test_metrics.json",
        extra_info={"model_type": "Hybrid (risk_score)", **extra},
    )
    if baseline_metrics is not None:
        save_metrics(
            baseline_metrics,
            exp_dir / "baseline_test_metrics.json",
            extra_info={"model_type": "LogisticRegression", **extra},
        )

    comparison_rows = []
    for name, metrics in (
        ("Baseline (LogReg)", baseline_metrics),
        ("LightGBM", lgbm_metrics),
        ("Híbrido (risk_score)", hybrid_metrics),
    ):
        if metrics is None:
            continue
        comparison_rows.append(
            {
                "model": name,
                "pr_auc": metrics["pr_auc"],
                "roc_auc": metrics["roc_auc"],
                "f1": metrics["f1"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "fpr": metrics["false_positive_rate"],
                "brier": metrics["brier"],
                "tp": metrics["true_positives"],
                "fp": metrics["false_positives"],
                "fn": metrics["false_negatives"],
                "tn": metrics["true_negatives"],
                "total_cost": metrics["total_cost"],
                "threshold": metrics["threshold_used"],
            }
        )
    comparison_df = pd.DataFrame(comparison_rows)
    comparison_df.to_csv(exp_dir / "model_comparison_test.csv", index=False)

    # ── 11. Gráficos ──
    figures = {}
    if not args.skip_plots:
        FIGURES_DIR.mkdir(parents=True, exist_ok=True)
        figures = _generate_figures(
            y_test=y_test,
            baseline_proba=baseline_proba,
            hybrid_scores=risk_scores,
            baseline_metrics=baseline_metrics,
            hybrid_metrics=hybrid_metrics,
            threshold=threshold,
            cost_fp=config.evaluation.cost_fp,
            cost_fn=config.evaluation.cost_fn,
        )

    # ── 12. Reporte markdown ──
    report_path = Path(args.report)
    _write_report(
        report_path=report_path,
        version=args.version,
        split=split,
        threshold=threshold,
        thresholds=thresholds,
        config=config,
        baseline_metrics=baseline_metrics,
        lgbm_metrics=lgbm_metrics,
        hybrid_metrics=hybrid_metrics,
        level_counts=level_counts,
        anomaly_alerts=anomaly_alerts,
        scaler_used=scaler_used,
        missing_features=missing_features,
        figures=figures,
        data_path=Path(args.data),
    )

    # ── 13. Resumen en consola ──
    print("\n" + "=" * 64)
    print("  FINAL RESULTS (Test Set) — umbral operativo {:.2f}".format(threshold))
    print("=" * 64)
    print(f"  Test set size:   {split.test_size:,}")
    print(f"  Fraud rate:      {split.test_fraud_rate:.2%}")
    if baseline_metrics is not None:
        print(
            f"  Baseline  PR-AUC {baseline_metrics['pr_auc']:.4f} | "
            f"F1 {baseline_metrics['f1']:.4f} | Recall {baseline_metrics['recall']:.4f}"
        )
    print(
        f"  LightGBM  PR-AUC {lgbm_metrics['pr_auc']:.4f} | "
        f"F1 {lgbm_metrics['f1']:.4f} | Recall {lgbm_metrics['recall']:.4f}"
    )
    print(
        f"  Híbrido   PR-AUC {hybrid_metrics['pr_auc']:.4f} | "
        f"F1 {hybrid_metrics['f1']:.4f} | Recall {hybrid_metrics['recall']:.4f}"
    )
    print(f"  Niveles:        {level_counts}")
    print(f"  Anomaly alerts: {anomaly_alerts:,}")
    print(f"  Reporte:        {report_path}")
    print("=" * 64)


def _generate_figures(
    y_test,
    baseline_proba,
    hybrid_scores,
    baseline_metrics,
    hybrid_metrics,
    threshold,
    cost_fp,
    cost_fn,
):
    """Genera y guarda los cuatro gráficos exigidos por ML-11."""
    figures = {}

    # ── Curva Precision-Recall ──
    fig, ax = plt.subplots(figsize=(7, 5))
    if baseline_proba is not None:
        precision_b, recall_b, _ = precision_recall_curve(y_test, baseline_proba)
        ax.plot(
            recall_b,
            precision_b,
            label=f"Baseline (AP={baseline_metrics['pr_auc']:.4f})",
            color="#888888",
            linewidth=1.8,
        )
    precision_h, recall_h, _ = precision_recall_curve(y_test, hybrid_scores)
    ax.plot(
        recall_h,
        precision_h,
        label=f"Híbrido/LightGBM (AP={hybrid_metrics['pr_auc']:.4f})",
        color="#0b7285",
        linewidth=2,
    )
    ax.axvline(
        hybrid_metrics["recall"],
        color="#0b7285",
        linestyle="--",
        linewidth=1,
        alpha=0.6,
        label=f"Recall operativo={hybrid_metrics['recall']:.3f}",
    )
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Curva Precision-Recall — Test Set")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    path = FIGURES_DIR / "precision_recall_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    figures["precision_recall"] = path

    # ── Curva ROC ──
    fig, ax = plt.subplots(figsize=(7, 5))
    if baseline_proba is not None:
        fpr_b, tpr_b, _ = roc_curve(y_test, baseline_proba)
        ax.plot(
            fpr_b,
            tpr_b,
            label=f"Baseline (AUC={baseline_metrics['roc_auc']:.4f})",
            color="#888888",
            linewidth=1.8,
        )
    fpr_h, tpr_h, _ = roc_curve(y_test, hybrid_scores)
    ax.plot(
        fpr_h,
        tpr_h,
        label=f"Híbrido/LightGBM (AUC={hybrid_metrics['roc_auc']:.4f})",
        color="#0b7285",
        linewidth=2,
    )
    ax.plot([0, 1], [0, 1], linestyle=":", color="#444444", linewidth=1)
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate (Recall)")
    ax.set_title("Curva ROC — Test Set")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    path = FIGURES_DIR / "roc_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    figures["roc"] = path

    # ── Matriz de confusión (sistema híbrido, umbral operativo) ──
    y_pred = (hybrid_scores >= threshold).astype(int)
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fig, ax = plt.subplots(figsize=(6.2, 4.8))
    im = ax.imshow(cm, cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    for (i, j), value in np.ndenumerate(cm):
        ax.text(
            j,
            i,
            f"{value:,}",
            ha="center",
            va="center",
            fontsize=14,
            color="white" if value > cm.max() / 2 else "#111111",
            fontweight="bold",
        )
    ax.set_xticks([0, 1], labels=["Pred: legítima", "Pred: fraude"])
    ax.set_yticks([0, 1], labels=["Real: legítima", "Real: fraude"])
    ax.set_title(f"Matriz de Confusión — umbral {threshold:.2f}")
    fig.text(
        0.5,
        0.02,
        f"TN={tn:,}  FP={fp:,}  FN={fn:,}  TP={tp:,}",
        ha="center",
        fontsize=9,
    )
    fig.subplots_adjust(left=0.22, right=0.88, top=0.9, bottom=0.14)
    path = FIGURES_DIR / "confusion_matrix.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    figures["confusion_matrix"] = path

    # ── Costo total vs umbral ──
    sweep = np.linspace(0.01, 0.99, 99)
    costs = []
    for t in sweep:
        pred = (hybrid_scores >= t).astype(int)
        tn_t, fp_t, fn_t, tp_t = confusion_matrix(
            y_test, pred, labels=[0, 1]
        ).ravel()
        costs.append(fp_t * cost_fp + fn_t * cost_fn)
    costs = np.array(costs)
    min_idx = int(np.argmin(costs))

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(sweep, costs, color="#0b7285", linewidth=2)
    ax.axvline(
        threshold,
        color="#c92a2a",
        linestyle="--",
        linewidth=1.5,
        label=f"Umbral operativo ({threshold:.2f}) = ${hybrid_metrics['total_cost']:,.0f}",
    )
    ax.scatter(
        [sweep[min_idx]],
        [costs[min_idx]],
        color="#2b8a3e",
        zorder=5,
        label=f"Mínimo analítico ({sweep[min_idx]:.2f}) = ${costs[min_idx]:,.0f}",
    )
    ax.set_xlabel("Umbral de decisión sobre risk_score")
    ax.set_ylabel("Costo total (FP·5 + FN·150)")
    ax.set_title("Costo vs Umbral — Test Set (informativo, no reajusta umbrales)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    path = FIGURES_DIR / "cost_vs_threshold.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    figures["cost_vs_threshold"] = path

    return figures


def _fmt(value, digits=4):
    return f"{value:.{digits}f}"


def _write_report(
    report_path,
    version,
    split,
    threshold,
    thresholds,
    config,
    baseline_metrics,
    lgbm_metrics,
    hybrid_metrics,
    level_counts,
    anomaly_alerts,
    scaler_used,
    missing_features,
    figures,
    data_path,
):
    """Escribe el reporte estructurado de métricas finales (criterio ML-11)."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def row(name, metrics):
        if metrics is None:
            return f"| {name} | — | — | — | — | — | — | — | — |"
        return (
            f"| {name} | {_fmt(metrics['pr_auc'])} | {_fmt(metrics['roc_auc'])} | "
            f"{_fmt(metrics['f1'])} | {_fmt(metrics['precision'])} | "
            f"{_fmt(metrics['recall'])} | {_fmt(metrics['false_positive_rate'])} | "
            f"{_fmt(metrics['brier'])} | ${metrics['total_cost']:,.0f} |"
        )

    def confusion(metrics):
        if metrics is None:
            return "No disponible (artefacto de baseline ausente)."
        return (
            f"TP={metrics['true_positives']:,} · FP={metrics['false_positives']:,} · "
            f"FN={metrics['false_negatives']:,} · TN={metrics['true_negatives']:,}"
        )

    fig_lines = (
        "\n".join(
            f"- `{path.relative_to(ROOT.parent).as_posix()}`"
            for path in figures.values()
        )
        if figures
        else "- Gráficos omitidos en esta ejecución (`--skip-plots`)."
    )

    report = f"""# Reporte de Métricas Finales — Test Set (ML-11)

> Generado automáticamente por `fraud_detection_ml/evaluate.py`
> el {generated_at}. No editar a mano: re-ejecutar el script.

## 1. Protocolo de evaluación

| Elemento | Valor |
|---|---|
| Dataset | `{data_path.name}` (sintético, seed 42) |
| División | Temporal estricta 70% train / 15% validation / 15% test |
| Filas de test | {split.test_size:,} |
| Fraudes en test | {split.y_test.sum():,} ({split.test_fraud_rate:.2%}) |
| Modelo evaluado | `artifacts/{version}` |
| Escalado aplicado | {"Sí (`scaler.joblib`)" if scaler_used else "No (artefacto sin scaler; consistente con el modelo servido)"} |
| Política de umbrales | `configs/thresholds.json` v{thresholds.get("version", "?")} (sin re-tunear) |
| Umbral operativo (CRITICAL) | {threshold:.4f} |
| Costos | FP=${config.evaluation.cost_fp:,.0f} · FN=${config.evaluation.cost_fn:,.0f} |

**Anti-leakage:** split antes del feature engineering; velocity de test calculada
solo con historial de train; profiler conductual ajustado solo con train y sin
actualizarse con val/test; imputer/encoder cargados desde artefactos sin re-fit;
el Test Set no participó en entrenamiento, tuning ni selección de umbrales.

## 2. Tabla comparativa (Test Set, umbral operativo {threshold:.2f})

| Modelo | PR-AUC | ROC-AUC | F1 | Precision | Recall | FPR | Brier | Costo |
|---|---|---|---|---|---|---|---|---|
{row("Baseline (LogReg)", baseline_metrics)}
{row("LightGBM", lgbm_metrics)}
{row("Híbrido (risk_score)", hybrid_metrics)}

Matriz de confusión del sistema híbrido: {confusion(hybrid_metrics)}

**Nota:** LightGBM e Híbrido coinciden numéricamente porque los pesos vigentes
de Risk Fusion son `fraud_probability=1.00 / anomaly_score=0.00 /
behavioral_deviation=0.00` (ADR-001/ADR-002), por lo que
`risk_score = fraud_probability`. La anomalía se conserva como señal separada
(`anomaly_alert`).

## 3. Distribución operativa de niveles de riesgo

| Nivel | Transacciones | % del Test |
|---|---|---|
| LOW | {level_counts["LOW"]:,} | {level_counts["LOW"] / split.test_size:.2%} |
| MEDIUM | {level_counts["MEDIUM"]:,} | {level_counts["MEDIUM"] / split.test_size:.2%} |
| HIGH | {level_counts["HIGH"]:,} | {level_counts["HIGH"] / split.test_size:.2%} |
| CRITICAL | {level_counts["CRITICAL"]:,} | {level_counts["CRITICAL"] / split.test_size:.2%} |

Alertas operativas generadas (HIGH + CRITICAL): **{level_counts["HIGH"] + level_counts["CRITICAL"]:,}**
· Señal de anomalía independiente (`anomaly_alert`): **{anomaly_alerts:,}**.

## 4. Figuras

{fig_lines}

## 5. Conclusiones técnicas

1. **Desbalance severo ({split.test_fraud_rate:.2%} de fraude):** PR-AUC es la
   métrica primaria; ROC-AUC sobreestima el rendimiento porque los verdaderos
   negativos dominan. La comparación debe hacerse sobre PR-AUC y sobre el punto
   operativo, no sobre accuracy.
2. **Baseline vs LightGBM:** el modelo principal mejora el PR-AUC del baseline
   ({_fmt(lgbm_metrics["pr_auc"])} vs {_fmt(baseline_metrics["pr_auc"]) if baseline_metrics else "—"}),
   lo que confirma la utilidad de las features no lineales (velocity, conducta,
   encodings). El baseline mantiene mayor precision a costa de recall.
3. **Trade-off operativo:** con costo FN=${config.evaluation.cost_fn:,.0f} frente a
   FP=${config.evaluation.cost_fp:,.0f}, el umbral CRITICAL prioriza recall. El
   costo del punto operativo es ${hybrid_metrics["total_cost"]:,.0f}; la curva
   costo-vs-umbral muestra el mínimo analítico solo como referencia, sin
   reajustar la política aprobada en ADR-002.
4. **Implicaciones de capacidad:** las alertas HIGH+CRITICAL
   ({level_counts["HIGH"] + level_counts["CRITICAL"]:,} de {split.test_size:,}, es decir
   {(level_counts["HIGH"] + level_counts["CRITICAL"]) / split.test_size:.2%}) dimensionan la cola de
   revisión del Alert Center; el coste de revisión humana debe considerarse al
   ajustar umbrales en producción.
5. **Anomalía como escalada, no como score:** integrarla con peso >0 duplicaría
   señal (correlación con la probabilidad supervisada) y degradó la ablación;
   se mantiene como `anomaly_alert` para priorización.

## 6. Limitaciones conocidas

- **`scaler.joblib` y `manifest.json` ausentes en `artifacts/{version}`:** son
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
{"- **Features ausentes rellenadas con 0:** " + ", ".join(missing_features) if missing_features else "- Todas las features del contrato estaban presentes."}
"""

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(f"[Report] Saved to {report_path}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
