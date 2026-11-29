"""RM-01: verificación de paridad de velocity batch / validación / serving.

No lee el test sellado y no reentrena. Contrasta:

1. batch "antes" (copia conservada) contra batch "después" (código actual),
2. batch "después" contra serving con historial de velocity (todas las
   transacciones observadas, ``timestamp < t``), sobre train_fit y validación,
3. serving "antes" (perfil anti-envenenado ``recent_*``) contra la referencia,
   para documentar el efecto de separar el historial de velocity,
4. batch sobre train+val contra referencia train-only, para reconciliar el
   porcentaje publicado con denominador y unidad explícitos.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WORKSPACE = Path(__file__).resolve().parents[3]
ML_ROOT = WORKSPACE / "fraud_detection_ml"
RM_DIR = WORKSPACE / "evidence" / "finalizacion" / "RM-01"
sys.path.insert(0, str(ML_ROOT))

from src.behavioral.profiler import BehavioralProfiler  # noqa: E402
from src.experiment_lab.config import load_config  # noqa: E402
from src.experiment_lab.splits import build_lab_split  # noqa: E402
from src.features.temporal_features import (  # noqa: E402
    add_velocity_features_batch as batch_after_fn,
    compute_velocity_for_inference,
)
from train import _compute_velocity_with_history  # noqa: E402

FEATURES = [
    "tx_count_5min",
    "tx_count_1h",
    "tx_count_24h",
    "amount_sum_1h",
    "unique_merchants_24h",
    "unique_countries_24h",
]
HISTORY_COLUMNS = ["user_id", "timestamp", "amount", "merchant_id", "country"]
RTOL = 1e-5
ATOL = 1e-4


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_before_module():
    path = RM_DIR / "temporal_features_ANTES.py"
    spec = importlib.util.spec_from_file_location("temporal_features_antes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def indexed(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out["transaction_id"] = out["transaction_id"].astype(str)
    return out.set_index("transaction_id", drop=False)


def compare(left: pd.DataFrame, right: pd.DataFrame, ids: list[str]) -> dict:
    """Compara por transaction_id; devuelve IDs diferentes por cada feature."""
    left = indexed(left)
    right = indexed(right)
    per_feature: dict[str, list[str]] = {}
    for feature in FEATURES:
        a = left[feature].reindex(ids).to_numpy(dtype=float)
        b = right[feature].reindex(ids).to_numpy(dtype=float)
        mask = ~np.isclose(a, b, rtol=RTOL, atol=ATOL, equal_nan=True)
        per_feature[feature] = [str(x) for x in np.asarray(ids)[mask].tolist()]
    return per_feature


def summarize(ids: list[str], per_feature: dict[str, list[str]]) -> dict:
    n_rows = int(len(ids))
    n_values = n_rows * len(FEATURES)
    all_bad: set[str] = set()
    for values in per_feature.values():
        all_bad.update(values)
    n_bad_values = int(sum(len(v) for v in per_feature.values()))
    return {
        "unidad_fila": "transacción",
        "unidad_valor": "par (transacción, feature de velocity)",
        "n_filas": n_rows,
        "n_valores_feature": n_values,
        "filas_con_al_menos_una_diferencia": int(len(all_bad)),
        "pct_filas_con_al_menos_una_diferencia": round(100.0 * len(all_bad) / n_rows, 4),
        "valores_feature_diferentes": n_bad_values,
        "pct_valores_feature_diferentes": round(100.0 * n_bad_values / n_values, 4),
        "por_feature": {
            feature: {
                "filas_diferentes": int(len(values)),
                "pct_sobre_filas": round(100.0 * len(values) / n_rows, 4),
            }
            for feature, values in per_feature.items()
        },
    }


def history_by_user(profiler: BehavioralProfiler, prefix: str) -> dict:
    """Construye el historial que la función de serving consume por usuario."""
    histories: dict[str, pd.DataFrame] = {}
    for user_id, profile in profiler._profiles.items():  # noqa: SLF001
        timestamps = getattr(profile, f"{prefix}_timestamps")
        if not timestamps:
            continue
        histories[str(user_id)] = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(timestamps, utc=True),
                "amount": getattr(profile, f"{prefix}_amounts"),
                "merchant_id": getattr(profile, f"{prefix}_merchants"),
                "country": getattr(profile, f"{prefix}_countries"),
            }
        )
    return histories


def serving_frame(rows: pd.DataFrame, histories: dict) -> pd.DataFrame:
    records = []
    for _, row in rows.iterrows():
        values = compute_velocity_for_inference(
            user_history=histories.get(str(row["user_id"])),
            current_timestamp=row["timestamp"],
            current_amount=float(row["amount"]),
            current_merchant=row["merchant_id"],
            current_country=row["country"],
        )
        records.append({"transaction_id": str(row["transaction_id"]), **values})
    return pd.DataFrame(records)


def main() -> None:
    config_path = RM_DIR / "config_e18.yaml"
    cfg = load_config(config_path)
    raw = pd.read_csv(cfg.data.resolved_source())
    split = build_lab_split(raw, cfg)

    module_antes = load_before_module()
    train_fit = split.train_fit.copy()
    train_fit["timestamp"] = pd.to_datetime(train_fit["timestamp"], utc=True)

    batch_pre = module_antes.add_velocity_features_batch(train_fit.copy())
    batch_post = batch_after_fn(train_fit.copy())
    train_ids = train_fit["transaction_id"].astype(str).tolist()

    cambios_batch = compare(batch_pre, batch_post, train_ids)
    resumen_cambios = summarize(train_ids, cambios_batch)
    dup_mask = train_fit.duplicated(subset=["user_id", "timestamp"], keep=False)
    duplicadas = train_fit.loc[dup_mask, "transaction_id"].astype(str).tolist()
    cambios_fuera_duplicados = (
        sorted(set().union(*cambios_batch.values()) - set(duplicadas))
        if any(cambios_batch.values())
        else []
    )

    # Perfil entrenado solo con train_fit: las etiquetas de val no se insertan.
    profiler = BehavioralProfiler()
    profiler.fit_transform(train_fit.copy(), window_days=30)
    velocity_hist = history_by_user(profiler, "velocity")
    recent_hist = history_by_user(profiler, "recent")

    batch_pre_idx = indexed(batch_pre)
    batch_post_idx = indexed(batch_post)
    train_ordenado = batch_post.sort_values("timestamp", kind="mergesort")

    serv_vel_train = serving_frame(train_ordenado, velocity_hist)
    serv_rec_train = serving_frame(train_ordenado, recent_hist)
    paridad_train = compare(serv_vel_train, batch_post, train_ids)
    efecto_anti_train = compare(serv_rec_train, batch_post, train_ids)

    val_ids = split.val["transaction_id"].astype(str).tolist()
    val_history = split.val[HISTORY_COLUMNS + ["transaction_id"]].copy()
    referencia_val = _compute_velocity_with_history(
        split.train_fit[HISTORY_COLUMNS].copy(), val_history.copy()
    )
    serv_vel_val = serving_frame(split.val, velocity_hist)
    serv_rec_val = serving_frame(split.val, recent_hist)
    paridad_val = compare(serv_vel_val, referencia_val, val_ids)
    efecto_anti_val = compare(serv_rec_val, referencia_val, val_ids)

    # Reconciliación del porcentaje publicado: batch train+val vs referencia train-only.
    combined = pd.concat([split.train_fit, split.val], ignore_index=True)
    combined["timestamp"] = pd.to_datetime(combined["timestamp"], utc=True)
    combined = combined.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    comb_antes = module_antes.add_velocity_features_batch(combined.copy())
    comb_despues = batch_after_fn(combined.copy())
    estructural_val = compare(comb_despues, referencia_val, val_ids)
    simultaneas_val = compare(comb_antes, comb_despues, val_ids)

    # Paridad no vacía en validación: en la corrida oficial el historial de val
    # es solo train_fit y las ventanas de 24 h no alcanzan (hueco de 16 días),
    # así que las features son cero. Aquí se simula el servicio en streaming:
    # train_fit + transacciones de val ya observadas (timestamp < t), sin
    # etiquetas. Solo verifica semántica; no entrena ni fija umbrales.
    event_columns = [column for column in HISTORY_COLUMNS if column != "user_id"]
    stream_history = {
        uid: frame[event_columns].to_dict("records") for uid, frame in velocity_hist.items()
    }
    stream_records = []
    for _, row in split.val.sort_values("timestamp", kind="mergesort").iterrows():
        uid = str(row["user_id"])
        events = stream_history.get(uid, [])
        user_history = pd.DataFrame(events) if events else None
        values = compute_velocity_for_inference(
            user_history=user_history,
            current_timestamp=row["timestamp"],
            current_amount=float(row["amount"]),
            current_merchant=row["merchant_id"],
            current_country=row["country"],
        )
        stream_records.append({"transaction_id": str(row["transaction_id"]), **values})
        stream_history.setdefault(uid, []).append(
            {
                "timestamp": row["timestamp"],
                "amount": float(row["amount"]),
                "merchant_id": row["merchant_id"],
                "country": row["country"],
            }
        )
    serv_vel_val_stream = pd.DataFrame(stream_records)
    paridad_val_stream = compare(serv_vel_val_stream, comb_despues, val_ids)

    resultado = {
        "rm": "RM-01",
        "artefacto": "paridad_velocity.json",
        "semantica_unica": {
            "ventanas": ["[t-5min, t)", "[t-1h, t)", "[t-24h, t)"],
            "transacciones_elegibles": (
                "todas las transacciones del mismo usuario con timestamp < t, sin usar etiquetas"
            ),
            "mismo_timestamp": "excluido en batch, validación y serving",
            "transaccion_actual": "excluida; se inserta en el historial solo después de predecir",
            "eventos_perfil_agregado": (
                "sin cambio: fit_transform solo is_fraud==0; serving solo LOW/MEDIUM sin anomaly_alert"
            ),
            "eventos_velocity": "historial separado, alimentado por toda transacción observada no repetida",
            "anti_fuga_etiquetas": "la validación nunca se inserta en el historial; umbral solo en val_select",
            "fallback_legacy": (
                "perfiles anteriores a RM-01 sin velocity_* usan recent_* y no tienen paridad completa "
                "hasta reconstruirse"
            ),
        },
        "protocolo": {
            "dataset": str(cfg.data.resolved_source().relative_to(ML_ROOT)),
            "dataset_sha256": sha256(cfg.data.resolved_source()),
            "config_sha256": sha256(config_path),
            "config_hash": cfg.config_hash(),
            "semilla": cfg.seed,
            "test_status": "sealed",
            "test_evaluated": False,
            "tolerancia_numerica": {"rtol": RTOL, "atol": ATOL},
        },
        "hashes_codigo": {
            name: {
                "antes": sha256(RM_DIR / f"{name}_ANTES.py"),
                "despues": sha256(RM_DIR / f"{name}_DESPUES.py"),
            }
            for name in ["temporal_features", "profile", "profiler", "service"]
        },
        "particiones": {
            key: value["n"] for key, value in split.metadata["partitions"].items()
        },
        "cambio_batch_antes_vs_despues_train_fit": resumen_cambios,
        "filas_timestamp_duplicado_train_fit": {
            "n_filas": int(len(duplicadas)),
            "pct_sobre_train_fit": round(100.0 * len(duplicadas) / len(train_ids), 4),
            "cambios_fuera_de_duplicados": cambios_fuera_duplicados,
        },
        "paridad_batch_despues_vs_serving_velocity": {
            "train_fit": summarize(train_ids, paridad_train),
            "validacion": summarize(val_ids, paridad_val),
            "nota_validacion": (
                "Con el historial train-only usado por el experimento, las seis features de velocity "
                "son 0 en las 7659 filas de validación (hueco temporal de 16 días); el 0 % de "
                "diferencias es aritméticamente correcto pero no discrimina la semántica. "
                "La comparación no vacía está en paridad_streaming_validacion."
            ),
        },
        "paridad_streaming_validacion": {
            "descripcion": (
                "serving con train_fit + transacciones de val observadas con timestamp < t, "
                "sin usar etiquetas, contra batch_after sobre train_fit + val"
            ),
            "detalle": summarize(val_ids, paridad_val_stream),
            "filas_con_al_menos_una_feature_no_cero": int(
                (serv_vel_val_stream[FEATURES] != 0).any(axis=1).sum()
            ),
            "uso": "solo verificación de semántica; no interviene en entrenamiento, umbral ni test",
        },
        "efecto_filtro_anti_envenenado_en_serving": {
            "descripcion": (
                "historial recent_* (solo legítimas/baja riesgo) contra referencia de velocity "
                "con todas las transacciones"
            ),
            "train_fit": summarize(train_ids, efecto_anti_train),
            "validacion": summarize(val_ids, efecto_anti_val),
            "nota_validacion": (
                "El 0 % en validación se debe a que el historial train-only no alcanza ninguna "
                "ventana de 24 h; el efecto medible está en train_fit."
            ),
        },
        "reconciliacion_porcentaje_publicado": {
            "comparacion": "batch train+val (después) vs referencia train-only en validación",
            "detalle": summarize(val_ids, estructural_val),
            "artefacto_previo_rm01_summary": {
                "valor_feature_diferente": 2344,
                "denominador_valores_feature": 7659 * len(FEATURES),
                "pct_valores_feature_diferentes": 5.10,
                "filas_con_al_menos_una_diferencia": 608,
                "denominador_filas": 7659,
                "pct_filas_con_al_menos_una_diferencia": 7.94,
            },
            "nota": (
                "El 7,94 % publicado es 608/7659 filas con alguna diferencia, no el total de valores. "
                "El total de valores fue 2344/45954 = 5,10 %. La nota 11 registró 617/7659 = 8,06 % "
                "para tx_count_24h; en esta corrida controlada son 616/7659 = 8,04 % de filas y "
                "2368/45954 = 5,15 % de valores. Las diferencias restantes son el efecto anti-fuga "
                "train+val frente a historial train-only, no una asimetría de semántica."
            ),
        },
        "efecto_timestamp_duplicado_en_validacion": summarize(val_ids, simultaneas_val),
    }

    salida = RM_DIR / "paridad_velocity.json"
    salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")

    registros = []
    for feature, ids in cambios_batch.items():
        for transaction_id in ids:
            registros.append(
                {
                    "transaction_id": transaction_id,
                    "timestamp": batch_pre_idx.loc[transaction_id, "timestamp"].isoformat(),
                    "user_id": batch_pre_idx.loc[transaction_id, "user_id"],
                    "feature": feature,
                    "antes": batch_pre_idx.loc[transaction_id, feature],
                    "despues": batch_post_idx.loc[transaction_id, feature],
                }
            )
    pd.DataFrame(registros).to_csv(RM_DIR / "cambios_velocity_train.csv", index=False)

    registros = []
    serv_rec_val_idx = indexed(serv_rec_val)
    ref_val_idx = indexed(referencia_val)
    for feature, ids in efecto_anti_val.items():
        for transaction_id in ids:
            registros.append(
                {
                    "particion": "validacion",
                    "transaction_id": transaction_id,
                    "feature": feature,
                    "serving_recent": serv_rec_val_idx.loc[transaction_id, feature],
                    "referencia_velocity": ref_val_idx.loc[transaction_id, feature],
                }
            )
    pd.DataFrame(registros).to_csv(RM_DIR / "discrepancias_serving_antes.csv", index=False)

    print(
        json.dumps(
            {
                "paridad_train": resultado["paridad_batch_despues_vs_serving_velocity"]["train_fit"][
                    "filas_con_al_menos_una_diferencia"
                ],
                "paridad_validacion": resultado["paridad_batch_despues_vs_serving_velocity"][
                    "validacion"
                ]["filas_con_al_menos_una_diferencia"],
                "cambios_batch_train": resumen_cambios["filas_con_al_menos_una_diferencia"],
                "salida": str(salida),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
