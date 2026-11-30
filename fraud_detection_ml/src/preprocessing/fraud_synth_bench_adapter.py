"""Schema adapter for the online channel of fraud-synth-bench.

This module only canonicalizes source records. It does not build model
features, score transactions, fit a model, or expose labels to inference.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd


SOURCE_URL = "https://huggingface.co/datasets/thanatchon36/fraud-synth-bench"
SOURCE_LICENSE = "Apache-2.0 (as declared by the dataset card)"
REQUIRED_TX_COLUMNS = {
    "tx_id",
    "timestamp",
    "account_id",
    "merchant_id",
    "device_id",
    "amount",
    "channel",
    "country",
}
REQUIRED_LABEL_COLUMNS = {"tx_id", "is_fraud"}
CANONICAL_COLUMNS = [
    "transaction_id",
    "user_id",
    "amount",
    "timestamp",
    "country",
    "device_id",
    "merchant_id",
]


class DatasetContractError(ValueError):
    """Raised when the external files do not satisfy the declared mapping."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_columns(frame: pd.DataFrame, required: set[str], name: str) -> None:
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise DatasetContractError(f"{name}: faltan columnas requeridas: {missing}")


def canonicalize(
    transactions: pd.DataFrame,
    labels: pd.DataFrame,
    dataset_instance: str,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return online transactions and their separate evaluation labels.

    The returned transaction frame contains no label fields. Identifiers are
    namespaced by dataset instance because source IDs are local to each seed
    and condition. Incomplete online rows fail closed instead of receiving
    guessed device, merchant, country, timestamp, or amount values.
    """
    _require_columns(transactions, REQUIRED_TX_COLUMNS, "transactions.parquet")
    _require_columns(labels, REQUIRED_LABEL_COLUMNS, "labels.parquet")
    if not dataset_instance or "/" not in dataset_instance:
        raise DatasetContractError(
            "dataset_instance debe identificar condición y semilla, p. ej. small_fr0.005/seed0"
        )

    if transactions["tx_id"].duplicated().any():
        raise DatasetContractError("tx_id duplicado en transactions.parquet")
    if labels["tx_id"].duplicated().any():
        raise DatasetContractError("tx_id duplicado en labels.parquet")

    source_rows = len(transactions)
    online = transactions.loc[transactions["channel"].eq("online")].copy()
    if online.empty:
        raise DatasetContractError("No hay filas con channel='online'.")

    missing_values = online[
        ["tx_id", "timestamp", "account_id", "merchant_id", "device_id", "amount", "country"]
    ].isna()
    if missing_values.any().any():
        counts = missing_values.sum()
        details = {key: int(value) for key, value in counts.items() if value}
        raise DatasetContractError(
            "Hay filas online sin campos requeridos; no se imputan equivalencias: "
            f"{details}. Filtra/revisa la fuente antes de usar este adaptador."
        )

    amount = pd.to_numeric(online["amount"], errors="coerce")
    if amount.isna().any() or (amount <= 0).any() or not amount.map(math.isfinite).all():
        raise DatasetContractError("amount debe ser numérico, finito y mayor que cero.")
    if not labels["is_fraud"].isin([0, 1, False, True]).all():
        raise DatasetContractError("labels.is_fraud debe contener solo valores binarios 0/1.")

    online_ids = set(online["tx_id"].astype(str))
    label_ids = set(labels["tx_id"].astype(str))
    missing_labels = sorted(online_ids.difference(label_ids))
    if missing_labels:
        raise DatasetContractError(
            f"Faltan etiquetas para {len(missing_labels)} transacciones online."
        )
    label_rows = labels.loc[labels["tx_id"].astype(str).isin(online_ids)].copy()

    prefix = "FSB:" + dataset_instance + ":"
    canonical = pd.DataFrame(
        {
            "transaction_id": prefix + online["tx_id"].astype(str),
            "user_id": prefix + online["account_id"].astype(str),
            "amount": amount.astype(float),
            "timestamp": pd.to_datetime(online["timestamp"], utc=True, errors="coerce"),
            "country": online["country"].astype(str).str.upper(),
            "device_id": prefix + online["device_id"].astype(str),
            "merchant_id": prefix + online["merchant_id"].astype(str),
        },
        index=online.index,
    )
    if canonical["timestamp"].isna().any():
        raise DatasetContractError("timestamp contiene valores que no se pueden interpretar.")
    if canonical["country"].str.len().lt(2).any():
        raise DatasetContractError("country contiene códigos vacíos o demasiado cortos.")

    # Labels remain a separate artifact and are keyed by the canonical ID.
    evaluation_labels = pd.DataFrame(
        {
            "transaction_id": prefix + label_rows["tx_id"].astype(str),
            "is_fraud": label_rows["is_fraud"].astype(int),
        }
    )
    canonical = canonical.sort_values(
        ["timestamp", "transaction_id"], kind="stable"
    ).reset_index(drop=True)
    evaluation_labels = evaluation_labels.sort_values(
        "transaction_id", kind="stable"
    ).reset_index(drop=True)

    summary = {
        "source": SOURCE_URL,
        "license": SOURCE_LICENSE,
        "dataset_instance": dataset_instance,
        "source_transaction_rows": int(source_rows),
        "online_rows": int(len(canonical)),
        "non_online_rows_excluded": int(source_rows - len(canonical)),
        "canonical_columns": CANONICAL_COLUMNS,
        "label_columns_written_separately": ["transaction_id", "is_fraud"],
        "label_rows": int(len(evaluation_labels)),
        "labels_used_for_inference": False,
        "input_timestamp_interpretation": (
            "normalized to UTC; naive timestamps are assumed UTC and that assumption "
            "must be confirmed against the generator documentation before interpreting hour features"
        ),
        "identifiers_namespaced": True,
        "note": (
            "Schema conversion only. No feature engineering or scoring is performed. "
            "The labels file must not be passed to inference."
        ),
    }
    return canonical[CANONICAL_COLUMNS], evaluation_labels, summary


def adapt_files(
    transactions_path: str | Path,
    labels_path: str | Path,
    out_dir: str | Path,
    dataset_instance: str,
) -> dict[str, Any]:
    tx_path, labels_path, destination = (
        Path(transactions_path),
        Path(labels_path),
        Path(out_dir),
    )
    transactions = pd.read_parquet(tx_path)
    labels = pd.read_parquet(labels_path)
    canonical, evaluation_labels, summary = canonicalize(
        transactions, labels, dataset_instance
    )

    destination.mkdir(parents=True, exist_ok=True)
    tx_out = destination / "canonical_transactions.csv"
    labels_out = destination / "evaluation_labels_separate.csv"
    manifest_out = destination / "adapter_manifest.json"
    canonical.to_csv(tx_out, index=False)
    evaluation_labels.to_csv(labels_out, index=False)
    summary.update(
        {
            "input_files": {
                "transactions": {"path": str(tx_path), "sha256": _sha256(tx_path)},
                "labels": {"path": str(labels_path), "sha256": _sha256(labels_path)},
            },
            "output_files": {
                "transactions": {"path": tx_out.name, "sha256": _sha256(tx_out)},
                "labels_separate": {"path": labels_out.name, "sha256": _sha256(labels_out)},
            },
        }
    )
    manifest_out.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convierte fraud-synth-bench al esquema crudo de ZeroFraudE."
    )
    parser.add_argument("--transactions", required=True, help="Ruta a transactions.parquet")
    parser.add_argument("--labels", required=True, help="Ruta a labels.parquet")
    parser.add_argument("--out-dir", required=True, help="Directorio destino")
    parser.add_argument(
        "--dataset-instance",
        required=True,
        help="Condición/semilla, p. ej. small_fr0.005/seed0",
    )
    args = parser.parse_args()
    summary = adapt_files(
        args.transactions, args.labels, args.out_dir, args.dataset_instance
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
