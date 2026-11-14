@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml"
setlocal EnableDelayedExpansion
set "OUT=C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\hash-artifacts-3.0.0.txt"
echo "=== Hash SHA-256 de artefactos version 3.0.0 ===" > "%OUT%"
echo "Fecha: %DATE% %TIME%" >> "%OUT%"
echo "Directorio: artifacts/3.0.0" >> "%OUT%"
echo. >> "%OUT%"
for %%F in (artifacts/3.0.0/*) do (
    echo "%%~nxF" >> "%OUT%"
    "venv\Scripts\python.exe" -c "import hashlib; h=hashlib.sha256(); f=open('artifacts/3.0.0/%%~nxF','rb'); h.update(f.read()); f.close(); print(h.hexdigest())" >> "%OUT%"
)
echo. >> "%OUT%"
echo "=== Hash SHA-256 del dataset sintético ===" >> "%OUT%"
"venv\Scripts\python.exe" -c "import hashlib; h=hashlib.sha256(); f=open('data/raw/synthetic_transactions.csv','rb'); h.update(f.read()); f.close(); print(h.hexdigest())" >> "%OUT%"
echo "Fin." >> "%OUT%"
type "%OUT%"
