# Logs — RM-30

**Estado:** sin datos. No se ejecutó ningún comando de carga, no se construyó imagen de prueba y no se inició servidor productivo.

Cuando la prueba se ejecute, este directorio debe contener, como mínimo:

- manifiesto de build/commit/digest de imagen y hashes previos a la corrida;
- salida de `/ready` y `/actuator/health` antes del calentamiento;
- log del generador de carga con inicio/fin UTC, tasa, concurrencia, semilla y errores;
- log del servidor con desglose por componente y correlación por `transactionId` seudónimo;
- evento de detención normal o anticipada, con causa y hora UTC;
- registro de reintentos por infraestructura, con la causa corregida documentada.

No hay archivos en este directorio porque no hay corrida.
