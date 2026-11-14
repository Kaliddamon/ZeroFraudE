@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
set SPRING_PROFILES_ACTIVE=test
set SPRING_DATASOURCE_URL=jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE
set SPRING_DATASOURCE_USERNAME=sa
set SPRING_DATASOURCE_PASSWORD=
set JWT_SECRET=TestSecretKeyThatIsAtLeast32CharactersLong!!
set ML_SERVICE_URL=http://localhost:8000
echo "Levantando Backend (perfil test, H2 en memoria)..."
mvn.cmd spring-boot:run -Dspring-boot.run.profiles=test > "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-sync-test.log" 2> "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-sync-test-err.log"
echo "Maven finalizo con codigo: %ERRORLEVEL%"
