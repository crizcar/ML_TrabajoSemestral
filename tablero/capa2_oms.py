"""Capa 2: alerta con los umbrales de la OMS, el método que usa el MINSAL.

Encargo: investigacion_alerta/encargo_oms.md. Solo hechos; la interpretación la escribe el grupo.

MÉTODO (Organización Mundial de la Salud, *Global Epidemiological Surveillance Standards for
Influenza*, Ginebra, 2013; capítulo 10, páginas 40–41, y anexo 8, páginas 67–71; en el PDF son las
páginas 48–49 y 75–79):

1. Curva epidémica promedio, alineada por el peak (anexo 8, pasos 1–3, páginas 67–68; capítulo 10,
   página 41: «creating an average curve centred around the median week of peak transmission for
   several years»):
   - el peak de cada temporada de referencia es su semana de máximo anual;
   - la semana objetivo es la mediana de esas semanas de peak, redondeada a la semana entera;
   - cada temporada se corre para que su peak caiga en la semana objetivo, igual que la planilla del
     manual («pasting each year's data in a column ... with their peaks falling in the same row»);
     los valores que salen del rango 1–52 se descartan;
   - la curva promedio de la posición w es la media de las temporadas en esa posición. El manual
     permite suavizarla con una media móvil de 4 semanas; aquí no se suaviza.
2. Umbral de alerta (anexo 8, página 69, fórmula de la varianza con denominador n−1; capítulo 10,
   página 41): `umbral(w) = media(w) + 1,645 · DE(w)`, con la DE entre temporadas. El manual: «el
   límite superior del intervalo de confianza de 90 % define el umbral de alerta» y «solo 1 de cada
   20 temporadas debería superarlo a lo largo de toda la temporada».
3. Umbral estacional (anexo 8, página 71): «a simple method that results in a numeric value is to
   calculate the annual median amplitude for the data being plotted»; el ejemplo del manual usa «the
   annual median proportion positivity» de un año completo. Aquí: para cada temporada de referencia
   se toma la mediana de sus semanas (año completo) y el umbral es la mediana de esas medianas
   anuales (equivale a la mediana de todos los valores semanales de la referencia). Hay transmisión
   sostenida cuando el valor supera ese umbral durante 2–3 semanas; aquí se exigen 2 seguidas.

Niveles: rojo si el valor ≥ umbral de alerta; amarillo si el valor ≥ curva promedio y ≥ umbral
estacional sin llegar a rojo; verde el resto. `temporada_activa` va en una columna aparte: valor ≥
umbral estacional dos semanas seguidas.

SERIES Y NIVELES: total (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4). Red
(Gran Concepción, suma de los 26 centros), red_24 (solo los 24 centros que existen desde 2017) y cada
centro. Semana ISO de lunes a domingo (la semana 53 se descarta, ver supuestos).

TEMPORADAS DE REFERENCIA para el año Y: todos los años ISO anteriores a Y con al menos 90 % de días
normales según `comun.senal_regimen()` (2017 no tiene señal y se trata como normal), con datos
suficientes en la serie. Mínimo 3 temporadas; si no se cumple, la línea es NaN.

DATOS: solo hasta el 05-07-2026; nada desde el 06-07-2026 (`comun.INICIO_TEST`). No hay parámetros
que calibrar: el 1,645 es fijo.

SALIDAS (salidas/oms/): lineas_semanales.parquet, evaluacion_oms.csv, deficiencias_oms.csv,
resultados_oms.md, eventos_oms.csv, picos_oms.csv, pandemia_oms.csv, comparacion_oms.csv,
temporadas_referencia.csv, resumen_centros_oms.csv, control_total.png, control_resp_0_4.png.

Correr desde notas/tablero_jefatura/: PYTHONIOENCODING=utf-8 python capa2_oms.py  (≈ 10–30 s)
"""
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import comun as C

# ---------------------------------------------------------------- constantes del método
Z_OMS = 1.645                  # anexo 8, página 69
PCT_NORMAL_ANIO = 0.90         # encargo
MIN_TEMPORADAS = 3             # encargo
MIN_SEMANAS_ANIO = 50          # temporada «completa»: 52 semanas menos la 53 descartada
SEMANAS_ACTIVA = 2             # anexo 8, página 71 («two to three weeks»)
INICIO_EVAL = pd.Timestamp("2019-01-01")
FIN_CALIB = pd.Timestamp("2024-12-31")
FIN_EVAL = C.INICIO_TEST - pd.Timedelta(days=1)          # 05-07-2026
ANIOS = list(range(INICIO_EVAL.year, FIN_EVAL.year + 1))
TRAMOS = {"calibración 2019–2024": (INICIO_EVAL, FIN_CALIB),
          "confirmación 2025–jul 2026": (FIN_CALIB + pd.Timedelta(days=1), FIN_EVAL)}
VENTANA_CAMBIO = 26            # semanas antes y después de un cambio de nivel
ANIOS_BAJOS = {"18-913": 2020, "18-912": 2024}           # San Pedro y Chiguayante (CLAUDE.md)
# fecha del cambio de nivel, la conocida del proyecto (no se estima con un algoritmo)
FECHAS_BAJOS = {"18-913": pd.Timestamp("2020-03-16"), "18-912": pd.Timestamp("2024-01-01")}
MESES = {1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio", 7: "julio", 8: "agosto",
         9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre"}
DIR = C.DIR_SALIDAS / "oms"

# ---------------------------------------------------------------- datos
info, Y_total, Y_resp, paneles = C.cargar()
SERIES = {"total": Y_total, "resp_0_4": paneles["resp_0_4"]}
red = Y_total.sum(axis=1, min_count=1)
resp_red = paneles["resp_0_4"].sum(axis=1, min_count=1)
senal = C.senal_regimen(red, Y_resp.sum(axis=1, min_count=1))
COLS_24 = [c for c in Y_total.columns if pd.Timestamp(info.at[c, "primer_dia"]) <= pd.Timestamp("2017-01-15")]
assert len(COLS_24) == 24, f"se esperaban 24 centros desde 2017, hay {len(COLS_24)}"
COLS_NUEVOS = [c for c in Y_total.columns if c not in COLS_24]
assert len(COLS_NUEVOS) == 2, COLS_NUEVOS
FECHAS = red.index


# ---------------------------------------------------------------- semana ISO
def semanal(s):
    """Suma de lunes a domingo. Se exigen los 7 días y se descarta la semana 53."""
    monday = s.index - pd.to_timedelta(s.index.dayofweek, unit="D")
    g = pd.DataFrame({"valor": s.to_numpy(dtype=float), "semana": monday}).groupby("semana")["valor"]
    w = pd.DataFrame({"valor": g.sum(min_count=7), "dias": g.count()})
    iso = w.index.isocalendar()
    w["anio"] = iso["year"].to_numpy().astype(int)
    w["sem"] = iso["week"].to_numpy().astype(int)
    w = w[(w["dias"] == 7) & (w["sem"] <= 52)].copy()
    w["valor"] = w["valor"].astype(float)
    return w[["valor", "anio", "sem"]]


def semana_normal():
    """Semana normal = los 7 días son normales según senal_regimen() (2017: normal por supuesto)."""
    normal = senal["normal"].reindex(FECHAS).fillna(True).astype(bool)
    monday = FECHAS - pd.to_timedelta(FECHAS.dayofweek, unit="D")
    g = pd.DataFrame({"normal": normal.to_numpy(), "semana": monday}).groupby("semana")["normal"]
    return (g.sum() == 7) & (g.count() == 7)


SEM_NORMAL = semana_normal()
iso_d = FECHAS.isocalendar()
PCT_NORMAL = (pd.DataFrame({"anio": iso_d["year"].to_numpy(),
                            "normal": senal["normal"].reindex(FECHAS).fillna(True).to_numpy()})
              .groupby("anio")["normal"].mean())

# series semanales de cada nivel de cálculo: red, red_24 y cada centro
SEMANAL, DIARIA = {}, {}
for serie, panel in SERIES.items():
    DIARIA[(serie, "red")] = panel.sum(axis=1, min_count=1)
    DIARIA[(serie, "red_24")] = panel[COLS_24].sum(axis=1, min_count=1)
    for c in panel.columns:
        DIARIA[(serie, c)] = panel[c]
    for (s, nivel), d in list(DIARIA.items()):
        if s == serie:
            SEMANAL[(serie, nivel)] = semanal(d)
NIVELES_EVAL = ["red", "red_24"]


# ---------------------------------------------------------------- líneas OMS
def temporadas(w, anio):
    """Años ISO anteriores a `anio` con ≥ 90 % de días normales y datos suficientes."""
    candidatos = [a for a in sorted(PCT_NORMAL.index) if a < anio and PCT_NORMAL.loc[a] >= PCT_NORMAL_ANIO]
    return [a for a in candidatos if int((w["anio"] == a).sum()) >= MIN_SEMANAS_ANIO]


def lineas_oms(w, refs):
    """Curva promedio alineada por el peak, umbral de alerta y umbral estacional."""
    picos = {}
    for a in refs:
        x = w[w["anio"] == a]
        picos[a] = int(x.loc[x["valor"].idxmax(), "sem"])
    objetivo = int(np.floor(np.median(list(picos.values())) + 0.5))
    bolsas = {p: [] for p in range(1, 53)}
    for a in refs:
        for _, r in w[w["anio"] == a].iterrows():
            p = int(r["sem"]) - picos[a] + objetivo
            if 1 <= p <= 52:
                bolsas[p].append(float(r["valor"]))
    n = np.array([len(bolsas[p]) for p in range(1, 53)], dtype=int)
    curva = np.array([np.mean(bolsas[p]) if n[i] >= MIN_TEMPORADAS else np.nan
                      for i, p in enumerate(range(1, 53))], dtype=float)
    de = np.array([np.std(bolsas[p], ddof=1) if n[i] >= MIN_TEMPORADAS else np.nan
                   for i, p in enumerate(range(1, 53))], dtype=float)
    estacional = float(np.median([np.median(w.loc[w["anio"] == a, "valor"].to_numpy()) for a in refs]))
    df = pd.DataFrame({"curva_promedio": curva, "de": de, "n_temporadas": n,
                       "umbral_alerta": curva + Z_OMS * de, "umbral_estacional": estacional},
                      index=pd.Index(range(1, 53), name="semana_iso"))
    meta = {"picos": picos, "objetivo": objetivo, "estacional": estacional}
    return df, meta


def color_en(valor, sem, lin):
    """Mismo criterio de colores que la tabla, para una semana y un juego de líneas."""
    if lin is None:
        return "sin_linea"
    if pd.isna(valor):
        return "sin_valor"
    f = lin.loc[int(sem)]
    if pd.isna(f["curva_promedio"]):
        return "sin_linea"
    if valor >= f["umbral_alerta"]:
        return "rojo"
    if valor >= f["curva_promedio"] and valor >= f["umbral_estacional"]:
        return "amarillo"
    return "verde"


# ---------------------------------------------------------------- todas las líneas
filas, registro = [], []
for serie, panel in SERIES.items():
    niveles = NIVELES_EVAL + list(panel.columns)
    for nivel in niveles:
        w = SEMANAL[(serie, nivel)]
        for anio in ANIOS:
            refs = temporadas(w, anio)
            if len(refs) >= MIN_TEMPORADAS:
                lin, meta = lineas_oms(w, refs)
            else:
                lin, meta = None, {"picos": {}, "objetivo": np.nan, "estacional": np.nan}
            x = w[w["anio"] == anio]
            for monday, r in x.iterrows():
                if lin is not None:
                    f = lin.loc[int(r["sem"])]
                    curva, umbral, est, n_t = f["curva_promedio"], f["umbral_alerta"], f["umbral_estacional"], f["n_temporadas"]
                else:
                    curva = umbral = est = np.nan
                    n_t = 0
                filas.append({"serie": serie, "nivel_calculo": nivel, "semana_inicio": monday,
                              "anio_iso": int(r["anio"]), "semana_iso": int(r["sem"]), "valor": float(r["valor"]),
                              "curva_promedio": curva, "umbral_alerta": umbral, "umbral_estacional": est,
                              "n_temporadas": int(n_t)})
            if nivel == "red":
                registro.append({"serie": serie, "anio": anio, "n_temporadas": len(refs),
                                 "temporadas": ",".join(map(str, refs)),
                                 "objetivo": meta["objetivo"],
                                 "picos": ",".join(f"{a}:{p}" for a, p in meta["picos"].items()),
                                 "estacional": meta["estacional"],
                                 "mediana_todos_valores": float(np.median(
                                     np.concatenate([w.loc[w["anio"] == a, "valor"].to_numpy() for a in refs])))
                                 if len(refs) >= MIN_TEMPORADAS else np.nan})

T = pd.DataFrame(filas).sort_values(["serie", "nivel_calculo", "semana_inicio"]).reset_index(drop=True)
T["semana_normal"] = T["semana_inicio"].map(SEM_NORMAL).astype(bool)
T["color"] = np.select(
    [T["curva_promedio"].isna(), T["valor"].isna(),
     T["valor"] >= T["umbral_alerta"],
     (T["valor"] >= T["curva_promedio"]) & (T["valor"] >= T["umbral_estacional"])],
    ["sin_linea", "sin_valor", "rojo", "amarillo"], default="verde")
sob = (T["valor"] >= T["umbral_estacional"]).astype(int)
T["temporada_activa"] = (sob.groupby([T["serie"], T["nivel_calculo"]])
                         .transform(lambda s: s.rolling(SEMANAS_ACTIVA, min_periods=SEMANAS_ACTIVA).sum()
                                    == SEMANAS_ACTIVA)).astype(bool)
T = T[["serie", "nivel_calculo", "semana_inicio", "anio_iso", "semana_iso", "valor", "curva_promedio",
       "umbral_alerta", "umbral_estacional", "n_temporadas", "color", "temporada_activa", "semana_normal"]]
REG = pd.DataFrame(registro)

# ---------------------------------------------------------------- comprobaciones
assert T["semana_inicio"].max() < C.INICIO_TEST, "hay semanas del test reservado"
assert T["semana_inicio"].dt.dayofweek.eq(0).all(), "las semanas deben empezar en lunes"
con = T["curva_promedio"].notna()
assert con.any(), "ninguna línea calculada"
assert (T.loc[con, "umbral_alerta"] >= T.loc[con, "curva_promedio"]).all(), "umbral < curva"
assert (T.loc[con, "n_temporadas"] >= MIN_TEMPORADAS).all(), "hay líneas con menos de 3 temporadas"
assert (T.loc[T["umbral_estacional"].notna() & con, "n_temporadas"] >= MIN_TEMPORADAS).all()

# ---------------------------------------------------------------- evaluación por tramo y año
SIN_COLOR = ["sin_linea", "sin_valor"]


def bloque(sel, serie, nivel, tramo, anio):
    sub = T[sel]
    c = (sub["color"] == "rojo").sum()
    a = (sub["color"] == "amarillo").sum()
    v = (sub["color"] == "verde").sum()
    sinl = (sub["color"] == "sin_linea").sum()
    sinv = (sub["color"] == "sin_valor").sum()
    conl = int(c + a + v)
    nor = sub[sub["semana_normal"] & ~sub["color"].isin(SIN_COLOR)]
    nor_rojo = int((nor["color"] == "rojo").sum())
    return {"serie": serie, "nivel_calculo": nivel, "tramo": tramo, "anio": str(anio),
            "semanas": int(len(sub)), "semanas_rojo": int(c), "semanas_amarillo": int(a),
            "semanas_verde": int(v), "semanas_sin_linea": int(sinl), "semanas_sin_valor": int(sinv),
            "semanas_con_linea": conl,
            "pct_rojo": round(100 * c / conl, 1) if conl else np.nan,
            "pct_amarillo": round(100 * a / conl, 1) if conl else np.nan,
            "pct_verde": round(100 * v / conl, 1) if conl else np.nan,
            "semanas_temporada_activa": int(sub["temporada_activa"].sum()),
            "semanas_sobre_umbral_alerta": int((sub["valor"] >= sub["umbral_alerta"]).sum()),
            "semanas_sobre_umbral_estacional": int((sub["valor"] >= sub["umbral_estacional"]).sum()),
            "semanas_normales_con_linea": int(len(nor)),
            "semanas_normales_rojo": nor_rojo,
            "pct_rojo_semanas_normales": round(100 * nor_rojo / len(nor), 1) if len(nor) else np.nan,
            "valor_medio": round(float(sub["valor"].mean()), 1) if conl else np.nan,
            "curva_media": round(float(sub["curva_promedio"].mean()), 1) if conl else np.nan,
            "umbral_medio": round(float(sub["umbral_alerta"].mean()), 1) if conl else np.nan}


evaluacion = []
for serie in SERIES:
    for nivel in NIVELES_EVAL:
        for tramo, (ini, fin) in TRAMOS.items():
            base = (T["serie"] == serie) & (T["nivel_calculo"] == nivel) & \
                   T["anio_iso"].between(ini.year, fin.year)
            for anio in sorted(T.loc[base, "anio_iso"].unique()):
                evaluacion.append(bloque(base & (T["anio_iso"] == anio), serie, nivel, tramo, anio))
            evaluacion.append(bloque(base, serie, nivel, tramo, "todos"))
EV = pd.DataFrame(evaluacion)

# evaluación por centro (secundaria, para el mapa)
centros = []
for serie in SERIES:
    for nivel in list(SERIES[serie].columns):
        for tramo, (ini, fin) in TRAMOS.items():
            centros.append(bloque((T["serie"] == serie) & (T["nivel_calculo"] == nivel)
                                  & T["anio_iso"].between(ini.year, fin.year), serie, nivel, tramo, "todos"))
CEN = pd.DataFrame(centros)

# ---------------------------------------------------------------- eventos
eventos = pd.read_csv(C.DIR_SALIDAS / "eventos.csv", parse_dates=["inicio", "fin", "primera_alerta"])
ev_corr = pd.read_csv(C.DIR_SALIDAS / "corredor" / "eventos_corredor.csv", parse_dates=["inicio", "fin"])
SENAL = "Señal respiratoria 0-4 (nombre por definir)"


def eventos_serie(serie):
    salida = []
    sub = T[(T["serie"] == serie) & (T["nivel_calculo"] == "red")]
    for _, e in eventos.dropna(subset=["inicio"]).iterrows():
        sem = sub[(sub["semana_inicio"] + pd.Timedelta(days=6) >= e["inicio"]) & (sub["semana_inicio"] <= e["fin"])]
        col = sem[sem["color"].isin(["rojo", "amarillo"])]
        roj = sem[sem["color"] == "rojo"]
        fila = {"serie": serie, "evento": e["evento"], "inicio": e["inicio"].date(), "fin": e["fin"].date(),
                "esperado": e["esperado"], "semanas_en_el_evento": int(len(sem)),
                "detecta_rojo_o_amarillo": bool(len(col)),
                "primera_semana": col["semana_inicio"].min().date() if len(col) else None,
                "color_primera": col["color"].iloc[0] if len(col) else None,
                "semanas_respecto_inicio": round((col["semana_inicio"].min() - e["inicio"]).days / 7, 1)
                if len(col) else np.nan,
                "dias_hasta_fin_de_la_semana": (col["semana_inicio"].min() + pd.Timedelta(days=6)
                                                - e["inicio"]).days if len(col) else np.nan,
                "detecta_rojo": bool(len(roj)),
                "primera_roja": roj["semana_inicio"].min().date() if len(roj) else None,
                "semanas_respecto_inicio_rojo": round((roj["semana_inicio"].min() - e["inicio"]).days / 7, 1)
                if len(roj) else np.nan,
                "regla_anterior_detecto": bool(e["detecto"])}
        c = ev_corr[(ev_corr["serie"] == serie) & (ev_corr["evento"] == e["evento"])]
        fila["corredor_detecto"] = bool(c["corredor_sono"].iloc[0]) if len(c) else np.nan
        fila["corredor_dias_respecto_inicio"] = float(c["corredor_dias_respecto_inicio"].iloc[0]) if len(c) else np.nan
        salida.append(fila)
    return salida


EVENTOS = pd.DataFrame(eventos_serie("total") + eventos_serie("resp_0_4"))

# ---------------------------------------------------------------- resp_0_4 y el peak anual
picos = []
sub = T[(T["serie"] == "resp_0_4") & (T["nivel_calculo"] == "red")]
for anio in ANIOS:
    x = sub[sub["anio_iso"] == anio]
    i = x["valor"].idxmax()
    ini, val, sem = x.loc[i, "semana_inicio"], float(x.loc[i, "valor"]), int(x.loc[i, "semana_iso"])
    antes = x[x["semana_inicio"] < ini]
    am = antes[antes["color"].isin(["amarillo", "rojo"])]
    ro = antes[antes["color"] == "rojo"]
    picos.append({"serie": "resp_0_4", "anio": anio, "peak_semana": sem, "peak_fecha": ini.date(),
                  "peak_valor": val, "peak_color": x.loc[i, "color"],
                  "n_amarillo_anio": int((x["color"] == "amarillo").sum()),
                  "n_rojo_anio": int((x["color"] == "rojo").sum()),
                  "primer_amarillo_o_rojo": am["semana_inicio"].min().date() if len(am) else None,
                  "semanas_antes_del_peak_amarillo": int((ini - am["semana_inicio"].min()).days / 7)
                  if len(am) else np.nan,
                  "primer_rojo": ro["semana_inicio"].min().date() if len(ro) else None,
                  "semanas_antes_del_peak_rojo": int((ini - ro["semana_inicio"].min()).days / 7)
                  if len(ro) else np.nan})
PICOS = pd.DataFrame(picos)

# ---------------------------------------------------------------- pandemia
def ventana(serie, ini, fin):
    x = T[(T["serie"] == serie) & (T["nivel_calculo"] == "red")]
    x = x[(x["semana_inicio"] + pd.Timedelta(days=6) >= ini) & (x["semana_inicio"] <= fin)]
    conl = x[~x["color"].isin(SIN_COLOR)]
    de = (conl["umbral_alerta"] - conl["curva_promedio"]) / Z_OMS
    bajo_lim = conl["valor"] < conl["curva_promedio"] - Z_OMS * de
    return {"serie": serie, "ventana": f"{ini:%d-%m-%Y} a {fin:%d-%m-%Y}", "semanas": int(len(x)),
            "semanas_con_linea": int(len(conl)),
            "rojo": int((x["color"] == "rojo").sum()), "amarillo": int((x["color"] == "amarillo").sum()),
            "verde": int((x["color"] == "verde").sum()), "sin_linea": int((x["color"] == "sin_linea").sum()),
            "pct_bajo_curva": round(100 * float((conl["valor"] < conl["curva_promedio"]).mean()), 1)
            if len(conl) else np.nan,
            "pct_bajo_limite_inferior": round(100 * float(bajo_lim.mean()), 1) if len(conl) else np.nan,
            "valor_sobre_curva_medio": round(float((conl["valor"] / conl["curva_promedio"]).mean()), 3)
            if len(conl) else np.nan,
            "temporada_activa": int(x["temporada_activa"].sum())}


PAND = pd.DataFrame([ventana(s, ini, fin) for s in SERIES
                     for ini, fin, _ in [(pd.Timestamp("2020-03-16"), pd.Timestamp("2020-06-30"), "caída"),
                                         (pd.Timestamp("2020-01-01"), pd.Timestamp("2020-12-31"), "2020"),
                                         (pd.Timestamp("2021-01-01"), pd.Timestamp("2021-12-31"), "2021"),
                                         (pd.Timestamp("2022-01-01"), pd.Timestamp("2022-04-30"), "2022 ene–abr")]])
PAND["tramo"] = ["caída 16-03 a 30-06-2020", "2020", "2021", "2022 ene–abr"] * len(SERIES)
PAND = PAND[["serie", "tramo", "ventana", "semanas", "semanas_con_linea", "rojo", "amarillo", "verde",
             "sin_linea", "pct_bajo_curva", "pct_bajo_limite_inferior", "valor_sobre_curva_medio",
             "temporada_activa"]]

# ---------------------------------------------------------------- comparación con las otras reglas
v1 = pd.read_csv(C.DIR_SALIDAS / "alerta_diaria.csv", parse_dates=["fecha"], keep_default_na=False)
v1 = v1.set_index("fecha")["alerta"]
v1 = v1[v1.index.isin(pd.date_range("2020-01-01", FIN_EVAL, freq="D"))]


def a_semanas(booleano):
    """Días con alerta → semanas (lunes) con al menos un día con alerta."""
    idx = booleano.index
    monday = idx - pd.to_timedelta(idx.dayofweek, unit="D")
    g = pd.Series(booleano.to_numpy(), index=monday).groupby(level=0).max()
    return g


SEMANAS_TODO = sorted(T["semana_inicio"].unique())
ANIO_SEMANA = pd.Series(T["anio_iso"].to_numpy(), index=T["semana_inicio"]).groupby(level=0).first()
SEM_ALERTA, CUBRE = {}, {}
SEM_ALERTA[("total", "v1")] = a_semanas(
    v1.ne("").reindex(pd.date_range("2020-01-01", FIN_EVAL, freq="D"), fill_value="")).reindex(SEMANAS_TODO).fillna(False).astype(bool)
CUBRE[("total", "v1")] = a_semanas(pd.Series(True, index=pd.date_range("2020-01-01", FIN_EVAL, freq="D"))
                                  ).reindex(SEMANAS_TODO).fillna(False).astype(bool)
for version, etiqueta in (("corredor", "corredor_conteo"), ("corredor_tasa", "corredor_tasa")):
    r = pd.read_csv(C.DIR_SALIDAS / version / "alerta_red_corredor.csv", parse_dates=["fecha"])
    for serie in SERIES:
        x = r[r["serie"] == serie].set_index("fecha")
        SEM_ALERTA[(serie, f"{etiqueta}_rojo")] = a_semanas(x["A_red"].eq(1)
                                                            ).reindex(SEMANAS_TODO).fillna(False).astype(bool)
        SEM_ALERTA[(serie, f"{etiqueta}_rojo_amarillo")] = a_semanas(
            x["nivel_red"].isin(["rojo", "amarillo"])
        ).reindex(SEMANAS_TODO).fillna(False).astype(bool)
        CUBRE[(serie, f"{etiqueta}_rojo")] = a_semanas(x["cuota_roja"].notna()).reindex(SEMANAS_TODO).fillna(False).astype(bool)
        CUBRE[(serie, f"{etiqueta}_rojo_amarillo")] = CUBRE[(serie, f"{etiqueta}_rojo")]
for serie in SERIES:
    x = T[(T["serie"] == serie) & (T["nivel_calculo"] == "red")]
    for etiqueta, colores in (("oms_rojo", ["rojo"]), ("oms_rojo_amarillo", ["rojo", "amarillo"])):
        SEM_ALERTA[(serie, etiqueta)] = pd.Series(x["color"].isin(colores).to_numpy(), index=x["semana_inicio"])


def detecto_evento(metodo, serie, e):
    s = SEM_ALERTA.get((serie, metodo))
    if s is None:
        return np.nan
    sem = s[(s.index + pd.Timedelta(days=6) >= e["inicio"]) & (s.index <= e["fin"])]
    return bool(sem.any())


comparacion = []
for serie in SERIES:
    metodos = [("v1", "diaria")] if serie == "total" else []
    metodos += [("corredor_conteo_rojo", "diaria"), ("corredor_conteo_rojo_amarillo", "diaria"),
                ("corredor_tasa_rojo", "diaria"), ("corredor_tasa_rojo_amarillo", "diaria"),
                ("oms_rojo", "semanal"), ("oms_rojo_amarillo", "semanal")]
    for metodo, cadencia in metodos:
        for tramo, (ini, fin) in TRAMOS.items():
            semanas = [d for d in SEMANAS_TODO if ini.year <= ANIO_SEMANA[d] <= fin.year]
            s = SEM_ALERTA[(serie, metodo)].reindex(semanas).fillna(False).astype(bool)
            cub = CUBRE.get((serie, metodo))
            if cub is not None:
                cub = cub.reindex(semanas).fillna(False).astype(bool)
                semanas_validas = int(cub.sum())
                n_alerta = int((s & cub).sum())
            else:
                semanas_validas, n_alerta = len(semanas), int(s.sum())
            ev_tramo = eventos[(eventos["inicio"] >= ini) & (eventos["inicio"] <= fin) & eventos["inicio"].notna()]
            propio = np.nan
            if metodo == "v1":
                propio = int(ev_tramo["detecto"].sum())
            elif metodo == "corredor_conteo_rojo":
                ec = ev_corr[(ev_corr["serie"] == serie) & ev_corr["inicio"].between(ini, fin)]
                propio = int(ec["corredor_sono"].sum())
            comparacion.append({"serie": serie, "metodo": metodo, "cadencia": cadencia, "tramo": tramo,
                                "semanas": len(semanas), "semanas_con_regla": semanas_validas,
                                "semanas_con_alerta": n_alerta,
                                "pct_semanas_con_alerta": round(100 * n_alerta / semanas_validas, 1)
                                if semanas_validas else np.nan,
                                "eventos_en_el_tramo": int(len(ev_tramo)),
                                "eventos_detectados_misma_regla": int(sum(detecto_evento(metodo, serie, e)
                                                                          for _, e in ev_tramo.iterrows())),
                                "eventos_detectados_propio": propio})
COMP = pd.DataFrame(comparacion)

# ---------------------------------------------------------------- deficiencias
DEF = []


def d(numero, nombre, serie, ambito, caso, metrica, valor, detalle=""):
    DEF.append({"numero": numero, "deficiencia": nombre, "serie": serie, "ambito": ambito, "caso": caso,
                "metrica": metrica, "valor": valor, "detalle": detalle})


# D1. rezago
for serie in SERIES:
    x = EVENTOS[(EVENTOS["serie"] == serie) & EVENTOS["esperado"].eq("sobre")]
    difs = []
    for _, e in x.iterrows():
        if pd.isna(e["dias_hasta_fin_de_la_semana"]):
            d(1, "Rezago", serie, "red", e["evento"], "no_detectado", np.nan, "sin semana en color dentro del evento")
            continue
        dif = e["dias_hasta_fin_de_la_semana"] - e["corredor_dias_respecto_inicio"] \
            if pd.notna(e["corredor_dias_respecto_inicio"]) and e["corredor_detecto"] else np.nan
        difs.append(dif)
        d(1, "Rezago", serie, "red", e["evento"], "dias_desde_inicio_hasta_conocer_la_alerta",
          int(e["dias_hasta_fin_de_la_semana"]), f"primera semana en color: {e['primera_semana']} ({e['color_primera']})")
        d(1, "Rezago", serie, "red", e["evento"], "dias_del_corredor_diario", e["corredor_dias_respecto_inicio"],
          "primera alerta del corredor de conteos (salidas/corredor/eventos_corredor.csv)")
        if pd.notna(dif):
            d(1, "Rezago", serie, "red", e["evento"], "diferencia_dias_oms_menos_corredor", int(dif), "")
    difs = [v for v in difs if pd.notna(v)]
    if difs:
        d(1, "Rezago", serie, "red", "promedio", "diferencia_dias_oms_menos_corredor", round(float(np.mean(difs)), 1),
          "solo eventos que las dos reglas detectaron")

# D2. pocas temporadas limpias
for serie in SERIES:
    reg = REG[REG["serie"] == serie]
    for _, r in reg.iterrows():
        d(2, "Pocas temporadas limpias", serie, "red", int(r["anio"]), "n_temporadas", int(r["n_temporadas"]),
          f"temporadas: {r['temporadas'] or 'ninguna'}")
    # DE con 3 contra 5 temporadas (los años que tienen 5 o más)
    for anio in ANIOS:
        refs = temporadas(SEMANAL[(serie, "red")], anio)
        if len(refs) < 5:
            continue
        w = SEMANAL[(serie, "red")]
        l3, _ = lineas_oms(w, refs[-3:])
        l5, _ = lineas_oms(w, refs[-5:])
        ambos = l3["umbral_alerta"].notna() & l5["umbral_alerta"].notna()
        dif = (l3.loc[ambos, "umbral_alerta"] - l5.loc[ambos, "umbral_alerta"]).abs() / l5.loc[ambos, "umbral_alerta"]
        x = T[(T["serie"] == serie) & (T["nivel_calculo"] == "red") & (T["anio_iso"] == anio)]
        c3, c5 = [], []
        for _, f in x.iterrows():
            c3.append(color_en(f["valor"], f["semana_iso"], l3))
            c5.append(color_en(f["valor"], f["semana_iso"], l5))
        c3, c5 = np.array(c3), np.array(c5)
        d(2, "Pocas temporadas limpias", serie, "red", anio, "pct_diferencia_media_umbral_3_vs_5",
          round(100 * float(dif.mean()), 1), f"3 = {refs[-3:]}, 5 = {refs[-5:]}")
        d(2, "Pocas temporadas limpias", serie, "red", anio, "pct_diferencia_maxima_umbral_3_vs_5",
          round(100 * float(dif.max()), 1), f"semana {int(dif.idxmax())}" if len(dif) else "")
        d(2, "Pocas temporadas limpias", serie, "red", anio, "pct_semanas_con_color_distinto_3_vs_5",
          round(100 * float((c3 != c5).mean()), 1), "")

# D3. alineación por peak con dos peaks
for serie in SERIES:
    w = SEMANAL[(serie, "red")]
    for a in sorted(w["anio"].unique()):
        x = w[w["anio"] == a]
        i = x["valor"].idxmax()
        sem = int(x.loc[i, "sem"])
        d(3, "Alineación por peak", serie, "red", int(a), "semana_del_peak", sem,
          f"fecha {i:%d-%m-%Y}")
        d(3, "Alineación por peak", serie, "red", int(a), "mes_del_peak", MESES[int(i.month)],
          f"valor {float(x.loc[i, 'valor']):.0f}")
    reg = REG[REG["serie"] == serie]
    for _, r in reg.iterrows():
        if pd.isna(r["objetivo"]):
            d(3, "Alineación por peak", serie, "red", int(r["anio"]), "sin_semana_objetivo", np.nan,
              "menos de 3 temporadas")
        else:
            d(3, "Alineación por peak", serie, "red", int(r["anio"]), "semana_objetivo", int(r["objetivo"]),
              f"peaks: {r['picos']}")

# D4. no ve caídas
for serie in SERIES:
    x = PAND[(PAND["serie"] == serie) & (PAND["tramo"] == "caída 16-03 a 30-06-2020")].iloc[0]
    d(4, "No ve caídas", serie, "red", "caída 16-03 a 30-06-2020", "semanas_rojo", int(x["rojo"]), "")
    d(4, "No ve caídas", serie, "red", "caída 16-03 a 30-06-2020", "semanas_amarillo", int(x["amarillo"]), "")
    d(4, "No ve caídas", serie, "red", "caída 16-03 a 30-06-2020", "semanas_verde", int(x["verde"]), "")
    d(4, "No ve caídas", serie, "red", "caída 16-03 a 30-06-2020", "pct_semanas_bajo_la_curva",
      float(x["pct_bajo_curva"]), "el método no tiene umbral inferior: la caída no se marca")
    d(4, "No ve caídas", serie, "red", "caída 16-03 a 30-06-2020", "pct_semanas_bajo_el_limite_inferior_90",
      float(x["pct_bajo_limite_inferior"]), "curva − 1,645 DE: el límite inferior que sí define el manual")

# D5. cambios de nivel
for serie in SERIES:
    r = T[(T["serie"] == serie) & T["nivel_calculo"].isin(NIVELES_EVAL)]
    p = r.pivot_table(index="semana_inicio", columns="nivel_calculo", values=["valor", "umbral_alerta", "color"], aggfunc="first")
    val_dif = (p[("valor", "red")] - p[("valor", "red_24")]).abs() / p[("valor", "red_24")]
    umb_dif = (p[("umbral_alerta", "red")] - p[("umbral_alerta", "red_24")]).abs() / p[("umbral_alerta", "red_24")]
    ok = p[("umbral_alerta", "red")].notna() & p[("umbral_alerta", "red_24")].notna()
    d(5, "Cambios de nivel", serie, "red vs red_24", "semanas_con_linea", "pct_diferencia_media_del_umbral",
      round(100 * float(umb_dif[ok].mean()), 2), "26 centros contra los 24 que existen desde 2017")
    d(5, "Cambios de nivel", serie, "red vs red_24", "semanas_con_linea", "pct_diferencia_maxima_del_umbral",
      round(100 * float(umb_dif[ok].max()), 2), f"semana {umb_dif[ok].idxmax():%d-%m-%Y}")
    d(5, "Cambios de nivel", serie, "red vs red_24", "semanas_con_linea", "pct_diferencia_media_del_valor",
      round(100 * float(val_dif[ok].mean()), 2), "")
    pcol = p[("color", "red")] != p[("color", "red_24")]
    d(5, "Cambios de nivel", serie, "red vs red_24", "semanas_con_linea", "semanas_con_color_distinto",
      int(pcol[ok].sum()), f"{100 * pcol[ok].mean():.1f} % de las semanas con línea")
    # centros con saltos: 26 semanas antes y después de la fecha conocida del cambio
    for centro, anio in ANIOS_BAJOS.items():
        fecha = FECHAS_BAJOS[centro]
        x = T[(T["serie"] == serie) & (T["nivel_calculo"] == centro)]
        antes = x[(x["semana_inicio"] < fecha) & (x["semana_inicio"] >= fecha - pd.Timedelta(weeks=VENTANA_CAMBIO))]
        desp = x[(x["semana_inicio"] >= fecha) & (x["semana_inicio"] < fecha + pd.Timedelta(weeks=VENTANA_CAMBIO))]
        for etiqueta, y in (("antes", antes), ("después", desp)):
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "rojo",
              int((y["color"] == "rojo").sum()), f"26 semanas {etiqueta} de {fecha:%d-%m-%Y}")
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "amarillo",
              int((y["color"] == "amarillo").sum()), "")
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "verde",
              int((y["color"] == "verde").sum()), "")
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "sin_linea",
              int((y["color"] == "sin_linea").sum()), "")
            conl = y[~y["color"].isin(SIN_COLOR)]
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "valor_medio",
              round(float(y["valor"].mean()), 1) if len(y) else np.nan, "")
            d(5, "Cambios de nivel", serie, centro, f"{centro} {anio} {etiqueta}", "valor_sobre_curva_medio",
              round(float((conl["valor"] / conl["curva_promedio"]).mean()), 3) if len(conl) else np.nan, "")
    d(5, "Cambios de nivel", serie, "red", "centros_nuevos", "cambio_medio_del_valor_semanal",
      round(100 * float(val_dif[ok].mean()), 2), f"los 2 centros nuevos: {', '.join(COLS_NUEVOS)}")

d(6, "No mira el futuro ni la capacidad", "todas", "red", "—", "nota", np.nan,
  "Es reactivo: mira semanas completas ya ocurridas y no usa capacidad (box, camas, turnos). "
  "Ver investigacion_alerta/informe.md, secciones 3.2 y 4.")
d(7, "Conteos sin denominador", "todas", "red", "—", "nota", np.nan,
  "Se comparan conteos semanales, no tasas por 100.000 habitantes como en la vigilancia centinela del "
  "MINSAL; un cambio de población o de derivaciones mueve el valor sin cambiar el riesgo.")

DEFS = pd.DataFrame(DEF)

# tabla por año de los dos centros con salto (serie total): el nivel cambia y la referencia no
CENTROS_ANIO = []
for centro in ANIOS_BAJOS:
    x = T[(T["serie"] == "total") & (T["nivel_calculo"] == centro)]
    for a in ANIOS:
        y = x[x["anio_iso"] == a]
        conl = y[~y["color"].isin(SIN_COLOR)]
        CENTROS_ANIO.append({"centro": centro, "año": a, "semanas": int(len(y)),
                             "con línea": int(len(conl)),
                             "valor medio": round(float(y["valor"].mean()), 1),
                             "curva media": round(float(conl["curva_promedio"].mean()), 1) if len(conl) else np.nan,
                             "valor/curva": round(float((conl["valor"] / conl["curva_promedio"]).mean()), 3)
                             if len(conl) else np.nan,
                             "rojo": int((y["color"] == "rojo").sum()),
                             "amarillo": int((y["color"] == "amarillo").sum()),
                             "verde": int((y["color"] == "verde").sum()),
                             "sin línea": int((y["color"] == "sin_linea").sum())})
CENTROS_ANIO = pd.DataFrame(CENTROS_ANIO)

# ---------------------------------------------------------------- figuras
COLOR_HEX = {"rojo": "#c0392b", "amarillo": "#e8b23a", "verde": "#2e8b7e",
             "sin_linea": "#dddddd", "sin_valor": "#dddddd"}
NOMBRE_SERIE = {"total": "Total de atenciones", "resp_0_4": "Respiratorio 0–4 años"}


def figura(serie):
    x = T[(T["serie"] == serie) & (T["nivel_calculo"] == "red")
          & (T["semana_inicio"] >= pd.Timestamp("2023-01-01"))].reset_index(drop=True)
    medio = x["semana_inicio"] + pd.Timedelta(days=3.5)
    fig, ax = plt.subplots(figsize=(14, 5.6))
    for _, r in x.iterrows():
        ini = r["semana_inicio"] - pd.Timedelta(days=0.5)
        ax.axvspan(ini, ini + pd.Timedelta(days=7), color=COLOR_HEX[r["color"]], alpha=0.3, linewidth=0)
    ax.plot(medio, x["valor"], color="#1b2a32", lw=1.6, marker="o", ms=2.6, label="Valor semanal")
    ax.plot(medio, x["curva_promedio"], color="#0b4f6c", lw=1.8, ls="--", label="Curva epidémica promedio")
    ax.plot(medio, x["umbral_alerta"], color="#8e2b20", lw=1.6, label="Umbral de alerta")
    ax.plot(medio, x["umbral_estacional"], color="#5d5d5d", lw=1.4, ls=":", label="Umbral estacional")
    for a in (2024, 2025, 2026):
        ax.axvline(pd.Timestamp(f"{a}-01-01"), color="#9a9a9a", lw=0.7, ls="-", alpha=0.6)
    ax.set_title(f"Umbrales OMS, red Gran Concepción · {NOMBRE_SERIE[serie]}\n"
                 "Semanas de lunes a domingo; el color del fondo es el nivel de la semana", fontsize=11, pad=42)
    ax.set_ylabel("Atenciones en la semana")
    ax.set_xlabel("Semana (inicio, lunes)")
    ax.grid(axis="y", alpha=0.25)
    from matplotlib.patches import Patch
    asas = [Patch(color=COLOR_HEX[c], alpha=0.3, label=f"Nivel {c}") for c in ("rojo", "amarillo", "verde")]
    asas.append(Patch(color=COLOR_HEX["sin_linea"], alpha=0.5, label="Sin línea"))
    h, l = ax.get_legend_handles_labels()
    ax.legend(handles=h + asas, loc="lower left", bbox_to_anchor=(0, 1.005), ncol=4, fontsize=8,
              frameon=False)
    ax.margins(x=0.01)
    fig.text(0.01, 0.005, "Fuente: DEIS/MINSAL, atenciones de urgencia, causa 1 (total) y causa 2 en menores de 5 "
             "años. Nada desde el 06-07-2026. Umbrales OMS (2013), anexo 8.",
             fontsize=7, color="#555555")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(DIR / f"control_{serie}.png", dpi=150)
    plt.close(fig)


DIR.mkdir(parents=True, exist_ok=True)
for _s in SERIES:
    figura(_s)

# ---------------------------------------------------------------- informes
PEND = "\n**Interpretación (grupo):** _pendiente_\n"


def tabla(df):
    """Tabla Markdown sin depender de tabulate."""
    def celda(v):
        if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
            return "—"
        if isinstance(v, (float, np.floating)):
            return f"{v:g}" if float(v).is_integer() else f"{v:.2f}"
        if isinstance(v, (bool, np.bool_)):
            return "sí" if v else "no"
        return str(v)
    filas = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    filas += ["| " + " | ".join(celda(v) for v in fila) + " |" for fila in df.itertuples(index=False)]
    return "\n".join(filas)


def piv(n, idx=("serie", "caso")):
    x = DEFS[DEFS["numero"] == n]
    return (x.pivot_table(index=list(idx), columns="metrica", values="valor", aggfunc="first")
            .reset_index().sort_values(list(idx)))


COLS_EVAL = {"tramo": "tramo", "anio": "año", "semanas": "semanas", "semanas_con_linea": "con línea",
             "semanas_rojo": "rojo", "semanas_amarillo": "amarillo", "semanas_verde": "verde",
             "semanas_sin_linea": "sin línea", "semanas_sin_valor": "sin valor",
             "semanas_temporada_activa": "temporada activa", "semanas_normales_con_linea": "normales",
             "semanas_normales_rojo": "rojo en normales", "pct_rojo_semanas_normales": "% rojo en normales",
             "umbral_medio": "umbral de alerta medio"}
REG_RED = REG.copy()
dif_est = (REG_RED["estacional"] - REG_RED["mediana_todos_valores"]).abs() / REG_RED["mediana_todos_valores"]
dif_est_serie = (100 * dif_est).groupby(REG_RED["serie"]).max()

# tablas propias de algunas deficiencias
D1 = EVENTOS[EVENTOS["esperado"] == "sobre"].copy()
D1["dias_del_oms"] = D1["dias_hasta_fin_de_la_semana"]
D1["diferencia_dias"] = D1["dias_del_oms"] - D1["corredor_dias_respecto_inicio"]
D1 = D1[["serie", "evento", "inicio", "corredor_detecto", "corredor_dias_respecto_inicio",
         "detecta_rojo_o_amarillo", "dias_del_oms", "diferencia_dias"]]
D1_TABLA = (D1.groupby("serie", as_index=False)
            .agg(eventos=("evento", "size"),
                 detectados_por_el_oms=("detecta_rojo_o_amarillo", "sum"),
                 detectados_por_el_corredor=("corredor_detecto", "sum"),
                 diferencia_media_dias=("diferencia_dias", "mean")))

NOMBRE_METODO = {"v1": "v1 (error del pronóstico)", "corredor_conteo_rojo": "corredor de conteos, rojo",
                 "corredor_conteo_rojo_amarillo": "corredor de conteos, rojo o amarillo",
                 "corredor_tasa_rojo": "corredor de tasas, rojo",
                 "corredor_tasa_rojo_amarillo": "corredor de tasas, rojo o amarillo",
                 "oms_rojo": "OMS, rojo", "oms_rojo_amarillo": "OMS, rojo o amarillo"}

# ---------------------------------------------------------------- texto del informe
md = ["# Alerta con los umbrales de la OMS: resultados",
      "",
      f"Generado por `capa2_oms.py`. Datos del {FECHAS.min():%d-%m-%Y} al {FIN_EVAL:%d-%m-%Y}; nada del test "
      f"reservado (desde {C.INICIO_TEST:%d-%m-%Y}). Encargo: `investigacion_alerta/encargo_oms.md`. "
      "Este archivo solo trae hechos; la interpretación la escribe el grupo.",
      "",
      "## 1. Cómo se calculó",
      "",
      "- **Fuente del método:** OMS, *Global Epidemiological Surveillance Standards for Influenza* (Ginebra, "
      "2013). Capítulo 10, páginas 40–41 (en el PDF, 48–49), y anexo 8, páginas 67–71 (en el PDF, 75–79).",
      "- **Curva epidémica promedio (anexo 8, pasos 1–3, páginas 67–68):** el peak de cada temporada de "
      "referencia es su semana de máximo anual; la semana objetivo es la mediana de esas semanas de peak "
      "(redondeada); cada temporada se corre para que su peak caiga en la semana objetivo, como la planilla "
      "del manual, y se descartan los valores que salen de las semanas 1 a 52; la curva promedio de cada "
      "semana es la media de las temporadas que caen en esa posición. No se aplicó el suavizado opcional de "
      "4 semanas.",
      "- **Umbral de alerta (anexo 8, página 69; capítulo 10, página 41):** `curva(w) + 1,645 × DE(w)`, con la "
      "desviación estándar entre temporadas (denominador n−1, como la fórmula del manual). El manual: «the "
      "upper 90% confidence interval will define the alert threshold» y «only 1 in 20 seasons should exceed "
      "this threshold». El 1,645 no se calibró.",
      "- **Umbral estacional (anexo 8, página 71):** el manual pide «the annual median amplitude for the data "
      "being plotted»; el ejemplo usa la mediana anual de la proporción de positividad de años completos. Aquí: "
      "para cada temporada de referencia se toma la mediana de sus 52 semanas y el umbral es la mediana de esas "
      "medianas anuales. Si en vez de eso se toma la mediana de todos los valores semanales agrupados, la cifra "
      f"cambia como máximo {dif_est_serie.max():.1f} % "
      f"(total {dif_est_serie.get('total', np.nan):.1f} %, respiratorio 0–4 "
      f"{dif_est_serie.get('resp_0_4', np.nan):.1f} %): en el respiratorio los años recientes tienen valores "
      "más bajos y pesan más en la mediana agrupada. Se usa la mediana de las medianas anuales, que es la que "
      "describe el manual.",
      "- **Niveles:** rojo si el valor ≥ umbral de alerta; amarillo si el valor ≥ curva promedio y ≥ umbral "
      "estacional sin llegar a rojo; verde el resto; `sin línea` si la semana no tiene umbrales.",
      "- **Temporada activa (columna aparte):** valor ≥ umbral estacional dos semanas seguidas. El manual dice "
      "«two to three weeks».",
      "- **Series:** total (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4). **Niveles:** red "
      "(26 centros), red_24 (los 24 centros que existen desde 2017) y cada centro. **Semana:** ISO, de lunes a "
      "domingo, suma de los 7 días.",
      "- **Temporadas de referencia del año Y:** años ISO anteriores a Y con al menos 90 % de días normales "
      "según `senal_regimen()` y con datos suficientes. Mínimo 3; si no, la semana queda sin línea.",
      f"- **Última semana completa:** {T['semana_inicio'].max():%d-%m-%Y} a "
      f"{T['semana_inicio'].max() + pd.Timedelta(days=6):%d-%m-%Y}.",
      ""]

md += ["## 2. Temporadas de referencia y semana objetivo", "",
       "Solo la red. `n` es el número de temporadas que cumplen el 90 % de días normales; `picos` es la semana "
       "del máximo anual de cada una; `objetivo` es la mediana redondeada; `estacional` es el umbral estacional. "
       "2019 no tiene líneas: solo hay 2 temporadas anteriores limpias (2017 y 2018) y el método exige 3.", ""]
for serie in SERIES:
    x = REG_RED[REG_RED["serie"] == serie][["anio", "n_temporadas", "temporadas", "picos", "objetivo",
                                            "estacional"]]
    md += [f"### {serie}", "", tabla(x), ""]
md += ["**Interpretación (grupo):** _pendiente_", ""]

md += ["## 3. Evaluación por tramo y año", "",
       "Solo la red. `con línea` son las semanas con umbrales; `rojo`, `amarillo` y `verde` cuentan solo esas "
       "semanas. `normales` son las semanas con los 7 días normales, y `% rojo en normales` es el porcentaje que "
       "el manual espera cerca de 5 % (1 de cada 20 temporadas). Las semanas `sin línea` son 13 por año hasta "
       "2023 y 9 en 2024: al correr las temporadas para alinear el peak, el comienzo y el final del año quedan "
       "con menos de 3 valores. En 2025 y 2026, con 5 y 6 temporadas, no hay semanas sin línea. 2019 no tiene "
       "ninguna porque solo hay 2 temporadas limpias anteriores.", ""]
for serie in SERIES:
    for nivel in NIVELES_EVAL:
        x = EV[(EV["serie"] == serie) & (EV["nivel_calculo"] == nivel)]
        md += [f"### {serie} · {nivel}", "", tabla(x[list(COLS_EVAL)].rename(columns=COLS_EVAL)), ""]
md += [PEND]

md += ["## 4. Eventos de `salidas/eventos.csv`", "",
       "`primera semana` es la primera semana en rojo o amarillo que se cruza con el evento; "
       "`semanas respecto al inicio` es (lunes de esa semana − inicio) ÷ 7, y `días hasta conocer la alerta` "
       "es hasta el domingo, que es cuando la semana está completa. `corredor` es la regla diaria de "
       "`capa2_corredor.py` leída de su propia salida (llega a sonar hasta 21 días antes del inicio).", ""]
for serie in SERIES:
    x = EVENTOS[EVENTOS["serie"] == serie]
    md += [f"### {serie}", "",
           tabla(x[["evento", "inicio", "fin", "esperado", "detecta_rojo_o_amarillo", "color_primera",
                     "primera_semana", "semanas_respecto_inicio", "dias_hasta_fin_de_la_semana",
                     "detecta_rojo", "primera_roja", "semanas_respecto_inicio_rojo",
                     "regla_anterior_detecto", "corredor_detecto", "corredor_dias_respecto_inicio"]]), ""]
md += [PEND]

md += ["## 5. respiratorio 0–4: primeras señales antes del peak anual", "",
       "`semanas antes del peak` se mide desde el lunes de la primera semana en color (amarillo o rojo) del año "
       "hasta el lunes de la semana del máximo anual.", "",
       tabla(PICOS.rename(columns={"anio": "año", "peak_semana": "semana del peak",
                                   "semanas_antes_del_peak_amarillo": "semanas antes del peak (amarillo o rojo)",
                                   "semanas_antes_del_peak_rojo": "semanas antes del peak (rojo)"})
             [["año", "semana del peak", "peak_fecha", "peak_valor", "peak_color", "n_amarillo_anio", "n_rojo_anio",
               "primer_amarillo_o_rojo", "semanas antes del peak (amarillo o rojo)", "primer_rojo",
               "semanas antes del peak (rojo)"]]), "", PEND]

md += ["## 6. Prueba de estrés: pandemia", "",
       "Las ventanas se cortan en semanas completas. `pct bajo la curva` es el porcentaje de semanas con línea "
       "cuyo valor quedó bajo la curva promedio (la caída); `pct bajo el límite inferior 90 %` usa "
       "`curva − 1,645 × DE`, el límite inferior que el capítulo 10 menciona y que la regla de 3 colores no usa.", "",
       tabla(PAND), "", PEND]

md += ["## 7. Comparación con las otras reglas", "",
       "Cada regla con su propia salida, pasada a semanas (una semana tiene alerta si algún día tiene alerta). "
       "`semanas con regla` descuenta las semanas sin datos de la regla. `misma regla` cuenta los eventos con "
       "la definición de este informe (alerta roja o amarilla dentro del evento, de inicio a fin); `propio` es "
       "lo que la regla informa en su propio archivo.", "",
       tabla(COMP.assign(metodo=COMP["metodo"].map(NOMBRE_METODO))
             .rename(columns={"pct_semanas_con_alerta": "% semanas",
                              "semanas_con_regla": "semanas con regla",
                              "semanas_con_alerta": "semanas con alerta",
                              "eventos_en_el_tramo": "eventos en el tramo",
                              "eventos_detectados_misma_regla": "eventos detectados (misma regla)",
                              "eventos_detectados_propio": "eventos detectados (propio)"})
             [["serie", "metodo", "cadencia", "tramo", "semanas", "semanas con regla", "semanas con alerta",
               "% semanas", "eventos en el tramo", "eventos detectados (misma regla)",
               "eventos detectados (propio)"]]), "", PEND]

md += ["## 8. Deficiencias, con cifras", ""]
md += ["### 8.1 Rezago: la regla mira semanas completas", "",
       "`días del corredor` es su primera alerta diaria (llega a sonar hasta 21 días antes del inicio); "
       "`días del OMS` es el domingo de la primera semana en color, que es cuando la semana queda completa y la "
       "alerta se puede leer. Solo eventos «sobre». La diferencia es en días: positivo = el OMS llega después "
       "que el corredor. La media usa solo los eventos que las dos reglas detectaron.", "",
       tabla(D1.rename(columns={"corredor_dias_respecto_inicio": "días del corredor",
                                "detecta_rojo_o_amarillo": "el OMS detecta",
                                "dias_del_oms": "días del OMS", "diferencia_dias": "diferencia (días)"})), "",
       tabla(D1_TABLA.rename(columns={"detectados_por_el_oms": "detectados por el OMS",
                                      "detectados_por_el_corredor": "detectados por el corredor",
                                      "diferencia_media_dias": "diferencia media (días)"})), "", PEND]
md += ["### 8.2 Pocas temporadas limpias", "",
       "Temporadas de referencia por año (ver también la sección 2).", "",
       tabla(REG_RED[["serie", "anio", "n_temporadas", "temporadas"]].rename(columns={"anio": "año"})), "",
       "Efecto de usar 3 en vez de 5 temporadas (solo se puede comparar en 2025 y 2026, los únicos años con 5 o "
       "más). `pct diferencia del umbral` es |umbral(3) − umbral(5)| ÷ umbral(5), por semana; la última columna "
       "es el % de semanas del año cuyo color cambia.", "",
       tabla(DEFS[(DEFS["numero"] == 2) & DEFS["metrica"].ne("n_temporadas")
                  & DEFS["valor"].notna()]
             .pivot_table(index=["serie", "caso"], columns="metrica", values="valor", aggfunc="first")
             .reset_index()
             .rename(columns={"caso": "año", "pct_diferencia_media_umbral_3_vs_5": "diferencia media del umbral (%)",
                              "pct_diferencia_maxima_umbral_3_vs_5": "diferencia máxima del umbral (%)",
                              "pct_semanas_con_color_distinto_3_vs_5": "semanas con otro color (%)"})), "", PEND]
md += ["### 8.3 Alineación por peak con dos peaks al año", "",
       "Semana y mes del máximo anual de cada temporada (el total tiene dos alzas, una en otoño y otra en "
       "primavera), y semana objetivo que resulta para cada año evaluado (la mediana de los peaks de sus "
       "temporadas de referencia).", "",
       tabla(piv(3).rename(columns={"caso": "año", "mes_del_peak": "mes del peak",
                                    "semana_del_peak": "semana del peak",
                                    "semana_objetivo": "semana objetivo"})), "", PEND]
md += ["### 8.4 No ve caídas", "",
       "Ventana de la caída: 16-03 a 30-06-2020 (las semanas completas que tocan esa ventana), red. "
       "«Bajo la curva» es el porcentaje de semanas con línea cuyo valor quedó bajo la curva promedio; «bajo el "
       "límite inferior» usa `curva − 1,645 × DE`, el límite inferior que el capítulo 10 menciona y que la regla "
       "de 3 colores no usa.", "",
       tabla(DEFS[DEFS["numero"] == 4].pivot_table(index="serie", columns="metrica", values="valor",
                                                   aggfunc="first").reset_index()
             .rename(columns={"pct_semanas_bajo_la_curva": "semanas bajo la curva (%)",
                              "pct_semanas_bajo_el_limite_inferior_90": "semanas bajo el límite inferior (%)"})
             [["serie", "semanas_rojo", "semanas_amarillo", "semanas_verde", "semanas bajo la curva (%)",
               "semanas bajo el límite inferior (%)"]]
             .rename(columns={"semanas_rojo": "rojo", "semanas_amarillo": "amarillo", "semanas_verde": "verde"})),
       "", PEND]
md += ["### 8.5 Cambios de nivel de la red y de los centros", "",
       "**Red con 26 centros contra los 24 que existen desde 2017.**", "",
       tabla(DEFS[(DEFS["numero"] == 5) & (DEFS["ambito"] == "red vs red_24")]
             .pivot_table(index=["serie"], columns="metrica", values="valor", aggfunc="first").reset_index()
             .rename(columns={"pct_diferencia_media_del_umbral": "umbral: diferencia media (%)",
                              "pct_diferencia_maxima_del_umbral": "umbral: diferencia máxima (%)",
                              "pct_diferencia_media_del_valor": "valor semanal: diferencia media (%)",
                              "semanas_con_color_distinto": "semanas con otro color"})), "",
       "**Centros con saltos (serie total).** El nivel del centro cambia y la referencia sigue siendo la de los "
       "años anteriores. La fecha del cambio es la conocida del proyecto: 16-03-2020 en San Pedro (caída de la "
       "pandemia) y 01-01-2024 en Chiguayante (su parte del total pasa de 4,7 % a 7,8 % entre 2023 y 2024). No se "
       "estima con un algoritmo, porque la estacionalidad se confunde con un salto. San Pedro no tiene líneas "
       "antes del cambio (2019 no tiene temporadas suficientes), así que de su caída solo se ve el después.", "",
       tabla(CENTROS_ANIO), "",
       "Las 26 semanas antes y después de esas fechas:", "",
       tabla(DEFS[(DEFS["numero"] == 5) & (DEFS["ambito"].isin(ANIOS_BAJOS)) & (DEFS["serie"] == "total")]
             .pivot_table(index=["ambito", "caso"], columns="metrica", values="valor", aggfunc="first")
             .reset_index().rename(columns={"ambito": "centro", "caso": "ventana"})
             [["centro", "ventana", "rojo", "amarillo", "verde", "sin_linea", "valor_medio",
               "valor_sobre_curva_medio"]]
             .rename(columns={"sin_linea": "sin línea", "valor_medio": "valor medio",
                              "valor_sobre_curva_medio": "valor / curva"})), "", PEND]
md += ["### 8.6 No mira el futuro ni la capacidad", "",
       "Es reactivo: mira semanas completas ya ocurridas y no usa capacidad (box, camas, turnos). "
       "Ver `investigacion_alerta/informe.md`, secciones 3.2 y 4.", ""]
md += ["### 8.7 Conteos sin denominador", "",
       "Se comparan conteos semanales, no tasas por 100.000 habitantes como en la vigilancia centinela del "
       "MINSAL; un cambio de población o de derivaciones mueve el valor sin cambiar el riesgo.", ""]

md += ["## 9. Supuestos", "",
       "1. **2017 sin señal de régimen:** sus días son NaN y se tratan como normales (lo pide el encargo), así "
       "que 2017 cuenta como temporada limpia.",
       "2. **Semana 53:** solo 2020 tiene 53 semanas ISO. Se descarta esa semana en todos los cálculos. Sumarla "
       "a la 52 daría un valor de 14 días y rompería la escala semanal (el corredor diario sí la agrupa con la 52).",
       "3. **Semana objetivo:** la mediana de las semanas de peak se redondea con `piso(mediana + 0,5)`. Con un "
       "número par de temporadas la mediana cae entre dos semanas.",
       "4. **Semanas sin línea:** una posición tiene curva y umbral solo si al menos 3 temporadas aportan un "
       "valor ahí después del corrimiento. Si no, el color es `sin línea`.",
       "5. **Semana normal:** los 7 días son normales según `senal_regimen()`. Una sola jornada anómala saca la "
       "semana de la comparación.",
       "6. **«Sobre» el umbral:** se implementó como ≥, igual que la definición de los colores.",
       "7. **Curva sin suavizar:** el manual permite una media móvil de 4 semanas; no se usó.",
       "8. **Centros:** una semana cuenta solo si el centro tiene dato los 7 días. Hay centros con días sin dato "
       "(hasta 36 días sueltos en 19-807); esas semanas quedan `sin valor`.",
       "9. **Umbral estacional:** mediana de las medianas anuales de las temporadas de referencia. Es la lectura "
       "del ejemplo del manual. La alternativa (mediana de todos los valores semanales agrupados) cambia la cifra "
       f"hasta {dif_est_serie.max():.1f} % en el respiratorio 0–4 y casi nada en el total.",
       "10. **Sin test reservado:** no se usó ningún dato desde el 06-07-2026; hay `assert`.",
       ""]

md += ["## 10. Archivos (salidas/oms/)", "",
       "| Archivo | Contenido |", "|---|---|",
       "| `lineas_semanales.parquet` | serie, nivel de cálculo, semana de inicio, año y semana ISO, valor, curva "
       "promedio, umbral de alerta, umbral estacional, temporadas que aportan a la semana, color y temporada "
       "activa |",
       "| `evaluacion_oms.csv` | por serie, nivel (red y red_24), tramo y año: semanas por color, temporada "
       "activa, semanas normales y % sobre el umbral de alerta |",
       "| `deficiencias_oms.csv` | una fila por cifra de las 7 deficiencias |",
       "| `eventos_oms.csv` | los eventos con la primera semana en color y el corredor al lado |",
       "| `picos_oms.csv` | resp_0_4: semana del peak y primeras señales antes del peak |",
       "| `pandemia_oms.csv` | colores y caída en las ventanas de la pandemia |",
       "| `comparacion_oms.csv` | v1, corredor por conteos, corredor por tasas y OMS, en semanas |",
       "| `temporadas_referencia.csv` | temporadas usadas, peaks y semana objetivo por año |",
       "| `resumen_centros_oms.csv` | color y temporada activa por centro y tramo |",
       "| `control_total.png` | gráfico de control de la red, 2023–2026 |",
       "| `control_resp_0_4.png` | ídem para el respiratorio 0–4 |",
       "| `resultados_oms.md` | este informe |", ""]

# ---------------------------------------------------------------- guardar
COLUMNAS_PARQUET = ["serie", "nivel_calculo", "semana_inicio", "anio_iso", "semana_iso", "valor",
                    "curva_promedio", "umbral_alerta", "umbral_estacional", "n_temporadas", "color",
                    "temporada_activa"]
T[COLUMNAS_PARQUET].to_parquet(DIR / "lineas_semanales.parquet", index=False)
EV.to_csv(DIR / "evaluacion_oms.csv", index=False)
DEFS.to_csv(DIR / "deficiencias_oms.csv", index=False)
EVENTOS.to_csv(DIR / "eventos_oms.csv", index=False)
PICOS.to_csv(DIR / "picos_oms.csv", index=False)
PAND.to_csv(DIR / "pandemia_oms.csv", index=False)
COMP.to_csv(DIR / "comparacion_oms.csv", index=False)
REG.to_csv(DIR / "temporadas_referencia.csv", index=False)
CEN.to_csv(DIR / "resumen_centros_oms.csv", index=False)
(DIR / "resultados_oms.md").write_text("\n".join(md), encoding="utf-8")

assert T["semana_inicio"].max() + pd.Timedelta(days=6) <= FIN_EVAL, "la última semana pasa el 05-07-2026"
assert COLUMNAS_PARQUET == ["serie", "nivel_calculo", "semana_inicio", "anio_iso", "semana_iso", "valor",
                             "curva_promedio", "umbral_alerta", "umbral_estacional", "n_temporadas", "color",
                             "temporada_activa"]

pd.set_option("display.width", 250)
print("\nEvaluación (red, filas 'todos'):")
print(EV[(EV["nivel_calculo"] == "red") & (EV["anio"] == "todos")].to_string(index=False))
print("\nEventos (total, red):")
print(EVENTOS[EVENTOS["serie"] == "total"][["evento", "detecta_rojo_o_amarillo", "primera_semana",
                                            "semanas_respecto_inicio", "dias_hasta_fin_de_la_semana"]]
      .to_string(index=False))
print(f"\nListo: {DIR / 'resultados_oms.md'}")

