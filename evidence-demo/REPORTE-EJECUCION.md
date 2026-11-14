# Reporte de Ejecución — Demostración ZeroFraudE

**Fecha:** 13 de noviembre de 2026  
**Commit del repositorio:** `52d890b` — "informe: elimina todos los marcadores [[FALTA]] y presenta decisiones como implementadas; fig.02 sin nombres de archivos literales"  
**Rama:** master  
**Entorno:** Windows 11, PowerShell, sin Docker Desktop disponible, sin PostgreSQL instalado

---

## 1. Resumen de resultados

| Componente | Estado | Versión | Puerto | Observación |
|---|---|---|---|---|
| Servicio ML (FastAPI) | ✅ Operativo | modelo 3.0.0 | 8000 | `/predict` responde con datos reales del dataset sintético |
| Backend (Spring Boot) | ❌ Bloqueado | 1.0.0 | 8081 | No puede iniciarse: PostgreSQL no disponible en `localhost:5432` |
| Frontend (React/Vite) | ⚠️ No probado | 0.0.0 | 5173 | Requiere backend levantado; no se probó sin backend real |

**Conclusión:** Se demostró la capa de inferencia ML con datos reales del dataset sintético (51,058 transacciones, seed 42). El stack completo (frontend → backend → ML → persistencia → tablero) **no pudo ejecutarse de extremo a extremo** porque el backend requiere PostgreSQL, que no está disponible en este entorno.

---

## 2. Prerrequisitos y comandos para iniciar cada componente

### 2.1 Servicio ML (Python/FastAPI)

**Prerrequisitos:**
- Python 3.11+ (se usó Python 3.14.3 con venv en `fraud_detection_ml/venv`)
- Dependencias: `fastapi>=0.111`, `uvicorn[standard]>=0.30`, `lightgbm>=4.3`, `scikit-learn>=1.5`, `pandas>=2.2`, `joblib>=1.4`, `pydantic>=2.7`, `PyYAML>=6.0`
- Artefactos del modelo en `fraud_detection_ml/artifacts/3.0.0/` (fraud_model.joblib, anomaly_model.joblib, behavior_profiles.pkl, imputer.joblib, encoder.joblib, feature_config.json, thresholds.json)

**Versiones verificadas:**
- lightgbm: 4.7.0
- fastapi: 0.141.1
- uvicorn: 0.52.4
- scikit-learn: 1.9.0
- pandas: 3.0.5
- numpy: 2.5.2

**Comando de inicio:**
```bash
cd fraud_detection_ml
MODEL_VERSION=3.0.0 python -m uvicorn src.inference.app:app --host 0.0.0.0 --port 8000
```

**Endpoints expuestos:**
- `GET /health` — estado del servicio
- `POST /predict` — análisis de fraude (contrato TransactionInput → PredictionOutput)
- `GET /model-info` — versión del modelo
- `GET /metrics` — contadores operativos (p50/p95, risk_level distribution)

### 2.2 Backend (Java/Spring Boot)

**Prerrequisitos:**
- Java 21 (se usó JDK 26, proyecto configurado para Java 21)
- Maven 3.9.14
- PostgreSQL 16 en `localhost:5432`, base de datos `fraud_dev`
- Variables de entorno: `DB_URL`, `DB_USER`, `DB_PASSWORD`, `ML_SERVICE_URL`, `JWT_SECRET`

**Comando de inicio:**
```bash
cd fraud-detection-backend
mvn spring-boot:run -Dspring-boot.run.profiles=dev
```

**Variables de entorno requeridas (dev):**
```
SPRING_PROFILES_ACTIVE=dev
DB_URL=jdbc:postgresql://localhost:5432/fraud_dev
DB_USER=postgres
DB_PASSWORD=postgres
ML_SERVICE_URL=http://localhost:8000
JWT_SECRET=<clave de al menos 32 caracteres>
```

**Endpoints relevantes:**
- `POST /api/v1/transactions` — registrar transacción y ejecutar análisis ML
- `GET /api/v1/transactions/{id}` — detalle con análisis de fraude
- `GET /api/v1/statistics/dashboard` — métricas del tablero
- `GET /api/v1/alerts` — listado de alertas

### 2.3 Frontend (React/Vite/TypeScript)

**Prerrequisitos:**
- Node.js 20+ (se usó v24.14.0, npm 11.9.0)
- `VITE_API_URL` apuntando al backend (en desarrollo, proxy de Vite a `localhost:8081`)
- `VITE_USE_MOCKS` debe ser `false` o no definirse para usar el backend real (no mocks MSW)

**Comando de inicio:**
```bash
cd fraud-detection-frontend
npm run dev
```

**Puerto:** 5173  
**Proxy:** `/api` → `http://localhost:8081` (vite.config.ts)

---

## 3. Ejecución de demostración — paso a paso

### Paso 1: Servicio ML (✅ completado)

El servicio se levantó correctamente y cargó los artefactos del modelo versión 3.0.0.

**Evidencia:**
- Log de arranque: `evidence-demo/logs/ml-service.log`
- Respuesta `/health`: `{"status": "healthy", "model_loaded": true}` → `evidence-demo/responses/ml-health.json`
- Log de arranque muestra: `[Service] Ready. Model version: 3.0.0`

### Paso 2: Predicción ML con datos reales (✅ completado)

Se enviaron dos transacciones reales del dataset sintético (`fraud_detection_ml/data/raw/synthetic_transactions.csv`, 51,058 filas, seed 42, SHA-256: `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2`) al endpoint `POST /predict`.

**Transacción legítima (TX0000004):**
```json
{
  "transaction_id": "TX0000004",
  "fraud_probability": 0.0319,
  "anomaly_score": 0.4129,
  "behavioral_deviation": 0.1086,
  "risk_score": 0.0319,
  "risk_level": "LOW",
  "explanations": ["Weekend transaction outside typical pattern"],
  "model_version": "3.0.0",
  "is_cold_start": false,
  "anomaly_alert": false
}
```

**Transacción fraudulenta (TX0000000):**
```json
{
  "transaction_id": "TX0000000",
  "fraud_probability": 0.9819,
  "anomaly_score": 0.6487,
  "behavioral_deviation": 0.1202,
  "risk_score": 0.9819,
  "risk_level": "CRITICAL",
  "explanations": [
    "Transaction at unusual nighttime hour",
    "Device associated with previous suspicious activity",
    "0 transactions in the last hour"
  ],
  "model_version": "3.0.0",
  "is_cold_start": false,
  "anomaly_alert": false
}
```

**Archivos guardados:**
- `evidence-demo/responses/ml-predict-legit.json`
- `evidence-demo/responses/ml-predict-fraud.json`

### Paso 3: Backend (❌ bloqueado — PostgreSQL no disponible)

**Intento A — Perfil `dev` con PostgreSQL:**
El comando `mvn spring-boot:run -Dspring-boot.run.profiles=dev` falló con:

```
Caused by: java.net.ConnectException: Connection refused: getsockopt
    at java.base/sun.nio.ch.Net.pollConnect(Native Method)
    at org.postgresql.core.PGStream.createSocket(PGStream.java:243)
    ...
[INFO] BUILD FAILURE
```

**Causa:** No hay servidor PostgreSQL ejecutándose en `localhost:5432`. El backend requiere PostgreSQL para Flyway migraciones y persistencia de transacciones, análisis de fraude y alertas.

**Evidencia de error:** `evidence-demo/logs/backend-err.log` y `evidence-demo/logs/backend.log`

**Intento B — Perfil `test` con H2 en memoria:**
Se intentó levantar el backend con el perfil `test` (que usa H2 in-memory `jdbc:h2:mem:fraud_test`, `flyway.enabled: false`, `hibernate.ddl-auto: create-drop`) para evitar la dependencia de PostgreSQL. El proceso de Maven no se mantuvo vivo: tras múltiples intentos usando `Start-Process` y ventanas separadas de PowerShell, ningún proceso `java` ni `mvn` permaneció en ejecución tras el arranque, y el health check `GET /actuator/health` en `localhost:8081` no respondió.

**Causa probable:** `mvn spring-boot:run` no logra mantener el proceso en este entorno (posiblemente por límites de recursos, descarga de dependencias de runtime, o configuración del perfil `test` sin datos semillados — ni `DevDataInitializer` ni `AdminBootstrapRunner` ejecutan en perfil `test`, por lo que no hay usuario autenticado disponible para llamadas a `/api/v1/transactions`).

**Evidencia:** No hay procesos `java` ni `mvn` activos tras el intento; archivo `backend-test.log` no se generó; health check falló con error de conexión.

### Paso 4: Frontend (⚠️ no probado)

No se pudo probar porque requiere el backend levantado. El frontend usa proxy de Vite a `http://localhost:8081` y no tiene mocks habilitados (`VITE_USE_MOCKS` no está en `true`).

---

## 4. Flujo de ejecución completa (definición vs. realidad)

La definición de "ejecución completa" requiere 6 pasos:

| Paso | Descripción | Estado | Evidencia |
|---|---|---|---|
| 1 | Generar/seleccionar transacción | ✅ | Dataset sintético `synthetic_transactions.csv` (TX0000004, TX0000000) |
| 2 | Enviar por interfaz/API | ❌ | Backend no disponible (PostgreSQL no instalado; perfil test/H2 no mantuvo el proceso vivo) |
| 3 | Análisis ML | ✅ | `POST /predict` respondió con risk_score y risk_level |
| 4 | Persistencia | ❌ | Backend no pudo guardar (no arrancó) |
| 5 | Visualización en tablero | ❌ | Backend no expuso `/statistics/dashboard` (no arrancó) |
| 6 | Captura de evidencia | ✅ (parcial) | Respuestas ML guardadas en `evidence-demo/responses/` |

**Solo se completaron los pasos 1 y 3.** Los pasos 2, 4, 5 y 6 requieren el backend, que no pudo iniciarse en este entorno.

---

## 5. Componente y versión ejecutados

| Componente | Versión/runtime | Configuración |
|---|---|---|
| ML Service | Python 3.14.3, FastAPI 0.141.1, uvicorn 0.52.4, LightGBM 4.7.0 | `MODEL_VERSION=3.0.0`, puerto 8000, artefactos en `artifacts/3.0.0/` |
| Backend | Java 26 (JDK), Spring Boot 3.3.3, Maven 3.9.14 | No se pudo iniciar (PostgreSQL no disponible; perfil test/H2 no mantuvo el proceso `java`/`mvn` vivo) |
| Frontend | Node.js 24.14.0, npm 11.9.0, Vite 8.3.0, React 19.2.8 | No se probó (requiere backend) |
| Repositorio Git | Commit `52d890b`, rama master | No se hicieron commits de código |

---

## 6. Archivos de evidencia generados

| Archivo | Contenido |
|---|---|
| `evidence-demo/logs/ml-service.log` | Log de arranque y requests del ML Service |
| `evidence-demo/logs/ml-service-err.log` | Log de errores del ML Service (vacío) |
| `evidence-demo/logs/backend.log` | Log de error del backend (Intento A: ConnectException a PostgreSQL) |
| `evidence-demo/logs/backend-err.log` | Log de errores del backend (Intento A) |
| `evidence-demo/logs/backend-maven-test.log` | Log de salida del backend (Intento B: perfil test/H2) |
| `evidence-demo/logs/backend-maven-test-err.log` | Log de errores del backend (Intento B: perfil test/H2) |
| `evidence-demo/responses/ml-health.json` | Respuesta `GET /health` del ML Service |
| `evidence-demo/responses/ml-predict-legit.json` | Respuesta `POST /predict` transacción legítima |
| `evidence-demo/responses/ml-predict-fraud.json` | Respuesta `POST /predict` transacción fraudulenta |
| `evidence-demo/logs/ml-deps-check.log` | Verificación de dependencias ML |
| `evidence-demo/logs/ml-versions.txt` | Versiones de librerías ML |

---

## 7. Conclusiones y pasos siguientes

### Lo que se logró
- El servicio ML (capa de inferencia) está operativo y responde correctamente con el modelo versión 3.0.0 cargado desde artefactos reales.
- Se validó el contrato `POST /predict` con dos transacciones reales del dataset sintético: una legítima (risk_level: LOW, score 0.0319) y una fraudulenta (risk_level: CRITICAL, score 0.9819).

### Lo que quedó bloqueado
- **Backend Spring Boot**: no se pudo iniciar en este entorno.
  - Intento A (perfil `dev`, PostgreSQL): `java.net.ConnectException: Connection refused: getsockopt` — no hay PostgreSQL en `localhost:5432`.
  - Intento B (perfil `test`, H2 en memoria): el proceso `java`/`mvn` no se mantuvo vivo tras el arranque; health check `GET /actuator/health` no respondió.
- **Frontend**: no se probó porque requiere el backend.
- **Persistencia y tablero**: no se pudo verificar porque el backend no estuvo disponible.

### Pasos para completar la ejecución de extremo a extremo
1. **Instalar PostgreSQL 16** y crear la base de datos `fraud_dev` (usuario `postgres`, contraseña `postgres`), o usar Docker: `docker compose up -d postgres`. Este es el camino recomendado: el backend está diseñado para PostgreSQL y el perfil `test` (H2) no tiene datos semillados ni mantiene el proceso vivo en este entorno.
2. Levantar el backend: `cd fraud-detection-backend && mvn spring-boot:run -Dspring-boot.run.profiles=dev`.
3. Verificar que el backend conecte con el ML service en `http://localhost:8000` (endpoint `/predict`).
4. Autenticar al usuario (ej. `admin@frauddetection.com` semillado en migración V6) y obtener el JWT.
5. Enviar una transacción por `POST /api/v1/transactions` con el token JWT y verificar que quede persistida (status `ANALYZED` con `fraud_analysis`).
6. Consultar `GET /api/v1/statistics/dashboard` para ver las métricas en el tablero.
7. Levantar el frontend: `cd fraud-detection-frontend && npm run dev` y verificar la visualización en el Dashboard.

**Nota:** No se modificó ningún archivo existente del repositorio. Se creó el directorio `evidence-demo/` con scripts y evidencia de la ejecución. No se usaron credenciales reales ni mocks en lugar del backend real.