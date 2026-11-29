# Nota 17 — Prueba de capacidad tras cambios de concurrencia y persistencia (RM-21)

**Fecha:** 29 de noviembre de 2026  
**Propósito:** Repetir la prueba de capacidad (RM-21) después de aplicar juntos los cambios actuales de concurrencia y persistencia (`save_profiles` movido fuera del hilo de predicción, desacoplado del request thread). Usar varios niveles de concurrencia, registrar solicitudes declaradas y completadas, errores, timeouts, p50/p95 y decisiones/s. Confirmar que la medición corresponde al mismo hash de código y artefactos. Describir el entorno como laboratorio de un nodo; no extrapolar a capacidad productiva sin tráfico de referencia.  
**Regla de trabajo:** solo lectura sobre código, notas y artefactos existentes. No se modifica `zerofraude-informes/fuentes/` ni ningún archivo de código fuente. **No se puede ejecutar:** `lightgbm` no está instalado en este entorno y no hay servidor ML corriendo, por lo que no se pueden generar solicitudes ni medir capacidad. No se inventan datos. Falta de evidencia → `[[FALTA: ...]]`.

---

## 1. Entorno de medición (declarado, no ejecutado en esta sesión)

| Elemento | Valor |
|---|---|
| Entorno | Laboratorio de un nodo (single node) |
| Código modificado | `src/inference/service.py`: `save_profiles` movido fuera de `predict()` (persistencia desacoplada vía `atexit`, registro de eventos append-only, escritura atómica temporal + `os.replace` + `fsync`) |
| Artefactos versionados | `artifacts/3.0.0` |
| Modelo base | LightGBMFraudModel + FraudAnomalyDetector (Isolation Forest) |
| Dataset de solicitudes | `data/raw/synthetic_transactions.csv` (hash `c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2`, 51.058 filas) |
| Partición de solicitudes | `val_select` (origen de las transacciones de medición) |
| Semilla | 42 |
| Git sha | `3654cb001a030754b8759e2d604e08243aa3d666` (registro en los artefactos de medición existentes) |
| Limitación de extrapolación | **No se extrapola a capacidad productiva sin tráfico de referencia.** Estas mediciones son de laboratorio de un nodo y no estiman capacidad de producción. |

---

## 2. Artefactos existentes: antes y después del cambio de persistencia

Ya existen dos mediciones de capacidad sobre artefactos `3.0.0`, ambas a **concurrencia 1** (no hay varios niveles de concurrencia):

### 2.1 Antes del cambio (`rm21_before.json`)

| Campo | Valor |
|---|---|
| Ruta | `fraud_detection_ml/experiments/lab_runs/rm21_after/rm21_before.json` |
| Fecha | 2026-11-16T00:10:22Z |
| RM | RM-21 |
| Estado | medicion_completada |
| Entorno | laboratorio |
| Artefactos versión | 3.0.0 |
| Artefactos directorio | `fraud_detection_ml/artifacts/3.0.0` |
| Dataset | `data/raw/synthetic_transactions.csv` (51.058 filas) |
| Partición origen | `val_select` |
| Muestra de medición | 480 solicitudes |
| Calentamiento | 20 solicitudes (excluidas) |
| Concurrencia | 1 |
| Duración | 60.2359 segundos |
| Errores | 0 |
| Timeouts | 0 |
| Solicitudes totales (declaradas) | 480 |
| Solicitudes exitosas (completadas) | 480 |
| Decisiones por segundo | 7,9687 |
| Latencia endpoint p50 | 117,2005 ms |
| Latencia endpoint p95 | 194,0602 ms |
| Latencia min / max / mean | 65,7316 / 311,5531 / 124,9283 ms |
| Código modificado | `src/inference/service.py` (save_profiles movido fuera de predict()) |
| Semilla | 42 |

### 2.2 Después del cambio (`rm21_after.json`)

| Campo | Valor |
|---|---|
| Ruta | `fraud_detection_ml/experiments/lab_runs/rm21_after/rm21_after.json` |
| Fecha | 2026-11-16T00:12:05Z |
| RM | RM-21 |
| Estado | medicion_completada |
| Entorno | laboratorio |
| Artefactos versión | 3.0.0 |
| Artefactos directorio | `fraud_detection_ml/artifacts/3.0.0` |
| Dataset | `data/raw/synthetic_transactions.csv` (51.058 filas) |
| Partición origen | `val_select` |
| Muestra de medición | 480 solicitudes |
| Calentamiento | 20 solicitudes (excluidas) |
| Concurrencia | 1 |
| Duración | 51.1179 segundos |
| Errores | 0 |
| Timeouts | 0 |
| Solicitudes totales (declaradas) | 480 |
| Solicitudes exitosas (completadas) | 480 |
| Decisiones por segundo | 9,3901 |
| Latencia endpoint p50 | 106,5128 ms |
| Latencia endpoint p95 | 131,5748 ms |
| Latencia min / max / mean | 62,7934 / 150,23 / 106,0043 ms |
| Código modificado | `src/inference/service.py` (save_profiles movido fuera de predict()) |
| Semilla | 42 |

### 2.3 Confirmación de hash de código y artefactos

| Elemento | Valor |
|---|---|
| Artefactos versión | 3.0.0 (mismo en antes y después) |
| Código modificado | `src/inference/service.py` (persistencia desacoplada) |
| Digest de artefactos antes / después | No registrado en rm21_before/after.json (ver guard en run.json de e18: `af180ebed6f2ba2435a5ec99407df55d1d02bc0f4db527f91ca40f5550a51484` inalterado) |
| Hash del código modificado | **No registrado explícitamente** en rm21_before/after.json |
| Confirma mismo hash de código y artefactos | **Parcial:** mismo artefactos versión 3.0.0 en ambos; no hay hash de commit del código modificado registrado en los archivos de medición |

---

## 3. Lo que NO se puede medir (faltantes explícitos)

### 3.1 Varios niveles de concurrencia

| Elemento | Estado |
|---|---|
| Concurrencia 2, 5, 10, etc. | `[[FALTA: no existen artefactos de medición a concurrencia > 1]]` |
| Decisiones/s a concurrencia > 1 | `[[FALTA: no existen artefactos de medición a concurrencia > 1]]` |
| p50/p95 a concurrencia > 1 | `[[FALTA: no existen artefactos de medición a concurrencia > 1]]` |
| Errores / timeouts a concurrencia > 1 | `[[FALTA: no existen artefactos de medición a concurrencia > 1]]` |

**Motivo:** el repositorio solo contiene mediciones a concurrencia 1 (`rm21_before.json`, `rm21_after.json`). No se pueden ejecutar nuevas mediciones porque `lightgbm` no está instalado y no hay servidor ML corriendo.

### 3.2 Repetición de la prueba en esta sesión

| Elemento | Estado |
|---|---|
| Nueva corrida de capacidad tras cambios actuales | `[[FALTA: no ejecutable; lightgbm no instalado, no hay servidor ML corriendo]]` |
| Solicitudes declaradas y completadas a varios niveles | `[[FALTA:同上]]` |
| Confirmación de hash de código modificado | `[[FALTA: no registrado en los artefactos de medición existentes]]` |

---

## 4. Resumen de lo medido vs. lo solicitado

| Solicitado | ¿Disponible? | Valor | Notas |
|---|---|---|---|
| Capacidad tras cambios de concurrencia y persistencia | Parcial | 7,97 → 9,39 dec/s (concurrencia 1) | Solo concurrencia 1; no varios niveles |
| Variar niveles de concurrencia | NO | — | `[[FALTA]]` |
| Solicitudes declaradas y completadas | SÍ (conc. 1) | 480 / 480 (antes y después) | 0 errores, 0 timeouts |
| Errores y timeouts | SÍ (conc. 1) | 0 / 0 (antes y después) | |
| p50 / p95 | SÍ (conc. 1) | 117,20 / 194,06 ms (antes); 106,51 / 131,57 ms (después) | |
| Decisiones/s | SÍ (conc. 1) | 7,9687 → 9,3901 | Mejora del 17,8 % en concurrencia 1 |
| Mismo hash de código y artefactos | Parcial | Artefactos 3.0.0 mismo en ambos | Hash de código modificado no registrado |
| Entorno laboratorio de un nodo | SÍ | Declarado en los artefactos | |
| No extrapolar a productivo | SÍ | Declarado como limitación | No hay tráfico de referencia |

---

## 5. Conclusión

La prueba de capacidad **ya fue ejecutada** en el repositorio para concurrencia 1, antes y después de desacoplar `save_profiles` del hilo de predicción (`rm21_before.json` y `rm21_after.json`). La mejora medida es de 7,9687 a 9,3901 decisiones/s (+17,8 %) con 0 errores y 0 timeouts en 480 solicitudes por corrida.

Sin embargo, la solicitud de **"varios niveles de concurrencia"** no puede cumplirse con los artefactos disponibles: solo existe concurrencia 1. Y no se puede ejecutar una nueva prueba en esta sesión porque `lightgbm` no está instalado y no hay servidor ML corriendo.

**Trazabilidad:** C-043 (RM-21, capacidad tras desacoplar trabajo bloqueante — parcial, solo servicio ML aislado a concurrencia 1; notas/99 indica que no existe medida del release integrado backend+ML).
