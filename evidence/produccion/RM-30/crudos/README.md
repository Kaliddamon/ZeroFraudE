# Crudos — RM-30

**Estado:** sin datos. No se envió ninguna solicitud; no se inició generador de carga ni servidor.

Este directorio existe para conservar, cuando la prueba se ejecute, los registros crudos anonimizados o los agregados suficientes para reproducir p50, p95, p99, máximo, throughput, errores, timeouts, saturación, profundidad de cola y edad de cola, separados por cliente y por componente del servidor.

Reglas para el momento de la ejecución:

- Sin datos personales innecesarios; `transactionId` seudónimo o agregado.
- Sin etiquetas; solo fixtures de `val_select` sin etiquetas; test sellado sin abrir.
- Las solicitudes de calentamiento se conservan con etiqueta `warmup`, separadas de la medición.
- Las solicitudes fallidas no se excluyen: se conservan con su error y su latencia censurada cuando corresponda.
- Un cambio de imagen, código, artefacto o configuración obliga a nueva versión/hash y a repetir el protocolo completo.

No hay archivos en este directorio porque no hay corrida.
