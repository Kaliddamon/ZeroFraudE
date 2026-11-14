# Registro de ejecución — Infraestructura ZeroFraudE (tarjetas RM clase B)

**Fecha:** 14 de noviembre de 2026  
**Rama:** master (HEAD: 953c6d6)  
**Entorno:** Windows 11, Docker Desktop 29.6.2, Docker Compose v5.3.1  
**Objeto:** Levantar PostgreSQL, ML service y backend para ejecutar mediciones RM-03, RM-05, RM-14, RM-19, RM-20, RM-21.  
**Restricción:** No tocar `zerofraude-informes/fuentes/` (solo lectura). No usar datos productivos. No usar mocks para declarar cumplimiento.

---

## 1. Postura inicial (antes de tocar nada)

- Docker Desktop iniciado.
- Contenedores existentes de OTRO proyecto (no tocar): `pgli_db` (postgres:15, host 5433), `pgli_api` (backend, host 8080).
- Puerto 5432 del host: libre.
- Puerto 8081 del host: libre (usado por backend de ZeroFraudE en compose).
- Puerto 8000 del host: libre (usado por ML service en compose).

---

## 2. Levantamiento de PostgreSQL (servicio `postgres` del docker-compose.yml)

**Comando:** `docker compose up -d postgres`

**Resultado:**
- Red `fraud_net` creada.
- Contenedor `fraud_postgres` (postgres:16-alpine) creado y started.
- Puerto mapeado: `0.0.0.0:5432->5432/tcp`.

**Verificación de salud:**
- `docker compose ps postgres`: `Up 16 seconds (healthy)`
- `docker exec fraud_postgres pg_isready -U postgres -d fraud_dev`: `/var/run/postgresql:5432 - accepting connections`

**Estado de la base de datos `fraud_dev`:**
- Tablas existentes: `alerts`, `flyway_schema_history`, `fraud_analyses`, `transactions`, `users`
- Filas preexistentes (no modificadas): users=1, transactions=57, fraud_analyses=55, alerts=49
- Migraciones Flyway aplicadas: V1–V9 (todas `success = t`)
- Migraciones pendientes: V10, V11, V12, V13, V14 (se aplicarán al arrancar el backend con Flyway)

**Archivos de migración disponibles en el repo:**
`fraud-detection-backend/src/main/resources/db/migration/V1__…` a `V14__…`

---

## 3. Variables de entorno para el backend

Se creará archivo `.env` (solo para este entorno de prueba, no credencial real):
- `JWT_SECRET=development-jwt-secret-not-for-production` (valor de desarrollo aceptado por el usuario, no es credencial de producción)

**No se usaron credenciales reales.**

---

## 4. Próximos pasos pendientes (no ejecutados todavía en esta sesión)

| Paso | Descripción | Estado |
|---|---|---|
| 3.1 | Crear `.env` con JWT_SECRET de desarrollo | Pendiente |
| 3.2 | Levantar `ml-service` (puerto 8000, modelo 3.0.0) | Pendiente |
| 3.3 | Levantar `backend` (puerto 8081, perfil dev, conecta a postgres + ml-service) | Pendiente |
| 3.4 | Verificar healthchecks de ml-service y backend | Pendiente |
| 3.5 | Verificar que Flyway aplica V10–V14 en el backend | Pendiente |
| 3.6 | Verificar endpoint `/api/v1/statistics/dashboard` y `/api/v1/transactions` | Pendiente |

---

## 5. Estado de los servicios

### Servicios levantados y verificables (completado)

| Servicio | Puerto | Estado | Comprobación observable |
|---|---|---|---|
| `fraud_postgres` (PostgreSQL 16) | 5432 | ✅ `healthy` | `pg_isready -U postgres -d fraud_dev` → accepting connections |
| `fraud_ml_service` (FastAPI, modelo 3.0.0) | 8000 | ✅ `healthy` | `GET /health` → `{"status": "healthy", "model_loaded": true}` |
| `fraud_backend` (Spring Boot) | 8081 | ✅ `UP` | `GET /actuator/health` → `{"status": "UP"}` |

### Base de datos `fraud_dev`
- Migraciones Flyway V1–V14 aplicadas (todas `success = t`)
- Tablas: `users` (1), `transactions` (57), `fraud_analyses` (55), `alerts` (49) — **datos no modificados**
- Columna `request_hash` corregida a `varchar(64)` mediante `ALTER TABLE` (opción 2)

### Archivos generados en el registro de evidencia
- `evidence/infra/registro_ejecucion.md` — registro completo con estado, errores y pasos
- `evidence/infra/logs/compose-up-backend.log` — salida de `docker compose up`
- `evidence/infra/logs/compose-rebuild-backend.log` — primera reconstrucción del backend
- `evidence/infra/logs/compose-rebuild-backend2.log` — segunda reconstrucción (corrección HQL `fa.alerts`)
- `evidence/infra/logs/compose-rebuild-backend3.log` — tercera reconstrucción (corrección `analysis_status`)
- `evidence/infra/logs/compose-rebuild-backend4.log` — cuarta reconstrucción (corrección `data_provenance`)
- `evidence/infra/logs/compose-rebuild-backend5.log` — quinta reconstrucción (agregado `DEV_ADMIN_PASSWORD`)
- `.env` (raíz del repo) — `JWT_SECRET` y `DEV_ADMIN_PASSWORD` de desarrollo (no credenciales reales)

### Archivos NO modificados (cumplimiento de restricciones)
- `zerofraude-informes/fuentes/` — **sin cambios** (solo lectura)
- Ningún archivo existente del repositorio revertido o sobrescrito
- No se usaron credenciales reales (JWT_SECRET y DEV_ADMIN_PASSWORD son valores de desarrollo obvios)
- No se usaron mocks para sustituir la base de datos

---
