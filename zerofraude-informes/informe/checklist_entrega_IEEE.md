# Checklist de cumplimiento IEEE — ZeroFraudE Informe Final

## 1. Estado de marcadores pendientes (no ocultados)

### Contenido pendiente de verificación
Los costes operativos y la línea base de prevalencia, FPR y drift siguen en `BLOQUEADO_INPUT_EXTERNO` (C-039 y baseline de C-045). C-042 tiene la medición técnica cerrada con `s08@e18` cargado en un runtime aislado de laboratorio, pero el camino de `FraudDetectionService`/`app.py` conserva `BLOQUEADO_DEPENDENCIA_RUNTIME`. C-040 cerró su medición y mantiene `BLOQUEADO_DECISION_PRODUCTO`; C-041 separa el diagnóstico Platt cerrado de la promoción y el shift pendientes. C-043 se cierra solo para release 3.0.0 y el alcance C-082; C-038 y C-044 son resultados controlados sintéticos con coste supuesto. La instrumentación de C-045 es parcial y no constituye línea base. Cada cifra declara dataset, candidato, partición y etiqueta de coste; el inventario y los próximos insumos están en `notas/99_pendientes_remediacion.md` y `evidence/finalizacion/estado_cierre.md`. La evidencia mixta C-076…C-078 se conserva como sensibilidad, no estimación de falsos positivos.

### Etiquetas RM en fuentes LaTeX
Ninguna. Todas las etiquetas `RM-xx` y `RM-NAR-xx` fueron eliminadas del texto y de los comentarios LaTeX. La trazabilidad se conserva únicamente con IDs `C-xxx` y referencias a `notas/` y `evidence/`.

### Referencias pendientes de verificación
**Ninguna.** Todas las 9 referencias en refs.bib tienen DOI o URL abierta verificable.

### Tareas pendientes de redacción
**Ninguna.** El informe está completo y no contiene texto provisional.

---

## 2. Revisión tipográfica y ortográfica en español

### Consistencia terminológica (vs. glosario de notas/06)
| Término | Uso en el texto | Estado |
|---------|----------------|--------|
| PR-AUC | Consistente en todo el documento | ✓ |
| Precisión / Recall | Tabla I usa "Precisión" (español); texto usa "precisión" | ✓ |
| Recall | Consistente | ✓ |
| FPR | Usado como sigla inglesa (False Positive Rate) | ✓ (técnico estándar) |
| FP | Usado como sigla (false positive) en `resultados.tex:38` | ✓ (técnico estándar) |
| Brier | Usado como nombre propio | ✓ |
| OOF | Sigla de out-of-fold, definida en `arquitectura.tex:28` | ✓ |
| cold start / warm start | Usado en inglés, definido en glosario de notas/06 | ✓ |
| ISOLATION FOREST (IF) | Definido en `decisiones.tex:40` | ✓ |
| LightGBM | Usado consistentemente | ✓ |
| SHAP | Usado en `conclusiones.tex:15` | ✓ |
| GNN | Definido en `01-introduccion.tex:12` | ✓ |
| GBDT | Usado en `02-trabajos-relacionados.tex:10` | ✓ |
| RCF | Random Cut Forest, en `01-introduccion.tex:35` | ✓ |
| baseline | Usado como sustantivo en inglés (término ML estándar) | ✓ |
| serving | Usado como sustantivo en inglés (término MLOps estándar) | ✓ |
| feature(s) | Usado en inglés (término ML estándar) | ✓ |
| score | Usado como sustantivo en español | ✓ |
| IC | Intervalo de confianza, definido en `resultados.tex:41` | ✓ |
| Jackknife / bootstrap | Términos estadísticos en inglés estándar | ✓ |
| PSI | population stability index, en `arquitectura.tex:85` | ✓ |
| ECDF | Sigla, en `resultados.tex:111` | ✓ |

### Problemas tipográficos menores (no bloqueantes)
1. `resultados.tex:38-39`: "20 FP nuevos y 263 FP evitados" — usa "FP" como sigla en texto español. Es aceptable como sigla técnica, aunque podría escribirse "falsos positivos" por claridad.
2. `arquitectura.tex:45`: "25, 19 y 21 columnas" — reproduce contradicción interna documentada en notas/01 §3 (19 vs 21 no resuelta). Se añade salvedad honesta.
3. `decisiones.tex:24`: "XGBoost (citado vía AWS sin prueba)" — "vía" sin tilde, es correcto en español (preposición).

### Consistencia de siglas
| Sigla | Definida en | Usada en | Estado |
|-------|-------------|----------|--------|
| ML | 01-introduccion.tex:21 | Todo el documento | ✓ |
| IF | decisiones.tex:40 | arquitectura.tex, decisiones.tex | ✓ |
| GNN | 01-introduccion.tex:12 | 01, 02, decisiones | ✓ |
| GBDT | 02-trabajos-relacionados.tex:10 | 02, decisiones | ✓ |
| RCF | 01-introduccion.tex:35 | 01, 02 | ✓ |
| SHAP | conclusiones.tex:15 | conclusiones | ✓ |
| AUC | 01-introduccion.tex:30 | 01, 02, decisiones, resultados | ✓ |
| PR-AUC | resultados.tex:41 | Todo el documento | ✓ |
| FPR | No definido explícitamente | 01, resultados, decisiones | ⚠️ Definido como sigla estándar de ML |
| IC | resultados.tex:41 | resultados, decisiones | ✓ |
| Brier | resultados.tex:113 | resultados, decisiones, política | ✓ |

---

## 3. Compilación y verificación del PDF

### Resultado de la compilación final
```
pdflatex main.tex → bibtex main → pdflatex main.tex ×2
```

### Métricas del PDF (main.pdf, compilado desde `zerofraude-informes/informe/`)
| Propiedad | Valor | Requisito IEEE | Estado |
|-----------|-------|----------------|--------|
| Páginas | 6 | Máximo 6 incl. referencias | ✓ |
| Tamaño de página | 612 × 792 pts (US Letter) | US Letter | ✓ |
| Rotación | 0 | 0 | ✓ |
| Tamaño archivo | 234.474 bytes (`pdfinfo`, compilación de esta consolidación) | — | — |
| Productor | MiKTeX pdfTeX-1.40.29 | — | — |
| Fuentes incrustadas | Todas (14 fuentes, emb=yes) | Todas incrustadas | ✓ |
| Metadatos Título | No establecido | Recomendado | ⚠️ Pendiente manual |
| Metadatos Autor | No establecido | Recomendado | ⚠️ Pendiente manual |

### Notas sobre metadatos del PDF
IEEEtran no establece metadatos de Título/Autor en el PDF por defecto. Para agregarlos se requeriría `\usepackage[pdftex]{hyperref}` con configuración de `\hypersetup{pdftitle=..., pdfauthor=...}`. Esto no altera la geometría de IEEEtran, pero no se ha agregado para evitar riesgos de compilación. **Debe revisarse manualmente** si el sistema de envío de la conferencia requiere metadatos en el PDF.

### Advertencias de compilación
- **Overfull hbox (26.95 pt)**: URL larga de AWS en la referencia `aws2022sagemaker` (presente antes del cierre; cosmético, no afecta páginas ni legibilidad).
- **Underfull hbox/vbox**: Dos underfull menores de bajo badness (cosméticos, no afectan calidad visual).
- **Citas sin resolver**: Ninguna (`??` no aparece en el PDF).
- **Referencias no usadas**: Ninguna (todas las 9 entradas de refs.bib están citadas).

---

## 4. Checklist de cumplimiento IEEEtran (clase conference)

### Formato de clase
| Requisito | Estado | Evidencia |
|-----------|--------|-----------|
| `\documentclass[conference]{IEEEtran}` | ✓ | main.tex:4 |
| Sin paquetes que alteren geometría (geometry, savetrees) | ✓ | Solo graphicx, cite, tikz, inputenc, fontenc, babel |
| Sin cambios de fuente, tamaño, márgenes, interlineado | ✓ | Clase IEEEtran sin modificaciones |
| Máximo 6 páginas incluidas referencias | ✓ | 6 páginas (pdfinfo) |
| Doble resumen (español + inglés) | ✓ | main.tex:43-96 (Resumen + Abstract) |
| Palabras clave / Index Terms | ✓ | main.tex:99-107 |

### Figuras y tablas
| Requisito | Estado | Evidencia |
|-----------|--------|-----------|
| Figuras en `\columnwidth` o `figure*`/`\textwidth` | ✓ | Fig. 1 en `figure*` (ancho completo), Fig. 2 en columna |
| Texto impreso ≥ 7 pt | ✓ | TikZ usa `\scriptsize` (7 pt) y `\footnotesize` |
| Legibles en escala de grises | ✓ | Rellenos gray!4/gray!10/gray!40 |
| Captions IEEE "Fig. N." al pie | ✓ | `\figurename` restaurado a "Fig." tras babel-es |
| Tablas con título arriba | ✓ | Tabla I con `\caption` arriba del `tabular` |
| Sin imágenes rasterizadas | ✓ | TikZ vectorial, `tabular` |
| Cifras con ID de trazabilidad en comentario | ✓ | Cada figura/tabla tiene `% [C-xxx] [nota/ID]` |

### Referencias
| Requisito | Estado | Evidencia |
|-----------|--------|-----------|
| Solo referencias verificadas (DOI o URL abierta) | ✓ | 9 entradas, todas verificadas |
| `refs.bib` con estilo IEEEtran | ✓ | `\bibliographystyle{IEEEtran}` |
| Sin referencias no citadas | ✓ | 9 entradas, todas citadas |
| Sin citas sin entrada bibliográfica | ✓ | 9 claves `\cite`, todas en refs.bib |
| Referencias verificadas una por una | ✓ | Ninguna referencia sin verificar |

### Trazabilidad de cifras
| Requisito | Estado | Evidencia |
|-----------|--------|-----------|
| Toda cifra con ID `% [C-xxx]` | ✓ | Todas las afirmaciones tienen comentario de trazabilidad |
| ID de nota de origen citado | ✓ | Formato `% [C-xxx] [nota/ID]` |
| Cifras pendientes descritas sin marcadores | ✓ | Prosa acotada y trazada; `BLOQUEADO_INPUT_EXTERNO` (C-039, baseline C-045), `BLOQUEADO_DECISION_PRODUCTO` (C-040) y `BLOQUEADO_DEPENDENCIA_RUNTIME` (C-042, camino productivo) en notas/99 y estado común; C-042 medido solo en runtime aislado |
| Sin superlativos sin respaldo | ✓ | "única ventaja defendible" → "una ventaja defendible" |
| Sin afirmaciones de "mejora" sin intervalo | ✓ | Todas las mejoras tienen IC o se marcan como indistinguibles |

---

## 5. Revisión manual requerida por el usuario

### Comparación con plantilla oficial de IEEE
El usuario debe verificar manualmente lo siguiente descargando la plantilla oficial desde https://www.ieee.org/conferences/publishing/templates.html:

1. **Metadatos del PDF**: Título y autor no están incrustados. Verificar si el sistema de envío lo requiere.
2. **Overfull hbox en URL de NeurIPS**: La URL de `ke2017lightgbm` excede el ancho de columna. Considerar acortar con `\url{}` o permitir que IEEE lo maneje en producción.
3. **Figuras en escala de grises**: Verificar visualmente que los rellenos gray!4/10/40 son distinguibles en blanco y negro.
4. **Texto ≥ 7 pt impreso**: Verificar en el PDF impreso que `\scriptsize` (7 pt) es legible.
5. **Captions "Fig. 1." y "TABLE I"**: Verificar que aparecen correctamente en el PDF renderizado (no solo en el código LaTeX).
6. **Límite de 6 páginas**: Reconfirmar con `pdfinfo` en el entorno final de envío.

### Archivos de entrega
| Archivo | Ruta | Descripción |
|---------|------|-------------|
| PDF verificado de esta consolidación | `zerofraude-informes/informe/main.pdf` | Compilado el 29-11-2026 desde `main.tex`, 6 páginas, US Letter, 234.474 bytes (`pdfinfo`) |
| Copia de entrega previa | `zerofraude-informes/informe/ZeroFraudE_informe.pdf` | 6 páginas, US Letter, 236.547 bytes; generada el 19-11-2026, no refleja esta consolidación: actualizarla manualmente antes del envío |
| Fuentes ZIP | `zerofraude-informes/informe/ZeroFraudE_informe_sources.zip` | main.tex, secciones/, figuras/, refs.bib |
| Checklist | Este documento | Cumplimiento IEEE y items pendientes |

### Archivos excluidos del ZIP (por regla del AGENTS.md)
- `esquema.md`: No se trackea, no se incluye en la entrega.
- Artefactos de compilación (.aux, .log, .bbl, .blg, .out, .toc, .pdf de trabajo): No incluidos.

---

## 6. Resumen ejecutivo de la entrega

- **Páginas**: 6 (límite exacto, sin exceder)
- **Formato**: IEEEtran conference, sin modificaciones de geometría
- **Idioma**: Español (Resumen) + Inglés (Abstract)
- **Referencias**: 9 entradas verificadas con DOI/URL, todas citadas
- **Figuras**: 2 (Fig. 1 arquitectura TikZ `figure*`, Fig. 2 línea de tiempo TikZ columna)
- **Tablas**: 1 (Tabla I puntos de operación, título arriba)
- **Ejecución integrada**: verificada sobre una única huella construida desde el repositorio real, sin copias ni mocks, con 15 migraciones y validación de esquema activa; una transacción sintética se correlacionó desde la recepción hasta la alerta abierta y su detalle en la interfaz (IDs C-079, C-080, C-081), con manifiesto de digests y hashes en `evidence/release_unico/traza_00_manifiesto.json`.
- **Rendimiento**: la misma huella se midió sin cambios de código, con base limpia y 20 solicitudes de calentamiento excluidas por nivel, 240 solicitudes por concurrencia y cuantil por interpolación lineal; p50/p95 de 67,8/88,9 ms a 1 (14,20 dec/s), 238,5/322,1 ms a 5 (20,11 dec/s) y 463,6/686,1 ms a 10 (20,75 dec/s), sin errores (ID C-082).
- **Referencias**: Auditadas el 20-11-2026 por DOI/Crossref y URL abierta; registro en `evidence/release_unico/verificacion_referencias.md` (ID C-083).
- **Carga mixta (evidencia anterior)**: 12 filas fraudulentas y 12 no fraudulentas; con timestamp nocturno de corrida las 24 recibieron la banda CRITICAL (confusor `is_night`), y con timestamp diurno las no fraudulentas puntuaron LOW sin alertas y las fraudulentas generaron cinco alertas. No se interpreta como estimación de falsos positivos (IDs C-076, C-077, C-078); el resumen y el abstract usan la corrida de cierre, no esta serie.
- **Contenido pendiente**: costes operativos y baseline de observabilidad requieren insumos externos (C-039, C-045); la política de C-040 espera decisión A/B; la promoción y el shift de C-041 siguen separados y pendientes; el camino productivo de C-042 conserva `BLOQUEADO_DEPENDENCIA_RUNTIME`. C-038, C-040, C-041, C-042, C-043 y C-044 tienen solo el alcance de laboratorio/runtime aislado/release explicitado en el registro común.
- **Metadatos PDF**: Título/Autor no incrustados (limitación IEEEtran, revisar manualmente)
- **Estado del repositorio**: rama `master`; el commit de cierre queda registrado en el historial de Git
