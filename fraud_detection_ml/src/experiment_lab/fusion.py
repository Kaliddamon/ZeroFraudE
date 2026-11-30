"""
src/experiment_lab/fusion.py
============================
Fusion and meta-model study on top of an existing supervised run.

The study answers concrete questions with the two extra production signals
(``anomaly_score`` from the Isolation Forest and ``behavioral_deviation`` from
the behavioural profiler) plus temporal meta-modelling:

    s01  anomaly_score standalone
    s02  behavioral_deviation standalone
    s03  fraud_probability + anomaly_score       (weight tuned on val_select)
    s04  fraud_probability + behavioral_deviation(weight tuned on val_select)
    s05  fraud_probability + anomaly + behavioral(weights tuned on val_select)
    s06  cold-start-aware weights (production cold weights 0.70/0.30/0.00)
    s07  rank-average fusion (ECDF fitted on val_select)
    s08  logistic meta-model on temporal OOF predictions

Rules
-----
* Only train and validation are used. Test is never materialised.
* Weights/thresholds are selected on ``val_select``; ``val_confirm`` is a
  single confirmation pass.
* The base model is never retrained or modified: the study consumes its
  persisted predictions/transformers.
* Every architecture writes a normal lab run directory, so ``compare_runs``
  includes it in the same table as the base experiments.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.anomaly.isolation_forest import FraudAnomalyDetector
from src.experiment_lab import metrics as lab_metrics
from src.experiment_lab import reporting
from src.experiment_lab.config import ExperimentConfig, config_from_dict
from src.experiment_lab.errors import LabError
from src.experiment_lab.features import FeatureBundle
from src.experiment_lab.guards import (
    assert_writable_run_dir,
    production_artifacts_fingerprint,
)
from src.experiment_lab.oof import generate_oof_predictions, split_oof_by_time
from src.experiment_lab.registry import (
    environment_versions,
    git_sha,
    record_run,
    utc_now,
    write_json,
)
from src.experiment_lab.splits import build_lab_split
from src.models.lgbm_model import LightGBMFraudModel
from src.models.logistic_model import LogisticFraudModel

LAB_VERSION = "0.1.0"
FUSION_TAG = "fusion"
STUDY_DIRNAME = "fusion_studies"


# ── Pure score combiners (unit-tested) ──────────────────────────────────────
def weighted_two(primary, extra, w_extra: float) -> np.ndarray:
    return (1.0 - float(w_extra)) * np.asarray(primary, float) + float(w_extra) * np.asarray(extra, float)


def weighted_three(primary, anomaly, behavioral, w_anomaly: float, w_behavioral: float) -> np.ndarray:
    w_a, w_b = float(w_anomaly), float(w_behavioral)
    if w_a + w_b > 1.0:
        raise LabError("Los pesos de fusion no pueden sumar mas de 1.0.")
    return (1.0 - w_a - w_b) * np.asarray(primary, float) + w_a * np.asarray(anomaly, float) + w_b * np.asarray(behavioral, float)


def cold_aware(
    primary,
    anomaly,
    is_cold,
    w_anomaly_cold: float = 0.30,
) -> np.ndarray:
    """Production cold-start policy: 0.70/0.30/0.00 for cold rows, fraud-only otherwise."""
    primary = np.asarray(primary, float)
    anomaly = np.asarray(anomaly, float)
    cold = np.asarray(is_cold, int).astype(bool)
    w_a = float(w_anomaly_cold)
    fused = (1.0 - w_a) * primary + w_a * anomaly
    return np.where(cold, fused, primary)


def ecdf_transform(reference, values) -> np.ndarray:
    """Percentile rank of ``values`` under the ECDF of ``reference``."""
    ref = np.sort(np.asarray(reference, float))
    vals = np.asarray(values, float)
    if len(ref) == 0:
        return np.zeros_like(vals)
    return np.searchsorted(ref, vals, side="right").astype(float) / float(len(ref))


def rank_average(select_values: Dict[str, np.ndarray], values: Dict[str, np.ndarray]) -> np.ndarray:
    """Average ECDF rank of every signal; ECDF fitted on val_select only."""
    names = sorted(select_values)
    if not names:
        raise LabError("rank_average necesita al menos una senal.")
    stacked = []
    for name in names:
        stacked.append(ecdf_transform(select_values[name], values[name]))
    return np.mean(np.vstack(stacked), axis=0)


def meta_features(frame: pd.DataFrame) -> np.ndarray:
    """Design matrix for the temporal meta-model.

    The base probability comes from ``fraud_probability`` for validation rows
    and from ``oof_score`` for the out-of-fold training rows; both are the
    same quantity (the score of the supervised model on that row).
    """
    if "fraud_probability" in frame.columns:
        probability = frame["fraud_probability"]
    elif "oof_score" in frame.columns:
        probability = frame["oof_score"]
    else:
        raise LabError(
            "El frame de senales no contiene 'fraud_probability' ni 'oof_score'."
        )

    p = np.clip(np.asarray(probability, float), 1e-6, 1 - 1e-6)
    logit = np.log(p / (1.0 - p))
    return np.column_stack(
        [
            logit,
            np.asarray(frame["anomaly_score"], float),
            np.asarray(frame["behavioral_deviation"], float),
            np.asarray(frame["is_cold_start"], float),
        ]
    )


# ── Base-run signals ────────────────────────────────────────────────────────
@dataclass
class BaseSignals:
    run_dir: Path
    run_doc: Dict[str, Any]
    cfg: ExperimentConfig
    split_meta: Dict[str, Any]
    table: pd.DataFrame
    anomaly_model: FraudAnomalyDetector
    oof: Optional[pd.DataFrame] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def base_run_id(self) -> str:
        return str(self.run_doc.get("run_id"))

    def partition(self, name: str) -> pd.DataFrame:
        return self.table[self.table["partition"] == name].reset_index(drop=True)


ARCHITECTURES: List[Dict[str, Any]] = [
    {
        "id": "s01_anomaly_standalone",
        "kind": "single",
        "signal": "anomaly_score",
        "question": "El Isolation Forest por si solo detecta fraude (PR-AUC y rango operativo)?",
        "tags": ["fusion", "signal", "anomaly"],
    },
    {
        "id": "s02_behavioral_standalone",
        "kind": "single",
        "signal": "behavioral_deviation",
        "question": "behavioral_deviation por si sola detecta fraude y en que rango?",
        "tags": ["fusion", "signal", "behavioral"],
    },
    {
        "id": "s03_fusion_fraud_anomaly",
        "kind": "weighted_two",
        "signal": "anomaly_score",
        "weights": [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40],
        "question": "Anadir anomaly_score al modelo supervisado mejora coste/recall sin disparar FP?",
        "tags": ["fusion", "anomaly"],
    },
    {
        "id": "s04_fusion_fraud_behavioral",
        "kind": "weighted_two",
        "signal": "behavioral_deviation",
        "weights": [0.05, 0.10, 0.15, 0.20, 0.25, 0.30],
        "question": "Anadir behavioral_deviation al modelo supervisado mejora el rango operativo?",
        "tags": ["fusion", "behavioral"],
    },
    {
        "id": "s05_fusion_three_signals",
        "kind": "weighted_three",
        "grid": {"anomaly": [0.05, 0.10, 0.15, 0.20, 0.30], "behavioral": [0.05, 0.10, 0.15]},
        "question": "La fusion de las tres senales supera a las fusiones de dos?",
        "tags": ["fusion", "combined"],
    },
    {
        "id": "s06_fusion_cold_start_weights",
        "kind": "cold_aware",
        "w_anomaly_cold": 0.30,
        "question": "Los pesos de cold start de produccion (0.70/0.30) mejoran a los usuarios nuevos?",
        "tags": ["fusion", "cold-start"],
    },
    {
        "id": "s07_fusion_rank_average",
        "kind": "rank_average",
        "question": "Una fusion por rangos (robusta a calibracion) iguala o supera a la lineal?",
        "tags": ["fusion", "rank"],
    },
    {
        "id": "s08_meta_logistic_oof",
        "kind": "meta_oof",
        "folds": 3,
        "question": "Un meta-modelo logistico con OOF temporal aprende una fusion mejor que los pesos fijos?",
        "tags": ["fusion", "meta-model", "oof"],
    },
]


def architecture(architecture_id: str) -> Dict[str, Any]:
    for item in ARCHITECTURES:
        if item["id"] == architecture_id:
            return item
    raise LabError(f"Arquitectura de fusion desconocida: {architecture_id}")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_run_dir(run_ref: str | Path, runs_root: Path) -> Path:
    path = Path(run_ref)
    if path.is_absolute() or path.exists():
        return path.resolve()
    return (runs_root / run_ref).resolve()


def load_base_signals(
    run_dir: str | Path,
    include_oof: bool = False,
    oof_cache: Optional[str | Path] = None,
) -> BaseSignals:
    """Recompute val signals for an existing run without retraining its model.

    ``oof_cache`` points to a persisted ``oof_predictions.csv``. When it is
    available the temporal OOF is reused instead of being recomputed (the OOF
    pass is the most expensive part of the study and its result is
    deterministic for a given config and seed).
    """
    run_dir = Path(run_dir)
    with open(run_dir / "run.json", "r", encoding="utf-8") as f:
        run_doc = json.load(f)

    cfg = config_from_dict(run_doc["config"])
    source = cfg.data.resolved_source()
    expected_sha = (run_doc.get("dataset") or {}).get("sha256")
    if expected_sha and _sha256_file(source) != expected_sha:
        raise LabError(
            "El dataset actual no coincide con el de la corrida base "
            f"({_sha256_file(source)} != {expected_sha})."
        )

    raw = pd.read_csv(source)
    split = build_lab_split(raw, cfg)

    bundle = FeatureBundle.load(run_dir)
    X_val = bundle.transform(split.val)
    if run_doc.get("model", {}).get("kind") == "logistic":
        model = LogisticFraudModel.load(run_dir / "model.joblib")
    else:
        model = LightGBMFraudModel.load(run_dir / "model.joblib")
    fraud_probability = np.asarray(model.predict_proba(X_val), dtype=float)

    persisted = pd.read_csv(run_dir / "predictions_val.csv")
    if len(persisted) != len(fraud_probability):
        raise LabError("Las predicciones persistidas no coinciden en tamano con val.")
    if not np.allclose(persisted["score"].to_numpy(), fraud_probability, rtol=0, atol=1e-9):
        raise LabError("El modelo recargado no reproduce las predicciones de la corrida base.")

    # Anomaly detector trained exactly like production: only legitimate
    # train_fit rows, on the streaming feature matrix produced by fit().
    fresh = FeatureBundle(
        feature_list=cfg.feature_list(),
        extras=cfg.features.extras,
        use_scaler=cfg.features.use_scaler,
    )
    X_fit, y_fit = fresh.fit(split.train_fit, split.y(split.train_fit))
    legit = np.asarray(y_fit, dtype=int) == 0
    detector = FraudAnomalyDetector(random_state=int(cfg.seed))
    detector.fit(X_fit.loc[legit].reset_index(drop=True))
    anomaly_score = np.asarray(detector.score(X_val), dtype=float)

    aux = bundle.aux_signals(split.val)
    n_select = len(split.val_select)
    partitions = np.array(["val_select"] * n_select + ["val_confirm"] * (len(split.val) - n_select))

    table = pd.DataFrame(
        {
            "transaction_id": split.val["transaction_id"].astype(str).to_numpy(),
            "timestamp": pd.to_datetime(split.val[cfg.data.timestamp_col], utc=True).to_numpy(),
            "y_true": split.y(split.val).to_numpy(dtype=int),
            "partition": partitions,
            "fraud_probability": fraud_probability,
            "anomaly_score": anomaly_score,
            "behavioral_deviation": aux["behavioral_deviation"].to_numpy(dtype=float),
            "is_cold_start": aux["is_cold_start"].to_numpy(dtype=int),
        }
    )
    if len(table) != len(split.val):
        raise LabError("Las senales no estan alineadas con val.")

    warnings: List[str] = []
    if "device_seen_in_train" in cfg.features.extras:
        warnings.append(
            "La corrida base usa device_seen_in_train (artefacto del generador); "
            "las conclusiones de fusion heredan esa limitacion."
        )

    oof = None
    if include_oof:
        cache = Path(oof_cache) if oof_cache else None
        if cache is not None and cache.exists():
            oof = pd.read_csv(cache)
        else:
            oof = generate_oof_predictions(
                raw, cfg, n_folds=3, include_signals=True
            )
        if set(oof["transaction_id"]).intersection(set(split.val["transaction_id"])):
            raise LabError("El OOF contiene transacciones de validacion: fuga temporal.")

    return BaseSignals(
        run_dir=run_dir,
        run_doc=run_doc,
        cfg=cfg,
        split_meta=split.metadata,
        table=table,
        anomaly_model=detector,
        oof=oof,
        warnings=warnings,
    )


# ── Architecture scoring ────────────────────────────────────────────────────
@dataclass
class ScoredArchitecture:
    scores: np.ndarray
    params: Dict[str, Any]
    tuning_trace: List[Dict[str, Any]]


def _select_threshold(y, scores, cfg) -> float:
    table = lab_metrics.threshold_table(y, scores, cfg.evaluation.cost_fp, cfg.evaluation.cost_fn)
    return lab_metrics.select_threshold(table, cfg.evaluation.selection_metric)


def _cost_of(y, scores, cfg) -> Tuple[float, float]:
    threshold = _select_threshold(y, scores, cfg)
    table = lab_metrics.threshold_table(y, scores, cfg.evaluation.cost_fp, cfg.evaluation.cost_fn)
    row = table.loc[table["threshold"] == threshold].iloc[0]
    return float(row["cost"]), float(threshold)


def score_architecture(
    arch: Dict[str, Any],
    base: BaseSignals,
    meta_model: Optional[Pipeline] = None,
) -> ScoredArchitecture:
    """Compute val scores for one architecture (weights tuned on val_select)."""
    table = base.table
    select = table[table["partition"] == "val_select"]
    y_select = select["y_true"].to_numpy(dtype=int)
    kind = arch["kind"]
    trace: List[Dict[str, Any]] = []

    if kind == "single":
        signal = arch["signal"]
        scores = table[signal].to_numpy(dtype=float)
        return ScoredArchitecture(scores=scores, params={"signal": signal}, tuning_trace=trace)

    if kind == "weighted_two":
        signal = arch["signal"]
        best: Optional[Tuple[float, float]] = None
        best_w = 0.0
        for w in arch["weights"]:
            s = weighted_two(table["fraud_probability"], table[signal], w)
            cost, threshold = _cost_of(y_select, s[table["partition"] == "val_select"], base.cfg)
            trace.append({"w_extra": float(w), "val_select_cost": cost, "threshold": threshold})
            if best is None or cost < best[0]:
                best, best_w = (cost, threshold), float(w)
        scores = weighted_two(table["fraud_probability"], table[signal], best_w)
        return ScoredArchitecture(
            scores=scores,
            params={"w_extra": best_w, "signal": signal, "val_select_cost": best[0]},
            tuning_trace=trace,
        )

    if kind == "weighted_three":
        best: Optional[Tuple[float, float]] = None
        best_pair = (0.0, 0.0)
        for wa in arch["grid"]["anomaly"]:
            for wb in arch["grid"]["behavioral"]:
                if wa + wb > 0.45:
                    continue
                s = weighted_three(
                    table["fraud_probability"], table["anomaly_score"],
                    table["behavioral_deviation"], wa, wb,
                )
                cost, threshold = _cost_of(
                    y_select, s[table["partition"] == "val_select"], base.cfg
                )
                trace.append({
                    "w_anomaly": float(wa), "w_behavioral": float(wb),
                    "val_select_cost": cost, "threshold": threshold,
                })
                if best is None or cost < best[0]:
                    best, best_pair = (cost, threshold), (float(wa), float(wb))
        scores = weighted_three(
            table["fraud_probability"], table["anomaly_score"],
            table["behavioral_deviation"], *best_pair,
        )
        return ScoredArchitecture(
            scores=scores,
            params={
                "w_anomaly": best_pair[0],
                "w_behavioral": best_pair[1],
                "val_select_cost": best[0],
            },
            tuning_trace=trace,
        )

    if kind == "cold_aware":
        scores = cold_aware(
            table["fraud_probability"], table["anomaly_score"],
            table["is_cold_start"], arch.get("w_anomaly_cold", 0.30),
        )
        return ScoredArchitecture(
            scores=scores,
            params={
                "w_anomaly_cold": float(arch.get("w_anomaly_cold", 0.30)),
                "w_anomaly_normal": 0.0,
            },
            tuning_trace=trace,
        )

    if kind == "rank_average":
        select_values = {
            "fraud_probability": select["fraud_probability"].to_numpy(float),
            "anomaly_score": select["anomaly_score"].to_numpy(float),
            "behavioral_deviation": select["behavioral_deviation"].to_numpy(float),
        }
        values = {
            name: table[name].to_numpy(float) for name in select_values
        }
        scores = rank_average(select_values, values)
        return ScoredArchitecture(
            scores=scores, params={"signals": sorted(select_values)}, tuning_trace=trace
        )

    if kind == "meta_oof":
        if meta_model is None:
            raise LabError("La arquitectura meta requiere un meta-modelo ajustado con OOF.")
        scores = np.asarray(
            meta_model.predict_proba(meta_features(table))[:, 1], dtype=float
        )
        return ScoredArchitecture(scores=scores, params={"meta_model": "logistic"}, tuning_trace=trace)

    raise LabError(f"Tipo de arquitectura no soportado: {kind}")


# ── Meta-model on temporal OOF ──────────────────────────────────────────────
def fit_meta_model(base: BaseSignals) -> Tuple[Pipeline, Dict[str, Any]]:
    if base.oof is None:
        raise LabError("BaseSignals no contiene OOF; llama load_base_signals(include_oof=True).")

    oof = base.oof.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    meta_fit, meta_confirm = split_oof_by_time(oof, 0.60)

    def _fit(frame: pd.DataFrame) -> Pipeline:
        pipeline = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "logistic",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=2000,
                        random_state=int(base.cfg.seed),
                    ),
                ),
            ]
        )
        pipeline.fit(meta_features(frame), frame["y_true"].to_numpy(dtype=int))
        return pipeline

    probe = _fit(meta_fit)
    confirm_scores = probe.predict_proba(meta_features(meta_confirm))[:, 1]
    meta_confirm_metrics = lab_metrics.compute_metrics(
        meta_confirm["y_true"], confirm_scores,
        base.cfg.evaluation.primary_threshold,
        base.cfg.evaluation.cost_fp, base.cfg.evaluation.cost_fn,
    )

    final = _fit(oof)
    document = {
        "n_oof": int(len(oof)),
        "n_meta_fit": int(len(meta_fit)),
        "n_meta_confirm": int(len(meta_confirm)),
        "fit_strategy": "expanding-window OOF on the train partition; confirm on the last 40%",
        "refit_on_all_oof": True,
        "oof_confirm_metrics_at_primary": meta_confirm_metrics,
        "features": ["logit(fraud_probability)", "anomaly_score", "behavioral_deviation", "is_cold_start"],
    }
    return final, document


# ── Incremental-gain analysis ───────────────────────────────────────────────
def incremental_gain(base: BaseSignals, fused: Dict[str, np.ndarray]) -> Dict[str, Any]:
    """Extra frauds captured by a signal/fusion vs the base model at its threshold."""
    cfg = base.cfg
    select = base.table[base.table["partition"] == "val_select"]
    confirm = base.table[base.table["partition"] == "val_confirm"]
    y_select = select["y_true"].to_numpy(int)
    y_confirm = confirm["y_true"].to_numpy(int)

    base_threshold = _select_threshold(y_select, select["fraud_probability"].to_numpy(float), cfg)
    base_flagged = confirm["fraud_probability"].to_numpy(float) >= base_threshold
    base_tp = int(np.sum(base_flagged & (y_confirm == 1)))
    base_fp = int(np.sum(base_flagged & (y_confirm == 0)))
    base_fn = int(np.sum(~base_flagged & (y_confirm == 1)))

    report: Dict[str, Any] = {
        "base": {
            "threshold": base_threshold,
            "tp": base_tp,
            "fp": base_fp,
            "fn": base_fn,
            "cost": float(base_fp * cfg.evaluation.cost_fp + base_fn * cfg.evaluation.cost_fn),
        },
        "rescue_candidates": {},
    }

    for name, scores in fused.items():
        scores = np.asarray(scores, float)
        select_scores = scores[base.table["partition"].to_numpy() == "val_select"]
        confirm_scores = scores[base.table["partition"].to_numpy() == "val_confirm"]
        threshold = _select_threshold(y_select, select_scores, cfg)
        flagged = confirm_scores >= threshold
        added_tp = int(np.sum(flagged & ~base_flagged & (y_confirm == 1)))
        added_fp = int(np.sum(flagged & ~base_flagged & (y_confirm == 0)))
        added_alerts = added_tp + added_fp
        cost_delta = float(
            added_fp * cfg.evaluation.cost_fp - added_tp * cfg.evaluation.cost_fn
        )
        report["rescue_candidates"][name] = {
            "threshold": float(threshold),
            "added_alerts": added_alerts,
            "added_tp": added_tp,
            "added_fp": added_fp,
            "added_precision": float(added_tp / added_alerts) if added_alerts else 0.0,
            "recall_gain": float(added_tp / max(base_fn + base_tp, 1)),
            "cost_delta_vs_base": cost_delta,
        }
    return report


# ── Study runner ────────────────────────────────────────────────────────────
def _study_run_id(base_run_id: str, arch: Dict[str, Any], params: Dict[str, Any]) -> str:
    payload = json.dumps(
        {"base": base_run_id, "arch": arch["id"], "params": params},
        sort_keys=True, separators=(",", ":"),
    )
    return f"{arch['id']}__{hashlib.sha256(payload.encode()).hexdigest()[:12]}"


def _base_run_id_of(run_dir: Path) -> str:
    """Read the run id of a persisted run without loading the whole document."""
    run_file = Path(run_dir) / "run.json"
    if run_file.exists():
        with open(run_file, "r", encoding="utf-8") as f:
            return str(json.load(f).get("run_id", Path(run_dir).name))
    return Path(run_dir).name


def _prepare_study_dir(root: Path, run_id: str, overwrite: bool) -> Tuple[Path, bool]:
    """Create the study run dir; reuse it when it already exists (idempotent)."""
    run_dir = assert_writable_run_dir(root / run_id)
    if run_dir.exists():
        if not overwrite:
            return run_dir, False
        backup = root / f"{run_id}.prev-{utc_now().replace(':', '').replace('-', '')}"
        run_dir.rename(backup)
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir, True


def run_fusion_study(
    base_run: str | Path,
    runs_root: Optional[str | Path] = None,
    architectures: Optional[Sequence[str]] = None,
    overwrite: bool = False,
    verbose: bool = True,
) -> Dict[str, Any]:
    """Run the fusion/meta architectures over one base run."""
    runs_root = Path(runs_root or (Path(__file__).resolve().parents[2] / "experiments" / "lab_runs"))
    runs_root = assert_writable_run_dir(runs_root)
    base_dir = _resolve_run_dir(base_run, runs_root)

    selected_archs = (
        [architecture(a) for a in architectures] if architectures else list(ARCHITECTURES)
    )
    needs_oof = any(arch["kind"] == "meta_oof" for arch in selected_archs)

    artifacts_before = production_artifacts_fingerprint()
    if verbose:
        print(f"[fusion] base run : {base_dir}")
        print(f"[fusion] loading signals (oof={needs_oof}) ...")

    # The temporal OOF is the most expensive artefact of the study; when a
    # previous study already persisted it, it is reused (deterministic for a
    # given config/seed) instead of being recomputed.
    cached_oof = runs_root / STUDY_DIRNAME / _base_run_id_of(base_dir) / "oof_predictions.csv"
    base = load_base_signals(
        base_dir,
        include_oof=needs_oof,
        oof_cache=cached_oof if (needs_oof and not overwrite) else None,
    )

    study_dir = runs_root / STUDY_DIRNAME / base.base_run_id
    study_dir.mkdir(parents=True, exist_ok=True)
    base.table.to_csv(study_dir / "signals_val.csv", index=False)

    meta_model = None
    meta_doc = None
    if needs_oof:
        cached_model = study_dir / "meta_model.joblib"
        cached_meta_doc = study_dir / "meta_model.json"
        if cached_model.exists() and not overwrite:
            if verbose:
                print(f"[fusion] reusing meta-model: {cached_model}")
            meta_model = joblib.load(cached_model)
            if cached_meta_doc.exists():
                with open(cached_meta_doc, "r", encoding="utf-8") as f:
                    meta_doc = json.load(f)
        else:
            if verbose:
                print("[fusion] fitting temporal OOF meta-model ...")
            meta_model, meta_doc = fit_meta_model(base)
            joblib.dump(meta_model, cached_model, compress=3)
            write_json(cached_meta_doc, meta_doc)
        if base.oof is not None:
            base.oof.to_csv(study_dir / "oof_predictions.csv", index=False)

    results: List[Dict[str, Any]] = []
    fused_scores: Dict[str, np.ndarray] = {}

    for arch in selected_archs:
        if verbose:
            print(f"\n[fusion] {arch['id']}")
        scored = score_architecture(arch, base, meta_model=meta_model)
        fused_scores[arch["id"]] = scored.scores
        params = scored.params
        run_id = _study_run_id(base.base_run_id, arch, params)
        run_dir, created = _prepare_study_dir(runs_root, run_id, overwrite=overwrite)
        if not created:
            results.append({"architecture": arch["id"], "status": "existing", "run_id": run_id})
            continue

        table = base.table.copy()
        table["score"] = scored.scores
        select = table[table["partition"] == "val_select"].reset_index(drop=True)
        confirm = table[table["partition"] == "val_confirm"].reset_index(drop=True)

        y_select = select["y_true"].to_numpy(int)
        y_confirm = confirm["y_true"].to_numpy(int)
        s_select = select["score"].to_numpy(float)
        s_confirm = confirm["score"].to_numpy(float)
        y_full = np.concatenate([y_select, y_confirm])
        s_full = np.concatenate([s_select, s_confirm])

        if len(np.unique(y_select)) < 2:
            raise LabError("val_select no contiene ambas clases.")

        table_select = lab_metrics.threshold_table(
            y_select, s_select, base.cfg.evaluation.cost_fp, base.cfg.evaluation.cost_fn
        )
        selected = lab_metrics.select_threshold(table_select, base.cfg.evaluation.selection_metric)
        primary = base.cfg.evaluation.primary_threshold
        points = lab_metrics.operating_points(table_select, base.cfg.evaluation)

        metrics_doc = {
            "run_id": run_id,
            "config_hash": None,
            "created_at": utc_now(),
            "thresholds": {
                "primary": float(primary),
                "selected": float(selected),
                "selection_metric": base.cfg.evaluation.selection_metric,
                "selection_partition": "val_select",
                "confirmation_partition": "val_confirm",
                "production_threshold": None,
                "table_threshold": float(selected),
                "parity_abs_diff": None,
                "fusion_params": params,
                "fusion_tuning_trace": scored.tuning_trace,
            },
            "val_select": {
                **reporting.evaluation_bundle(y_select, s_select, base.cfg, selected),
                "n": int(len(y_select)),
                "n_fraud": int(y_select.sum()),
            },
            "val_confirm": {
                **reporting.evaluation_bundle(y_confirm, s_confirm, base.cfg, selected),
                "n": int(len(y_confirm)),
                "n_fraud": int(y_confirm.sum()),
            },
            "val_full": {
                **reporting.evaluation_bundle(y_full, s_full, base.cfg, selected),
                "n": int(len(y_full)),
                "n_fraud": int(y_full.sum()),
            },
            "operating_points": points,
            "capacity": reporting.capacity_bundle(y_confirm, s_confirm, base.cfg.evaluation.k_values),
            "test": {"status": "sealed"},
        }
        if meta_doc is not None and arch["kind"] == "meta_oof":
            metrics_doc["meta_model"] = meta_doc

        reporting.write_curve_artifacts(
            run_dir, arch["id"], y_select, s_select, y_confirm, s_confirm,
            base.cfg, selected,
        )
        write_json(run_dir / "operating_points.json", points)
        reporting.write_confusion_artifacts(
            run_dir,
            {"val_select": (y_select, s_select), "val_confirm": (y_confirm, s_confirm)},
            {"selected": selected, "primary": primary},
            base.cfg.evaluation.cost_fp,
            base.cfg.evaluation.cost_fn,
        )

        predictions = pd.DataFrame(
            {
                "transaction_id": table["transaction_id"].to_numpy(),
                "timestamp": table["timestamp"].to_numpy(),
                "y_true": table["y_true"].to_numpy(int),
                "score": scored.scores,
                "partition": table["partition"].to_numpy(),
                "alert_at_selected": (scored.scores >= selected).astype(int),
                "alert_at_primary": (scored.scores >= primary).astype(int),
                "fraud_probability": table["fraud_probability"].to_numpy(float),
                "anomaly_score": table["anomaly_score"].to_numpy(float),
                "behavioral_deviation": table["behavioral_deviation"].to_numpy(float),
                "is_cold_start": table["is_cold_start"].to_numpy(int),
            }
        )
        predictions.to_csv(run_dir / "predictions_val.csv", index=False)

        artifacts_after = production_artifacts_fingerprint()
        if artifacts_after.get("digest") != artifacts_before.get("digest"):
            raise LabError(
                "Los artefactos de produccion cambiaron durante el estudio de fusion."
            )

        run_doc = {
            "lab_version": LAB_VERSION,
            "run_id": run_id,
            "name": arch["id"],
            "description": arch["question"],
            "tags": list(arch["tags"]),
            "created_at": utc_now(),
            "seed": int(base.cfg.seed),
            "config_hash": hashlib.sha256(
                json.dumps({"base": base.base_run_id, "arch": arch["id"], "params": params},
                           sort_keys=True).encode()
            ).hexdigest(),
            "config": base.cfg.to_dict(),
            "git_sha": git_sha(),
            "environment": environment_versions(),
            "dataset": base.run_doc.get("dataset"),
            "partitions": base.split_meta,
            "features": {"feature_list": base.cfg.feature_list()},
            "model": {
                "kind": "fusion",
                "params": {"architecture": arch["id"], **params},
                "base_run_id": base.base_run_id,
                "base_model_kind": (base.run_doc.get("model") or {}).get("kind"),
            },
            "study": {
                "type": "fusion",
                "base_run_id": base.base_run_id,
                "architecture": arch,
                "tuned_params": params,
                "tuning_trace": scored.tuning_trace,
                "meta_model": meta_doc if arch["kind"] == "meta_oof" else None,
                "signals": {
                    "anomaly_score": "IsolationForest(contamination=0.01, n_estimators=100)",
                    "behavioral_deviation": "BehavioralProfiler (frozen on train_fit)",
                },
            },
            "test_policy": {
                "evaluated": False,
                "requirements": [
                    "config.allow_test=true",
                    "runner allow_test=true",
                    "ZFE_LAB_ALLOW_TEST=1",
                ],
            },
            "warnings": list(base.warnings),
            "guard": {
                "production_artifacts_version": "3.0.0",
                "production_artifacts_digest_before": artifacts_before.get("digest"),
                "production_artifacts_digest_after": artifacts_after.get("digest"),
                "production_artifacts_unchanged": True,
            },
        }
        write_json(run_dir / "run.json", run_doc)
        write_json(run_dir / "metrics.json", metrics_doc)

        entry = {
            "run_id": run_id,
            "name": arch["id"],
            "created_at": run_doc["created_at"],
            "config_hash": run_doc["config_hash"],
            "seed": int(base.cfg.seed),
            "tags": list(arch["tags"]),
            "run_dir": str(run_dir),
            "dataset_source": (base.run_doc.get("dataset") or {}).get("source"),
            "dataset_sha256": (base.run_doc.get("dataset") or {}).get("sha256"),
            "selection_metric": base.cfg.evaluation.selection_metric,
            "selected_threshold": float(selected),
            "val_confirm_at_selected": metrics_doc["val_confirm"]["at_selected"],
            "test_status": "sealed",
        }
        record_run(run_dir, entry)
        results.append(
            {
                "architecture": arch["id"],
                "status": "created",
                "run_id": run_id,
                "run_dir": str(run_dir),
                "params": params,
                "val_confirm": metrics_doc["val_confirm"]["at_selected"],
            }
        )

    gain = incremental_gain(base, fused_scores)
    write_json(study_dir / "incremental_gain.json", gain)
    write_json(
        study_dir / "study_summary.json",
        {
            "base_run_id": base.base_run_id,
            "base_run_dir": str(base_dir),
            "finished_at": utc_now(),
            "architectures": results,
            "meta_model": meta_doc,
            "warnings": base.warnings,
        },
    )
    if verbose:
        print(f"\n[fusion] study artifacts: {study_dir}")

    return {
        "base_run_id": base.base_run_id,
        "study_dir": study_dir,
        "results": results,
        "incremental_gain": gain,
        "meta_model": meta_doc,
    }


__all__ = [
    "ARCHITECTURES",
    "BaseSignals",
    "architecture",
    "cold_aware",
    "ecdf_transform",
    "fit_meta_model",
    "incremental_gain",
    "load_base_signals",
    "meta_features",
    "rank_average",
    "run_fusion_study",
    "score_architecture",
    "weighted_three",
    "weighted_two",
]
