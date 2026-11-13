@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml"
"venv\Scripts\python.exe" -c "import fastapi, uvicorn, lightgbm, sklearn, pandas, numpy, yaml, joblib; print('ML deps OK')"
if %errorlevel% neq 0 (
    echo ERROR: Dependencias ML no disponibles
    exit /b 1
)
echo Dependencias ML verificadas correctamente
