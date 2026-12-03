# Alerta por corredor endémico sobre tasas (índice respecto al nivel anual del centro): resultados

Generado por `capa2_corredor.py --version tasa`. Datos 01-01-2019 a 05-07-2026; nada del test reservado (desde 06-07-2026). Encargo: `investigacion_alerta/encargo_corredor_tasa.md` (sobre `encargo_corredor.md`). Este archivo solo trae hechos.

## 1. Cómo se calculó

- **Series:** total de atenciones (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4), por centro y día.
- **Índice (versión tasa):** `nivel_anual(c, d)` = media de la misma serie del centro en los días normales (`senal["normal"]`) de d−365 … d−1 (`rolling("365D", closed="left")`; no incluye d). Mínimo 90 días normales con dato; si no, NaN. `I(c, d) = y(c, d) / nivel_anual(c, d)`. El corredor, la red, la calibración, la evaluación y los eventos se calculan igual que en la versión por conteos, pero sobre I. El peso de cada centro y el peak del año siguen en conteos.
- **Semana y año:** semana ISO (la 53 cuenta como 52) y año ISO del día. El corredor del año k usa solo años ISO < k (hay `assert`).
- **Referencia de (centro, semana w, año k):** índices diarios I de las semanas w−1, w, w+1 (cíclicas dentro de cada año de referencia) de los 5 años más recientes anteriores a k que aportan al menos 7 días normales en esa ventana. Días normales: `senal_regimen()` del Gran Concepción, igual que `gru.cargar_todo()`. Mínimo 2 años y 30 valores; si no, NaN.
- **Percentiles:** q25, q50, q75, q90, q95 (interpolación lineal de pandas/numpy).
- **Marca diaria:** rojo si I ≥ q_rojo; amarillo si q75 ≤ I < q_rojo; verde si no; `bajo` (aparte) si I < q25. **Umbral equivalente en pacientes** (en `marcas_diarias.parquet`): `umbral_pacientes` = q_rojo × nivel_anual.
- **Red:** peso = media del total del centro en d−28 … d−1 (mínimo 20 días); cuota_roja = Σ peso·rojo / Σ peso, solo centros con corredor y peso válidos; A_red = cuota_roja ≥ U durante D días seguidos. Nivel de red: rojo = A_red; amarillo = al menos un centro rojo o cuota_roja ≥ U sin persistencia; verde si no.
- **Tablas por año:** año calendario de la fecha (el corredor de cada día usa su año ISO).
- **Episodio:** racha de días seguidos con A_red = 1; se cuenta en el tramo donde empieza.
- **Peak del año:** día con la mayor suma móvil de 7 días **centrada** de la serie sumada en la red, entre el 1-mar y el 30-nov (2026: hasta el 05-07). **Oportunidad** = días entre la primera alerta roja de red en [peak − 60, peak] y el peak; NaN si no suena.
- **Calibración (2019–2024):** grilla q_rojo ∈ {q90, q95} × U ∈ {0,15 … 0,40} × D ∈ {1, 2, 3}. Episodios por año = episodios que empiezan en los tramos normales (2019, 01-05 a 31-12-2022, 2023, 2024) ÷ días de esos tramos / 365,25. Se quedan las que dan 4–12; gana la mayor oportunidad media en 2019, 2022, 2023 y 2024 (un año sin alerta antes del peak cuenta 0 días); empate: menos días de alerta en los tramos normales.
- **Eventos:** los de `salidas/eventos.csv`. Ventana de detección: inicio − 21 días hasta el fin (igual que `capa2_alerta.py`). La alerta del corredor solo mira hacia arriba (rojo); para eventos «bajo» se informa además la cuota ponderada de centros en `bajo`.
- **Falsas alarmas:** días con A_red = 1 fuera de toda ventana de evento (inicio − 21 a fin + 21) y fuera de las semanas «de riesgo» de la capa 4 (grupo de la serie). Para la regla anterior se usa la misma definición con las semanas de riesgo del total, solo en los días que cubre (desde 2020).
- **Versión anticipada (D):** `I_pred = pred / nivel_anual(c, origen)` (origen = d − h, columna `origen` de `predicciones_capa1.parquet`; `assert` de que origen = fecha − h) y `rojo_pronosticado = I_pred ≥ q_rojo` con el corredor de la fecha objetivo. El peso usa solo lo conocido en el origen (media de d−h−27 … d−h). Misma U y D, aplicadas a la serie diaria de cada h. Se compara con A_red real del mismo día. Anticipación de un episodio = h − (primer día del episodio marcado por el pronóstico − inicio del episodio).

## 2. Comprobaciones

- **Sin fuga en `nivel_anual`:** la ventana es [d−365, d) por fecha; `assert` de que poner y(c, d) = 10⁹ no cambia `nivel_anual(c, d)` (un centro, 15-05-2024, cada serie).
- **`nivel_anual` e I a mano** (bucle día por día de d−1 a d−365 contra la versión vectorizada; `assert` de igualdad):

| serie | centro | fecha | y | dias_normales_ventana | nivel_anual_mano | nivel_anual_script | I_mano | I_script | coincide |
|---|---|---|---|---|---|---|---|---|---|
| total | 18-100 | 2024-05-15 | 266 | 339 | 279.23 | 279.23 | 0.95 | 0.95 | True |
| total | 19-803 | 2025-01-02 | 62 | 335 | 62.92 | 62.92 | 0.99 | 0.99 | True |
| total | 201018 | 2022-07-25 | 124 | 147 | 121.99 | 121.99 | 1.02 | 1.02 | True |
| resp_0_4 | 18-100 | 2024-05-15 | 19 | 339 | 15.96 | 15.96 | 1.19 | 1.19 | True |
| resp_0_4 | 19-803 | 2025-01-02 | 0 | 335 | 2.35 | 2.35 | 0 | 0 | True |
| resp_0_4 | 201018 | 2022-07-25 | 8 | 147 | 7.29 | 7.29 | 1.10 | 1.10 | True |

- **Sin fuga:** `assert` en cada año: el año de referencia más reciente es siempre < año evaluado (diferencia mínima año evaluado − año de referencia más reciente: 1).
- **Percentiles a mano** (bucle simple contra la versión vectorizada; `assert` de igualdad):

| serie | centro | anio | semana | n_valores | anios_usados | q25_mano | q90_mano | q95_mano | q90_script | q95_script | coincide |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total | 18-100 | 2024 | 20 | 84 | 2017,2018,2019,2023 | 0.85 | 1.28 | 1.30 | 1.28 | 1.30 | True |
| total | 19-803 | 2025 | 1 | 84 | 2019,2020,2022,2023,2024 | 0.71 | 1.02 | 1.10 | 1.02 | 1.10 | True |
| total | 201018 | 2023 | 30 | 84 | 2017,2018,2019,2022 | 0.73 | 1.16 | 1.26 | 1.16 | 1.26 | True |
| resp_0_4 | 18-100 | 2024 | 20 | 84 | 2017,2018,2019,2023 | 1.28 | 2.16 | 2.65 | 2.16 | 2.65 | True |
| resp_0_4 | 19-803 | 2025 | 1 | 84 | 2019,2020,2022,2023,2024 | 0.29 | 1.33 | 1.55 | 1.33 | 1.55 | True |
| resp_0_4 | 201018 | 2023 | 30 | 84 | 2017,2018,2019,2022 | 0.50 | 1.28 | 1.60 | 1.28 | 1.60 | True |

- **Por construcción, dentro de la referencia:** % medio de los valores de referencia ≥ q90 y ≥ q95 (los empates suben el porcentaje):

| serie | pct_ref_sobre_q90 | pct_ref_sobre_q95 |
|---|---|---|
| resp_0_4 | 10.96 | 6.11 |
| total | 10.94 | 6.11 |

- **C.1 fuera de la referencia** (días-centro de días normales del año evaluado; nominal 10 % con q90 y 5 % con q95). Detalle por año en la sección 4:

| serie | tramo | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales |
|---|---|---|---|
| total | calibración 2019–2024 | 11.04 | 6.81 |
| total | confirmación 2025–jul 2026 | 8.90 | 4.77 |
| resp_0_4 | calibración 2019–2024 | 11.82 | 7.46 |
| resp_0_4 | confirmación 2025–jul 2026 | 11.57 | 6.90 |

## 3. Calibración (2019–2024)

### total

Combinaciones en el rango 4–12 episodios/año: 11 de 30.

| q_rojo | U | D | episodios_por_anio_normal | dias_alerta_normales | oportunidad_media_dias | anios_con_alerta_antes_del_peak | elegido |
|---|---|---|---|---|---|---|---|
| q95 | 0.25 | 1 | 10.35 | 69 | 39.75 | 4 | True |
| q90 | 0.25 | 2 | 9.26 | 82 | 39.75 | 4 | False |
| q90 | 0.20 | 3 | 7.63 | 76 | 39 | 4 | False |
| q95 | 0.15 | 2 | 10.35 | 92 | 37 | 4 | False |
| q95 | 0.15 | 3 | 5.99 | 54 | 36 | 4 | False |
| q90 | 0.25 | 3 | 4.63 | 48 | 28.75 | 4 | False |
| q95 | 0.20 | 2 | 6.81 | 54 | 28.75 | 4 | False |
| q90 | 0.30 | 2 | 6.54 | 54 | 28.50 | 4 | False |
| q95 | 0.30 | 1 | 7.35 | 42 | 28 | 4 | False |
| q90 | 0.40 | 1 | 8.17 | 46 | 26.75 | 3 | False |

**Elegido:** q95, U = 0.25, D = 1. Grilla completa en `calibracion_corredor.csv`.

### resp_0_4

Combinaciones en el rango 4–12 episodios/año: 11 de 30.

| q_rojo | U | D | episodios_por_anio_normal | dias_alerta_normales | oportunidad_media_dias | anios_con_alerta_antes_del_peak | elegido |
|---|---|---|---|---|---|---|---|
| q90 | 0.15 | 3 | 11.17 | 179 | 30.50 | 3 | True |
| q95 | 0.15 | 2 | 10.62 | 104 | 21.50 | 3 | False |
| q90 | 0.25 | 2 | 9.26 | 97 | 20.75 | 3 | False |
| q90 | 0.20 | 3 | 8.99 | 101 | 20.50 | 3 | False |
| q95 | 0.20 | 2 | 6.26 | 47 | 19.25 | 3 | False |
| q95 | 0.15 | 3 | 5.72 | 65 | 19.25 | 3 | False |
| q90 | 0.40 | 1 | 7.90 | 51 | 18.50 | 3 | False |
| q90 | 0.30 | 2 | 6.26 | 56 | 18.50 | 3 | False |
| q95 | 0.30 | 1 | 7.90 | 41 | 18.25 | 3 | False |
| q90 | 0.25 | 3 | 6.81 | 63 | 17.75 | 3 | False |

**Elegido:** q90, U = 0.15, D = 3. Grilla completa en `calibracion_corredor.csv`.


**Interpretación (grupo):** _pendiente_

## 4. Evaluación por año (parámetros elegidos)

`pct_dc_*`: % de días-centro en días normales. `alerta_*_semanas_riesgo`: días de A_red = 1 dentro y fuera de las semanas «de riesgo». `regla_anterior_*`: `salidas/alerta_diaria.csv` (cubre desde 2020).

### total (q95, U = 0.25, D = 1)

| tramo | anio | dias | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales | pct_dc_bajo_normales | dias_alerta_red | episodios | alerta_en_semanas_riesgo | alerta_fuera_semanas_riesgo | peak | oportunidad_dias | falsas_alarmas | regla_anterior_dias_alerta | regla_anterior_falsas_alarmas | eventos_en_el_anio | corredor_eventos_detectados | regla_anterior_eventos_detectados |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 365 | 11.24 | 7.09 | 30.01 | 15 | 10 | 7 | 8 | 2019-09-22 | 38 | 8 | 0 | 0 | 0 | 0 | 0 |
| calibración 2019–2024 | 2020 | 366 | 9.48 | 5.53 | 33.62 | 3 | 2 | 1 | 2 | 2020-03-12 | 45 | 2 | 54 | 7 | 2 | 2 | 1 |
| calibración 2019–2024 | 2021 | 365 | — | — | — | 0 | 0 | 0 | 0 | 2021-11-17 | — | 0 | 0 | 0 | 1 | 0 | 0 |
| calibración 2019–2024 | 2022 | 365 | 14.32 | 10.27 | 29.09 | 29 | 11 | 9 | 20 | 2022-10-23 | 13 | 20 | 1 | 0 | 2 | 0 | 1 |
| calibración 2019–2024 | 2023 | 365 | 9.03 | 5.18 | 27.95 | 11 | 10 | 4 | 7 | 2023-05-04 | 49 | 2 | 0 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | 2024 | 366 | 11.16 | 6.32 | 24.29 | 14 | 7 | 0 | 14 | 2024-09-25 | 59 | 10 | 1 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | todos | 2192 | 11.04 | 6.81 | 27.97 | 72 | 40 | 21 | 51 | — | 34 | 42 | 56 | 7 | 7 | 4 | 2 |
| confirmación 2025–jul 2026 | 2025 | 365 | 8.37 | 4.45 | 27.27 | 4 | 3 | 0 | 4 | 2025-03-22 | — | 4 | 0 | 0 | 1 | 0 | 0 |
| confirmación 2025–jul 2026 | 2026 | 186 | 9.97 | 5.42 | 24.64 | 2 | 2 | 1 | 1 | 2026-06-13 | — | 1 | 0 | 0 | 1 | 1 | 0 |
| confirmación 2025–jul 2026 | todos | 551 | 8.90 | 4.77 | 26.39 | 6 | 5 | 1 | 5 | — | 0 | 5 | 0 | 0 | 2 | 1 | 0 |

Días por nivel de red:

| tramo | dias | dias_nivel_rojo | dias_nivel_amarillo | dias_nivel_verde |
|---|---|---|---|---|
| calibración 2019–2024 | 2192 | 72 | 655 | 862 |
| confirmación 2025–jul 2026 | 551 | 6 | 282 | 263 |

### resp_0_4 (q90, U = 0.15, D = 3)

| tramo | anio | dias | pct_dc_rojo_q90_normales | pct_dc_rojo_q95_normales | pct_dc_bajo_normales | dias_alerta_red | episodios | alerta_en_semanas_riesgo | alerta_fuera_semanas_riesgo | peak | oportunidad_dias | falsas_alarmas | regla_anterior_dias_alerta | regla_anterior_falsas_alarmas | eventos_en_el_anio | corredor_eventos_detectados | regla_anterior_eventos_detectados |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 365 | 9.05 | 5.43 | 33.24 | 23 | 10 | 17 | 6 | 2019-08-18 | 41 | 6 | 0 | 0 | 0 | 0 | 0 |
| calibración 2019–2024 | 2020 | 366 | 7.05 | 4.11 | 38.59 | 0 | 0 | 0 | 0 | 2020-03-13 | — | 0 | 54 | 7 | 2 | 0 | 1 |
| calibración 2019–2024 | 2021 | 365 | — | — | — | 0 | 0 | 0 | 0 | 2021-11-04 | — | 0 | 0 | 0 | 1 | 0 | 0 |
| calibración 2019–2024 | 2022 | 365 | 16.80 | 11.48 | 31.99 | 55 | 9 | 19 | 36 | 2022-05-13 | — | 36 | 1 | 0 | 2 | 0 | 1 |
| calibración 2019–2024 | 2023 | 365 | 11.55 | 7.12 | 29.40 | 29 | 8 | 26 | 3 | 2023-05-17 | 55 | 3 | 0 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | 2024 | 366 | 12.33 | 7.71 | 34.42 | 72 | 14 | 44 | 28 | 2024-08-17 | 26 | 17 | 1 | 0 | 1 | 1 | 0 |
| calibración 2019–2024 | todos | 2192 | 11.82 | 7.46 | 32.67 | 179 | 41 | 106 | 73 | — | 20.33 | 62 | 56 | 7 | 7 | 2 | 2 |
| confirmación 2025–jul 2026 | 2025 | 365 | 11.26 | 6.62 | 31.82 | 45 | 16 | 22 | 23 | 2025-06-07 | 5 | 23 | 0 | 0 | 1 | 1 | 0 |
| confirmación 2025–jul 2026 | 2026 | 186 | 12.21 | 7.48 | 25.93 | 14 | 6 | 14 | 0 | 2026-06-13 | 26 | 0 | 0 | 0 | 1 | 1 | 0 |
| confirmación 2025–jul 2026 | todos | 551 | 11.57 | 6.90 | 29.86 | 59 | 22 | 36 | 23 | — | 15.50 | 23 | 0 | 0 | 2 | 2 | 0 |

Días por nivel de red:

| tramo | dias | dias_nivel_rojo | dias_nivel_amarillo | dias_nivel_verde |
|---|---|---|---|---|
| calibración 2019–2024 | 2192 | 179 | 752 | 658 |
| confirmación 2025–jul 2026 | 551 | 59 | 392 | 100 |


**Interpretación (grupo):** _pendiente_

## 5. Eventos

| serie | evento | inicio | esperado | corredor_sono | corredor_primera_alerta | corredor_dias_respecto_inicio | cuota_bajo_media_evento | regla_anterior_detecto | regla_anterior_dias_respecto_inicio |
|---|---|---|---|---|---|---|---|---|---|
| total | Pandemia: caída | 2020-03-16 | bajo | True | 2020-03-15 | -1 | 0.99 | True | 3 |
| total | Ómicron: alza | 2022-01-01 | sobre | False | — | — | — | True | 29 |
| total | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | sobre | True | 2020-03-15 | 3 | 0.44 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | sobre | False | — | — | — | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sobre | False | — | — | — | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sobre | True | 2023-02-20 | -19 | 0.15 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sobre | True | 2024-07-23 | 133 | 0.32 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | sobre | False | — | — | 0.23 | False | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | sobre | True | 2026-06-14 | 95 | 0.25 | False | — |
| resp_0_4 | Pandemia: caída | 2020-03-16 | bajo | False | — | — | 0.99 | True | 3 |
| resp_0_4 | Ómicron: alza | 2022-01-01 | sobre | False | — | — | — | True | 29 |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | sobre | False | — | — | 0.45 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | sobre | False | — | — | — | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sobre | False | — | — | — | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sobre | True | 2023-03-13 | 2 | 0.12 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sobre | True | 2024-07-22 | 132 | 0.48 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | sobre | True | 2025-03-18 | 6 | 0.29 | False | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | sobre | True | 2026-05-18 | 68 | 0.26 | False | — |


**Interpretación (grupo):** _pendiente_

## 6. Prueba de estrés: pandemia (16-03 a 30-06-2020)

| serie | dias | dias_centro | pct_dc_bajo_estres | pct_dc_rojo_estres | dias_alerta_red |
|---|---|---|---|---|---|
| total | 107 | 2542 | 99.53 | 0.04 | 0 |
| resp_0_4 | 107 | 2542 | 99.45 | 0.04 | 0 |


**Interpretación (grupo):** _pendiente_

## 7. Versión anticipada con la GRU (total)

Parámetros del total: q95, U = 0.25, D = 1. Tramos por fecha objetivo.

**¿Con cuántos días de anticipación la GRU predice que la red entra en rojo?** Episodios reales cuyo primer día quedó marcado por el pronóstico hecho h días antes:

- calibración 2019–2024: h = 1: 1 de 40; h = 3: 1 de 40; h = 7: 2 de 40; h = 14: 3 de 40.
- confirmación 2025–jul 2026: h = 1: 1 de 5; h = 3: 2 de 5; h = 7: 2 de 5; h = 14: 2 de 5.

| h | tramo | dias_alerta_real | dias_alerta_pronosticada | sensibilidad_% | especificidad_% | VPP_% | episodios_reales | episodios_primer_dia_pronosticado | episodios_con_algun_dia_pronosticado | anticipacion_mediana_dias |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | calibración 2019–2024 | 72 | 13 | 12.50 | 99.70 | 69.20 | 40 | 1 | 6 | 0 |
| 1 | confirmación 2025–jul 2026 | 6 | 8 | 16.70 | 98.70 | 12.50 | 5 | 1 | 1 | 1 |
| 3 | calibración 2019–2024 | 72 | 14 | 8.30 | 99.50 | 42.90 | 40 | 1 | 5 | 2 |
| 3 | confirmación 2025–jul 2026 | 6 | 12 | 33.30 | 98.20 | 16.70 | 5 | 2 | 2 | 3 |
| 7 | calibración 2019–2024 | 72 | 21 | 5.60 | 98.90 | 19 | 40 | 2 | 4 | 6.50 |
| 7 | confirmación 2025–jul 2026 | 6 | 15 | 50 | 97.80 | 20 | 5 | 2 | 3 | 7 |
| 14 | calibración 2019–2024 | 72 | 28 | 11.10 | 98.70 | 28.60 | 40 | 3 | 5 | 14 |
| 14 | confirmación 2025–jul 2026 | 6 | 19 | 50 | 97.10 | 15.80 | 5 | 2 | 3 | 14 |


**Interpretación (grupo):** _pendiente_

## 8. Archivos (salidas/corredor_tasa/)

| Archivo | Contenido |
|---|---|
| `corredor_percentiles.parquet` | serie, centro, año ISO, semana ISO, q25…q95 de I, n de valores, años usados, % de la referencia ≥ q90/q95 |
| `marcas_diarias.parquet` | serie, fecha, centro, y, nivel_anual, indice (I), percentiles de I, peso, umbral_pacientes, marca, `bajo`, día normal |
| `alerta_red_corredor.csv` | serie, fecha, cuota_roja, cuota_bajo, centros válidos/rojos, nivel de red, A_red |
| `calibracion_corredor.csv` | grilla completa con episodios/año, días de alerta y oportunidad por año |
| `evaluacion_corredor.csv` | métricas por serie, tramo y año, más la fila de estrés |
| `eventos_corredor.csv` | eventos con la regla anterior al lado |
| `anticipada_corredor.csv` | tabla 2×2, sensibilidad, especificidad, VPP y anticipación por h y tramo |
| `comprobacion_percentiles.csv` | los 3 percentiles recalculados a mano |
| `comprobacion_nivel_anual.csv` | los 3 `nivel_anual` e I recalculados a mano |
| `conteo_vs_tasa.csv` | resumen de la sección 9 (conteo y tasa, por serie y tramo) |
| `comprobacion_por_construccion.csv` | % bajo q25 / sobre q90 / sobre q95 por año y tramo, conteo y tasa |
| `resultados_corredor_tasa.md` | este informe |

## 9. Conteo vs tasa

Conteo: `salidas/corredor/` (sin cambios en esta corrida). Tasa: esta carpeta. Cada versión con sus propios parámetros elegidos por el mismo criterio de calibración. `episodios_por_anio` = episodios del tramo ÷ (días del tramo / 365,25). `eventos_detectados`: eventos de `eventos.csv` que empiezan en el tramo y en los que sonó la alerta de red. `pct_*`: % de días-centro en días normales (nominal 25 %, 10 % y 5 %). `dias_centro_normales`: días-centro con valor, corredor y peso válidos. `dias_sin_corredor`: días del tramo sin ningún centro válido (cuota_roja NaN; no pueden alertar).

Rachas de días sin corredor, 2019 a jul-2026 (iguales en las dos series, hay `assert`):

- conteo: ninguna
- tasa: 01-01-2019 a 24-03-2019 (83 días); 25-12-2020 a 28-05-2022 (520 días)

### total

| tramo | version | parametros | dias_alerta_red | episodios | episodios_por_anio | eventos_detectados | dias_sin_corredor | falsas_alarmas | oportunidad_media_dias | anios_con_alerta_antes_del_peak | dias_centro_normales | pct_bajo_q25 | pct_sobre_q90 | pct_sobre_q95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | conteo | q95, U = 0.15, D = 3 | 166 | 49 | 8.16 | 4 de 7 | 0 | 60 | 33.67 | 5 de 6 | 34543 | 30.39 | 15.38 | 10.62 |
| calibración 2019–2024 | tasa | q95, U = 0.25, D = 1 | 72 | 40 | 6.67 | 4 de 7 | 603 | 42 | 34 | 5 de 6 | 30255 | 27.97 | 11.04 | 6.81 |
| confirmación 2025–jul 2026 | conteo | q95, U = 0.15, D = 3 | 1 | 1 | 0.66 | 1 de 2 | 0 | 0 | 0 | 0 de 2 | 13626 | 30.68 | 8.35 | 4.58 |
| confirmación 2025–jul 2026 | tasa | q95, U = 0.25, D = 1 | 6 | 5 | 3.31 | 1 de 2 | 0 | 5 | 0 | 0 de 2 | 13556 | 26.39 | 8.90 | 4.77 |

### resp_0_4

| tramo | version | parametros | dias_alerta_red | episodios | episodios_por_anio | eventos_detectados | dias_sin_corredor | falsas_alarmas | oportunidad_media_dias | anios_con_alerta_antes_del_peak | dias_centro_normales | pct_bajo_q25 | pct_sobre_q90 | pct_sobre_q95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | conteo | q90, U = 0.15, D = 2 | 96 | 45 | 7.50 | 4 de 7 | 0 | 30 | 29.67 | 5 de 6 | 34543 | 40.67 | 6.37 | 3.64 |
| calibración 2019–2024 | tasa | q90, U = 0.15, D = 3 | 179 | 41 | 6.83 | 2 de 7 | 603 | 62 | 20.33 | 3 de 6 | 30255 | 32.67 | 11.82 | 7.46 |
| confirmación 2025–jul 2026 | conteo | q90, U = 0.15, D = 2 | 1 | 1 | 0.66 | 1 de 2 | 0 | 0 | 2.50 | 1 de 2 | 13626 | 39.30 | 2.45 | 1.12 |
| confirmación 2025–jul 2026 | tasa | q90, U = 0.15, D = 3 | 59 | 22 | 14.58 | 2 de 2 | 0 | 23 | 15.50 | 2 de 2 | 13556 | 29.86 | 11.57 | 6.90 |

### Comprobación por construcción, por año y tramo

% de días-centro en días normales bajo q25, sobre q90 (≥) y sobre q95 (≥). `n_dc`: días-centro normales válidos de cada versión. Archivo: `comprobacion_por_construccion.csv`.

#### total

| tramo | anio | n_dc_conteo | n_dc_tasa | bajo_q25_conteo | bajo_q25_tasa | sobre_q90_conteo | sobre_q90_tasa | sobre_q95_conteo | sobre_q95_tasa |
|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 8716 | 6688 | 26.14 | 30.01 | 16.91 | 11.24 | 12.04 | 7.09 |
| calibración 2019–2024 | 2020 | 1972 | 1972 | 29.82 | 33.62 | 13.03 | 9.48 | 8.62 | 5.53 |
| calibración 2019–2024 | 2021 | 0 | 0 | — | — | — | — | — | — |
| calibración 2019–2024 | 2022 | 7368 | 5208 | 35.26 | 29.09 | 19.58 | 14.32 | 14.71 | 10.27 |
| calibración 2019–2024 | 2023 | 8115 | 8115 | 32.37 | 27.95 | 11.77 | 9.03 | 7.58 | 5.18 |
| calibración 2019–2024 | 2024 | 8372 | 8272 | 28.73 | 24.29 | 14.14 | 11.16 | 8.98 | 6.32 |
| calibración 2019–2024 | todos | 34543 | 30255 | 30.39 | 27.97 | 15.38 | 11.04 | 10.62 | 6.81 |
| confirmación 2025–jul 2026 | 2025 | 9121 | 9051 | 31.01 | 27.27 | 8.87 | 8.37 | 5.07 | 4.45 |
| confirmación 2025–jul 2026 | 2026 | 4505 | 4505 | 30.03 | 24.64 | 7.30 | 9.97 | 3.60 | 5.42 |
| confirmación 2025–jul 2026 | todos | 13626 | 13556 | 30.68 | 26.39 | 8.35 | 8.90 | 4.58 | 4.77 |

#### resp_0_4

| tramo | anio | n_dc_conteo | n_dc_tasa | bajo_q25_conteo | bajo_q25_tasa | sobre_q90_conteo | sobre_q90_tasa | sobre_q95_conteo | sobre_q95_tasa |
|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 8716 | 6688 | 31.34 | 33.24 | 10.82 | 9.05 | 6.71 | 5.43 |
| calibración 2019–2024 | 2020 | 1972 | 1972 | 35.65 | 38.59 | 7.25 | 7.05 | 4.06 | 4.11 |
| calibración 2019–2024 | 2021 | 0 | 0 | — | — | — | — | — | — |
| calibración 2019–2024 | 2022 | 7368 | 5208 | 48.14 | 31.99 | 5.36 | 16.80 | 2.97 | 11.48 |
| calibración 2019–2024 | 2023 | 8115 | 8115 | 38.53 | 29.40 | 5.41 | 11.55 | 2.91 | 7.12 |
| calibración 2019–2024 | 2024 | 8372 | 8272 | 47.04 | 34.42 | 3.37 | 12.33 | 1.65 | 7.71 |
| calibración 2019–2024 | todos | 34543 | 30255 | 40.67 | 32.67 | 6.37 | 11.82 | 3.64 | 7.46 |
| confirmación 2025–jul 2026 | 2025 | 9121 | 9051 | 43.11 | 31.82 | 2.34 | 11.26 | 1.09 | 6.62 |
| confirmación 2025–jul 2026 | 2026 | 4505 | 4505 | 31.59 | 25.93 | 2.69 | 12.21 | 1.18 | 7.48 |
| confirmación 2025–jul 2026 | todos | 13626 | 13556 | 39.30 | 29.86 | 2.45 | 11.57 | 1.12 | 6.90 |

### Versión anticipada con la GRU (total)

| h | tramo | version | parametros | dias_alerta_real | dias_alerta_pronosticada | sensibilidad_% | especificidad_% | VPP_% | episodios_reales | episodios_primer_dia_pronosticado |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | calibración 2019–2024 | conteo | q95, U = 0.15, D = 3 | 166 | 87 | 45.20 | 99.40 | 86.20 | 49 | 8 |
| 1 | calibración 2019–2024 | tasa | q95, U = 0.25, D = 1 | 72 | 13 | 12.50 | 99.70 | 69.20 | 40 | 1 |
| 3 | calibración 2019–2024 | conteo | q95, U = 0.15, D = 3 | 166 | 74 | 35.50 | 99.30 | 79.70 | 49 | 6 |
| 3 | calibración 2019–2024 | tasa | q95, U = 0.25, D = 1 | 72 | 14 | 8.30 | 99.50 | 42.90 | 40 | 1 |
| 7 | calibración 2019–2024 | conteo | q95, U = 0.15, D = 3 | 166 | 58 | 27.10 | 99.40 | 77.60 | 49 | 4 |
| 7 | calibración 2019–2024 | tasa | q95, U = 0.25, D = 1 | 72 | 21 | 5.60 | 98.90 | 19 | 40 | 2 |
| 14 | calibración 2019–2024 | conteo | q95, U = 0.15, D = 3 | 166 | 53 | 21.10 | 99.10 | 66 | 49 | 2 |
| 14 | calibración 2019–2024 | tasa | q95, U = 0.25, D = 1 | 72 | 28 | 11.10 | 98.70 | 28.60 | 40 | 3 |
| 1 | confirmación 2025–jul 2026 | conteo | q95, U = 0.15, D = 3 | 1 | 0 | 0 | 100 | — | 1 | 0 |
| 1 | confirmación 2025–jul 2026 | tasa | q95, U = 0.25, D = 1 | 6 | 8 | 16.70 | 98.70 | 12.50 | 5 | 1 |
| 3 | confirmación 2025–jul 2026 | conteo | q95, U = 0.15, D = 3 | 1 | 1 | 0 | 99.80 | 0 | 1 | 0 |
| 3 | confirmación 2025–jul 2026 | tasa | q95, U = 0.25, D = 1 | 6 | 12 | 33.30 | 98.20 | 16.70 | 5 | 2 |
| 7 | confirmación 2025–jul 2026 | conteo | q95, U = 0.15, D = 3 | 1 | 0 | 0 | 100 | — | 1 | 0 |
| 7 | confirmación 2025–jul 2026 | tasa | q95, U = 0.25, D = 1 | 6 | 15 | 50 | 97.80 | 20 | 5 | 2 |
| 14 | confirmación 2025–jul 2026 | conteo | q95, U = 0.15, D = 3 | 1 | 1 | 0 | 99.80 | 0 | 1 | 0 |
| 14 | confirmación 2025–jul 2026 | tasa | q95, U = 0.25, D = 1 | 6 | 19 | 50 | 97.10 | 15.80 | 5 | 2 |


**Interpretación (grupo):** _pendiente_
