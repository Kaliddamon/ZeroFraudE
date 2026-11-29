# RM-18/RM-20 — Preflight de latencia de `s08@e18`

**Estado:** bloqueado antes de medir por ausencia del meta-modelo persistido e integrado. No se envió tráfico ni se obtuvo latencia. [C-042]

## Verificación realizada

Se revisó `FraudDetectionService` y el paquete `fraud_detection_ml/artifacts/3.0.0/`. El cargador actual abre el modelo base, Isolation Forest, encoder, imputer y scaler disponibles y crea `RiskFusionEngine.from_config`; la fusión es la política de pesos estáticos definida en configuración. No hay ruta que cargue el meta-modelo logístico OOF de `s08` ni el calibrador Platt RM-05. El manifiesto de features 3.0.0 contiene 25 columnas; el candidato `s08@e18` usa su propio contrato de 19 columnas.

El directorio de corrida `s08_meta_logistic_oof__63aa74ef74ed` contiene manifiesto y predicciones de validación, pero no un archivo persistido `meta_model.joblib`, `fusion_model.joblib` o `s08_meta_model.joblib`. El calibrador RM-05 existe como artefacto de laboratorio, pero el servicio no lo carga. No se cambió el servicio, la imagen ni el modelo para fabricar una ruta de benchmark.

Los hashes de código, artefactos y mediciones examinados están en `preflight_bloqueo.json`. Servicio: SHA-256 `a7cd7f60318ae1c009b0a80e8ed98d9a83a1502986c57fb0cae466fbf2411305`; `fusion.py`: `2479f841f80f14b91061a0721e2bb0138afb3cc34cdce6371853020c59db3089`; artefacto de modelo base 3.0.0: `89a5caa9b4c4ae069d41fc521671d0442a208e7b2b01ff0a61118c8f7bb9fb6c`; manifest de features 3.0.0 (25): `0c7fadab68ba69082ee653dd6a60754c3311070f2797bb5d6cc6aeeceb2a8c6d`.

## Dependencia exacta para destrabar

1. Persistir y versionar el meta-modelo logístico entrenado para `s08_meta_logistic_oof__63aa74ef74ed`, con su orden de entradas `logit(fraud_probability)`, `anomaly_score`, `behavioral_deviation`, `is_cold_start`, formato y hash.
2. Integrarlo en `FraudDetectionService` y publicar un manifiesto único que ate el modelo base e18 (19 features), meta-modelo, transformaciones, calibrador Platt si se aprueba, configuración de bandas y código.
3. Confirmar que el runtime carga todos esos hashes antes de generar solicitudes de latencia.

No repetir la medición histórica de `e18` sobre `3.0.0`; no satisface el alcance de C-042.

## Método preparado para reanudar después de integración

Una vez publicados los artefactos y manifiesto: fijar una sola imagen/digest y árbol de código durante toda la corrida; probar datos permitidos sin etiquetas del test; separar 20 solicitudes de calentamiento por nivel y luego medir 240 solicitudes a concurrencia 1, 5 y 10; registrar cada solicitud cruda, p50, p95, máximo, throughput, errores, timeouts y desglose de preparación de variables, base, Isolation Forest, meta-modelo, regla de riesgo, serialización y HTTP. Publicar al menos una repetición completa. Si falla infraestructura, conservar logs y permitir un solo reintento después de documentar y corregir la causa. No definir SLO sin decisión aprobada.

## Resultado de este preflight

`preflight_bloqueo.json` es el resultado reproducible de verificación. `requests_sent=0`, `latency_results=null`; no existe archivo de datos crudos de rendimiento ni logs de carga porque la dependencia impidió iniciar el benchmark. El bloqueo no es LightGBM: el venv de laboratorio sí tiene LightGBM 4.7.0. [C-042]
