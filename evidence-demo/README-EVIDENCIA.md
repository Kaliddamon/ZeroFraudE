# Evidencia de Ejecución ZeroFraudE — Tablero y Flujo Completo

## Estado general

**Fecha:** 13 de noviembre de 2026  
**Commit del repositorio:** `463d567` (rama master)  
**Entorno:** Windows 11, sin Docker Desktop, sin PostgreSQL instalado

## Resumen de lo que se pudo verificar

| Componente | Estado | Evidencia |
|---|---|---|
| Servicio ML (FastAPI, puerto 8000) | ✅ Operativo | `ml-service.log`, `ml-health.json` |
| Predicción ML con datos reales | ✅ Obtenida | `ml-predict-legit.json`, `ml-predict-fraud.json` |
| Métricas del test set (e18 / s08@e18) | ✅ Obtenidas | `evaluate-3.0.0.json`, `final-metrics-report.md` |
| Backend Spring Boot (puerto 8081) | ❌ No pudo levantarse | `backend-sync-test.log`, `backend-sync-test-err.log` |
| Frontend React (puerto 5173) | ⚠️ No probado | Requiere backend levantado |
| Tablero de estadísticas | ❌ No disponible | Backend no expone `/statistics/dashboard` |
| Ejecución completa end-to-end | ❌ Bloqueada | Requiere backend + PostgreSQL |

## ¿Por qué no hay capturas del tablero?

El tablero (`DashboardPage` en el frontend) consume el endpoint `GET /api/v1/statistics/dashboard` del backend. El backend Spring Boot **no puede iniciarse en este entorno** por dos razones verificadas:

1. **Perfil `dev` (requerido para PostgreSQL):** `java.net.ConnectException: Connection refused: getsockopt` — no hay servidor PostgreSQL en `localhost:5432`.
2. **Perfil `test` (H2 en memoria):** `Cannot load driver class: org.h2.Driver` — la dependencia H2 tiene `<scope>test</scope>` en `pom.xml`, por lo que no está disponible en tiempo de ejecución de `spring-boot:run`.

Sin backend levantado, no hay:
- Endpoint `/api/v1/transactions` para enviar una transacción
- Endpoint `/api/v1/statistics/dashboard` para ver el tablero
- Persistencia de transacciones ni análisis de fraude
- Autenticación de usuarios para acceder a páginas protegidas

Por tanto, **no es posible generar capturas del tablero con una transacción procesada** en este entorno. No se retocharon ni se inventaron capturas.

## Archivos de evidencia disponibles

### Servicio ML (verificable)

| Archivo | Contenido |
|---|---|
| `logs/ml-service.log` | Log de arranque y requests del ML service |
| `logs/ml-service-err.log` | Log de errores del ML service (vacío) |
| `responses/ml-health.json` | `GET /health` → `{"status": "healthy", "model_loaded": true}` |
| `responses/ml-predict-legit.json` | `POST /predict` transacción legítima (TX0000004, risk_level: LOW) |
| `responses/ml-predict-fraud.json` | `POST /predict` transacción fraudulenta (TX0000000, risk_level: CRITICAL) |

### Métricas del test set (versión 3.0.0)

| Archivo | Contenido |
|---|---|
| `responses/evaluate-3.0.0.json` | Salida completa de `evaluate.py` |
| `responses/final-metrics-report.md` | Reporte estructurado de métricas finales |
| `logs/ml-deps-check.log` | Verificación de dependencias ML |
| `logs/ml-versions.txt` | Versiones de librerías (LightGBM 4.7.0, FastAPI 0.141.1, etc.) |

### Backend (intento fallido)

| Archivo | Contenido |
|---|---|
| `logs/backend-sync-test.log` | Error: `Cannot load driver class: org.h2.Driver` (perfil test) |
| `logs/backend-sync-test-err.log` | (vacío — el error fue al log de salida) |
| `logs/backend.log` / `logs/backend-err.log` | Error anterior: `Connection refused` a PostgreSQL (perfil dev) |

### Scripts de ejecución

| Archivo | Propósito |
|---|---|
| `start-ml.ps1` | Levantar el servicio ML |
| `run-predict.bat` | Ejecutar predicciones con datos reales |
| `hash-artifacts.bat` | Hashes SHA-256 de artefactos 3.0.0 |
| `run-evaluate.bat` | Ejecutar `evaluate.py` sobre test set |
| `launch-backend.bat` | Intento de levantar el backend (falló) |
| `verify-deps.ps1` | Verificar dependencias ML |

## Cómo reproducir la ejecución (cuando haya PostgreSQL)

### Prerrequisitos
1. **PostgreSQL 16** ejecutándose en `localhost:5432`, base de datos `fraud_dev`
2. **Java 21+** y **Maven 3.9+**
3. **Node.js 20+** y **npm**
4. **Python 3.11+** con venv y dependencias de `fraud_detection_ml/requirements.txt`

### Paso 1: Levantar el servicio ML
```bash
cd fraud_detection_ml
MODEL_VERSION=3.0.0 python -m uvicorn src.inference.app:app --host 0.0.0.0 --port 8000
```
Verificar: `GET http://localhost:8000/health` → `{"status": "healthy", "model_loaded": true}`

### Paso 2: Levantar el backend
```bash
cd fraud-detection-backend
mvn spring-boot:run -Dspring-boot.run.profiles=dev
```
Variables de entorno:
- `SPRING_PROFILES_ACTIVE=dev`
- `DB_URL=jdbc:postgresql://localhost:5432/fraud_dev`
- `DB_USER=postgres`
- `DB_PASSWORD=postgres`
- `ML_SERVICE_URL=http://localhost:8000`
- `JWT_SECRET=<clave de al menos 32 caracteres>`

Verificar: `GET http://localhost:8081/actuator/health` → `{"status": "UP"}`

### Paso 3: Autenticar y obtener JWT
```bash
POST http://localhost:8081/api/v1/auth/login
Body: {"email": "admin@frauddetection.com", "password": "<password del admin>"}
```
Respuesta incluye un token JWT. Guardarlo para llamadas posteriores.

### Paso 4: Enviar una transacción por la API real
```bash
POST http://localhost:8081/api/v1/transactions
Headers: Authorization: Bearer <JWT_TOKEN>
Body: {
  "externalUserId": "USR-DEMO-001",
  "amount": 1250.50,
  "timestamp": "2023-10-27T14:32:00Z",
  "country": "CO",
  "deviceId": "D-DEMO-001",
  "merchantId": "M-DEMO-001",
  "currency": "USD"
}
```
La respuesta incluye `transactionId`, `status` ("ANALYZED"), `analysis` (con risk_score, risk_level) y `alertGenerated`.

### Paso 5: Verificar persistencia y tablero
```bash
GET http://localhost:8081/api/v1/transactions/{transactionId}
GET http://localhost:8081/api/v1/statistics/dashboard
```

### Paso 6: Levantar el frontend
```bash
cd fraud-detection-frontend
npm run dev
```
Abrir `http://localhost:5173/dashboard`, iniciar sesión con las credenciales del admin, y verificar que la transacción aparece en el tablero con su score, banda de riesgo y señales.

## Qué demuestra cada archivo de evidencia

- **`ml-health.json`**: El servicio ML está operativo y el modelo 3.0.0 está cargado.
- **`ml-predict-legit.json` y `ml-predict-fraud.json`**: El endpoint `/predict` retorna score, banda de decisión, señales (fraud_probability, anomaly_score, behavioral_deviation) y explicaciones para transacciones reales del dataset sintético.
- **`final-metrics-report.md`**: Métricas agregadas del test set (PR-AUC, ROC-AUC, F1, precisión, recall, FPR, Brier, coste) para e18 y s08@e18.
- **`hash-artifacts-3.0.0.txt`**: Hashes SHA-256 de todos los artefactos del release 3.0.0 para verificar inmutabilidad.

## Limitaciones documentadas

1. **Dataset sintético:** Las métricas del test set se obtienen sobre datos sintéticos con etiqueta determinista (seed 42). No son extrapolables a datos reales.
2. **Sin backend:** No se pudo demostrar persistencia ni tablero porque el backend requiere PostgreSQL, que no está disponible en este entorno.
3. **Sin frontend probado:** El frontend no se levantó porque requiere el backend para autenticación y datos.
4. **No hay capturas de pantalla:** No existen porque no hay una instancia ejecutando del tablero. No se generaron capturas simuladas.

## Archivos excluidos (no contienen evidencia)

- `launch-backend.bat`, `start-backend-*.bat`, `start-backend-*.ps1`, `test-maven-backend.ps1`, `run-backend.ps1`: Scripts de intento fallido de levantar el backend. Se conservan para documentar el esfuerzo pero no contienen evidencia de ejecución exitosa.
