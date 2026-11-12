# notas/ — Notas de trabajo y trazabilidad

Carpeta para las notas que respalden cada cifra o afirmación del informe
(`informe/secciones/*.tex`). Convención propuesta:

- Un archivo por tema o auditoría de origen, p. ej. `notas/2026-11-12-resultados-v311.md`.
- Cada dato relevante recibe un **ID de trazabilidad** único, p. ej. `ML-001`,
  `BE-001`, `FE-001`, en una tabla al final del archivo de notas.
- En el `.tex` se cita el ID como comentario: `% [ML-001]`.
- Origen de los IDs: documentos de `fuentes/` (solo lectura) y archivos de notas creados aquí.

Las fuentes de origen están en `fuentes/` y son de solo lectura.
