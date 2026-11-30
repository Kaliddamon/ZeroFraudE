import os, json, hashlib, sys
from pathlib import Path
import pandas as pd

os.environ["ML_AUTH_MODE"] = "none"
os.environ["ZF_ALLOW_INSECURE_LOCAL"] = "1"
os.environ["ML_MAX_BODY_BYTES"] = "1048576"
os.environ["ML_INFERENCE_TIMEOUT_MS"] = "120000"

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
import src.inference.app as app_module

INSTANCE = "small_fr0.005/seed0"
ADAPTER_DIR = ROOT / "data" / "processed" / "fraud_synth_bench" / "small_fr0.005" / "seed0"
OUT_DIR = ROOT.parent / "evidence" / "produccion" / "demo_secuencial" / "run_small_fr0.005_seed0"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Read canonical transactions
tx_df = pd.read_csv(ADAPTER_DIR / "canonical_transactions.csv")
tx_df["timestamp"] = pd.to_datetime(tx_df["timestamp"], utc=True)
# Deterministic subset: chronological by (timestamp, transaction_id), first 500
tx_df = tx_df.sort_values(["timestamp", "transaction_id"], kind="stable").reset_index(drop=True)
# Deterministic subset: skip first 5000 rows, take next 500 (chronological window)
subset = tx_df.iloc[5000:5500].copy().reset_index(drop=True)

# Build request without labels
transactions = []
for _, row in subset.iterrows():
    transactions.append({
        "transaction_id": str(row["transaction_id"]),
        "user_id": str(row["user_id"]),
        "amount": float(row["amount"]),
        "timestamp": row["timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "country": str(row["country"]),
        "device_id": str(row["device_id"]),
        "merchant_id": str(row["merchant_id"]),
    })

request_payload = {
    "dataset_instance": INSTANCE,
    "transactions": transactions,
}
request_path = OUT_DIR / "request_no_labels.json"
request_path.write_text(json.dumps(request_payload, ensure_ascii=False, indent=2), encoding="utf-8")

# Call endpoint
with TestClient(app_module.app, raise_server_exceptions=False) as client:
    r = client.post("/predict/batch-sequential", json=request_payload)
    raw = r.json()
    (OUT_DIR / "response_raw.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HTTP", r.status_code, "processed", raw.get("processed_count"))

# Join labels separately
labels_df = pd.read_csv(ADAPTER_DIR / "evaluation_labels_separate.csv")
merged = subset.merge(labels_df, on="transaction_id", how="left", validate="one_to_one")
# Attach response results
results_by_id = {x["transaction_id"]: x for x in raw["results"]}
merged["status"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("status"))
merged["fraud_probability"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("fraud_probability"))
merged["anomaly_score"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("anomaly_score"))
merged["behavioral_deviation"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("behavioral_deviation"))
merged["is_cold_start"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("is_cold_start"))
merged["meta_score"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("meta_score"))
merged["risk_score"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("risk_score"))
merged["risk_level"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("risk_level"))
merged["anomaly_alert"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("anomaly_alert"))
merged["sequence_index"] = merged["transaction_id"].map(lambda t: results_by_id.get(t, {}).get("sequence_index"))
demo_cols = ["transaction_id", "sequence_index", "timestamp", "user_id", "amount", "risk_score",
             "risk_level", "is_cold_start", "meta_score", "fraud_probability", "anomaly_score",
             "behavioral_deviation", "anomaly_alert", "is_fraud"]
demo_table = merged[demo_cols].sort_values("sequence_index", kind="stable")
demo_table.to_csv(OUT_DIR / "demo_results_with_labels.csv", index=False)

# Manifest
manifest = {
    "dataset_instance": INSTANCE,
    "source_url": "https://huggingface.co/datasets/thanatchon36/fraud-synth-bench",
    "license": "Apache-2.0",
    "adapter_manifest": json.loads((ADAPTER_DIR / "adapter_manifest.json").read_text(encoding="utf-8")),
    "selection_rule": "sort by (timestamp, transaction_id) stable; skip first 5000 rows; take next 500 rows",
    "subset_size": int(len(subset)),
    "unique_users": int(subset["user_id"].nunique()),
    "request_file": "request_no_labels.json",
    "request_sha256": hashlib.sha256(request_path.read_bytes()).hexdigest(),
    "response_file": "response_raw.json",
    "response_sha256": hashlib.sha256((OUT_DIR / "response_raw.json").read_bytes()).hexdigest(),
    "http_status": r.status_code,
    "demo_results_file": "demo_results_with_labels.csv",
    "ml_model_version": raw.get("model_variant"),
    "artifact_version": raw.get("artifact_version"),
    "policy_version": raw.get("policy_version"),
    "meta_score_role": raw.get("meta_score_role"),
    "notes": "Synthetic data demo; not production validation; meta_score informational only; labels joined after prediction.",
}
(OUT_DIR / "batch_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", OUT_DIR)
print("fraud rate in subset:", float(merged["is_fraud"].mean()))