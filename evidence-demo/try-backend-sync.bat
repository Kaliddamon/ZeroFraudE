@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
set SPRING_PROFILES_ACTIVE=test
set "spring.datasource.url=jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE"
set spring.datasource.username=sa
set spring.datasource.password=
set "jwt.secret=TestSecretKeyThatIsAtLeast32CharactersLong!!"
set ml.service.url=http://localhost:8000
echo "=== Intentando levantar Backend (perfil test, H2 en memoria) ==="
echo "Fecha: %DATE% %TIME%"
echo "Puerto: 8081"
echo "ML Service: http://localhost:8000"
echo.
"C:\Program Files\Apache\Maven\bin\mvn.bat" spring-boot:run -Dspring-boot.run.profiles=test -Dspring-boot.run.jvmArguments="-Dspring.datasource.url=jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE -Dspring.datasource.username=sa -Dspring.datasource.password= -Djwt.secret=TestSecretKeyThatIsAtLeast32CharactersLong!! -Dml.service.url=http://localhost:8000" > "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-sync-test.log" 2> "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-sync-test-err.log"
echo "Codigo de salida: %ERRORLEVEL%"
echo "=== Fin ==="
