@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
set SPRING_PROFILES_ACTIVE=test
set "spring.datasource.url=jdbc:h2:mem:fraud_test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE"
set spring.datasource.username=sa
set spring.datasource.password=
set "jwt.secret=TestSecretKeyThatIsAtLeast32CharactersLong!!"
set ml.service.url=http://localhost:8000
"C:\Program Files\Apache\Maven\bin\mvn.bat" spring-boot:run -Dspring-boot.run.profiles=test > "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test.log" 2> "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-test-err.log"
