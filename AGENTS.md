# Reglas permanentes — Informe final ZeroFraudE (IEEE conference)

Aplican a todo el trabajo sobre `zerofraude-informes/informe/` y `zerofraude-informes/notas/`.
Las fuentes en `zerofraude-informes/fuentes/` son de **solo lectura**: no se modifica ni se reescribe ningún archivo existente allí.

## Idioma
- Todo el informe en **español**.
- Doble resumen: **Resumen en español** y **Abstract en inglés** (ambos en `main.tex`).

## Formato
- Clase: `\documentclass[conference]{IEEEtran}`. **No tocar** la fuente, el tamaño, los márgenes, el interlineado ni el espaciado definidos por la clase IEEEtran; ni agregar paquetes que alteren la geometría (p. ej. `geometry`, `savetrees`).
- Límite estricto: **máximo 6 páginas** incluidas las referencias. Si se supera, recortar contenido, nunca el formato.

## Evidencia y trazabilidad
- Toda cifra o afirmación debe provenir de `fuentes/` o de `notas/`, con su **ID de trazabilidad** en comentario LaTeX (p. ej. `% [ML-007]`) o nota al pie del borrador.
- Si la evidencia no existe, escribir `[[FALTA: descripción]]` en el texto y continuar.
- **Nunca inventar** datos, resultados ni referencias.

## Vocabulario
- Sin superlativos ("mejor", "domina", "supera") salvo respaldo estadístico explícito en las notas.
- Preferir: "candidato", "consistente con", "no distinguible".

## Referencias
- Solo referencias **verificadas**: con DOI o URL abierta comprobable (`refs.bib`).
- Las referencias no verificadas se marcan `[[NO VERIFICADA]]` hasta comprobarse o eliminarse.

## Tono
- El informe comunica **logros, decisiones y rigor**.
- Las limitaciones van en un **párrafo breve** de "alcance y trabajo futuro" (`secciones/06-alcance-y-trabajo-futuro.tex`), no dispersas por todo el texto.

## Cierre de cada tarea
Al terminar cada tarea de redacción o ajuste:
1. Compilar: `pdflatex main.tex` → `bibtex main` → `pdflatex main.tex` ×2 (desde `zerofraude-informes/informe/`).
2. Reportar el **número de páginas** (`pdfinfo main.pdf`) y confirmar que no supera 6.
3. Hacer **commit** con mensaje descriptivo.
