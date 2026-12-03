# Prophet vs GRU (v0.14.0)

Compara la GRU final con Prophet **pronosticando**, en los mismos días de la validación. La fuente está en `notas/prophet_vs_gru/` (fuera del repo); esta carpeta es su copia.

- **GRU final (modelo A):** aprende hasta el 31-12-2024 y queda fija. En cada origen lee los 112 días anteriores. Sus predicciones salen de `tablero/salidas/predicciones_capa1.parquet` (etiqueta A).
- **Prophet:** el mismo del anexo F de la presentación final (`Modelado_Diario.ipynb`, celda 33):
  - multiplicativo, con estacionalidad anual de orden 10 y semanal;
  - un efecto por feriado;
  - la señal de régimen (`log_nivel28`, `log_resp28`) como regresor;
  - `changepoint_range` 0,95.
- **Lo que cambia en Prophet para que sea un pronóstico honesto:**
  - se ajusta **uno por centro**;
  - se **reentrena en cada origen** con los días desde 2017 hasta el origen: 551 orígenes × 26 centros, unos 14.300 ajustes;
  - en los 14 días futuros, la señal de régimen vale **lo último conocido** en el origen.
- **Mismos pares:** origen × centro × día +1…+14 donde hay dato real y los 3 métodos tienen pronóstico (197.869 pares, validación 01-01-2025 → 05-07-2026). **El test reservado no se usa.**

## Resultado (WAPE %)

| Tramo | GRU final | Prophet | Mismo día de la semana |
|---|---|---|---|
| Todos los días | **10,84** | 13,94 | 14,93 |
| Días peak (> P90) | **8,91** | 14,70 | 12,43 |
| Horizonte +1 a +7 | **10,49** | 13,62 | 14,38 |
| Horizonte +8 a +14 | **11,19** | 14,25 | 15,48 |
| Gran Concepción sumado | **5,05** | 6,90 | 7,28 |

- La GRU tiene menos error que Prophet en los **26 de 26 centros**.
- Detalle por tipo de centro, sesgo y error por mes: `salidas/resultados.md` y `salidas/comparacion.csv`.
- La interpretación queda pendiente del grupo.

## Cómo se corre

Desde esta carpeta, con `PYTHONIOENCODING=utf-8`:

```
python preparar.py                 # entradas/ (necesita tablero/salidas/predicciones_capa1.parquet)
modal run modal_prophet.py --prueba
modal run modal_prophet.py         # ~2-3 min en Modal (CPU), centavos de dólar
python evaluar.py
```

- `tablero/salidas/predicciones_capa1.parquet` no se versiona porque es grande. Se regenera con `python capa1_pronostico.py` en `tablero/`.
- `entradas/` no se versiona: la arma `preparar.py`.
