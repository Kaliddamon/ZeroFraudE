$python = "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml\venv\Scripts\python.exe"
$script = @"
import pandas as pd
import json
import urllib.request

# Leer una transacción real del dataset sintético
df = pd.read_csv("data/raw/synthetic_transactions.csv")
# Tomar la primera fila (legítima) y una fraudulenta
legit = df[df["is_fraud"] == 0].iloc[0]
fraud = df[df["is_fraud"] == 1].iloc[0]

def send_predict(row):
    payload = {
        "transaction_id": str(row["transaction_id"]),
        "user_id": str(row["user_id"]),
        "amount": float(row["amount"]),
        "timestamp": str(row["timestamp"]),
        "country": str(row["country"]),
        "device_id": str(row["device_id"]),
        "merchant_id": str(row["merchant_id"]),
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "http://localhost:8000/predict",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

result_legit = send_predict(legit)
result_fraud = send_predict(fraud)

print("=== TRANSACCIÓN LEGÍTIMA ===")
print(json.dumps(result_legit, indent=2, ensure_ascii=False))
print()
print("=== TRANSACCIÓN FRAUDULENTA ===")
print(json.dumps(result_fraud, indent=2, ensure_ascii=False))

# Guardar respuestas
with open("C:/Users/CRIST/Desktop/Pipeline 2/evidence-demo/responses/ml-predict-legit.json", "w", encoding="utf-8") as f:
    json.dump(result_legit, f, indent=2, ensure_ascii=False)
with open("C:/Users/CRIST/Desktop/Pipeline 2/evidence-demo/responses/ml-predict-fraud.json", "w", encoding="utf-8") as f:
    json.dump(result_fraud, f, indent=2, ensure_ascii=False)

print()
print("Respuestas guardadas en evidence-demo/responses/")
"@

& $python -c $script
