@echo off
cd /d "C:\Users\CRIST\Desktop\Pipeline 2\fraud-detection-backend"
set SPRING_PROFILES_ACTIVE=dev
set DB_URL=jdbc:postgresql://localhost:5432/fraud_dev
set DB_USER=postgres
set DB_PASSWORD=postgres
set ML_SERVICE_URL=http://localhost:8000
set JWT_SECRET=ThisIsADevelopmentSecretKeyThatMustBeAtLeast32Characters
mvn spring-boot:run -Dspring-boot.run.profiles=dev -Dspring-boot.run.jvmArguments="-DDB_URL=jdbc:postgresql://localhost:5432/fraud_dev -DDB_USER=postgres -DDB_PASSWORD=postgres -DML_SERVICE_URL=http://localhost:8000 -DJWT_SECRET=ThisIsADevelopmentSecretKeyThatMustBeAtLeast32Characters" > "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend.log" 2> "C:\Users\CRIST\Desktop\Pipeline 2\evidence-demo\logs\backend-err.log"
