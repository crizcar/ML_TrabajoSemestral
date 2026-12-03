# Presentación final (03-12-2026)

HTML de una sola pieza (escenario 1600×900, estilo revista, paleta «Lila» del dashboard). Se presenta en vivo y se exporta a PDF.

| Archivo | Para qué |
|---|---|
| `fuente.html` | Fuente editable: CSS, láminas y JS de los gráficos (clases propias con prefijo `ug-`). **Se edita este.** |
| `exportar_datos.py` | Lee los datos (parquet diario, salidas del tablero, dashboard) y escribe `datos.js`. Toda cifra de los gráficos sale de aquí. |
| `construir.py` | `fuente.html` + `datos.js` → `presentacion.html` → `presentacion_final.html` (fuentes e imágenes incrustadas, sin internet). |
| `empaquetar.py` | Lo usa `construir.py` para incrustar fuentes, capturas y figuras en base64. |
| `capturas/`, `figuras/` | Capturas del dashboard (lámina 13) y la Figura D7 de Prophet (anexo F). |
| `guion_demo.md` | Guion de la demo en vivo (~2 min, corte de validación 03-03-2025). |
| `Presentacion_Final_BIML_2026-1.pdf` | PDF exportado (21 páginas: 15 láminas + 6 anexos). |

## Regenerar

Desde la raíz del repo (`exportar_datos.py` lee también `../notas/tablero_jefatura/` y, para la lámina 9, `../notas/interpretacion_gru/salidas/`):

```
python presentacion_final/exportar_datos.py
python presentacion_final/construir.py
```

## Presentar y exportar

- Abrir `presentacion_final.html`. **→ / Espacio** avanza (o el siguiente paso), **←** retrocede, **O** índice, **F** pantalla completa, **S** temporizador.
- Lámina 8: la línea del comparador se arrastra con el mouse.
- Lámina 9 («Qué mira la GRU»): → revela 3 pasos (datos que usa, memoria de 112 días, compuerta z).
- PDF: Chrome o Edge, Ctrl+P, sin márgenes, con gráficos de fondo; o
  `msedge --headless=new --no-pdf-header-footer --print-to-pdf=salida.pdf file:///…/presentacion_final.html`.
