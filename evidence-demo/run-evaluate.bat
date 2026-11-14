@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml"
setlocal EnableDelayedExpansion
set "OUT=C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\evaluate-3.0.0.json"
set "REP=C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\final-metrics-report.md"
echo "Ejecutando evaluate.py sobre version 3.0.0..."
echo "Fecha: %DATE% %TIME%"
echo "Datos: data/raw/synthetic_transactions.csv"
echo "Version del modelo: 3.0.0"
echo.
"venv\Scripts\python.exe" evaluate.py --data data/raw/synthetic_transactions.csv --version 3.0.0 --report "%REP%" > "%OUT%" 2>&1
echo "Codigo de salida: %ERRORLEVEL%"
echo.
echo "=== Resumen de salida ==="
type "%OUT%"
