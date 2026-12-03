# Prophet vs GRU: validación 01-01-2025 → 05-07-2026

Generado por `evaluar.py`. Solo hechos; la interpretación es del grupo.

## Cómo se comparó

- **GRU final (modelo A):** aprende hasta el 31-12-2024 y queda fija; en cada origen lee los 112 días anteriores (predicciones del tablero, `predicciones_capa1.parquet`, etiqueta A).
- **Prophet:** el del anexo F (multiplicativo, estacionalidad anual de orden 10 y semanal, un efecto por feriado, la señal de régimen como regresor, `changepoint_range` 0,95), **uno por centro y reentrenado en cada origen** con todos los días desde 2017 hasta el origen. En los 14 días futuros, la señal de régimen vale lo último conocido.
- **Mismos pares:** origen × centro × día +1…+14 donde hay dato real y los 3 métodos tienen pronóstico (197,869 pares). El test reservado no se usa.
- **WAPE** = Σ|pronóstico − real| / Σ real. **Sesgo** = Σ(pronóstico − real) / Σ real.

## WAPE (%)

| tramo | GRU final (A) | Prophet (reentrenado cada día) | Mismo día de la semana |
|---|---|---|---|
| Todos los días | 10,84 | 13,94 | 14,93 |
| Días peak (> P90) | 8,91 | 14,70 | 12,43 |
| Horizonte +1 a +7 | 10,49 | 13,62 | 14,38 |
| Horizonte +8 a +14 | 11,19 | 14,25 | 15,48 |
| Tipo: Hospital | 8,65 | 10,09 | 12,32 |
| Tipo: SAR | 10,75 | 14,89 | 14,60 |
| Tipo: SAPU | 12,84 | 15,96 | 17,61 |
| Gran Concepción sumado | 5,05 | 6,90 | 7,28 |

- La GRU tiene menos error que Prophet en **26 de 26 centros**.
- Prophet dio pronósticos negativos en 0 pares (no se recortaron).

## Sesgo (%)

| tramo | GRU final (A) | Prophet (reentrenado cada día) | Mismo día de la semana |
|---|---|---|---|
| Todos los días | 2,00 | 0,50 | -0,01 |
| Días peak (> P90) | -6,31 | -13,49 | -8,78 |
| Horizonte +1 a +7 | 1,59 | 0,49 | 0,04 |
| Horizonte +8 a +14 | 2,41 | 0,52 | -0,05 |
| Tipo: Hospital | -0,16 | -0,02 | 0,06 |
| Tipo: SAR | 2,27 | 0,37 | 0,01 |
| Tipo: SAPU | 3,47 | 1,14 | -0,09 |
| Gran Concepción sumado | 2,00 | 0,50 | -0,01 |

## WAPE por mes (%)

| fecha | GRU | Prophet |
|---|---|---|
| 2025-01 | 10,70 | 15,60 |
| 2025-02 | 10,50 | 14,50 |
| 2025-03 | 11,50 | 14,70 |
| 2025-04 | 9,40 | 13,40 |
| 2025-05 | 10,40 | 12,60 |
| 2025-06 | 10,60 | 16,70 |
| 2025-07 | 11,80 | 17,50 |
| 2025-08 | 10,70 | 13,60 |
| 2025-09 | 10,70 | 12,70 |
| 2025-10 | 10,30 | 13,20 |
| 2025-11 | 9,60 | 13,50 |
| 2025-12 | 11,30 | 13,20 |
| 2026-01 | 12,10 | 14,80 |
| 2026-02 | 10,30 | 13,70 |
| 2026-03 | 10,50 | 12,50 |
| 2026-04 | 13,00 | 11,70 |
| 2026-05 | 11,80 | 13,80 |
| 2026-06 | 10,60 | 13,50 |
| 2026-07 | 9,70 | 21,10 |

**Interpretación (grupo):** _pendiente_
