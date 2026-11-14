$env:SPRING_PROFILES_ACTIVE = "test"
$env:spring_datasource_url = "jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE"
$env:spring_datasource_username = "sa"
$env:spring_datasource_password = ""
$env:jwt_secret = "TestSecretKeyThatIsAtLeast32CharactersLong!!"
$env:ml_service_url = "http://localhost:8000"

Set-Location "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"

Write-Host "Probando arranque del Backend (timeout 60s)..."
try {
    & 'C:\Program Files\Apache\Maven\bin\mvn.bat' spring-boot:run -Dspring-boot.run.profiles=test -Dspring-boot.run.fork=false > "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test.log" 2> "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test-err.log"
    Write-Host "Maven terminó con código: $LASTEXITCODE"
} catch {
    Write-Host "Excepción: $($_.Exception.Message)"
}

if (Test-Path "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test-err.log") {
    Write-Host "=== Últimas 40 líneas de error ==="
    Get-Content "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test-err.log" -Tail 40 2>$null
}
if (Test-Path "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test.log") {
    Write-Host "=== Últimas 20 líneas de salida ==="
    Get-Content "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-maven-test.log" -Tail 20 2>$null
}
