# Presentación de avance (Trabajo I, 15-10-2026)

HTML de una sola pieza (1600×900) que se presenta en vivo y se exporta a PDF.

| Archivo | Para qué |
|---|---|
| `fuente.html` | Fuente editable (CSS, láminas y JS de los gráficos). **Se edita este.** |
| `exportar_datos.py` | `urgencias_gc_semanal.parquet` → `datos.js` (serie semanal real, MAE del baseline y mezcla por rango de edad de cada establecimiento). |
| `construir.py` | `fuente.html` + `datos.js` → `presentacion.html` → `presentacion_final.html` (tipografías incrustadas, sin internet). |
| `Avance_Trabajo1_BIML_2026-1_BORRADOR.pdf` | PDF de prueba de la versión actual. |

## Regenerar

Desde la raíz del repo:

```
python presentacion/exportar_datos.py
python presentacion/construir.py
```

## Presentar y exportar

- Abrir `presentacion_final.html`. **→ / Espacio** avanza, **←** retrocede, **O** índice, **F** pantalla completa.
- PDF: abrir en Chrome o Edge, Ctrl+P, destino «Guardar como PDF», márgenes ninguno, activar «Gráficos de fondo». Sale una lámina por página (portada + 9 + cierre + 3 anexos).
- La versión actual ya no tiene marcas «por revisar» ni marcadores por completar.