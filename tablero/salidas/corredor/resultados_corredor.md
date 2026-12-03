# Alerta por corredor endémico (Candidato 1): resultados

Generado por `capa2_corredor.py`. Datos 01-01-2019 a 05-07-2026; nada del test reservado (desde 06-07-2026). Encargo: `investigacion_alerta/encargo_corredor.md`. Este archivo solo trae hechos.

## 1. Cómo se calculó

- **Series:** total de atenciones (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4), por centro y día.
- **Semana y año:** semana ISO (la 53 cuenta como 52) y año ISO del día. El corredor del año k usa solo años ISO < k (hay `assert`).
- **Referencia de (centro, semana w, año k):** conteos diarios de las semanas w−1, w, w+1 (cíclicas dentro de cada año de referencia) de los 5 años más recientes anteriores a k que aportan al menos 7 días normales en esa ventana. Días normales: `senal_regimen()` del Gran Concepción, igual que `gru.cargar_todo()`. Mínimo 2 años y 30 valores; si no, NaN.
- **Percentiles:** q25, q50, q75, q90, q95 (interpolación lineal de pandas/numpy).
- **Marca diaria:** rojo si y ≥ q_rojo; amarillo si q75 ≤ y < q_rojo; verde si no; `bajo` (aparte) si y < q25.
- **Red:** peso = media del total del centro en d−28 … d−1 (mínimo 20 días); cuota_roja = Σ peso·rojo / Σ peso, solo centros con corredor y peso válidos; A_red = cuota_roja ≥ U durante D días seguidos. Nivel de red: rojo = A_red; amarillo = al menos un centro rojo o cuota_roja ≥ U sin persistencia; verde si no.
- **Tablas por año:** año calendario de la fecha (el corredor de cada día usa su año ISO).
- **Episodio:** racha de días seguidos con A_red = 1; se cuenta en el tramo donde empieza.
- **Peak del año:** día con la mayor suma móvil de 7 días **centrada** de la serie sumada en la red, entre el 1-mar y el 30-nov (2026: hasta el 05-07). **Oportunidad** = días entre la primera alerta roja de red en [peak − 60, peak] y el peak; NaN si no suena.
- **Calibración (2019–2024):** grilla q_rojo ∈ {q90, q95} × U ∈ {0,15 … 0,40} × D ∈ {1, 2, 3}. Episodios por año = episodios que empiezan en los tramos normales (2019, 01-05 a 31-12-2022, 2023, 2024) ÷ días de esos tramos / 365,25. Se quedan las que dan 4–12; gana la mayor oportunidad media en 2019, 2022, 2023 y 2024 (un año sin alerta antes del peak cuenta 0 días); empate: menos días de alerta en los tramos normales.
- **Eventos:** los de `salidas/eventos.csv`. Ventana de detección: inicio − 21 días hasta el fin (igual que `capa2_alerta.py`). La alerta del corredor solo mira hacia arriba (rojo); para eventos «bajo» se informa además la cuota ponderada de centros en `bajo`.
- **Falsas alarmas:** días con A_red = 1 fuera de toda ventana de evento (inicio − 21 a fin + 21) y fuera de las semanas «de riesgo» de la capa 4 (grupo de la serie). Para la regla anterior se usa la misma definición con las semanas de riesgo del total, solo en los días que cubre (desde 2020).
- **Versión anticipada (D):** `rojo_pronosticado = pred ≥ q_rojo` con el corredor de la fecha objetivo. El peso usa solo lo conocido en el origen (media de d−h−27 … d−h). Misma U y D, aplicadas a la serie diaria de cada h. Se compara con A_red real del mismo día. Anticipación de un episodio = h − (primer día del episodio marcado por el pronóstico − inicio del episodio).

## 2. Comprobaciones

- **Sin fuga:** `assert` en cada año: el año de referencia más reciente es siempre < año evaluado (diferencia mínima año evaluado − año de referencia más reciente: 1).
- **Percentiles a mano** (bucle simple contra la versión vectorizada; `assert` de igualdad):

| serie | centro | anio | semana | n_valores | anios_usados | q25_mano | q90_mano | q95_mano | q90_script | q95_script | coincide |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total | 18-100 | 2024 | 20 | 105 | 2017,2018,2019,2022,2023 | 269 | 410.20 | 417.60 | 410.20 | 417.60 | True |
| total | 19-803 | 2025 | 1 | 96 | 2019,2020,2022,2023,2024 | 41 | 66 | 69 | 66 | 69 | True |
| total | 201018 | 2023 | 30 | 84 | 2017,2018,2019,2022 | 75 | 133.50 | 143.70 | 133.50 | 143.70 | True |
| resp_0_4 | 18-100 | 2024 | 20 | 105 | 2017,2018,2019,2022,2023 | 27 | 45.60 | 48.60 | 45.60 | 48.60 | True |
| resp_0_4 | 19-803 | 2025 | 1 | 96 | 2019,2020,2022,2023,2024 | 1 | 5 | 5 | 5 | 5 | True |
| resp_0_4 | 201018 | 2023 | 30 | 84 | 2017,2018,2019,2022 | 5 | 13.70 | 15 | 13.70 | 15 | True |

- **Por construcción, dentro de la referencia:** % medio de los valores de referencia ≥ q90 y ≥ q95 (con conteos enteros los empates suben el porcentaje):

| serie | pct_ref_sobre_q90 | pct_ref_sobre_q95 |
|---|---|---|
| resp_0_4 | 12.96 | 7.35 |
| total | 11.25 | 6.31 |

- **C.1 fuera de la referencia** (días-centro de días normales del año evaluado; nominal 10 % con q90 y 5 % con q95). Detalle por año en la sección 4:

| serie | tramo | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales |
|---|---|---|---|
| total | calibración 2019–2024 | 15.38 | 10.62 |
| total | confirmación 2025–jul 2026 | 8.35 | 4.58 |
| resp_0_4 | calibración 2019–2024 | 6.37 | 3.64 |
| resp_0_4 | confirmación 2025–jul 2026 | 2.45 | 1.12 |

## 3. Calibración (2019–2024)

### total

Combinaciones en el rango 4–12 episodios/año: 9 de 30.

| q_rojo | U | D | episodios_por_anio_normal | dias_alerta_normales | oportunidad_media_dias | anios_con_alerta_antes_del_peak | elegido |
|---|---|---|---|---|---|---|---|
| q95 | 0.15 | 3 | 11.17 | 104 | 39.25 | 4 | True |
| q90 | 0.40 | 1 | 11.71 | 63 | 33.50 | 4 | False |
| q90 | 0.30 | 2 | 10.35 | 73 | 28.75 | 4 | False |
| q90 | 0.25 | 3 | 8.17 | 71 | 28 | 4 | False |
| q90 | 0.30 | 3 | 4.09 | 35 | 26.75 | 4 | False |
| q95 | 0.30 | 1 | 11.17 | 64 | 26.75 | 4 | False |
| q95 | 0.25 | 2 | 6.81 | 46 | 24.75 | 3 | False |
| q95 | 0.20 | 3 | 7.63 | 57 | 24.25 | 4 | False |
| q95 | 0.40 | 1 | 5.18 | 23 | 23.75 | 3 | False |

**Elegido:** q95, U = 0.15, D = 3. Grilla completa en `calibracion_corredor.csv`.

### resp_0_4

Combinaciones en el rango 4–12 episodios/año: 7 de 30.

| q_rojo | U | D | episodios_por_anio_normal | dias_alerta_normales | oportunidad_media_dias | anios_con_alerta_antes_del_peak | elegido |
|---|---|---|---|---|---|---|---|
| q90 | 0.15 | 2 | 11.17 | 91 | 31 | 4 | True |
| q95 | 0.15 | 2 | 4.90 | 33 | 25 | 4 | False |
| q90 | 0.20 | 2 | 7.35 | 50 | 21.25 | 4 | False |
| q90 | 0.25 | 1 | 9.26 | 52 | 20.75 | 4 | False |
| q90 | 0.15 | 3 | 5.18 | 50 | 20.50 | 3 | False |
| q95 | 0.20 | 1 | 7.90 | 40 | 19.25 | 3 | False |
| q90 | 0.30 | 1 | 6.26 | 35 | 18.75 | 4 | False |

**Elegido:** q90, U = 0.15, D = 2. Grilla completa en `calibracion_corredor.csv`.


**Interpretación (grupo):** _pendiente_

## 4. Evaluación por año (parámetros elegidos)

`pct_dc_*`: % de días-centro en días normales. `alerta_*_semanas_riesgo`: días de A_red = 1 dentro y fuera de las semanas «de riesgo». `regla_anterior_*`: `salidas/alerta_diaria.csv` (cubre desde 2020).

### total (q95, U = 0.15, D = 3)

| tramo | anio | dias | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales | pct_dc_bajo_normales | dias_alerta_red | episodios | alerta_en_semanas_riesgo | alerta_fuera_semanas_riesgo | peak | oportunidad_dias | falsas_alarmas | regla_anterior_dias_alerta | regla_anterior_falsas_alarmas | eventos_en_el_anio | corredor_eventos_detectados | regla_anterior_eventos_detectados |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 365 | 16.91 | 12.04 | 26.14 | 31 | 18 | 15 | 16 | 2019-09-22 | 41 | 16 | 0 | 0 | 0 | 0 | 0 |
| calibración 2019–2024 | 2020 | 366 | 13.03 | 8.62 | 29.82 | 2 | 1 | 0 | 2 | 2020-03-12 | 45 | 2 | 54 | 7 | 2 | 0 | 1 |
| calibración 2019–2024 | 2021 | 365 | — | — | — | 1 | 1 | 0 | 1 | 2021-11-17 | — | 1 | 0 | 0 | 1 | 0 | 0 |
| calibración 2019–2024 | 2022 | 365 | 19.58 | 14.71 | 35.26 | 92 | 13 | 11 | 81 | 2022-10-23 | 11 | 29 | 1 | 0 | 2 | 2 | 1 |
| calibración 2019–2024 | 2023 | 365 | 11.77 | 7.58 | 32.37 | 24 | 6 | 7 | 17 | 2023-05-04 | 48 | 0 | 0 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | 2024 | 366 | 14.14 | 8.98 | 28.73 | 16 | 10 | 0 | 16 | 2024-09-25 | 57 | 12 | 1 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | todos | 2192 | 15.38 | 10.62 | 30.39 | 166 | 49 | 33 | 133 | — | 33.67 | 60 | 56 | 7 | 7 | 4 | 2 |
| confirmación 2025–jul 2026 | 2025 | 365 | 8.87 | 5.07 | 31.01 | 1 | 1 | 1 | 0 | 2025-03-22 | — | 0 | 0 | 0 | 1 | 1 | 0 |
| confirmación 2025–jul 2026 | 2026 | 186 | 7.30 | 3.60 | 30.03 | 0 | 0 | 0 | 0 | 2026-06-13 | — | 0 | 0 | 0 | 1 | 0 | 0 |
| confirmación 2025–jul 2026 | todos | 551 | 8.35 | 4.58 | 30.68 | 1 | 1 | 1 | 0 | — | 0 | 0 | 0 | 0 | 2 | 1 | 0 |

Días por nivel de red:

| tramo | dias | dias_nivel_rojo | dias_nivel_amarillo | dias_nivel_verde |
|---|---|---|---|---|
| calibración 2019–2024 | 2192 | 166 | 1156 | 870 |
| confirmación 2025–jul 2026 | 551 | 1 | 329 | 221 |

### resp_0_4 (q90, U = 0.15, D = 2)

| tramo | anio | dias | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales | pct_dc_bajo_normales | dias_alerta_red | episodios | alerta_en_semanas_riesgo | alerta_fuera_semanas_riesgo | peak | oportunidad_dias | falsas_alarmas | regla_anterior_dias_alerta | regla_anterior_falsas_alarmas | eventos_en_el_anio | corredor_eventos_detectados | regla_anterior_eventos_detectados |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 365 | 10.82 | 6.71 | 31.34 | 61 | 24 | 44 | 17 | 2019-08-18 | 42 | 17 | 0 | 0 | 0 | 0 | 0 |
| calibración 2019–2024 | 2020 | 366 | 7.25 | 4.06 | 35.65 | 1 | 1 | 0 | 1 | 2020-03-13 | 54 | 1 | 54 | 7 | 2 | 0 | 1 |
| calibración 2019–2024 | 2021 | 365 | — | — | — | 0 | 0 | 0 | 0 | 2021-11-04 | — | 0 | 0 | 0 | 1 | 0 | 0 |
| calibración 2019–2024 | 2022 | 365 | 5.36 | 2.97 | 48.14 | 18 | 13 | 3 | 15 | 2022-05-13 | 24 | 12 | 1 | 0 | 2 | 2 | 1 |
| calibración 2019–2024 | 2023 | 365 | 5.41 | 2.91 | 38.53 | 13 | 6 | 12 | 1 | 2023-05-17 | 38 | 0 | 0 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | 2024 | 366 | 3.37 | 1.65 | 47.04 | 3 | 1 | 0 | 3 | 2024-08-17 | 20 | 0 | 1 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | todos | 2192 | 6.37 | 3.64 | 40.67 | 96 | 45 | 59 | 37 | — | 29.67 | 30 | 56 | 7 | 7 | 4 | 2 |
| confirmación 2025–jul 2026 | 2025 | 365 | 2.34 | 1.09 | 43.11 | 0 | 0 | 0 | 0 | 2025-06-07 | — | 0 | 0 | 0 | 1 | 0 | 0 |
| confirmación 2025–jul 2026 | 2026 | 186 | 2.69 | 1.18 | 31.59 | 1 | 1 | 1 | 0 | 2026-06-13 | 5 | 0 | 0 | 0 | 1 | 1 | 0 |
| confirmación 2025–jul 2026 | todos | 551 | 2.45 | 1.12 | 39.30 | 1 | 1 | 1 | 0 | — | 2.50 | 0 | 0 | 0 | 2 | 1 | 0 |

Días por nivel de red:

| tramo | dias | dias_nivel_rojo | dias_nivel_amarillo | dias_nivel_verde |
|---|---|---|---|---|
| calibración 2019–2024 | 2192 | 96 | 831 | 1265 |
| confirmación 2025–jul 2026 | 551 | 1 | 220 | 330 |


**Interpretación (grupo):** _pendiente_

## 5. Eventos

| serie | evento | inicio | esperado | corredor_sono | corredor_primera_alerta | corredor_dias_respecto_inicio | cuota_bajo_media_evento | regla_anterior_detecto | regla_anterior_dias_respecto_inicio |
|---|---|---|---|---|---|---|---|---|---|
| total | Pandemia: caída | 2020-03-16 | bajo | False | — | — | 0.97 | True | 3 |
| total | Ómicron: alza | 2022-01-01 | sobre | True | 2022-01-12 | 11 | 0.29 | True | 29 |
| total | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | sobre | False | — | — | 0.34 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | sobre | False | — | — | 0.66 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sobre | True | 2022-02-22 | -21 | 0.43 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sobre | True | 2023-03-17 | 6 | 0.28 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sobre | True | 2024-04-16 | 35 | 0.38 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | sobre | True | 2025-03-25 | 13 | 0.26 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | sobre | False | — | — | 0.29 | False | — |
| resp_0_4 | Pandemia: caída | 2020-03-16 | bajo | False | — | — | 0.99 | True | 3 |
| resp_0_4 | Ómicron: alza | 2022-01-01 | sobre | True | 2022-02-07 | 37 | 0.35 | True | 29 |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | sobre | False | — | — | 0.41 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | sobre | False | — | — | 0.94 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sobre | True | 2022-04-19 | 35 | 0.42 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sobre | True | 2023-04-09 | 29 | 0.26 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sobre | True | 2024-07-28 | 138 | 0.62 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | sobre | False | — | — | 0.46 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | sobre | True | 2026-06-08 | 89 | 0.37 | False | — |


**Interpretación (grupo):** _pendiente_

## 6. Prueba de estrés: pandemia (16-03 a 30-06-2020)

| serie | dias | dias_centro | pct_dc_bajo_estres | pct_dc_rojo_estres | dias_alerta_red |
|---|---|---|---|---|---|
| total | 107 | 2542 | 98.62 | 0.08 | 0 |
| resp_0_4 | 107 | 2542 | 99.41 | 0.04 | 0 |


**Interpretación (grupo):** _pendiente_

## 7. Versión anticipada con la GRU (total)

Parámetros del total: q95, U = 0.15, D = 3. Tramos por fecha objetivo.

**¿Con cuántos días de anticipación la GRU predice que la red entra en rojo?** Episodios reales cuyo primer día quedó marcado por el pronóstico hecho h días antes:

- calibración 2019–2024: h = 1: 8 de 49; h = 3: 6 de 49; h = 7: 4 de 49; h = 14: 2 de 49.
- confirmación 2025–jul 2026: h = 1: 0 de 1; h = 3: 0 de 1; h = 7: 0 de 1; h = 14: 0 de 1.

| h | tramo | dias_alerta_real | dias_alerta_pronosticada | sensibilidad_% | especificidad_% | VPP_% | episodios_reales | episodios_primer_dia_pronosticado | episodios_con_algun_dia_pronosticado | anticipacion_mediana_dias |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | calibración 2019–2024 | 166 | 87 | 45.20 | 99.40 | 86.20 | 49 | 8 | 15 | 1 |
| 1 | confirmación 2025–jul 2026 | 1 | 0 | 0 | 100 | — | 1 | 0 | 0 | — |
| 3 | calibración 2019–2024 | 166 | 74 | 35.50 | 99.30 | 79.70 | 49 | 6 | 11 | 3 |
| 3 | confirmación 2025–jul 2026 | 1 | 1 | 0 | 99.80 | 0 | 1 | 0 | 0 | — |
| 7 | calibración 2019–2024 | 166 | 58 | 27.10 | 99.40 | 77.60 | 49 | 4 | 8 | 6.50 |
| 7 | confirmación 2025–jul 2026 | 1 | 0 | 0 | 100 | — | 1 | 0 | 0 | — |
| 14 | calibración 2019–2024 | 166 | 53 | 21.10 | 99.10 | 66 | 49 | 2 | 5 | 13 |
| 14 | confirmación 2025–jul 2026 | 1 | 1 | 0 | 99.80 | 0 | 1 | 0 | 0 | — |


**Interpretación (grupo):** _pendiente_

## 8. Archivos (salidas/corredor/)

| Archivo | Contenido |
|---|---|
| `corredor_percentiles.parquet` | serie, centro, año ISO, semana ISO, q25…q95, n de valores, años usados, % de la referencia ≥ q90/q95 |
| `marcas_diarias.parquet` | serie, fecha, centro, y, percentiles, peso, marca, `bajo`, día normal |
| `alerta_red_corredor.csv` | serie, fecha, cuota_roja, cuota_bajo, centros válidos/rojos, nivel de red, A_red |
| `calibracion_corredor.csv` | grilla completa con episodios/año, días de alerta y oportunidad por año |
| `evaluacion_corredor.csv` | métricas por serie, tramo y año, más la fila de estrés |
| `eventos_corredor.csv` | eventos con la regla anterior al lado |
| `anticipada_corredor.csv` | tabla 2×2, sensibilidad, especificidad, VPP y anticipación por h y tramo |
| `comprobacion_percentiles.csv` | los 3 percentiles recalculados a mano |
