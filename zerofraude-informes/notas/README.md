# notas/ — Notas de trabajo y trazabilidad

Carpeta para las notas que respalden cada cifra o afirmación del informe
(`informe/secciones/*.tex`). Convención propuesta:

- Un archivo por tema o auditoría de origen, p. ej. `notas/2026-11-12-resultados-v311.md`.
- Cada dato relevante recibe un **ID de trazabilidad** único, p. ej. `ML-001`,
  `BE-001`, `FE-001`, en una tabla al final del archivo de notas.
- En el `.tex` se cita el ID como comentario: `% [ML-001]`.
- Origen de los IDs: documentos de `fuentes/` (solo lectura) y archivos de notas creados aquí.

Las fuentes de origen están en `fuentes/` y son de solo lectura.

## Notas actuales

- `01.md`–`07.md`: fichas de auditorías #1–#6 (verificación, estadística,
  variables, arquitectura, coste, viabilidad productiva).
- `08.md`: roadmap de remediación RM-01…RM-25 (fuente de las tarjetas).
- `09.md`: anteproyecto y revisión bibliográfica (motivación y stack).
- `20_genealogia.md`: genealogía de decisiones del proyecto, del baseline `e01`
  a la arquitectura final, con las respuestas del autor `[AUTOR-01]`–`[AUTOR-08]`
  y las decisiones editoriales `[AUTOR-DEC-A]`/`[AUTOR-DEC-B]`.
- `21_matriz_remediacion.md`: las 25 tarjetas RM reescritas como narración de la
  arquitectura final (`s08@e18`), con clases A/B/C y `[[FALTA: re-medir RM-xx]]`.
- `22_registro_afirmaciones.md`: registro de afirmaciones `C-001`–`C-073` por
  estado (respaldadas, diseño adoptado, pendientes de re-medición, no usar).
- `31_estado_operativo_piloto.md`: consolidación por etapas y resultado
  `PILOTO NO EJECUTADO / OPERACIÓN GENERAL AÚN NO DEMOSTRADA` (`EO-01`–`EO-06`).
