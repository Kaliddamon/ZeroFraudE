"""
src/experiment_lab/config.py
============================
Configuracion reproducible de experimentos.

Una configuracion es un documento YAML con secciones anidadas:
    name, description, seed, tags
    data:       fuente, target, timestamp, recortes temporales
    split:      fraccion val-select / val-confirm, early stopping
    features:   feature set, exclusiones, extras, scaler
    model:      tipo y parametros
    evaluation: costos, umbral primario, valores de K, objetivos

La configuracion se valida contra los componentes productivos existentes
(MODEL_FEATURES y la firma de LightGBMFraudModel) para que un experimento
nunca entrene un modelo con parametros que el pipeline no pueda servir.

El hash canonico (JSON ordenado -> SHA-256) identifica de forma estable una
configuracion y se usa para construir el run_id.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from src.features.feature_pipeline import MODEL_FEATURES
from src.experiment_lab.errors import ConfigError

# Raiz del proyecto: .../fraud_detection_ml
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Features adicionales que el laboratorio sabe construir ademas de MODEL_FEATURES.
KNOWN_EXTRA_FEATURES = (
    "behavioral_deviation",
    "is_cold_start",
    "device_seen_in_train",
)

# Valores permitidos para el modo de early stopping.
ES_MODES = ("train_tail", "val", "none")

# Modelos supervisados aprobados para el laboratorio. Ambos existen ya en el
# pipeline productivo; no se anaden dependencias nuevas.
MODEL_KINDS = ("lightgbm", "logistic")


def _check_unknown_keys(data: Dict[str, Any], cls: type, path: str) -> None:
    known = {f.name for f in fields(cls)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(f"Claves desconocidas en '{path}': {unknown}. Validas: {sorted(known)}")


def _from_dict(cls: type, data: Optional[Dict[str, Any]], path: str):
    """Construye un dataclass anidado, rechazando claves desconocidas."""
    if data is None:
        return cls()
    if not isinstance(data, dict):
        raise ConfigError(f"'{path}' debe ser un mapeo YAML, recibido {type(data).__name__}")
    _check_unknown_keys(data, cls, path)
    return cls(**data)


@dataclass
class DataConfig:
    source: str = "data/raw/synthetic_transactions.csv"
    target_col: str = "is_fraud"
    timestamp_col: str = "timestamp"
    max_rows: Optional[int] = None          # recorte por orden temporal (solo smoke tests)
    train_end_date: Optional[str] = None
    val_end_date: Optional[str] = None

    def resolved_source(self) -> Path:
        path = Path(self.source)
        return path if path.is_absolute() else PROJECT_ROOT / path


@dataclass
class SplitConfig:
    val_select_fraction: float = 0.60       # primeros 60% temporales de val
    es_fraction: float = 0.15               # cola temporal de train para early stopping
    es_mode: str = "train_tail"             # train_tail | val | none


@dataclass
class FeaturesConfig:
    feature_set: str = "production"         # production | custom
    include: Optional[List[str]] = None     # solo si feature_set == custom
    exclude: List[str] = field(default_factory=list)
    extras: List[str] = field(default_factory=list)
    use_scaler: bool = False


@dataclass
class ModelConfig:
    kind: str = "lightgbm"
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationConfig:
    cost_fp: float = 5.0
    cost_fn: float = 150.0
    primary_threshold: float = 0.50
    k_values: List[int] = field(default_factory=lambda: [100, 250, 500])
    selection_metric: str = "cost"          # cost | f1 | f2
    precision_targets: List[float] = field(default_factory=lambda: [0.90, 0.95])
    recall_targets: List[float] = field(default_factory=lambda: [0.70, 0.75, 0.80])


@dataclass
class ExperimentConfig:
    name: str
    description: str = ""
    seed: int = 42
    tags: List[str] = field(default_factory=list)
    allow_test: bool = False                # nunca True en experimentos ordinarios
    data: DataConfig = field(default_factory=DataConfig)
    split: SplitConfig = field(default_factory=SplitConfig)
    features: FeaturesConfig = field(default_factory=FeaturesConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)

    # ── Serializacion ────────────────────────────────────────────────────────
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def canonical_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    def config_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def run_id(self) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", self.name).strip("_").lower()
        if not slug:
            raise ConfigError("El nombre del experimento no puede estar vacio.")
        return f"{slug}__{self.config_hash()[:12]}"

    def feature_list(self) -> List[str]:
        return resolve_feature_list(self.features)

    # ── Validacion ───────────────────────────────────────────────────────────
    def validate(self) -> "ExperimentConfig":
        _validate_features(self.features)
        _validate_split(self.split)
        _validate_evaluation(self.evaluation)
        _validate_model(self.model)
        if not re.fullmatch(r"[a-zA-Z0-9_.\- ]{1,80}", self.name):
            raise ConfigError(
                "El nombre del experimento solo admite letras, numeros, espacios, '.', '-' y '_' (1-80)."
            )
        if self.allow_test:
            # El test solo puede tocarse via TestSplitAccessError con doble token.
            # La validacion no lo impide, pero el runner exige autorizacion extra.
            pass
        if self.data.max_rows is not None and self.data.max_rows < 200:
            raise ConfigError("data.max_rows debe ser >= 200 (se necesitan fraudes para evaluar).")
        src = self.data.resolved_source()
        if not src.exists():
            raise ConfigError(f"No existe el dataset: {src}")
        return self


def _validate_features(cfg: FeaturesConfig) -> None:
    valid = set(MODEL_FEATURES) | set(KNOWN_EXTRA_FEATURES)
    if cfg.feature_set not in ("production", "custom"):
        raise ConfigError("features.feature_set debe ser 'production' o 'custom'.")
    if cfg.feature_set == "custom" and not cfg.include:
        raise ConfigError("features.include es obligatorio cuando feature_set == 'custom'.")
    if cfg.feature_set == "production" and cfg.include is not None:
        raise ConfigError("features.include solo se usa con feature_set == 'custom'.")
    requested = list(cfg.include or []) + list(cfg.exclude) + list(cfg.extras)
    unknown = sorted(set(requested) - valid)
    if unknown:
        raise ConfigError(f"Features desconocidas: {unknown}. Validas: {sorted(valid)}")
    if len(set(cfg.exclude)) != len(cfg.exclude):
        raise ConfigError("features.exclude contiene duplicados.")
    if len(set(cfg.extras)) != len(cfg.extras):
        raise ConfigError("features.extras contiene duplicados.")
    if set(cfg.extras) & set(cfg.exclude):
        raise ConfigError("Una feature no puede estar a la vez en extras y exclude.")
    if not resolve_feature_list(cfg):
        raise ConfigError("La lista final de features esta vacia.")


def resolve_feature_list(cfg: FeaturesConfig) -> List[str]:
    """Lista final y ordenada de features que vera el modelo."""
    base = list(MODEL_FEATURES) if cfg.feature_set == "production" else list(cfg.include or [])
    base = [c for c in base if c not in set(cfg.exclude)]
    for extra in cfg.extras:
        if extra not in base:
            base.append(extra)
    return base


def _validate_split(cfg: SplitConfig) -> None:
    if not (0.0 < cfg.val_select_fraction < 1.0):
        raise ConfigError("split.val_select_fraction debe estar en (0, 1).")
    if not (0.0 <= cfg.es_fraction < 0.5):
        raise ConfigError("split.es_fraction debe estar en [0, 0.5).")
    if cfg.es_mode not in ES_MODES:
        raise ConfigError(f"split.es_mode debe ser uno de {ES_MODES}.")


def _validate_evaluation(cfg: EvaluationConfig) -> None:
    if cfg.cost_fp <= 0 or cfg.cost_fn <= 0:
        raise ConfigError("Los costos FP/FN deben ser positivos.")
    if not (0.0 < cfg.primary_threshold < 1.0):
        raise ConfigError("evaluation.primary_threshold debe estar en (0, 1).")
    if not cfg.k_values or any(k <= 0 for k in cfg.k_values):
        raise ConfigError("evaluation.k_values debe contener enteros positivos.")
    if cfg.selection_metric not in ("cost", "f1", "f2"):
        raise ConfigError("evaluation.selection_metric debe ser cost, f1 o f2.")
    for p in cfg.precision_targets:
        if not (0.0 < p <= 1.0):
            raise ConfigError("precision_targets debe estar en (0, 1].")
    for r in cfg.recall_targets:
        if not (0.0 < r <= 1.0):
            raise ConfigError("recall_targets debe estar en (0, 1].")


def _validate_model(cfg: ModelConfig) -> None:
    if cfg.kind not in MODEL_KINDS:
        raise ConfigError(
            f"model.kind='{cfg.kind}' no soportado. Validos: {list(MODEL_KINDS)}."
        )
    # Imports perezosos para no pagar el coste de lightgbm si solo se usa config.
    if cfg.kind == "logistic":
        from src.models.logistic_model import LogisticFraudModel

        valid = set(inspect.signature(LogisticFraudModel.__init__).parameters) - {"self"}
        if "scale_pos_weight" in cfg.params or "n_estimators" in cfg.params:
            raise ConfigError(
                "Los hiperparametros de LightGBM no aplican a model.kind='logistic'."
            )
    else:
        from src.models.lgbm_model import LightGBMFraudModel

        valid = set(inspect.signature(LightGBMFraudModel.__init__).parameters) - {"self"}

    unknown = sorted(set(cfg.params) - valid)
    if unknown:
        raise ConfigError(f"Hiperparametros desconocidos para {cfg.kind}: {unknown}")


def load_config(path: str | Path) -> ExperimentConfig:
    """Carga, valida y devuelve una configuracion desde un YAML."""
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"No existe el archivo de configuracion: {path}")
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    if not isinstance(raw, dict):
        raise ConfigError("El YAML raiz debe ser un mapeo.")

    known = {f.name for f in fields(ExperimentConfig)}
    unknown = sorted(set(raw) - known)
    if unknown:
        raise ConfigError(f"Claves desconocidas en la configuracion: {unknown}. Validas: {sorted(known)}")

    cfg = ExperimentConfig(
        name=raw.get("name", ""),
        description=raw.get("description", ""),
        seed=int(raw.get("seed", 42)),
        tags=list(raw.get("tags", [])),
        allow_test=bool(raw.get("allow_test", False)),
        data=_from_dict(DataConfig, raw.get("data"), "data"),
        split=_from_dict(SplitConfig, raw.get("split"), "split"),
        features=_from_dict(FeaturesConfig, raw.get("features"), "features"),
        model=_from_dict(ModelConfig, raw.get("model"), "model"),
        evaluation=_from_dict(EvaluationConfig, raw.get("evaluation"), "evaluation"),
    )
    return cfg.validate()


def config_from_dict(data: Dict[str, Any]) -> ExperimentConfig:
    """Construye una configuracion desde un dict (util para tests y ablaciones)."""
    tmp = ExperimentConfig(
        name=data.get("name", ""),
        description=data.get("description", ""),
        seed=int(data.get("seed", 42)),
        tags=list(data.get("tags", [])),
        allow_test=bool(data.get("allow_test", False)),
        data=_from_dict(DataConfig, data.get("data"), "data"),
        split=_from_dict(SplitConfig, data.get("split"), "split"),
        features=_from_dict(FeaturesConfig, data.get("features"), "features"),
        model=_from_dict(ModelConfig, data.get("model"), "model"),
        evaluation=_from_dict(EvaluationConfig, data.get("evaluation"), "evaluation"),
    )
    known = {f.name for f in fields(ExperimentConfig)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(f"Claves desconocidas en la configuracion: {unknown}.")
    return tmp.validate()
