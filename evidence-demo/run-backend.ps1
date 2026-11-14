$env:SPRING_PROFILES_ACTIVE = "test"
$env:spring_datasource_url = "jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE"
$env:spring_datasource_username = "sa"
$env:spring_datasource_password = ""
$env:jwt_secret = "TestSecretKeyThatIsAtLeast32CharactersLong!!"
$env:ml_service_url = "http://localhost:8000"

Set-Location "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"

Write-Host "Levantando Backend con perfil 'test' (H2 en memoria)..."
& 'C:\Program Files\Apache\Maven\bin\mvn.bat' spring-boot:run -Dspring-boot.run.profiles=test
