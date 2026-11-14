$backendDir = "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
$logFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test.log"
$errFile = "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test-err.log"

Set-Location $backendDir

Write-Host "Levantando Backend con perfil 'test' (H2 en memoria)..."
Write-Host "ML Service URL: http://localhost:8000"

# Iniciar Maven en background
Start-Process "powershell.exe" -ArgumentList "-NoExit", "-Command", "& { cd '$backendDir'; mvn spring-boot:run -Dspring-boot.run.profiles=test -Dspring-boot.run.jvmArguments=""'-Dspring.datasource.url=jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE -Dspring.datasource.username=sa -Dspring.datasource.password=' -Djwt.secret=TestSecretKeyThatIsAtLeast32CharactersLong!! -Dml.service.url=http://localhost:8000"" > '$logFile' 2> '$errFile' }" -WindowStyle Hidden

Write-Host "Esperando 90 segundos para que arranque el backend..."
Start-Sleep -Seconds 90

Write-Host "Verificando health del Backend..."
try {
    $resp = Invoke-RestMethod -Uri "http://localhost:8081/actuator/health" -TimeoutSec 10
    Write-Host "Backend saludable:"
    $resp | ConvertTo-Json -Depth 3
    $resp | ConvertTo-Json -Depth 3 | Out-File -FilePath "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\responses\backend-health.json"
} catch {
    Write-Host "ERROR al consultar Backend: $($_.Exception.Message)"
    Write-Host "=== Log de errores (últimas 30 líneas) ==="
    Get-Content $errFile -Tail 30 2>$null
    Write-Host "=== Log de salida (últimas 30 líneas) ==="
    Get-Content $logFile -Tail 30 2>$null
}
