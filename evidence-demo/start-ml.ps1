$mlDir = "C:\Users\CRIST\Desktop\Pipeline 2\fraud_detection_ml"
$logFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\ml-service.log"
$errFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\ml-service-err.log"

Set-Location $mlDir

Write-Host "Levantando ML Service en puerto 8000..."
$python = "$mlDir\venv\Scripts\python.exe"
$args = "-m uvicorn src.inference.app:app --host 0.0.0.0 --port 8000"

# Iniciar en background, redirigiendo salida a archivos de log
Start-Process "powershell.exe" -ArgumentList "-NoExit", "-Command", "& { cd '$mlDir'; & '$python' $args > '$logFile' 2> '$errFile' }" -WindowStyle Hidden

Write-Host "Esperando 20 segundos para que cargue los artefactos del modelo (3.0.0)..."
Start-Sleep -Seconds 20

Write-Host "Verificando health del ML Service..."
try {
    $resp = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 10
    Write-Host "ML Service saludable:"
    $resp | ConvertTo-Json -Depth 3
    $resp | ConvertTo-Json -Depth 3 | Out-File -FilePath "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\ml-health.json"
} catch {
    Write-Host "ERROR al consultar ML Service: $($_.Exception.Message)"
    Write-Host "=== Log de errores (últimas 30 líneas) ==="
    Get-Content $errFile -Tail 30 2>$null
    Write-Host "=== Log de salida (últimas 30 líneas) ==="
    Get-Content $logFile -Tail 30 2>$null
}
