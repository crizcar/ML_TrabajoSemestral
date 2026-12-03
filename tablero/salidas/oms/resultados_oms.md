# Alerta con los umbrales de la OMS: resultados

Generado por `capa2_oms.py`. Datos del 01-01-2017 al 05-07-2026; nada del test reservado (desde 06-07-2026). Encargo: `investigacion_alerta/encargo_oms.md`. Este archivo solo trae hechos; la interpretación la escribe el grupo.

## 1. Cómo se calculó

- **Fuente del método:** OMS, *Global Epidemiological Surveillance Standards for Influenza* (Ginebra, 2013). Capítulo 10, páginas 40–41 (en el PDF, 48–49), y anexo 8, páginas 67–71 (en el PDF, 75–79).
- **Curva epidémica promedio (anexo 8, pasos 1–3, páginas 67–68):** el peak de cada temporada de referencia es su semana de máximo anual; la semana objetivo es la mediana de esas semanas de peak (redondeada); cada temporada se corre para que su peak caiga en la semana objetivo, como la planilla del manual, y se descartan los valores que salen de las semanas 1 a 52; la curva promedio de cada semana es la media de las temporadas que caen en esa posición. No se aplicó el suavizado opcional de 4 semanas.
- **Umbral de alerta (anexo 8, página 69; capítulo 10, página 41):** `curva(w) + 1,645 × DE(w)`, con la desviación estándar entre temporadas (denominador n−1, como la fórmula del manual). El manual: «the upper 90% confidence interval will define the alert threshold» y «only 1 in 20 seasons should exceed this threshold». El 1,645 no se calibró.
- **Umbral estacional (anexo 8, página 71):** el manual pide «the annual median amplitude for the data being plotted»; el ejemplo usa la mediana anual de la proporción de positividad de años completos. Aquí: para cada temporada de referencia se toma la mediana de sus 52 semanas y el umbral es la mediana de esas medianas anuales. Si en vez de eso se toma la mediana de todos los valores semanales agrupados, la cifra cambia como máximo 20.3 % (total 0.3 %, respiratorio 0–4 20.3 %): en el respiratorio los años recientes tienen valores más bajos y pesan más en la mediana agrupada. Se usa la mediana de las medianas anuales, que es la que describe el manual.
- **Niveles:** rojo si el valor ≥ umbral de alerta; amarillo si el valor ≥ curva promedio y ≥ umbral estacional sin llegar a rojo; verde el resto; `sin línea` si la semana no tiene umbrales.
- **Temporada activa (columna aparte):** valor ≥ umbral estacional dos semanas seguidas. El manual dice «two to three weeks».
- **Series:** total (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4). **Niveles:** red (26 centros), red_24 (los 24 centros que existen desde 2017) y cada centro. **Semana:** ISO, de lunes a domingo, suma de los 7 días.
- **Temporadas de referencia del año Y:** años ISO anteriores a Y con al menos 90 % de días normales según `senal_regimen()` y con datos suficientes. Mínimo 3; si no, la semana queda sin línea.
- **Última semana completa:** 29-06-2026 a 05-07-2026.

## 2. Temporadas de referencia y semana objetivo

Solo la red. `n` es el número de temporadas que cumplen el 90 % de días normales; `picos` es la semana del máximo anual de cada una; `objetivo` es la mediana redondeada; `estacional` es el umbral estacional. 2019 no tiene líneas: solo hay 2 temporadas anteriores limpias (2017 y 2018) y el método exige 3.

### total

| anio | n_temporadas | temporadas | picos | objetivo | estacional |
|---|---|---|---|---|---|
| 2019 | 2 | 2017,2018 |  | — | — |
| 2020 | 3 | 2017,2018,2019 | 2017:38,2018:25,2019:34 | 34 | 23774 |
| 2021 | 3 | 2017,2018,2019 | 2017:38,2018:25,2019:34 | 34 | 23774 |
| 2022 | 3 | 2017,2018,2019 | 2017:38,2018:25,2019:34 | 34 | 23774 |
| 2023 | 3 | 2017,2018,2019 | 2017:38,2018:25,2019:34 | 34 | 23774 |
| 2024 | 4 | 2017,2018,2019,2023 | 2017:38,2018:25,2019:34,2023:18 | 30 | 23738.25 |
| 2025 | 5 | 2017,2018,2019,2023,2024 | 2017:38,2018:25,2019:34,2023:18,2024:17 | 25 | 23774 |
| 2026 | 6 | 2017,2018,2019,2023,2024,2025 | 2017:38,2018:25,2019:34,2023:18,2024:17,2025:43 | 30 | 23827 |

### resp_0_4

| anio | n_temporadas | temporadas | picos | objetivo | estacional |
|---|---|---|---|---|---|
| 2019 | 2 | 2017,2018 |  | — | — |
| 2020 | 3 | 2017,2018,2019 | 2017:26,2018:21,2019:33 | 26 | 1890 |
| 2021 | 3 | 2017,2018,2019 | 2017:26,2018:21,2019:33 | 26 | 1890 |
| 2022 | 3 | 2017,2018,2019 | 2017:26,2018:21,2019:33 | 26 | 1890 |
| 2023 | 3 | 2017,2018,2019 | 2017:26,2018:21,2019:33 | 26 | 1890 |
| 2024 | 4 | 2017,2018,2019,2023 | 2017:26,2018:21,2019:33,2023:20 | 24 | 1874.25 |
| 2025 | 5 | 2017,2018,2019,2023,2024 | 2017:26,2018:21,2019:33,2023:20,2024:33 | 26 | 1858.50 |
| 2026 | 6 | 2017,2018,2019,2023,2024,2025 | 2017:26,2018:21,2019:33,2023:20,2024:33,2025:23 | 25 | 1601 |

**Interpretación (grupo):** _pendiente_

## 3. Evaluación por tramo y año

Solo la red. `con línea` son las semanas con umbrales; `rojo`, `amarillo` y `verde` cuentan solo esas semanas. `normales` son las semanas con los 7 días normales, y `% rojo en normales` es el porcentaje que el manual espera cerca de 5 % (1 de cada 20 temporadas). Las semanas `sin línea` son 13 por año hasta 2023 y 9 en 2024: al correr las temporadas para alinear el peak, el comienzo y el final del año quedan con menos de 3 valores. En 2025 y 2026, con 5 y 6 temporadas, no hay semanas sin línea. 2019 no tiene ninguna porque solo hay 2 temporadas limpias anteriores.

### total · red

| tramo | año | semanas | con línea | rojo | amarillo | verde | sin línea | sin valor | temporada activa | normales | rojo en normales | % rojo en normales | umbral de alerta medio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 52 | 0 | 0 | 0 | 0 | 52 | 0 | 0 | 0 | 0 | — | — |
| calibración 2019–2024 | 2020 | 52 | 39 | 0 | 0 | 39 | 13 | 0 | 0 | 3 | 0 | 0 | 28211 |
| calibración 2019–2024 | 2021 | 52 | 39 | 0 | 0 | 39 | 13 | 0 | 0 | 0 | 0 | — | 28211 |
| calibración 2019–2024 | 2022 | 52 | 39 | 2 | 8 | 29 | 13 | 0 | 14 | 32 | 2 | 6.20 | 28211 |
| calibración 2019–2024 | 2023 | 52 | 39 | 1 | 16 | 22 | 13 | 0 | 19 | 35 | 1 | 2.90 | 28211 |
| calibración 2019–2024 | 2024 | 52 | 43 | 3 | 24 | 16 | 9 | 0 | 27 | 38 | 3 | 7.90 | 28069.60 |
| calibración 2019–2024 | todos | 312 | 199 | 6 | 48 | 145 | 113 | 0 | 60 | 108 | 6 | 5.60 | 28180.50 |
| confirmación 2025–jul 2026 | 2025 | 52 | 52 | 2 | 20 | 30 | 0 | 0 | 24 | 49 | 2 | 4.10 | 27899.70 |
| confirmación 2025–jul 2026 | 2026 | 27 | 27 | 0 | 7 | 20 | 0 | 0 | 6 | 25 | 0 | 0 | 27573.70 |
| confirmación 2025–jul 2026 | todos | 79 | 79 | 2 | 27 | 50 | 0 | 0 | 30 | 74 | 2 | 2.70 | 27788.30 |

### total · red_24

| tramo | año | semanas | con línea | rojo | amarillo | verde | sin línea | sin valor | temporada activa | normales | rojo en normales | % rojo en normales | umbral de alerta medio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 52 | 0 | 0 | 0 | 0 | 52 | 0 | 0 | 0 | 0 | — | — |
| calibración 2019–2024 | 2020 | 52 | 39 | 0 | 0 | 39 | 13 | 0 | 0 | 3 | 0 | 0 | 28211 |
| calibración 2019–2024 | 2021 | 52 | 39 | 0 | 0 | 39 | 13 | 0 | 0 | 0 | 0 | — | 28211 |
| calibración 2019–2024 | 2022 | 52 | 39 | 2 | 7 | 30 | 13 | 0 | 14 | 32 | 2 | 6.20 | 28211 |
| calibración 2019–2024 | 2023 | 52 | 39 | 0 | 12 | 27 | 13 | 0 | 10 | 35 | 0 | 0 | 28211 |
| calibración 2019–2024 | 2024 | 52 | 43 | 0 | 18 | 25 | 9 | 0 | 16 | 38 | 0 | 0 | 28017.20 |
| calibración 2019–2024 | todos | 312 | 199 | 2 | 37 | 160 | 113 | 0 | 40 | 108 | 2 | 1.90 | 28169.20 |
| confirmación 2025–jul 2026 | 2025 | 52 | 52 | 1 | 11 | 40 | 0 | 0 | 9 | 49 | 1 | 2 | 27436.40 |
| confirmación 2025–jul 2026 | 2026 | 27 | 27 | 0 | 5 | 22 | 0 | 0 | 2 | 25 | 0 | 0 | 27160.30 |
| confirmación 2025–jul 2026 | todos | 79 | 79 | 1 | 16 | 62 | 0 | 0 | 11 | 74 | 1 | 1.40 | 27342.10 |

### resp_0_4 · red

| tramo | año | semanas | con línea | rojo | amarillo | verde | sin línea | sin valor | temporada activa | normales | rojo en normales | % rojo en normales | umbral de alerta medio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 52 | 0 | 0 | 0 | 0 | 52 | 0 | 0 | 0 | 0 | — | — |
| calibración 2019–2024 | 2020 | 52 | 40 | 0 | 0 | 40 | 12 | 0 | 0 | 7 | 0 | 0 | 2923.40 |
| calibración 2019–2024 | 2021 | 52 | 40 | 0 | 0 | 40 | 12 | 0 | 0 | 0 | 0 | — | 2923.40 |
| calibración 2019–2024 | 2022 | 52 | 40 | 0 | 1 | 39 | 12 | 0 | 3 | 30 | 0 | 0 | 2923.40 |
| calibración 2019–2024 | 2023 | 52 | 40 | 2 | 1 | 37 | 12 | 0 | 5 | 36 | 2 | 5.60 | 2923.40 |
| calibración 2019–2024 | 2024 | 52 | 47 | 0 | 0 | 47 | 5 | 0 | 0 | 42 | 0 | 0 | 2741.50 |
| calibración 2019–2024 | todos | 312 | 207 | 2 | 2 | 203 | 105 | 0 | 8 | 115 | 2 | 1.70 | 2882.10 |
| confirmación 2025–jul 2026 | 2025 | 52 | 52 | 0 | 0 | 52 | 0 | 0 | 0 | 49 | 0 | 0 | 2598.60 |
| confirmación 2025–jul 2026 | 2026 | 27 | 27 | 0 | 0 | 27 | 0 | 0 | 0 | 25 | 0 | 0 | 2622.60 |
| confirmación 2025–jul 2026 | todos | 79 | 79 | 0 | 0 | 79 | 0 | 0 | 0 | 74 | 0 | 0 | 2606.80 |

### resp_0_4 · red_24

| tramo | año | semanas | con línea | rojo | amarillo | verde | sin línea | sin valor | temporada activa | normales | rojo en normales | % rojo en normales | umbral de alerta medio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calibración 2019–2024 | 2019 | 52 | 0 | 0 | 0 | 0 | 52 | 0 | 0 | 0 | 0 | — | — |
| calibración 2019–2024 | 2020 | 52 | 40 | 0 | 0 | 40 | 12 | 0 | 0 | 7 | 0 | 0 | 2923.40 |
| calibración 2019–2024 | 2021 | 52 | 40 | 0 | 0 | 40 | 12 | 0 | 0 | 0 | 0 | — | 2923.40 |
| calibración 2019–2024 | 2022 | 52 | 40 | 0 | 1 | 39 | 12 | 0 | 3 | 30 | 0 | 0 | 2923.40 |
| calibración 2019–2024 | 2023 | 52 | 40 | 1 | 2 | 37 | 12 | 0 | 4 | 36 | 1 | 2.80 | 2923.40 |
| calibración 2019–2024 | 2024 | 52 | 47 | 0 | 0 | 47 | 5 | 0 | 0 | 42 | 0 | 0 | 2760.70 |
| calibración 2019–2024 | todos | 312 | 207 | 1 | 3 | 203 | 105 | 0 | 7 | 115 | 1 | 0.90 | 2886.50 |
| confirmación 2025–jul 2026 | 2025 | 52 | 52 | 0 | 0 | 52 | 0 | 0 | 0 | 49 | 0 | 0 | 2609.80 |
| confirmación 2025–jul 2026 | 2026 | 27 | 27 | 0 | 0 | 27 | 0 | 0 | 0 | 25 | 0 | 0 | 2619.70 |
| confirmación 2025–jul 2026 | todos | 79 | 79 | 0 | 0 | 79 | 0 | 0 | 0 | 74 | 0 | 0 | 2613.20 |


**Interpretación (grupo):** _pendiente_

## 4. Eventos de `salidas/eventos.csv`

`primera semana` es la primera semana en rojo o amarillo que se cruza con el evento; `semanas respecto al inicio` es (lunes de esa semana − inicio) ÷ 7, y `días hasta conocer la alerta` es hasta el domingo, que es cuando la semana está completa. `corredor` es la regla diaria de `capa2_corredor.py` leída de su propia salida (llega a sonar hasta 21 días antes del inicio).

### total

| evento | inicio | fin | esperado | detecta_rojo_o_amarillo | color_primera | primera_semana | semanas_respecto_inicio | dias_hasta_fin_de_la_semana | detecta_rojo | primera_roja | semanas_respecto_inicio_rojo | regla_anterior_detecto | corredor_detecto | corredor_dias_respecto_inicio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pandemia: caída | 2020-03-16 | 2020-04-30 | bajo | no | — | — | — | — | no | — | — | sí | no | — |
| Ómicron: alza | 2022-01-01 | 2022-02-28 | sobre | no | — | — | — | — | no | — | — | sí | sí | 11 |
| Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | 2020-03-16 | sobre | no | — | — | — | — | no | — | — | no | no | — |
| Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | 2021-11-07 | sobre | no | — | — | — | — | no | — | — | no | no | — |
| Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | 2022-05-16 | sobre | sí | amarillo | 2022-03-14 | -0.10 | 5 | no | — | — | no | sí | -21 |
| Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | 2023-05-20 | sobre | sí | amarillo | 2023-03-13 | 0.30 | 8 | no | — | — | no | sí | 6 |
| Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | 2024-08-20 | sobre | sí | amarillo | 2024-03-11 | -0.10 | 5 | no | — | — | no | sí | 35 |
| Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | 2025-06-10 | sobre | sí | amarillo | 2025-03-17 | 0.70 | 11 | sí | 2025-04-21 | 5.70 | no | sí | 13 |
| Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | 2026-06-16 | sobre | sí | amarillo | 2026-03-16 | 0.70 | 11 | no | — | — | no | no | — |

### resp_0_4

| evento | inicio | fin | esperado | detecta_rojo_o_amarillo | color_primera | primera_semana | semanas_respecto_inicio | dias_hasta_fin_de_la_semana | detecta_rojo | primera_roja | semanas_respecto_inicio_rojo | regla_anterior_detecto | corredor_detecto | corredor_dias_respecto_inicio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pandemia: caída | 2020-03-16 | 2020-04-30 | bajo | no | — | — | — | — | no | — | — | sí | no | — |
| Ómicron: alza | 2022-01-01 | 2022-02-28 | sobre | no | — | — | — | — | no | — | — | sí | sí | 37 |
| Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | 2020-03-16 | sobre | no | — | — | — | — | no | — | — | no | no | — |
| Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | 2021-11-07 | sobre | no | — | — | — | — | no | — | — | no | no | — |
| Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | 2022-05-16 | sobre | sí | amarillo | 2022-05-09 | 7.90 | 61 | no | — | — | no | sí | 35 |
| Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | 2023-05-20 | sobre | sí | rojo | 2023-05-01 | 7.30 | 57 | sí | 2023-05-01 | 7.30 | no | sí | 29 |
| Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | 2024-08-20 | sobre | no | — | — | — | — | no | — | — | no | sí | 138 |
| Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | 2025-06-10 | sobre | no | — | — | — | — | no | — | — | no | no | — |
| Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | 2026-06-16 | sobre | no | — | — | — | — | no | — | — | no | sí | 89 |


**Interpretación (grupo):** _pendiente_

## 5. respiratorio 0–4: primeras señales antes del peak anual

`semanas antes del peak` se mide desde el lunes de la primera semana en color (amarillo o rojo) del año hasta el lunes de la semana del máximo anual.

| año | semana del peak | peak_fecha | peak_valor | peak_color | n_amarillo_anio | n_rojo_anio | primer_amarillo_o_rojo | semanas antes del peak (amarillo o rojo) | primer_rojo | semanas antes del peak (rojo) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2019 | 33 | 2019-08-12 | 2870 | sin_linea | 0 | 0 | — | — | — | — |
| 2020 | 11 | 2020-03-09 | 1296 | verde | 0 | 0 | — | — | — | — |
| 2021 | 44 | 2021-11-01 | 1209 | verde | 0 | 0 | — | — | — | — |
| 2022 | 19 | 2022-05-09 | 2305 | amarillo | 1 | 0 | — | — | — | — |
| 2023 | 20 | 2023-05-15 | 2965 | amarillo | 1 | 2 | 2023-05-01 | 2 | 2023-05-01 | 2 |
| 2024 | 33 | 2024-08-12 | 1821 | verde | 0 | 0 | — | — | — | — |
| 2025 | 23 | 2025-06-02 | 1546 | verde | 0 | 0 | — | — | — | — |
| 2026 | 24 | 2026-06-08 | 1397 | verde | 0 | 0 | — | — | — | — |


**Interpretación (grupo):** _pendiente_

## 6. Prueba de estrés: pandemia

Las ventanas se cortan en semanas completas. `pct bajo la curva` es el porcentaje de semanas con línea cuyo valor quedó bajo la curva promedio (la caída); `pct bajo el límite inferior 90 %` usa `curva − 1,645 × DE`, el límite inferior que el capítulo 10 menciona y que la regla de 3 colores no usa.

| serie | tramo | ventana | semanas | semanas_con_linea | rojo | amarillo | verde | sin_linea | pct_bajo_curva | pct_bajo_limite_inferior | valor_sobre_curva_medio | temporada_activa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | caída 16-03 a 30-06-2020 | 16-03-2020 a 30-06-2020 | 16 | 16 | 0 | 0 | 16 | 0 | 100 | 100 | 0.40 | 0 |
| total | 2020 | 01-01-2020 a 31-12-2020 | 52 | 39 | 0 | 0 | 39 | 13 | 100 | 97.40 | 0.49 | 0 |
| total | 2021 | 01-01-2021 a 31-12-2021 | 52 | 39 | 0 | 0 | 39 | 13 | 100 | 84.60 | 0.72 | 0 |
| total | 2022 ene–abr | 01-01-2022 a 30-04-2022 | 18 | 8 | 0 | 1 | 7 | 10 | 62.50 | 0 | 0.94 | 3 |
| resp_0_4 | caída 16-03 a 30-06-2020 | 16-03-2020 a 30-06-2020 | 16 | 16 | 0 | 0 | 16 | 0 | 100 | 93.80 | 0.06 | 0 |
| resp_0_4 | 2020 | 01-01-2020 a 31-12-2020 | 52 | 40 | 0 | 0 | 40 | 12 | 100 | 82.50 | 0.12 | 0 |
| resp_0_4 | 2021 | 01-01-2021 a 31-12-2021 | 52 | 40 | 0 | 0 | 40 | 12 | 100 | 75 | 0.19 | 0 |
| resp_0_4 | 2022 ene–abr | 01-01-2022 a 30-04-2022 | 18 | 12 | 0 | 0 | 12 | 6 | 100 | 8.30 | 0.56 | 0 |


**Interpretación (grupo):** _pendiente_

## 7. Comparación con las otras reglas

Cada regla con su propia salida, pasada a semanas (una semana tiene alerta si algún día tiene alerta). `semanas con regla` descuenta las semanas sin datos de la regla. `misma regla` cuenta los eventos con la definición de este informe (alerta roja o amarilla dentro del evento, de inicio a fin); `propio` es lo que la regla informa en su propio archivo.

| serie | metodo | cadencia | tramo | semanas | semanas con regla | semanas con alerta | % semanas | eventos en el tramo | eventos detectados (misma regla) | eventos detectados (propio) |
|---|---|---|---|---|---|---|---|---|---|---|
| total | v1 (error del pronóstico) | diaria | calibración 2019–2024 | 312 | 260 | 20 | 7.70 | 7 | 4 | 2 |
| total | v1 (error del pronóstico) | diaria | confirmación 2025–jul 2026 | 79 | 79 | 0 | 0 | 2 | 0 | 0 |
| total | corredor de conteos, rojo | diaria | calibración 2019–2024 | 312 | 312 | 59 | 18.90 | 7 | 4 | 4 |
| total | corredor de conteos, rojo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 1 | 1.30 | 2 | 1 | 1 |
| total | corredor de conteos, rojo o amarillo | diaria | calibración 2019–2024 | 312 | 312 | 265 | 84.90 | 7 | 7 | — |
| total | corredor de conteos, rojo o amarillo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 74 | 93.70 | 2 | 2 | — |
| total | corredor de tasas, rojo | diaria | calibración 2019–2024 | 312 | 228 | 39 | 17.10 | 7 | 3 | — |
| total | corredor de tasas, rojo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 5 | 6.30 | 2 | 1 | — |
| total | corredor de tasas, rojo o amarillo | diaria | calibración 2019–2024 | 312 | 228 | 178 | 78.10 | 7 | 4 | — |
| total | corredor de tasas, rojo o amarillo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 73 | 92.40 | 2 | 2 | — |
| total | OMS, rojo | semanal | calibración 2019–2024 | 312 | 312 | 6 | 1.90 | 7 | 0 | — |
| total | OMS, rojo | semanal | confirmación 2025–jul 2026 | 79 | 79 | 2 | 2.50 | 2 | 1 | — |
| total | OMS, rojo o amarillo | semanal | calibración 2019–2024 | 312 | 312 | 54 | 17.30 | 7 | 3 | — |
| total | OMS, rojo o amarillo | semanal | confirmación 2025–jul 2026 | 79 | 79 | 29 | 36.70 | 2 | 2 | — |
| resp_0_4 | corredor de conteos, rojo | diaria | calibración 2019–2024 | 312 | 312 | 47 | 15.10 | 7 | 4 | 4 |
| resp_0_4 | corredor de conteos, rojo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 1 | 1.30 | 2 | 1 | 1 |
| resp_0_4 | corredor de conteos, rojo o amarillo | diaria | calibración 2019–2024 | 312 | 312 | 210 | 67.30 | 7 | 7 | — |
| resp_0_4 | corredor de conteos, rojo o amarillo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 66 | 83.50 | 2 | 2 | — |
| resp_0_4 | corredor de tasas, rojo | diaria | calibración 2019–2024 | 312 | 228 | 50 | 21.90 | 7 | 2 | — |
| resp_0_4 | corredor de tasas, rojo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 24 | 30.40 | 2 | 2 | — |
| resp_0_4 | corredor de tasas, rojo o amarillo | diaria | calibración 2019–2024 | 312 | 228 | 181 | 79.40 | 7 | 4 | — |
| resp_0_4 | corredor de tasas, rojo o amarillo | diaria | confirmación 2025–jul 2026 | 79 | 79 | 79 | 100 | 2 | 2 | — |
| resp_0_4 | OMS, rojo | semanal | calibración 2019–2024 | 312 | 312 | 2 | 0.60 | 7 | 1 | — |
| resp_0_4 | OMS, rojo | semanal | confirmación 2025–jul 2026 | 79 | 79 | 0 | 0 | 2 | 0 | — |
| resp_0_4 | OMS, rojo o amarillo | semanal | calibración 2019–2024 | 312 | 312 | 4 | 1.30 | 7 | 2 | — |
| resp_0_4 | OMS, rojo o amarillo | semanal | confirmación 2025–jul 2026 | 79 | 79 | 0 | 0 | 2 | 0 | — |


**Interpretación (grupo):** _pendiente_

## 8. Deficiencias, con cifras

### 8.1 Rezago: la regla mira semanas completas

`días del corredor` es su primera alerta diaria (llega a sonar hasta 21 días antes del inicio); `días del OMS` es el domingo de la primera semana en color, que es cuando la semana queda completa y la alerta se puede leer. Solo eventos «sobre». La diferencia es en días: positivo = el OMS llega después que el corredor. La media usa solo los eventos que las dos reglas detectaron.

| serie | evento | inicio | corredor_detecto | días del corredor | el OMS detecta | días del OMS | diferencia (días) |
|---|---|---|---|---|---|---|---|
| total | Ómicron: alza | 2022-01-01 | sí | 11 | no | — | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | no | — | no | — | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | no | — | no | — | — |
| total | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sí | -21 | sí | 5 | 26 |
| total | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sí | 6 | sí | 8 | 2 |
| total | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sí | 35 | sí | 5 | -30 |
| total | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | sí | 13 | sí | 11 | -2 |
| total | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | no | — | sí | 11 | — |
| resp_0_4 | Ómicron: alza | 2022-01-01 | sí | 37 | no | — | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2020 | 2020-03-12 | no | — | no | — | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2021 | 2021-03-20 | no | — | no | — | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2022 | 2022-03-15 | sí | 35 | sí | 61 | 26 |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2023 | 2023-03-11 | sí | 29 | sí | 57 | 28 |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2024 | 2024-03-12 | sí | 138 | no | — | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2025 | 2025-03-12 | no | — | no | — | — |
| resp_0_4 | Señal respiratoria 0–4 (nombre por definir) 2026 | 2026-03-11 | sí | 89 | no | — | — |

| serie | eventos | detectados por el OMS | detectados por el corredor | diferencia media (días) |
|---|---|---|---|---|
| resp_0_4 | 8 | 2 | 5 | 27 |
| total | 8 | 5 | 5 | -1 |


**Interpretación (grupo):** _pendiente_

### 8.2 Pocas temporadas limpias

Temporadas de referencia por año (ver también la sección 2).

| serie | año | n_temporadas | temporadas |
|---|---|---|---|
| total | 2019 | 2 | 2017,2018 |
| total | 2020 | 3 | 2017,2018,2019 |
| total | 2021 | 3 | 2017,2018,2019 |
| total | 2022 | 3 | 2017,2018,2019 |
| total | 2023 | 3 | 2017,2018,2019 |
| total | 2024 | 4 | 2017,2018,2019,2023 |
| total | 2025 | 5 | 2017,2018,2019,2023,2024 |
| total | 2026 | 6 | 2017,2018,2019,2023,2024,2025 |
| resp_0_4 | 2019 | 2 | 2017,2018 |
| resp_0_4 | 2020 | 3 | 2017,2018,2019 |
| resp_0_4 | 2021 | 3 | 2017,2018,2019 |
| resp_0_4 | 2022 | 3 | 2017,2018,2019 |
| resp_0_4 | 2023 | 3 | 2017,2018,2019 |
| resp_0_4 | 2024 | 4 | 2017,2018,2019,2023 |
| resp_0_4 | 2025 | 5 | 2017,2018,2019,2023,2024 |
| resp_0_4 | 2026 | 6 | 2017,2018,2019,2023,2024,2025 |

Efecto de usar 3 en vez de 5 temporadas (solo se puede comparar en 2025 y 2026, los únicos años con 5 o más). `pct diferencia del umbral` es |umbral(3) − umbral(5)| ÷ umbral(5), por semana; la última columna es el % de semanas del año cuyo color cambia.

| serie | año | diferencia máxima del umbral (%) | diferencia media del umbral (%) | semanas con otro color (%) |
|---|---|---|---|---|
| resp_0_4 | 2025 | 42.50 | 14.80 | 32.70 |
| resp_0_4 | 2026 | 66.80 | 30 | 11.10 |
| total | 2025 | 28.20 | 8.30 | 53.80 |
| total | 2026 | 25.20 | 10.40 | 22.20 |


**Interpretación (grupo):** _pendiente_

### 8.3 Alineación por peak con dos peaks al año

Semana y mes del máximo anual de cada temporada (el total tiene dos alzas, una en otoño y otra en primavera), y semana objetivo que resulta para cada año evaluado (la mediana de los peaks de sus temporadas de referencia).

| serie | año | mes del peak | semana del peak | semana objetivo |
|---|---|---|---|---|
| resp_0_4 | 2017 | junio | 26 | — |
| resp_0_4 | 2018 | mayo | 21 | — |
| resp_0_4 | 2019 | agosto | 33 | — |
| resp_0_4 | 2020 | marzo | 11 | 26 |
| resp_0_4 | 2021 | noviembre | 44 | 26 |
| resp_0_4 | 2022 | mayo | 19 | 26 |
| resp_0_4 | 2023 | mayo | 20 | 26 |
| resp_0_4 | 2024 | agosto | 33 | 24 |
| resp_0_4 | 2025 | junio | 23 | 26 |
| resp_0_4 | 2026 | junio | 24 | 25 |
| total | 2017 | septiembre | 38 | — |
| total | 2018 | junio | 25 | — |
| total | 2019 | agosto | 34 | — |
| total | 2020 | marzo | 11 | 34 |
| total | 2021 | noviembre | 46 | 34 |
| total | 2022 | octubre | 42 | 34 |
| total | 2023 | mayo | 18 | 34 |
| total | 2024 | abril | 17 | 30 |
| total | 2025 | octubre | 43 | 25 |
| total | 2026 | junio | 24 | 30 |


**Interpretación (grupo):** _pendiente_

### 8.4 No ve caídas

Ventana de la caída: 16-03 a 30-06-2020 (las semanas completas que tocan esa ventana), red. «Bajo la curva» es el porcentaje de semanas con línea cuyo valor quedó bajo la curva promedio; «bajo el límite inferior» usa `curva − 1,645 × DE`, el límite inferior que el capítulo 10 menciona y que la regla de 3 colores no usa.

| serie | rojo | amarillo | verde | semanas bajo la curva (%) | semanas bajo el límite inferior (%) |
|---|---|---|---|---|---|
| resp_0_4 | 0 | 0 | 16 | 100 | 93.80 |
| total | 0 | 0 | 16 | 100 | 100 |


**Interpretación (grupo):** _pendiente_

### 8.5 Cambios de nivel de la red y de los centros

**Red con 26 centros contra los 24 que existen desde 2017.**

| serie | umbral: diferencia máxima (%) | umbral: diferencia media (%) | valor semanal: diferencia media (%) | semanas con otro color |
|---|---|---|---|---|
| resp_0_4 | 2.93 | 0.37 | 4.04 | 1 |
| total | 11.80 | 1 | 3.72 | 34 |

**Centros con saltos (serie total).** El nivel del centro cambia y la referencia sigue siendo la de los años anteriores. La fecha del cambio es la conocida del proyecto: 16-03-2020 en San Pedro (caída de la pandemia) y 01-01-2024 en Chiguayante (su parte del total pasa de 4,7 % a 7,8 % entre 2023 y 2024). No se estima con un algoritmo, porque la estacionalidad se confunde con un salto. San Pedro no tiene líneas antes del cambio (2019 no tiene temporadas suficientes), así que de su caída solo se ve el después.

| centro | año | semanas | con línea | valor medio | curva media | valor/curva | rojo | amarillo | verde | sin línea |
|---|---|---|---|---|---|---|---|---|---|---|
| 18-913 | 2019 | 52 | 0 | 1431.40 | — | — | 0 | 0 | 0 | 52 |
| 18-913 | 2020 | 52 | 35 | 749.90 | 1519.70 | 0.42 | 0 | 0 | 35 | 17 |
| 18-913 | 2021 | 52 | 35 | 724.50 | 1519.70 | 0.49 | 0 | 0 | 35 | 17 |
| 18-913 | 2022 | 52 | 35 | 911.20 | 1519.70 | 0.62 | 0 | 0 | 35 | 17 |
| 18-913 | 2023 | 52 | 35 | 888.70 | 1519.70 | 0.60 | 0 | 0 | 35 | 17 |
| 18-913 | 2024 | 52 | 35 | 891.40 | 1366.10 | 0.68 | 0 | 0 | 35 | 17 |
| 18-913 | 2025 | 52 | 52 | 878.90 | 1250 | 0.71 | 0 | 0 | 52 | 0 |
| 18-913 | 2026 | 27 | 27 | 865.90 | 1251.40 | 0.70 | 0 | 0 | 27 | 0 |
| 18-912 | 2019 | 52 | 0 | 1302.40 | — | — | 0 | 0 | 0 | 52 |
| 18-912 | 2020 | 52 | 52 | 819.70 | 1185.50 | 0.71 | 4 | 4 | 44 | 0 |
| 18-912 | 2021 | 52 | 52 | 1517.80 | 1185.50 | 1.29 | 32 | 15 | 5 | 0 |
| 18-912 | 2022 | 52 | 52 | 968.60 | 1185.50 | 0.82 | 2 | 3 | 47 | 0 |
| 18-912 | 2023 | 52 | 52 | 1012.80 | 1185.50 | 0.85 | 0 | 2 | 50 | 0 |
| 18-912 | 2024 | 52 | 52 | 1720.70 | 1142.30 | 1.51 | 46 | 6 | 0 | 0 |
| 18-912 | 2025 | 52 | 52 | 1678.50 | 1197.20 | 1.41 | 37 | 14 | 1 | 0 |
| 18-912 | 2026 | 27 | 27 | 1577.10 | 1115.90 | 1.42 | 24 | 3 | 0 | 0 |

Las 26 semanas antes y después de esas fechas:

| centro | ventana | rojo | amarillo | verde | sin línea | valor medio | valor / curva |
|---|---|---|---|---|---|---|---|
| 18-912 | 18-912 2024 antes | 0 | 2 | 24 | 0 | 1091.20 | 0.90 |
| 18-912 | 18-912 2024 después | 22 | 4 | 0 | 0 | 1666.40 | 1.52 |
| 18-913 | 18-913 2020 antes | 0 | 0 | 0 | 26 | 1273.70 | — |
| 18-913 | 18-913 2020 después | 0 | 0 | 20 | 6 | 622.40 | 0.42 |


**Interpretación (grupo):** _pendiente_

### 8.6 No mira el futuro ni la capacidad

Es reactivo: mira semanas completas ya ocurridas y no usa capacidad (box, camas, turnos). Ver `investigacion_alerta/informe.md`, secciones 3.2 y 4.

### 8.7 Conteos sin denominador

Se comparan conteos semanales, no tasas por 100.000 habitantes como en la vigilancia centinela del MINSAL; un cambio de población o de derivaciones mueve el valor sin cambiar el riesgo.

## 9. Supuestos

1. **2017 sin señal de régimen:** sus días son NaN y se tratan como normales (lo pide el encargo), así que 2017 cuenta como temporada limpia.
2. **Semana 53:** solo 2020 tiene 53 semanas ISO. Se descarta esa semana en todos los cálculos. Sumarla a la 52 daría un valor de 14 días y rompería la escala semanal (el corredor diario sí la agrupa con la 52).
3. **Semana objetivo:** la mediana de las semanas de peak se redondea con `piso(mediana + 0,5)`. Con un número par de temporadas la mediana cae entre dos semanas.
4. **Semanas sin línea:** una posición tiene curva y umbral solo si al menos 3 temporadas aportan un valor ahí después del corrimiento. Si no, el color es `sin línea`.
5. **Semana normal:** los 7 días son normales según `senal_regimen()`. Una sola jornada anómala saca la semana de la comparación.
6. **«Sobre» el umbral:** se implementó como ≥, igual que la definición de los colores.
7. **Curva sin suavizar:** el manual permite una media móvil de 4 semanas; no se usó.
8. **Centros:** una semana cuenta solo si el centro tiene dato los 7 días. Hay centros con días sin dato (hasta 36 días sueltos en 19-807); esas semanas quedan `sin valor`.
9. **Umbral estacional:** mediana de las medianas anuales de las temporadas de referencia. Es la lectura del ejemplo del manual. La alternativa (mediana de todos los valores semanales agrupados) cambia la cifra hasta 20.3 % en el respiratorio 0–4 y casi nada en el total.
10. **Sin test reservado:** no se usó ningún dato desde el 06-07-2026; hay `assert`.

## 10. Archivos (salidas/oms/)

| Archivo | Contenido |
|---|---|
| `lineas_semanales.parquet` | serie, nivel de cálculo, semana de inicio, año y semana ISO, valor, curva promedio, umbral de alerta, umbral estacional, temporadas que aportan a la semana, color y temporada activa |
| `evaluacion_oms.csv` | por serie, nivel (red y red_24), tramo y año: semanas por color, temporada activa, semanas normales y % sobre el umbral de alerta |
| `deficiencias_oms.csv` | una fila por cifra de las 7 deficiencias |
| `eventos_oms.csv` | los eventos con la primera semana en color y el corredor al lado |
| `picos_oms.csv` | resp_0_4: semana del peak y primeras señales antes del peak |
| `pandemia_oms.csv` | colores y caída en las ventanas de la pandemia |
| `comparacion_oms.csv` | v1, corredor por conteos, corredor por tasas y OMS, en semanas |
| `temporadas_referencia.csv` | temporadas usadas, peaks y semana objetivo por año |
| `resumen_centros_oms.csv` | color y temporada activa por centro y tramo |
| `control_total.png` | gráfico de control de la red, 2023–2026 |
| `control_resp_0_4.png` | ídem para el respiratorio 0–4 |
| `resultados_oms.md` | este informe |
