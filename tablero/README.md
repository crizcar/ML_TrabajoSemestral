# Tablero de la jefatura de urgencias

> **Copia** de `notas/tablero_jefatura/` (la fuente está fuera del repo). Se actualiza con `python copiar_al_repo.py` desde esa carpeta. El dashboard ejecutable está en `../dashboard/`. Las salidas grandes (entrenamientos de la GRU y predicciones, ~480 MB) no se versionan: se regeneran con `modal run modal_gru.py` y `python capa1_pronostico.py` (ver «Cómo correr todo»).

Trabajo del 2026-12-02. Está fuera del repo: no toca `Repo GH/` (hash verificado) ni mira el test reservado (desde el 06-07-2026). Todas las interpretaciones quedan `_pendiente_` para el grupo.

**Usuario:** la jefatura de cada urgencia del Gran Concepción. **Qué responde:** las opciones de uso que eligió el usuario.

| Opción | Pregunta | Estado | Dónde |
|---|---|---|---|
| 1 | ¿Cuántos pacientes vienen, y cuántos son respiratorios «de riesgo»? | **Lista** (4 series con la GRU final) | `capa1_pronostico.py`, `capa1_respiratorio.py` |
| 2 | ¿Lo de hoy se sale de lo normal en la red? (alerta) | **Lista** (2026-12-02): umbrales OMS, el método del MINSAL; sus deficiencias van a la presentación | `capa2_oms.py`; comparación: `capa2_alerta.py`, `capa2_corredor.py` |
| 4 | ¿Qué semanas del año son tranquilas o de riesgo? (vacaciones y capacitación) | **Lista** | `capa4_calendario.py` |
| — | Dashboard Streamlit (mapa real, 3 paletas) | **Construido**; rediseño visual en curso | `dashboard/` |

La opción 3 (pabellón y camas) no se eligió.

## Documentos para leer primero

- **`GRU_final.md`**: qué es la GRU final, qué modelos se entrenan y entre qué fechas (A, B, práctica, V1), y las fórmulas de la primera alerta. Está en español simple.
- **`investigacion_alerta/informe.md`**: qué define una alerta según la literatura y el MINSAL, con 30 fuentes y 3 candidatas. Lo hizo DeepSeek; Claude corrigió la cifra del CUSUM contra la tabla del NIST.
- **`plan_dashboard_codex.md`**: la especificación del dashboard.
- **`plan.md`**: el plan original de las capas y el registro de cambios.

## Archivos

| Archivo | Qué hace |
|---|---|
| `comun.py` | Carga y paneles por objetivo (`OBJETIVOS`: `total`, `resp_0_4`, `resp_65`, `resp_riesgo`), señal de régimen, feriados, variables y XGBoost (copiados de `Repo GH/Modelado_Diario.ipynb`). También tiene las fechas de cada modelo (`cortes()`). Las rutas se cambian con variables `TABLERO_*`, que usa el contenedor de Modal. |
| `gru.py` | La GRU final (celdas 32 y 34 del notebook), con solo los canales base y el objetivo como parámetro. Corre en el PC o la llama Modal. |
| `modal_gru.py` | Entrenamiento en Modal: GPU L4, volumen `tablero-jefatura-gru`, orquestador remoto. Retoma solo, saltando lo que ya existe. |
| `capa1_pronostico.py` | Total: verifica V1 contra el notebook, entrena XGBoost (anexo), calcula el ensamble y los errores, y genera el pronóstico vigente. |
| `capa1_respiratorio.py` | Respiratorio 0–4, 65+ y «de riesgo»: validación (A), pronóstico vigente (B) y errores. |
| `capa2_alerta.py` | Alerta v1: error del pronóstico fuera de su rango histórico en N centros durante D días. |
| `capa2_corredor.py` | Alerta v2: corredor endémico por centro (candidata 1 del informe). Con `--version conteo` (por defecto) o `--version tasa`. |
| `capa4_calendario.py` | Calendario de semanas tranquilas y de riesgo. |
| `dashboard/` | App Streamlit. Ver `dashboard/README.md`. |
| `copiar_al_repo.py` | Copia el código y las salidas chicas a `Repo GH/tablero/` (2026-12-03). Correr después de cambiar algo. |
| `obsoleto/` | `capa1_composicion.py`: la capa 1 con XGBoost por trimestre, reemplazada. Sus salidas `salidas/capa1/`, `bloques.csv` y `capa1.log` ya no se usan. |

## Cómo correr todo (desde esta carpeta, Git Bash, `export PYTHONIOENCODING=utf-8`)

1. **Entrenar la GRU** (las salidas ya existen; solo hace falta repetir si cambia algo). Hay dos opciones:
   - **Modal:**
     ```
     modal run modal_gru.py --prueba                       # prueba corta (~3 min)
     modal run --detach modal_gru.py                       # total: V1 → práctica y A → B (~15 min, <1 USD)
     modal run --detach modal_gru.py --etapa respiratorio  # 0–4, 65+ y de riesgo: A y B (~10 min)
     modal run modal_gru.py --etapa descargar              # bajar del volumen a salidas/
     ```
   - **En el PC (RTX 3050):** `python gru.py --todo` (~60–90 min) y `python gru.py --respiratorio`.
2. **Capa 1:** `python capa1_pronostico.py` (~1 min) y `python capa1_respiratorio.py` (~1 min).
3. **Capa 2:** `python capa2_alerta.py`, `python capa2_corredor.py` y `python capa2_corredor.py --version tasa` (segundos cada uno).
4. **Capa 4:** `python capa4_calendario.py` (~2 min).
5. **Dashboard:** `cd dashboard && python preparar_datos.py && streamlit run app.py`.
6. **Test reservado (ya usado el 2026-12-03, no repetir):** `modal run modal_gru.py --etapa test` y `python capa1_pronostico.py --test`.

## Decisiones del 2026-12-02

- **Modelo:**
  - El modelo es la **GRU final** (`Repo GH/resultados/modelos/gru_parametros.json`).
  - El ensamble 0,75 GRU + 0,25 XGBoost queda solo como **anexo**.
- **Modelos y fechas** (detalle en `GRU_final.md`):
  - **A** aprende hasta el 31-12-2024 y se valida del 01-01-2025 al 05-07-2026.
  - **B** aprende con todo hasta el 05-07-2026, con épocas fijas igual a la mediana de A. Es el que usa el dashboard.
  - **Práctica P2019…P2024:** uno por año, solo para calibrar la alerta.
  - **V1:** solo para verificar que el código copiado reproduce el notebook.
  - **Semillas:** 5 en todos.
- **Respiratorio:**
  - Misma GRU y mismos ajustes que el total, sin Optuna propio.
  - Las 4 series son total, 0–4, 65+ y «de riesgo» (0–4 + 65+, entrenada directo).
- **Alerta:**
  - El rango excluye los días no normales de la señal de régimen.
  - La regla que antes se llamaba «inicio del invierno» cae en marzo todos los años. Queda como **«Señal respiratoria 0–4 (nombre por definir)»**.
  - Se probó el **Candidato 1** (corredor endémico), primero con conteos y después con tasas (índice respecto del nivel anual del centro).

## Resultados (solo hechos)

### Pronóstico del total (GRU final)

- **Verificación V1:** WAPE 12,22 % contra 12,19 % del notebook; la diferencia mediana por fila es de 0,2 %.
- **Modelo B:** 10 épocas fijas. Las mejores épocas de A fueron 10, 7, 18, 25 y 8.
- **WAPE por modelo de práctica:** P2019 16,44 · P2020 35,80 · P2021 14,24 · P2022 15,42 · P2023 12,54 · P2024 12,09 · **A 10,84**.
- **Validación 2025–jul 2026**, WAPE en %:

  | Método | Todos los centros | Días peak |
  |---|---|---|
  | GRU final | 10,84 | 8,91 |
  | XGBoost (anexo) | 11,74 | 12,35 |
  | Ensamble (anexo) | 10,57 | 9,34 |
  | Mismo día de la semana | 14,92 | 12,43 |
  | t−364 | 16,75 | 15,12 |

  El notebook, reentrenando cada 3 meses, daba 10,71 %.

### Test reservado (06-07 → 27-09-2026), usado una sola vez el 2026-12-03

- **Cómo:** `modal run modal_gru.py --etapa test` vuelve a entrenar B igual (mismas semillas, 10 épocas fijas, L4) como corte `T` con los datos hasta el 27-09 cargados (`TABLERO_INCLUIR_TEST=1`), y pronostica cada día del 05-07 al 13-09 (+1…+14) sin reentrenar. `python capa1_pronostico.py --test` compara T con B (diferencia máxima 0,025 % en el origen 05-07: es el mismo modelo), entrena XGBoost hasta el 05-07 y mide. Salidas en `salidas/test/`.
- **Cobertura:** 99,7 % de los centro-días; 25.676 pares (origen, día, centro), 3.696 en días peak.

  | Método | Todos los centros | Días peak | Gran Concepción sumado |
  |---|---|---|---|
  | GRU final | **12,05** (val. 10,84) | **10,25** (8,91) | 6,92 (5,05) |
  | XGBoost (anexo) | 13,17 (11,74) | 13,45 (12,35) | 8,51 (5,77) |
  | Ensamble (anexo) | 11,84 (10,57) | 10,62 (9,34) | 6,71 (4,69) |
  | Mismo día de la semana | 15,93 (14,92) | 13,48 (12,43) | 9,73 (7,28) |
  | t−364 | 16,15 (16,75) | 13,09 (15,12) | 7,97 (7,31) |

- Desde aquí el modelo no se cambia. La interpretación la escribe el grupo.

### Pronóstico respiratorio (validación 2025–jul 2026), WAPE en %

| Serie | Por centro | Gran Concepción sumado | Días peak | Baseline mismo día (sumado) |
|---|---|---|---|---|
| 0–4 años | 40,45 | 14,40 | 47,87 (empata con el baseline; sesgo −47,7 %) | 22,08 |
| 65+ | 44,37 | 16,08 | 40,84 | 18,52 |
| De riesgo (directo) | 32,09 | 12,59 | 34,76 | 16,12 |
| De riesgo (suma de 0–4 y 65+, calculada a mano) | 31,8 | 11,8 | — | — |

- Por centro son pocos casos: unas 5, 4 y 9 atenciones al día.
- El error mínimo que deja el azar (simulación de Poisson) es de ~33 %, ~38 % y ~26 % por centro.
- Épocas de B: 4 (0–4), 3 (65+) y 9 (de riesgo).

### Alerta elegida: umbrales OMS (decisión del usuario, 2026-12-02)

- Se deja fijo el método que usa Chile (vigilancia ETI/IRAG del MINSAL, manual OMS 2013, anexo 8): curva epidémica promedio alineada por el peak, umbral de alerta = curva + 1,645 DE, umbral estacional = mediana de las medianas anuales. Semanal, red y por centro, series `total` y `resp_0_4`. Sin parámetros que calibrar.
- Colores: rojo ≥ umbral de alerta; amarillo ≥ curva promedio y ≥ umbral estacional; verde el resto.
- Confirmación (79 semanas, 2025 a jun-2026, red): total 2 rojo / 27 amarillo / 50 verde; resp 0–4 0 / 0 / 79. Calibración 2019–2024: total 5,6 % de semanas normales en rojo (nominal 5 %).
- Las deficiencias (rezago semanal, pocas temporadas limpias, peak que salta en el total, no ve caídas, saltos de nivel, resp 0–4 que cae 45 % de 2019 a 2025 y nunca alerta) se exponen en la presentación. El usuario pidió **no** poner nota sobre resp 0–4 en el dashboard.
- Detalle: `salidas/oms/resultados_oms.md`; encargo: `investigacion_alerta/encargo_oms.md`.

### Versiones anteriores de la alerta (quedan como comparación)

| Versión | Parámetros elegidos (2019/2020–2024) | Días de alerta 2025–jul 2026 | Nota |
|---|---|---|---|
| v1: error del pronóstico (`capa2_alerta.py`) | P95, N = 6, D = 2 | 0 | La elección la dominó la pandemia. Solo con días normales saldría P90, N = 4, D = 3 |
| v2: corredor por **conteos** | total q95, U = 0,15, D = 3 · resp. 0–4 q90, 0,15, 2 | total 1 · resp. 1 | Desfase de nivel: la referencia 2017–2019 era más alta |
| v2: corredor por **tasas** | total q95, U = 0,25, D = 1 · resp. 0–4 q90, 0,15, 3 | total 6 (5 falsas) · resp. 59 (14,6 episodios/año) | Corrige el desfase (bajo q25: 26 % y 30 %), pero queda **sin corredor** del 25-12-2020 al 28-05-2022 y no ve ómicron |

Detalle en `salidas/capa2_alerta.log`, `salidas/corredor/resultados_corredor.md` y `salidas/corredor_tasa/resultados_corredor_tasa.md` (sección 9: conteo vs tasa).

### Calendario (opción 4)

- **Gran Concepción:**
  - semanas tranquilas: 1–10, 29–31 y 50–52;
  - semanas de riesgo: 11–13, 20–24, 33 y 35–42.
- **Confirmación:** correlación 0,49 con 2024 y 0,77 con 2025.

## Costos de Modal (2026-12-02)

- **Uso:** 4 corridas (prueba, total, respiratorio y de riesgo) en GPU L4. En total fue bastante menos de 2 USD; el detalle está en *Usage* en modal.com.
- **Corrida del total:** https://modal.com/apps/ccardenasarellano/main/ap-DFUvXJx6scs7lIQohqezig
- **Logs:** `salidas/modal_*.log`.

## Hecho el 2026-12-02

- **Banda P10–P90 del respiratorio en validación:** `modal run --detach modal_gru.py --etapa respiratorio_practica` entrenó P2019…P2024 × 5 semillas para las 3 series (90 tareas, ~15 min). `capa1_respiratorio.py` las agrega a `predicciones_resp.parquet` solo para la banda; `errores_resp.csv` y el vigente quedaron byte-idénticos. Cobertura de la banda en los cortes A: 100 % (antes, 0 %).

- **Paleta única «Lila» de alto contraste** (elegida por el usuario): violeta `#5B47D6` (6,1:1), «normal» gris, «sobre» naranja y «bajo» azul; sin selector de paleta. Gráficos con bandas, líneas y ejes más marcados; cifras más grandes y oscuras. Tema de Streamlit en `.streamlit/config.toml` igualado.

## Descartado (2026-12-02, decisión del usuario)

- Escenario «emergencia sanitaria»: cambiar solo la señal de régimen contradice las atenciones normales que la GRU también ve, y una sola pandemia no permite validarlo.
- Días de elección: no se consideran.

## Pendiente

1. **Hospital de referencia** (2026-12-02): reemplaza al «más cercano en línea recta»; regla por Servicio de Salud y comuna en `dashboard/preparar_datos.py`. Es un supuesto, no el protocolo oficial de derivación.
2. Decidir si se borran `dashboard/.pruebas-deps/` (pytest, 16 MB) y `.pruebas-tmp/`.
3. **Nombre de la «Señal respiratoria 0–4».**
4. Las interpretaciones las escribe el grupo. El test reservado se gasta una sola vez, al final.
