# Script para levantar el servicio ML en background
$mlDir = "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml"
$logFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\ml-service.log"
$errFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\ml-service-err.log"

Set-Location $mlDir

# Verificar que el venv existe y puede importar fastapi
Write-Host "Verificando dependencias ML..."
& "$mlDir\venv\Scripts\python.exe" -c "import fastapi, uvicorn, lightgbm, sklearn, pandas, numpy, yaml, joblib; print('ML deps OK')" 2>&1 | Tee-Object -FilePath "$mlDir\evidence-demo\logs\ml-deps-check.log"

# Levantar el servicio ML en background
Write-Host "Levantando ML Service en puerto 8000..."
Start-Process "powershell.exe" -ArgumentList "-NoExit", "-Command", "`"cd '$mlDir'; & `'$mlDir\venv\Scripts\python.exe`' -m uvicorn src.inference.app:app --host 0.0.0.0 --port 8000 > '$logFile' 2> '$errFile`"" -WindowStyle Hidden

Write-Host "ML Service iniciado en background. Esperando 15 segundos para que cargue los artefactos..."
Start-Sleep -Seconds 15

# Verificar que el servicio responde
Write-Host "Verificando health del ML Service..."
try {
    $resp = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 10
    Write-Host "ML Service saludable: $($resp | ConvertTo-Json -Depth 3)"
    $resp | ConvertTo-Json -Depth 3 | Out-File -FilePath "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\ml-health.json"
} catch {
    Write-Host "ERROR al consultar ML Service: $($_.Exception.Message)"
    Write-Host "Contenido del log de errores:"
    Get-Content $errFile -Tail 20 2>$null
}
