$backendDir = "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
$logFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test.log"
$errFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test-err.log"

Set-Location $backendDir

# Variables de entorno
$env:SPRING_PROFILES_ACTIVE = "test"
$env:spring_datasource_url = "jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE"
$env:spring_datasource_username = "sa"
$env:spring_datasource_password = ""
$env:jwt_secret = "TestSecretKeyThatIsAtLeast32CharactersLong!!"
$env:ml_service_url = "http://localhost:8000"

Write-Host "Levantando Backend con perfil 'test' (H2 en memoria)..."

# Ejecutar Maven en background
Start-Process "powershell.exe" -ArgumentList "-NoExit", "-Command", "& { Set-Location '$backendDir'; & 'C:\Program Files\Apache\Maven\bin\mvn.bat' spring-boot:run -Dspring-boot.run.profiles=test > '$logFile' 2> '$errFile' }" -WindowStyle Hidden

Write-Host "Backend iniciado en background. Esperando 120 segundos..."
Start-Sleep -Seconds 120

Write-Host "Verificando health del Backend..."
try {
    $resp = Invoke-RestMethod -Uri "http://localhost:8081/actuator/health" -TimeoutSec 10
    Write-Host "Backend saludable:"
    $resp | ConvertTo-Json -Depth 3
    $resp | ConvertTo-Json -Depth 3 | Out-File -FilePath "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\backend-health.json"
} catch {
    Write-Host "ERROR al consultar Backend: $($_.Exception.Message)"
    if (Test-Path $errFile) {
        Write-Host "=== Log de errores (últimas 30 líneas) ==="
        Get-Content $errFile -Tail 30 2>$null
    }
    if (Test-Path $logFile) {
        Write-Host "=== Log de salida (últimas 30 líneas) ==="
        Get-Content $logFile -Tail 30 2>$null
    }
}
