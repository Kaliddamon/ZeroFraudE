# Checklist de cumplimiento IEEE — ZeroFraudE Informe Final

## 1. Estado de marcadores pendientes (no ocultados)

### [[FALTA]] restantes (intentionales, documentados en notas/22 C-038 a C-045)
Estos marcadores están deliberadamente en el texto porque las mediciones correspondientes aún no existen. Se mantienen según las reglas del AGENTS.md.

| Archivo | Línea | Texto | ID de afirmación | Significado |
|---------|-------|-------|------------------|-------------|
| secciones/arquitectura.tex | 82 | `[[FALTA: re-medir RM-03]]` | C-039 | Ranking de candidatos con costes derivados de medición |
| secciones/arquitectura.tex | 99 | `[[FALTA: re-medir RM-18/RM-20]]` | C-042 | Latencia p50/p95 de la cascada completa tras remediación |
| secciones/arquitectura.tex | 100 | `[[FALTA: re-medir RM-21]]` | C-043 | Capacidad (decisiones/s) tras desacoplar trabajo bloqueante |
| secciones/arquitectura.tex | 102 | `[[FALTA: re-medir RM-14]]` | C-044 | Efecto de `is_cold_start` como entrada del base sobre PR-AUC y coste |
| secciones/arquitectura.tex | 107 | `[[FALTA: re-medir RM-05]]` | C-041 | Brier/ECE del `s08` final tras Platt sobre `e18'` |
| secciones/decisiones.tex | 75 | `[[FALTA: re-medir RM-01]]` | C-038 | Paridad de semántica de velocity batch/serving |
| secciones/politica.tex | 46 | `[[FALTA: re-medir RM-04]]` | C-040 | Punto de operación y coste finales bajo regla única de decisión |

### Comentarios de sección con referencia a [[FALTA]] (no son errores, son notas de sección)
- `secciones/arquitectura.tex:6`: comentario "las pendientes llevan [[FALTA: re-medir RM-xx]]"
- `secciones/politica.tex:5`: comentario "lo pendiente con [[FALTA: re-medir RM-xx]]"
- `secciones/05-resultados.tex:1`: comentario de archivo no usado (sección antigua no incluida en main.tex)
- `secciones/03-metodologia.tex:1`: comentario de archivo no usado (sección antigua no incluida en main.tex)

### [[NO VERIFICADA]]
**Ninguno.** Todas las 9 referencias en refs.bib tienen DOI o URL abierta verificable.

### TODO
**Ninguno.** Los matches encontrados en la búsqueda son falsos positivos (palabra "todo" en español común en comentarios).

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

### Métricas del PDF (ZeroFraudE_informe.pdf)
| Propiedad | Valor | Requisito IEEE | Estado |
|-----------|-------|----------------|--------|
| Páginas | 6 | Máximo 6 incl. referencias | ✓ |
| Tamaño de página | 612 × 792 pts (US Letter) | US Letter | ✓ |
| Rotación | 0 | 0 | ✓ |
| Tamaño archivo | 209,081 bytes | — | — |
| Productor | MiKTeX pdfTeX-1.40.29 | — | — |
| Fuentes incrustadas | Todas (14 fuentes, emb=yes) | Todas incrustadas | ✓ |
| Metadatos Título | No establecido | Recomendado | ⚠️ Pendiente manual |
| Metadatos Autor | No establecido | Recomendado | ⚠️ Pendiente manual |

### Notas sobre metadatos del PDF
IEEEtran no establece metadatos de Título/Autor en el PDF por defecto. Para agregarlos se requeriría `\usepackage[pdftex]{hyperref}` con configuración de `\hypersetup{pdftitle=..., pdfauthor=...}`. Esto no altera la geometría de IEEEtran, pero no se ha agregado para evitar riesgos de compilación. **Debe revisarse manualmente** si el sistema de envío de la conferencia requiere metadatos en el PDF.

### Advertencias de compilación
- **Overfull hbox (77.31 pt)**: URL larga de NeurIPS en la referencia `ke2017lightgbm` (cosmético, no afecta páginas ni legibilidad).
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
| `[[NO VERIFICADA]]` solo si aplica | ✓ | Ninguna referencia sin verificar |

### Trazabilidad de cifras
| Requisito | Estado | Evidencia |
|-----------|--------|-----------|
| Toda cifra con ID `% [C-xxx]` | ✓ | Todas las afirmaciones tienen comentario de trazabilidad |
| ID de nota de origen citado | ✓ | Formato `% [C-xxx] [nota/ID]` |
| `[[FALTA: ...]]` para cifras pendientes | ✓ | 7 marcadores en texto (listados arriba) |
| Sin superlativos sin respaldo | ✓ | "única ventaja defendible" → "una ventaja defendible" |
| Sin afirmaciones de "mejora" sin intervalo | ✓ | Todas las mejoras tienen IC o se marcan como indistinguibles |

---

## 5. Revisión manual requerida por el usuario

### Comparación con plantilla oficial de IEEE
El usuario debe verificar manualmente lo siguiente descargando la plantilla oficial desde https://www.ieee.org/conferences/publishing/templates.html:

1. **Metadatos del PDF**: Título y autor no están incrustados. Verificar si el sistema de envío lo requiere.
2. **Overfull hbox en URL de NeurIPS**: La URL de `ke2022sagemaker` (o `ke2017lightgbm`) excede el ancho de columna. Considerar acortar con `\url{}` o permitir que IEEE lo maneje en producción.
3. **Figuras en escala de grises**: Verificar visualmente que los rellenos gray!4/10/40 son distinguibles en blanco y negro.
4. **Texto ≥ 7 pt impreso**: Verificar en el PDF impreso que `\scriptsize` (7 pt) es legible.
5. **Captions "Fig. 1." y "TABLE I"**: Verificar que aparecen correctamente en el PDF renderizado (no solo en el código LaTeX).
6. **Límite de 6 páginas**: Reconfirmar con `pdfinfo` en el entorno final de envío.

### Archivos de entrega
| Archivo | Ruta | Descripción |
|---------|------|-------------|
| PDF del informe | `zerofraude-informes/informe/ZeroFraudE_informe.pdf` | Versión compilada, 6 páginas, US Letter |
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
- **Marcadores [[FALTA]]**: 7 (pendientes de re-medición, documentados en notas/22)
- **Metadatos PDF**: Título/Autor no incrustados (limitación IEEEtran, revisar manualmente)
- **Commit**: `0f4ba5c` (rama master)
