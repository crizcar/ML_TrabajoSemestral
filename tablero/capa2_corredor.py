"""Capa 2, Candidato 1: alerta por corredor endémico por centro (investigacion_alerta/informe.md, sección 6.1).

Encargo: investigacion_alerta/encargo_corredor.md. Solo hechos; la interpretación la escribe el grupo.

A. Corredor (centro c, día d, serie ∈ {total, resp_0_4}):
   - Semana ISO de d (la 53 cuenta como 52) y año ISO k de d.
   - Referencia: conteos diarios del centro en las semanas w−1, w, w+1 (cíclicas dentro de cada año ISO de
     referencia, así la semana 52 nunca toma la semana 1 del año siguiente) de los 5 años normales más
     recientes anteriores a k, solo con días normales según senal_regimen(). Un año «tiene datos» para (c, w)
     si aporta al menos MIN_VALORES_ANIO valores; mínimo 2 años y 30 valores, si no NaN.
   - Marca: rojo si y ≥ q_rojo; amarillo si q75 ≤ y < q_rojo; verde si no; bajo (aparte) si y < q25.
   - Red: peso(c,d) = media del total del centro en d−28 … d−1; cuota_roja = Σ peso·rojo / Σ peso (centros con
     corredor válido); A_red = cuota_roja ≥ U durante D días seguidos.
B. Calibración con 2019–2024: grilla q_rojo × U × D; se queda con 4–12 episodios por año en los tramos normales
   (2019, may–dic 2022, 2023, 2024) y elige la mayor oportunidad media (empate: menos días de alerta).
C. Evaluación por serie, tramo y año, eventos, prueba de estrés y comparación con la regla anterior.
D. Versión anticipada con la GRU (solo total): el mismo corredor aplicado a `pred`, h = 1, 3, 7, 14.

Salidas: salidas/corredor/ (ver resultados_corredor.md).
Correr desde esta carpeta: PYTHONIOENCODING=utf-8 python capa2_corredor.py  (≈ 1 min)

Versión «tasa» (encargo: investigacion_alerta/encargo_corredor_tasa.md), con --version tasa:
   - nivel_anual(c, d) = media de la misma serie del centro en los días normales de d−365 … d−1 (causal, mínimo
     90 días normales con dato; si no, NaN). I(c, d) = y(c, d) / nivel_anual(c, d).
   - El corredor, las marcas, la red, la calibración, la evaluación y los eventos son los mismos, pero sobre I.
   - umbral_pacientes(c, d) = q_rojo(c, w) × nivel_anual(c, d) (en marcas_diarias.parquet).
   - Anticipada: I_pred(c, d, h) = pred(c, d, h) / nivel_anual(c, origen), origen = d − h.
   - Escribe en salidas/corredor_tasa/ y agrega la sección «Conteo vs tasa» (lee salidas/corredor/, sin tocarla).
   La versión por conteos (--version conteo, por defecto) no cambia.
"""
import argparse
import itertools

import numpy as np
import pandas as pd

import comun as C

_args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_args.add_argument("--version", choices=["conteo", "tasa"], default="conteo")
VERSION = _args.parse_args().version
TASA = VERSION == "tasa"
COL = "indice" if TASA else "y"          # columna que se compara con el corredor
MIN_DIAS_NIVEL = 90

DIR_CONTEO = C.DIR_SALIDAS / "corredor"
DIR = C.DIR_SALIDAS / ("corredor_tasa" if TASA else "corredor")
INICIO_EVAL = pd.Timestamp("2019-01-01")
FIN_CALIB = pd.Timestamp("2024-12-31")
FIN_EVAL = C.INICIO_TEST - pd.Timedelta(days=1)          # 05-07-2026; nada del test reservado

ANIOS_REF, MIN_ANIOS, MIN_VALORES, MIN_VALORES_ANIO = 5, 2, 30, 7
CUANTILES = {"q25": 0.25, "q50": 0.50, "q75": 0.75, "q90": 0.90, "q95": 0.95}
GRILLA_Q, GRILLA_U, GRILLA_D = ["q90", "q95"], [0.15, 0.20, 0.25, 0.30, 0.40], [1, 2, 3]
EPISODIOS_MIN, EPISODIOS_MAX = 4, 12
TRAMOS_NORMALES_CALIB = [("2019-01-01", "2019-12-31"), ("2022-05-01", "2022-12-31"),
                         ("2023-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31")]
ANIOS_NORMALES_CALIB = [2019, 2022, 2023, 2024]
VENTANA_EVENTO, VENTANA_PEAK = 21, 60
ESTRES = (pd.Timestamp("2020-03-16"), pd.Timestamp("2020-06-30"))
H_ANTICIPADA = [1, 3, 7, 14]
GRUPO_CALENDARIO = {"total": "Gran Concepción (total)", "resp_0_4": "Respiratorio 0–4 años (Gran Concepción)"}
TRAMOS = {"calibración 2019–2024": (INICIO_EVAL, FIN_CALIB),
          "confirmación 2025–jul 2026": (FIN_CALIB + pd.Timedelta(days=1), FIN_EVAL)}

# ---------------------------------------------------------------- datos
info, Y_total, Y_resp, paneles = C.cargar()
senal = C.senal_regimen(Y_total.sum(axis=1, min_count=1), Y_resp.sum(axis=1, min_count=1))  # como gru.cargar_todo()
SERIES = {"total": Y_total, "resp_0_4": paneles["resp_0_4"]}
DIAS = pd.date_range(INICIO_EVAL, FIN_EVAL, freq="D")
PESO = Y_total.rolling(28, min_periods=20).mean()          # PESO.shift(1) = media de d−28 … d−1


def nivel_anual(Y):
    """Media de la serie del centro en los días normales de d−365 … d−1 (ventana [d−365, d) por fecha)."""
    normal = senal["normal"].reindex(Y.index).fillna(False).to_numpy(dtype=bool)
    r = Y.where(np.broadcast_to(normal[:, None], Y.shape)).rolling("365D", closed="left")
    suma, n = r.sum(), r.count()
    return (suma / n).where(n >= MIN_DIAS_NIVEL)


def nivel_a_mano(Y, centro, fecha):
    """Bucle simple: días d−1 … d−365, normales y con dato; NaN si son menos de 90."""
    vals = []
    for k in range(1, 366):
        d = fecha - pd.Timedelta(days=k)
        if d in Y.index and bool(senal["normal"].get(d, False)) and pd.notna(Y.at[d, centro]):
            vals.append(float(Y.at[d, centro]))
    return (np.mean(vals) if len(vals) >= MIN_DIAS_NIVEL else np.nan), len(vals)


NIVEL, INDICE = {}, {}
if TASA:
    for _s, _Y in SERIES.items():
        assert _Y.index.equals(pd.date_range(_Y.index[0], _Y.index[-1], freq="D")), "el panel debe ser diario"
        NIVEL[_s] = nivel_anual(_Y)
        INDICE[_s] = _Y / NIVEL[_s]
        # sin fuga: cambiar y(c, d) no puede mover nivel_anual(c, d)
        _c, _d = _Y.columns[0], pd.Timestamp("2024-05-15")
        _Yx = _Y[[_c]].copy()
        _Yx.loc[_d, _c] = 1e9
        assert np.isclose(nivel_anual(_Yx).at[_d, _c], NIVEL[_s].at[_d, _c]), "fuga: nivel_anual incluye el día d"


def anio_semana(fechas):
    iso = pd.DatetimeIndex(fechas).isocalendar()
    return iso["year"].to_numpy().astype(int), np.minimum(iso["week"].to_numpy().astype(int), 52)


def a_largo(panel, nombre):
    df = (panel.rename_axis(index="fecha", columns="IdEstablecimiento").reset_index()
          .melt(id_vars="fecha", var_name="IdEstablecimiento", value_name=nombre))
    return df


def semanas_riesgo(serie):
    cal = pd.read_csv(C.DIR_SALIDAS / "calendario_semanas.csv")
    cal = cal[cal["grupo"] == GRUPO_CALENDARIO[serie]]
    return set(cal.loc[cal["marca"] == "de riesgo", "semana_iso"].astype(int))


# ---------------------------------------------------------------- A. corredor
def referencia(Y):
    """Valores de referencia expandidos: cada día normal aporta a las semanas objetivo w−1, w y w+1."""
    largo = a_largo(Y, "y").dropna(subset=["y"])
    largo["anio"], largo["semana"] = anio_semana(largo["fecha"])
    ref = largo[senal["normal"].reindex(largo["fecha"]).to_numpy()]
    exp = pd.concat([ref.assign(semana_obj=(ref["semana"] - 1 + s) % 52 + 1) for s in (-1, 0, 1)],
                    ignore_index=True)
    return exp


def corredor(Y, serie):
    exp = referencia(Y)
    llave = ["IdEstablecimiento", "semana_obj"]
    n_anio = exp.groupby(llave + ["anio"]).size().rename("n").reset_index()
    con_datos = n_anio[n_anio["n"] >= MIN_VALORES_ANIO]
    anios_obj = range(INICIO_EVAL.year - 1, FIN_EVAL.year + 1)
    salida = []
    for k in anios_obj:
        elegidos = (con_datos[con_datos["anio"] < k].sort_values("anio")
                    .groupby(llave).tail(ANIOS_REF))
        resumen = elegidos.groupby(llave)["anio"].agg(
            n_anios="size", anios_usados=lambda a: ",".join(map(str, sorted(a)))).reset_index()
        validos = resumen[resumen["n_anios"] >= MIN_ANIOS]
        sel = exp.merge(elegidos[llave + ["anio"]], on=llave + ["anio"]).merge(validos[llave], on=llave)
        if sel.empty:
            continue
        assert sel["anio"].max() < k, f"fuga: el corredor de {k} usa el año {sel['anio'].max()}"
        g = sel.groupby(llave)["y"]
        q = g.quantile(list(CUANTILES.values())).unstack()
        q.columns = list(CUANTILES)
        q["n_valores"] = g.size()
        q = q.reset_index().merge(resumen, on=llave)
        q.loc[q["n_valores"] < MIN_VALORES, list(CUANTILES)] = np.nan
        # comprobación «por construcción»: % de los valores de referencia ≥ q90 / ≥ q95
        chk = sel.merge(q[llave + ["q90", "q95"]], on=llave)
        q = q.merge(chk.assign(r90=chk["y"] >= chk["q90"], r95=chk["y"] >= chk["q95"])
                    .groupby(llave)[["r90", "r95"]].mean().mul(100)
                    .rename(columns={"r90": "pct_ref_sobre_q90", "r95": "pct_ref_sobre_q95"}).reset_index(),
                    on=llave, how="left")
        salida.append(q.assign(anio=k))
    c = pd.concat(salida, ignore_index=True).rename(columns={"semana_obj": "semana"})
    c["anio_max_ref"] = c["anios_usados"].str.split(",").map(lambda a: max(map(int, a)))
    assert (c["anio_max_ref"] < c["anio"]).all(), "fuga: años de referencia ≥ año evaluado"
    c.insert(0, "serie", serie)
    return c[["serie", "IdEstablecimiento", "anio", "semana", *CUANTILES, "n_valores", "n_anios", "anios_usados",
              "pct_ref_sobre_q90", "pct_ref_sobre_q95"]]


def percentil_a_mano(Y, centro, k, w):
    """Recalcula un corredor con bucles simples, para comprobar la versión vectorizada."""
    s = Y[centro].dropna()
    anios, semanas = anio_semana(s.index)
    normal = senal["normal"].reindex(s.index).to_numpy()
    ventana = {(w - 2) % 52 + 1, w, w % 52 + 1}
    usados = []
    for j in range(k - 1, 2000, -1):
        vals = s.to_numpy()[(anios == j) & np.isin(semanas, list(ventana)) & normal]
        if len(vals) >= MIN_VALORES_ANIO:
            usados.append(vals)
        if len(usados) == ANIOS_REF:
            break
    v = np.concatenate(usados)
    return np.percentile(v, [25, 50, 75, 90, 95]), len(v), len(usados)


# ---------------------------------------------------------------- marcas y red
def marcas(Y, corr, serie):
    m = a_largo(Y, "y")
    if TASA:
        for nombre, panel in (("indice", INDICE[serie]), ("nivel_anual", NIVEL[serie])):
            otro = a_largo(panel, nombre)
            assert otro["fecha"].equals(m["fecha"]) and otro["IdEstablecimiento"].equals(m["IdEstablecimiento"])
            m[nombre] = otro[nombre].to_numpy()
    m = m[(m["fecha"] >= INICIO_EVAL) & (m["fecha"] <= FIN_EVAL)]
    m["anio"], m["semana"] = anio_semana(m["fecha"])
    m = m.merge(corr.drop(columns="serie"), on=["IdEstablecimiento", "anio", "semana"], how="left")
    m = m.merge(a_largo(PESO.shift(1), "peso"), on=["fecha", "IdEstablecimiento"], how="left")
    m["valido"] = m[COL].notna() & m["q90"].notna() & m["peso"].notna()
    for q in GRILLA_Q:
        m[f"rojo_{q}"] = m["valido"] & (m[COL] >= m[q])
    m["bajo"] = m["valido"] & (m[COL] < m["q25"])
    m.insert(0, "serie", serie)
    return m


def cuota(m, col):
    v = m[m["valido"]]
    num = (v["peso"] * v[col]).groupby(v["fecha"]).sum()
    den = v["peso"].groupby(v["fecha"]).sum()
    return (num / den).reindex(DIAS)


def alerta_red(cuota_dia, U, D):
    sobre = (cuota_dia >= U).astype(int)  # NaN → no
    return sobre.rolling(D, min_periods=D).sum().eq(D)


def inicios_episodio(a):
    return a & ~a.shift(1, fill_value=False)


def en_tramos(idx, tramos):
    sel = pd.Series(False, index=idx)
    for ini, fin in tramos:
        sel[ini:fin] = True
    return sel


def peaks(Y):
    """Peak de cada año: día con la mayor suma móvil de 7 días (centrada) de la red, entre marzo y noviembre."""
    s7 = Y.sum(axis=1, min_count=1).rolling(7, center=True, min_periods=7).sum()
    out = {}
    for anio in range(INICIO_EVAL.year, FIN_EVAL.year + 1):
        tramo = s7[f"{anio}-03-01":min(pd.Timestamp(f"{anio}-11-30"), FIN_EVAL)].dropna()
        if len(tramo):
            out[anio] = tramo.idxmax()
    return out


def oportunidad(a, peak):
    """Días entre la primera alerta roja de red (hasta 60 días antes del peak) y el peak; NaN si no suena."""
    ventana = a[peak - pd.Timedelta(days=VENTANA_PEAK):peak]
    hits = ventana[ventana]
    return (hits.index[0], (peak - hits.index[0]).days) if len(hits) else (pd.NaT, np.nan)


# ---------------------------------------------------------------- eventos (los de capa2_alerta.py)
eventos = pd.read_csv(C.DIR_SALIDAS / "eventos.csv", parse_dates=["inicio", "fin", "primera_alerta"])
en_evento = pd.Series(False, index=DIAS)
for _, e in eventos.dropna(subset=["inicio"]).iterrows():
    en_evento[e["inicio"] - pd.Timedelta(days=VENTANA_EVENTO):e["fin"] + pd.Timedelta(days=VENTANA_EVENTO)] = True

previa = pd.read_csv(C.DIR_SALIDAS / "alerta_diaria.csv", parse_dates=["fecha"], keep_default_na=False)
previa = previa.set_index("fecha")["alerta"].reindex(DIAS)          # NaN = días sin regla anterior (2019)
a_previa = previa.fillna("").ne("")
cubre_previa = previa.notna()

_, SEMANA_DIA = anio_semana(DIAS)


def falsas(a, riesgo):
    return a & ~en_evento & ~pd.Series(np.isin(SEMANA_DIA, list(riesgo)), index=DIAS)


# ---------------------------------------------------------------- A + B: por serie
todo_corr, todo_marcas, todo_red, todo_calib, todo_eval, todo_ev, comprob = [], [], [], [], [], [], []
elegidos, comprob_nivel = {}, []
for serie, Y in SERIES.items():
    print(f"\n=== Serie {serie} (versión {VERSION})")
    Y_val = INDICE[serie] if TASA else Y               # lo que se compara con el corredor
    corr = corredor(Y_val, serie)
    todo_corr.append(corr)
    if TASA:  # comprobación a mano de nivel_anual e I
        for centro, fecha in [("18-100", "2024-05-15"), ("19-803", "2025-01-02"), ("201018", "2022-07-25")]:
            fecha = pd.Timestamp(fecha)
            n_m, dias_m = nivel_a_mano(Y, centro, fecha)
            n_v, y_d = NIVEL[serie].at[fecha, centro], Y.at[fecha, centro]
            assert np.isclose(n_m, n_v, equal_nan=True), f"nivel_anual a mano distinto: {centro} {fecha:%F}"
            assert np.isclose(y_d / n_m, INDICE[serie].at[fecha, centro], equal_nan=True)
            comprob_nivel.append({"serie": serie, "centro": centro, "fecha": fecha.date(), "y": y_d,
                                  "dias_normales_ventana": dias_m, "nivel_anual_mano": round(n_m, 4),
                                  "nivel_anual_script": round(float(n_v), 4), "I_mano": round(y_d / n_m, 4),
                                  "I_script": round(float(INDICE[serie].at[fecha, centro]), 4), "coincide": True})
    # comprobación a mano de 3 percentiles
    for centro, k, w in [("18-100", 2024, 20), ("19-803", 2025, 1), ("201018", 2023, 30)]:
        fila = corr[(corr["IdEstablecimiento"] == centro) & (corr["anio"] == k) & (corr["semana"] == w)].iloc[0]
        q_mano, n_mano, a_mano = percentil_a_mano(Y_val, centro, k, w)
        q_vec = fila[list(CUANTILES)].to_numpy(dtype=float)
        assert np.allclose(q_mano, q_vec) and n_mano == fila["n_valores"] and a_mano == fila["n_anios"], \
            f"percentil a mano distinto: {centro} {k} s{w}"
        comprob.append({"serie": serie, "centro": centro, "anio": k, "semana": w, "n_valores": n_mano,
                        "anios_usados": fila["anios_usados"],
                        **{f"{n}_mano": round(v, 2) for n, v in zip(CUANTILES, q_mano)},
                        **{f"{n}_script": round(v, 2) for n, v in zip(CUANTILES, q_vec)}, "coincide": True})

    m = marcas(Y, corr, serie)
    riesgo = semanas_riesgo(serie)
    pk = peaks(Y)
    normal_calib = en_tramos(DIAS, TRAMOS_NORMALES_CALIB)
    anios_normal_calib = normal_calib.sum() / 365.25
    cal_idx = (DIAS <= FIN_CALIB)

    cuotas = {q: cuota(m, f"rojo_{q}") for q in GRILLA_Q}
    calib = []
    for q, U, D in itertools.product(GRILLA_Q, GRILLA_U, GRILLA_D):
        a = alerta_red(cuotas[q], U, D)
        ini = inicios_episodio(a)
        ops = [oportunidad(a, pk[anio])[1] for anio in ANIOS_NORMALES_CALIB]
        calib.append({"serie": serie, "q_rojo": q, "U": U, "D": D,
                      "episodios_por_anio_normal": round(ini[normal_calib].sum() / anios_normal_calib, 2),
                      "episodios_normales": int(ini[normal_calib].sum()),
                      "dias_alerta_normales": int(a[normal_calib].sum()),
                      "dias_alerta_2019_2024": int(a[cal_idx].sum()),
                      "pct_dias_alerta_2019_2024": round(100 * a[cal_idx].mean(), 2),
                      "oportunidad_media_dias": round(float(np.nan_to_num(ops).mean()), 2),
                      "anios_con_alerta_antes_del_peak": int(np.sum(~np.isnan(ops))),
                      **{f"oportunidad_{anio}": o for anio, o in zip(ANIOS_NORMALES_CALIB, ops)}})
    calib = pd.DataFrame(calib)
    calib["en_rango_4_12"] = calib["episodios_por_anio_normal"].between(EPISODIOS_MIN, EPISODIOS_MAX)
    candidatos = calib[calib["en_rango_4_12"]]
    if candidatos.empty:
        raise SystemExit(f"{serie}: ninguna combinación da 4–12 episodios por año; revisar la grilla.")
    eleg = candidatos.sort_values(["oportunidad_media_dias", "dias_alerta_normales"], ascending=[False, True]).iloc[0]
    calib["elegido"] = calib.index == eleg.name
    todo_calib.append(calib)
    Q, U, D = eleg["q_rojo"], float(eleg["U"]), int(eleg["D"])
    elegidos[serie] = (Q, U, D)
    print(f"Elegido: {Q}, U = {U}, D = {D} ({eleg['episodios_por_anio_normal']} episodios/año normal, "
          f"oportunidad media {eleg['oportunidad_media_dias']} días); {len(candidatos)} de {len(calib)} en rango")

    # ---- marcas y red con los parámetros elegidos
    m["q_rojo_usado"] = Q
    m["marca"] = np.where(~m["valido"], None,
                          np.where(m[f"rojo_{Q}"], "rojo", np.where(m[COL] >= m["q75"], "amarillo", "verde")))
    if TASA:
        m["umbral_pacientes"] = m[Q] * m["nivel_anual"]
        cols_m = ["serie", "fecha", "IdEstablecimiento", "y", "nivel_anual", "indice", *CUANTILES, "n_valores",
                  "peso", "q_rojo_usado", "umbral_pacientes", "marca", "bajo"]
    else:
        cols_m = ["serie", "fecha", "IdEstablecimiento", "y", *CUANTILES, "n_valores", "peso", "q_rojo_usado",
                  "marca", "bajo"]
    todo_marcas.append(m[cols_m].assign(normal_fecha=senal["normal"].reindex(m["fecha"]).to_numpy()))
    cr = cuotas[Q]
    a = alerta_red(cr, U, D)
    v = m[m["valido"]]
    algun_rojo = v.groupby("fecha")[f"rojo_{Q}"].any().reindex(DIAS, fill_value=False)
    nivel = np.where(a, "rojo", np.where(algun_rojo | (cr >= U), "amarillo", "verde"))
    red = pd.DataFrame({"serie": serie, "fecha": DIAS, "cuota_roja": cr.round(4).to_numpy(),
                        "cuota_bajo": cuota(m, "bajo").round(4).to_numpy(),
                        "centros_validos": v.groupby("fecha").size().reindex(DIAS, fill_value=0).to_numpy(),
                        "centros_rojos": v.groupby("fecha")[f"rojo_{Q}"].sum().reindex(DIAS, fill_value=0).to_numpy(),
                        "nivel_red": nivel, "A_red": a.astype(int).to_numpy()})
    red["nivel_red"] = np.where(red["cuota_roja"].isna(), "sin corredor", red["nivel_red"])
    todo_red.append(red)

    # ---- C.4 eventos
    for _, e in eventos.dropna(subset=["inicio"]).iterrows():
        ventana = a[e["inicio"] - pd.Timedelta(days=VENTANA_EVENTO):e["fin"]]
        hits = ventana[ventana]
        cb = cuota(m, "bajo")[e["inicio"]:e["fin"]]
        cr_v = cr[e["inicio"]:e["fin"]]
        todo_ev.append({"serie": serie, "parametros": f"{Q}, U = {U}, D = {D}", "evento": e["evento"],
                        "inicio": e["inicio"].date(), "fin": e["fin"].date(), "esperado": e["esperado"],
                        "corredor_sono": bool(len(hits)),
                        "corredor_primera_alerta": hits.index[0].date() if len(hits) else None,
                        "corredor_dias_respecto_inicio": (hits.index[0] - e["inicio"]).days if len(hits) else np.nan,
                        "corredor_dias_alerta_en_ventana": int(ventana.sum()),
                        "cuota_roja_media_evento": round(cr_v.mean(), 3),
                        "cuota_bajo_media_evento": round(cb.mean(), 3),
                        "regla_anterior_detecto": e["detecto"],
                        "regla_anterior_primera_alerta": e["primera_alerta"].date() if pd.notna(e["primera_alerta"])
                        else None,
                        "regla_anterior_dias_respecto_inicio": e["dias_respecto_inicio"]})

    # ---- C. evaluación por año y tramo
    fls = falsas(a, riesgo)
    fls_prev = falsas(a_previa, semanas_riesgo("total")) & cubre_previa
    riesgo_dia = pd.Series(np.isin(SEMANA_DIA, list(riesgo)), index=DIAS)
    normal_dia = senal["normal"].reindex(DIAS)
    v_normal = v[v["fecha"].map(senal["normal"])]

    def fila_eval(sel_dias, etiqueta, tramo):
        dias = DIAS[sel_dias]
        vn = v_normal[v_normal["fecha"].isin(dias)]
        ini = inicios_episodio(a)
        f = {"serie": serie, "parametros": f"{Q}, U = {U}, D = {D}", "tramo": tramo, "anio": etiqueta,
             "dias": int(sel_dias.sum()), "dias_normales": int(normal_dia[sel_dias].sum()),
             "dias_centro_normales": len(vn),
             "pct_dc_rojo_q90_normales": round(100 * vn["rojo_q90"].mean(), 2) if len(vn) else np.nan,
             "pct_dc_rojo_q95_normales": round(100 * vn["rojo_q95"].mean(), 2) if len(vn) else np.nan,
             "pct_dc_amarillo_normales": round(100 * ((vn[COL] >= vn["q75"]) & ~vn[f"rojo_{Q}"]).mean(), 2)
             if len(vn) else np.nan,
             "pct_dc_bajo_normales": round(100 * vn["bajo"].mean(), 2) if len(vn) else np.nan,
             "dias_alerta_red": int(a[sel_dias].sum()), "episodios": int(ini[sel_dias].sum()),
             "dias_nivel_rojo": int((red["nivel_red"].to_numpy()[sel_dias] == "rojo").sum()),
             "dias_nivel_amarillo": int((red["nivel_red"].to_numpy()[sel_dias] == "amarillo").sum()),
             "dias_nivel_verde": int((red["nivel_red"].to_numpy()[sel_dias] == "verde").sum()),
             "dias_semanas_riesgo": int(riesgo_dia[sel_dias].sum()),
             "alerta_en_semanas_riesgo": int((a & riesgo_dia)[sel_dias].sum()),
             "alerta_fuera_semanas_riesgo": int((a & ~riesgo_dia)[sel_dias].sum()),
             "falsas_alarmas": int(fls[sel_dias].sum()),
             "regla_anterior_dias_cubiertos": int(cubre_previa[sel_dias].sum()),
             "regla_anterior_dias_alerta": int(a_previa[sel_dias & cubre_previa].sum()),
             "regla_anterior_falsas_alarmas": int(fls_prev[sel_dias].sum())}
        return f

    for tramo, (ini_t, fin_t) in TRAMOS.items():
        sel_t = (DIAS >= ini_t) & (DIAS <= fin_t)
        filas_anio = []
        for anio in sorted(set(DIAS[sel_t].year)):
            f = fila_eval(sel_t & (DIAS.year == anio), anio, tramo)
            if anio in pk:
                primera, op = oportunidad(a, pk[anio])
                f.update({"peak": pk[anio].date(), "primera_alerta_antes_peak": primera.date() if pd.notna(primera)
                          else None, "oportunidad_dias": op})
            ev_anio = [x for x in todo_ev if x["serie"] == serie and x["inicio"].year == anio]
            f["eventos_en_el_anio"] = len(ev_anio)
            f["corredor_eventos_detectados"] = sum(x["corredor_sono"] for x in ev_anio)
            f["regla_anterior_eventos_detectados"] = sum(bool(x["regla_anterior_detecto"]) for x in ev_anio)
            filas_anio.append(f)
            todo_eval.append(f)
        f = fila_eval(sel_t, "todos", tramo)
        ops = np.array([x.get("oportunidad_dias", np.nan) for x in filas_anio if "peak" in x], dtype=float)
        f["oportunidad_dias"] = round(float(np.nan_to_num(ops).mean()), 2) if len(ops) else np.nan  # sin alerta = 0
        f["anios_con_alerta_antes_del_peak"] = f"{int((~np.isnan(ops)).sum())} de {len(ops)}"
        for col in ("eventos_en_el_anio", "corredor_eventos_detectados", "regla_anterior_eventos_detectados"):
            f[col] = sum(x[col] for x in filas_anio)
        todo_eval.append(f)

    # ---- C.5 estrés
    est = v[(v["fecha"] >= ESTRES[0]) & (v["fecha"] <= ESTRES[1])]
    todo_eval.append({"serie": serie, "parametros": f"{Q}, U = {U}, D = {D}", "tramo": "estrés pandemia",
                      "anio": "16-03 a 30-06-2020", "dias": int(est["fecha"].nunique()),
                      "dias_centro_normales": len(est),
                      "pct_dc_bajo_estres": round(100 * est["bajo"].mean(), 2),
                      "pct_dc_rojo_estres": round(100 * est[f"rojo_{Q}"].mean(), 2),
                      "dias_alerta_red": int(a[ESTRES[0]:ESTRES[1]].sum())})

# ---------------------------------------------------------------- D. versión anticipada (solo total)
Q, U, D = elegidos["total"]
corr_t = todo_corr[0]
red_real = todo_red[0].set_index("fecha")["A_red"].astype(bool)
pred = pd.read_parquet(C.DIR_SALIDAS / "predicciones_capa1.parquet",
                       columns=["serie", "origen", "fecha", "h", "IdEstablecimiento", "y", "pred"])
pred = pred[(pred["serie"] == "total") & pred["h"].isin(H_ANTICIPADA) & (pred["fecha"] <= FIN_EVAL)]
assert pred["fecha"].max() < C.INICIO_TEST
assert ((pred["fecha"] - pred["origen"]).dt.days == pred["h"]).all(), "origen ≠ fecha − h"
pred["anio"], pred["semana"] = anio_semana(pred["fecha"])
pred = pred.merge(corr_t[["IdEstablecimiento", "anio", "semana", Q]], on=["IdEstablecimiento", "anio", "semana"],
                  how="left")
if TASA:  # I_pred = pred / nivel_anual(c, origen): solo lo conocido en el origen
    pred = pred.merge(a_largo(NIVEL["total"], "nivel_origen").rename(columns={"fecha": "origen"}),
                      on=["origen", "IdEstablecimiento"], how="left")
    pred["pred"] = pred["pred"] / pred["nivel_origen"]
anticipada, filas_dia = [], []
for h in H_ANTICIPADA:
    p = pred[pred["h"] == h]
    # peso causal para un pronóstico hecho en el origen d − h: media del total en d−h−27 … d−h
    p = p.merge(a_largo(PESO.shift(h), "peso"), on=["fecha", "IdEstablecimiento"], how="left")
    p = p[p["pred"].notna() & p[Q].notna() & p["peso"].notna()]
    p = p.assign(rojo_pron=p["pred"] >= p[Q])
    cp = ((p["peso"] * p["rojo_pron"]).groupby(p["fecha"]).sum() / p["peso"].groupby(p["fecha"]).sum()).reindex(DIAS)
    ap = alerta_red(cp, U, D)
    hay = cp.notna()
    for tramo, (ini_t, fin_t) in TRAMOS.items():
        sel = hay & (DIAS >= ini_t) & (DIAS <= fin_t)
        r, pr = red_real[sel], ap[sel]
        vp, fp = int((r & pr).sum()), int((~r & pr).sum())
        fn, vn = int((r & ~pr).sum()), int((~r & ~pr).sum())
        # episodios reales: ¿la GRU marcó el primer día? ¿algún día? anticipación = h − (primer día marcado − inicio)
        ini_ep = red_real[sel][inicios_episodio(red_real)[sel]].index
        primer, alguno, antic = 0, 0, []
        for s in ini_ep:
            fin_ep = red_real[s:][~red_real[s:]].index
            fin_ep = (fin_ep[0] - pd.Timedelta(days=1)) if len(fin_ep) else DIAS[-1]
            marcados = ap[s:fin_ep][ap[s:fin_ep]].index
            primer += bool(ap.get(s, False))
            if len(marcados):
                alguno += 1
                antic.append(h - (marcados[0] - s).days)
        anticipada.append({"h": h, "tramo": tramo, "parametros": f"{Q}, U = {U}, D = {D}", "dias": int(sel.sum()),
                           "dias_alerta_real": int(r.sum()), "dias_alerta_pronosticada": int(pr.sum()),
                           "VP": vp, "FP": fp, "FN": fn, "VN": vn,
                           "sensibilidad_%": round(100 * vp / (vp + fn), 1) if vp + fn else np.nan,
                           "especificidad_%": round(100 * vn / (vn + fp), 1) if vn + fp else np.nan,
                           "VPP_%": round(100 * vp / (vp + fp), 1) if vp + fp else np.nan,
                           "episodios_reales": len(ini_ep), "episodios_primer_dia_pronosticado": primer,
                           "episodios_con_algun_dia_pronosticado": alguno,
                           "anticipacion_mediana_dias": float(np.median(antic)) if antic else np.nan,
                           "anticipacion_min_dias": min(antic) if antic else np.nan,
                           "anticipacion_max_dias": max(antic) if antic else np.nan})
anticipada = pd.DataFrame(anticipada)

# ---------------------------------------------------------------- guardar
DIR.mkdir(parents=True, exist_ok=True)
corr_all = pd.concat(todo_corr, ignore_index=True)
marcas_all = pd.concat(todo_marcas, ignore_index=True)
red_all = pd.concat(todo_red, ignore_index=True)
calib_all = pd.concat(todo_calib, ignore_index=True)
eval_all = pd.DataFrame(todo_eval)
ev_all = pd.DataFrame(todo_ev)
comprob = pd.DataFrame(comprob)
corr_all.to_parquet(DIR / "corredor_percentiles.parquet", index=False)
marcas_all.to_parquet(DIR / "marcas_diarias.parquet", index=False)
red_all.to_csv(DIR / "alerta_red_corredor.csv", index=False)
calib_all.to_csv(DIR / "calibracion_corredor.csv", index=False)
eval_all.to_csv(DIR / "evaluacion_corredor.csv", index=False)
ev_all.to_csv(DIR / "eventos_corredor.csv", index=False)
anticipada.to_csv(DIR / "anticipada_corredor.csv", index=False)
comprob.to_csv(DIR / "comprobacion_percentiles.csv", index=False)
comprob_nivel = pd.DataFrame(comprob_nivel)
if TASA:
    comprob_nivel.to_csv(DIR / "comprobacion_nivel_anual.csv", index=False)

# ---------------------------------------------------------------- resultados_corredor.md (solo hechos)
PEND = "\n**Interpretación (grupo):** _pendiente_\n"


def tabla(df):
    """Tabla Markdown sin depender de tabulate."""
    def celda(x):
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return "—"
        if isinstance(x, (float, np.floating)):
            return f"{x:g}" if float(x).is_integer() else f"{x:.2f}"
        return str(x)
    filas = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    filas += ["| " + " | ".join(celda(x) for x in fila) + " |" for fila in df.itertuples(index=False)]
    return "\n".join(filas)


md = ["# Alerta por corredor endémico (Candidato 1): resultados",
      "",
      f"Generado por `capa2_corredor.py`. Datos 01-01-2019 a {FIN_EVAL:%d-%m-%Y}; nada del test reservado "
      f"(desde {C.INICIO_TEST:%d-%m-%Y}). Encargo: `investigacion_alerta/encargo_corredor.md`. "
      "Este archivo solo trae hechos.",
      "",
      "## 1. Cómo se calculó",
      "",
      "- **Series:** total de atenciones (causa 1) y respiratorio 0–4 años (causa 2, menores de 1 + 1 a 4), "
      "por centro y día.",
      "- **Semana y año:** semana ISO (la 53 cuenta como 52) y año ISO del día. El corredor del año k usa solo "
      "años ISO < k (hay `assert`).",
      f"- **Referencia de (centro, semana w, año k):** conteos diarios de las semanas w−1, w, w+1 (cíclicas dentro "
      f"de cada año de referencia) de los {ANIOS_REF} años más recientes anteriores a k que aportan al menos "
      f"{MIN_VALORES_ANIO} días normales en esa ventana. Días normales: `senal_regimen()` del Gran Concepción, "
      f"igual que `gru.cargar_todo()`. Mínimo {MIN_ANIOS} años y {MIN_VALORES} valores; si no, NaN.",
      "- **Percentiles:** q25, q50, q75, q90, q95 (interpolación lineal de pandas/numpy).",
      "- **Marca diaria:** rojo si y ≥ q_rojo; amarillo si q75 ≤ y < q_rojo; verde si no; `bajo` (aparte) si y < q25.",
      "- **Red:** peso = media del total del centro en d−28 … d−1 (mínimo 20 días); cuota_roja = Σ peso·rojo / "
      "Σ peso, solo centros con corredor y peso válidos; A_red = cuota_roja ≥ U durante D días seguidos. "
      "Nivel de red: rojo = A_red; amarillo = al menos un centro rojo o cuota_roja ≥ U sin persistencia; verde si no.",
      "- **Tablas por año:** año calendario de la fecha (el corredor de cada día usa su año ISO).",
      "- **Episodio:** racha de días seguidos con A_red = 1; se cuenta en el tramo donde empieza.",
      "- **Peak del año:** día con la mayor suma móvil de 7 días **centrada** de la serie sumada en la red, entre "
      "el 1-mar y el 30-nov (2026: hasta el 05-07). **Oportunidad** = días entre la primera alerta roja de red "
      f"en [peak − {VENTANA_PEAK}, peak] y el peak; NaN si no suena.",
      "- **Calibración (2019–2024):** grilla q_rojo ∈ {q90, q95} × U ∈ {0,15 … 0,40} × D ∈ {1, 2, 3}. Episodios "
      "por año = episodios que empiezan en los tramos normales (2019, 01-05 a 31-12-2022, 2023, 2024) ÷ días de "
      "esos tramos / 365,25. Se quedan las que dan 4–12; gana la mayor oportunidad media en 2019, 2022, 2023 y "
      "2024 (un año sin alerta antes del peak cuenta 0 días); empate: menos días de alerta en los tramos normales.",
      f"- **Eventos:** los de `salidas/eventos.csv`. Ventana de detección: inicio − {VENTANA_EVENTO} días hasta el "
      "fin (igual que `capa2_alerta.py`). La alerta del corredor solo mira hacia arriba (rojo); para eventos "
      "«bajo» se informa además la cuota ponderada de centros en `bajo`.",
      f"- **Falsas alarmas:** días con A_red = 1 fuera de toda ventana de evento (inicio − {VENTANA_EVENTO} a fin + "
      f"{VENTANA_EVENTO}) y fuera de las semanas «de riesgo» de la capa 4 (grupo de la serie). Para la regla "
      "anterior se usa la misma definición con las semanas de riesgo del total, solo en los días que cubre "
      "(desde 2020).",
      "- **Versión anticipada (D):** `rojo_pronosticado = pred ≥ q_rojo` con el corredor de la fecha objetivo. "
      "El peso usa solo lo conocido en el origen (media de d−h−27 … d−h). Misma U y D, aplicadas a la serie "
      "diaria de cada h. Se compara con A_red real del mismo día. Anticipación de un episodio = h − (primer día "
      "del episodio marcado por el pronóstico − inicio del episodio).",
      ""]

if TASA:  # misma estructura; solo cambian las líneas que dependen de comparar I en vez de y
    cambios = {
        "# Alerta por corredor endémico (Candidato 1): resultados":
            "# Alerta por corredor endémico sobre tasas (índice respecto al nivel anual del centro): resultados",
        "Generado por `capa2_corredor.py`.": "Generado por `capa2_corredor.py --version tasa`.",
        "`investigacion_alerta/encargo_corredor.md`.":
            "`investigacion_alerta/encargo_corredor_tasa.md` (sobre `encargo_corredor.md`).",
        "conteos diarios de las semanas": "índices diarios I de las semanas",
        "- **Marca diaria:** rojo si y ≥ q_rojo; amarillo si q75 ≤ y < q_rojo; verde si no; `bajo` (aparte) si y < q25.":
            "- **Marca diaria:** rojo si I ≥ q_rojo; amarillo si q75 ≤ I < q_rojo; verde si no; `bajo` (aparte) si "
            "I < q25. **Umbral equivalente en pacientes** (en `marcas_diarias.parquet`): `umbral_pacientes` = "
            "q_rojo × nivel_anual.",
        "`rojo_pronosticado = pred ≥ q_rojo` con el corredor de la fecha objetivo.":
            "`I_pred = pred / nivel_anual(c, origen)` (origen = d − h, columna `origen` de "
            "`predicciones_capa1.parquet`; `assert` de que origen = fecha − h) y `rojo_pronosticado = I_pred ≥ q_rojo` "
            "con el corredor de la fecha objetivo.",
    }
    for viejo, nuevo in cambios.items():
        assert any(viejo in x for x in md), f"texto no encontrado: {viejo}"
        md = [x.replace(viejo, nuevo) for x in md]
    pos = next(i for i, x in enumerate(md) if x.startswith("- **Series:**")) + 1
    md.insert(pos, f"- **Índice (versión tasa):** `nivel_anual(c, d)` = media de la misma serie del centro en los "
                   f"días normales (`senal[\"normal\"]`) de d−365 … d−1 (`rolling(\"365D\", closed=\"left\")`; no "
                   f"incluye d). Mínimo {MIN_DIAS_NIVEL} días normales con dato; si no, NaN. `I(c, d) = y(c, d) / "
                   "nivel_anual(c, d)`. El corredor, la red, la calibración, la evaluación y los eventos se calculan "
                   "igual que en la versión por conteos, pero sobre I. El peso de cada centro y el peak del año siguen "
                   "en conteos.")

md += ["## 2. Comprobaciones", ""]
if TASA:
    md += ["- **Sin fuga en `nivel_anual`:** la ventana es [d−365, d) por fecha; `assert` de que poner y(c, d) = 10⁹ "
           "no cambia `nivel_anual(c, d)` (un centro, 15-05-2024, cada serie).",
           "- **`nivel_anual` e I a mano** (bucle día por día de d−1 a d−365 contra la versión vectorizada; "
           "`assert` de igualdad):", "",
           tabla(comprob_nivel), ""]
c1 = (corr_all.dropna(subset=["q90"]).groupby("serie")[["pct_ref_sobre_q90", "pct_ref_sobre_q95"]].mean().round(2)
      .reset_index())
md += ["- **Sin fuga:** `assert` en cada año: el año de referencia más reciente es siempre < año evaluado "
       f"(diferencia mínima año evaluado − año de referencia más reciente: "
       f"{int((corr_all['anio'] - corr_all['anios_usados'].str.split(',').map(lambda a: max(map(int, a)))).min())}).",
       "- **Percentiles a mano** (bucle simple contra la versión vectorizada; `assert` de igualdad):", "",
       tabla(comprob[["serie", "centro", "anio", "semana", "n_valores", "anios_usados", "q25_mano", "q90_mano",
                      "q95_mano", "q90_script", "q95_script", "coincide"]]), "",
       "- **Por construcción, dentro de la referencia:** % medio de los valores de referencia ≥ q90 y ≥ q95 "
       + ("(los empates suben el porcentaje):" if TASA else "(con conteos enteros los empates suben el porcentaje):"),
       "", tabla(c1), ""]
c1_fuera = eval_all[eval_all["anio"] == "todos"][["serie", "tramo", "pct_dc_rojo_q90_normales",
                                                   "pct_dc_rojo_q95_normales"]]
md += ["- **C.1 fuera de la referencia** (días-centro de días normales del año evaluado; nominal 10 % con q90 y "
       "5 % con q95). Detalle por año en la sección 4:", "", tabla(c1_fuera), ""]

md += ["## 3. Calibración (2019–2024)", ""]
for serie in SERIES:
    cs = calib_all[calib_all["serie"] == serie]
    md += [f"### {serie}", "",
           f"Combinaciones en el rango 4–12 episodios/año: {int(cs['en_rango_4_12'].sum())} de {len(cs)}.", "",
           tabla(cs[cs["en_rango_4_12"]].sort_values(["oportunidad_media_dias", "dias_alerta_normales"],
                                                    ascending=[False, True])
                 [["q_rojo", "U", "D", "episodios_por_anio_normal", "dias_alerta_normales",
                   "oportunidad_media_dias", "anios_con_alerta_antes_del_peak", "elegido"]].head(10)), "",
           f"**Elegido:** {elegidos[serie][0]}, U = {elegidos[serie][1]}, D = {elegidos[serie][2]}. "
           "Grilla completa en `calibracion_corredor.csv`.", ""]
md.append(PEND)

cols_anio = ["tramo", "anio", "dias", "pct_dc_rojo_q90_normales", "pct_dc_rojo_q95_normales",
             "pct_dc_bajo_normales", "dias_alerta_red", "episodios", "alerta_en_semanas_riesgo",
             "alerta_fuera_semanas_riesgo", "peak", "oportunidad_dias", "falsas_alarmas",
             "regla_anterior_dias_alerta", "regla_anterior_falsas_alarmas", "eventos_en_el_anio",
             "corredor_eventos_detectados", "regla_anterior_eventos_detectados"]
md += ["## 4. Evaluación por año (parámetros elegidos)", "",
       "`pct_dc_*`: % de días-centro en días normales. `alerta_*_semanas_riesgo`: días de A_red = 1 dentro y "
       "fuera de las semanas «de riesgo». `regla_anterior_*`: `salidas/alerta_diaria.csv` (cubre desde 2020).", ""]
for serie in SERIES:
    es = eval_all[(eval_all["serie"] == serie) & (eval_all["tramo"] != "estrés pandemia")]
    md += [f"### {serie} ({elegidos[serie][0]}, U = {elegidos[serie][1]}, D = {elegidos[serie][2]})", "",
           tabla(es[cols_anio]), ""]
    niveles = es[es["anio"] == "todos"][["tramo", "dias", "dias_nivel_rojo", "dias_nivel_amarillo", "dias_nivel_verde"]]
    md += ["Días por nivel de red:", "", tabla(niveles), ""]
md.append(PEND)

md += ["## 5. Eventos", "", tabla(ev_all[["serie", "evento", "inicio", "esperado", "corredor_sono",
                                           "corredor_primera_alerta", "corredor_dias_respecto_inicio",
                                           "cuota_bajo_media_evento", "regla_anterior_detecto",
                                           "regla_anterior_dias_respecto_inicio"]]), "", PEND]

est = eval_all[eval_all["tramo"] == "estrés pandemia"]
md += ["## 6. Prueba de estrés: pandemia (16-03 a 30-06-2020)", "",
       tabla(est[["serie", "dias", "dias_centro_normales", "pct_dc_bajo_estres", "pct_dc_rojo_estres",
                  "dias_alerta_red"]].rename(columns={"dias_centro_normales": "dias_centro"})), "", PEND]

md += ["## 7. Versión anticipada con la GRU (total)", "",
       f"Parámetros del total: {Q}, U = {U}, D = {D}. Tramos por fecha objetivo.", "",
       "**¿Con cuántos días de anticipación la GRU predice que la red entra en rojo?** Episodios reales cuyo "
       "primer día quedó marcado por el pronóstico hecho h días antes:", ""]
for tramo in TRAMOS:
    x = anticipada[anticipada["tramo"] == tramo]
    md.append(f"- {tramo}: " + "; ".join(
        f"h = {r.h}: {r.episodios_primer_dia_pronosticado} de {r.episodios_reales}" for r in x.itertuples()) + ".")
md += ["",
       tabla(anticipada[["h", "tramo", "dias_alerta_real", "dias_alerta_pronosticada", "sensibilidad_%",
                         "especificidad_%", "VPP_%", "episodios_reales", "episodios_primer_dia_pronosticado",
                         "episodios_con_algun_dia_pronosticado", "anticipacion_mediana_dias"]]), "", PEND]

md += ["## 8. Archivos (salidas/corredor/)", "",
       "| Archivo | Contenido |", "|---|---|",
       "| `corredor_percentiles.parquet` | serie, centro, año ISO, semana ISO, q25…q95, n de valores, años usados, % de la referencia ≥ q90/q95 |",
       "| `marcas_diarias.parquet` | serie, fecha, centro, y, percentiles, peso, marca, `bajo`, día normal |",
       "| `alerta_red_corredor.csv` | serie, fecha, cuota_roja, cuota_bajo, centros válidos/rojos, nivel de red, A_red |",
       "| `calibracion_corredor.csv` | grilla completa con episodios/año, días de alerta y oportunidad por año |",
       "| `evaluacion_corredor.csv` | métricas por serie, tramo y año, más la fila de estrés |",
       "| `eventos_corredor.csv` | eventos con la regla anterior al lado |",
       "| `anticipada_corredor.csv` | tabla 2×2, sensibilidad, especificidad, VPP y anticipación por h y tramo |",
       "| `comprobacion_percentiles.csv` | los 3 percentiles recalculados a mano |", ""]

if TASA:
    md = [x.replace("## 8. Archivos (salidas/corredor/)", "## 8. Archivos (salidas/corredor_tasa/)")
          .replace("| serie, centro, año ISO, semana ISO, q25…q95,", "| serie, centro, año ISO, semana ISO, q25…q95 de I,")
          .replace("| serie, fecha, centro, y, percentiles, peso, marca,",
                   "| serie, fecha, centro, y, nivel_anual, indice (I), percentiles de I, peso, umbral_pacientes, marca,")
          for x in md]
    md[-1:-1] = ["| `comprobacion_nivel_anual.csv` | los 3 `nivel_anual` e I recalculados a mano |",
                 "| `conteo_vs_tasa.csv` | resumen de la sección 9 (conteo y tasa, por serie y tramo) |",
                 "| `comprobacion_por_construccion.csv` | % bajo q25 / sobre q90 / sobre q95 por año y tramo, conteo y tasa |",
                 "| `resultados_corredor_tasa.md` | este informe |"]

    # ---------------------------------------------------------------- 9. Conteo vs tasa
    ev_c = pd.read_csv(DIR_CONTEO / "evaluacion_corredor.csv", dtype={"anio": str})
    cal_c = pd.read_csv(DIR_CONTEO / "calibracion_corredor.csv")
    evt_c = pd.read_csv(DIR_CONTEO / "eventos_corredor.csv")
    ant_c = pd.read_csv(DIR_CONTEO / "anticipada_corredor.csv")
    ev_t = eval_all.assign(anio=eval_all["anio"].astype(str))
    eleg_c = {r.serie: (r.q_rojo, r.U, int(r.D)) for r in cal_c[cal_c["elegido"]].itertuples()}

    red_c = pd.read_csv(DIR_CONTEO / "alerta_red_corredor.csv", parse_dates=["fecha"])

    def resumen(ev, evt, version, eleg, red_v):
        filas = []
        for serie in SERIES:
            for tramo in TRAMOS:
                x = ev[(ev["serie"] == serie) & (ev["tramo"] == tramo) & (ev["anio"] == "todos")].iloc[0]
                e = evt[(evt["serie"] == serie) & pd.to_datetime(evt["inicio"]).between(*TRAMOS[tramo])]
                q, u, d = eleg[serie]
                filas.append({"serie": serie, "tramo": tramo, "version": version, "parametros": f"{q}, U = {u}, D = {d}",
                              "dias_alerta_red": int(x["dias_alerta_red"]), "episodios": int(x["episodios"]),
                              "episodios_por_anio": round(x["episodios"] / (x["dias"] / 365.25), 2),
                              "eventos_detectados": f"{int(e['corredor_sono'].sum())} de {len(e)}",
                              "dias_sin_corredor": int(red_v[(red_v["serie"] == serie)
                                                             & red_v["fecha"].between(*TRAMOS[tramo])]
                                                       ["cuota_roja"].isna().sum()),
                              "falsas_alarmas": int(x["falsas_alarmas"]),
                              "oportunidad_media_dias": x["oportunidad_dias"],
                              "anios_con_alerta_antes_del_peak": x["anios_con_alerta_antes_del_peak"],
                              "dias_centro_normales": int(x["dias_centro_normales"]),
                              "pct_bajo_q25": x["pct_dc_bajo_normales"],
                              "pct_sobre_q90": x["pct_dc_rojo_q90_normales"],
                              "pct_sobre_q95": x["pct_dc_rojo_q95_normales"]})
        return pd.DataFrame(filas)

    comp = pd.concat([resumen(ev_c, evt_c, "conteo", eleg_c, red_c), resumen(ev_t, ev_all, "tasa", elegidos, red_all)])
    # tramos de fechas sin corredor (cuota_roja NaN), por versión: rachas de días seguidos
    sin_corr = []
    for version, red_v in (("conteo", red_c), ("tasa", red_all)):
        rachas = {}
        for serie in SERIES:
            x = red_v[red_v["serie"] == serie].set_index("fecha")["cuota_roja"].isna()
            grupo = (x != x.shift()).cumsum()
            rachas[serie] = [f"{g.index[0]:%d-%m-%Y} a {g.index[-1]:%d-%m-%Y} ({len(g)} días)"
                             for _, g in x[x].groupby(grupo[x])]
        assert rachas["total"] == rachas["resp_0_4"], "las rachas sin corredor difieren entre series"
        sin_corr.append(f"{version}: " + ("; ".join(rachas["total"]) if rachas["total"] else "ninguna"))
    comp["_s"], comp["_t"] = comp["serie"].map(list(SERIES).index), comp["tramo"].map(list(TRAMOS).index)
    comp = comp.sort_values(["_s", "_t", "version"]).drop(columns=["_s", "_t"])
    comp.to_csv(DIR / "conteo_vs_tasa.csv", index=False)

    # comprobación 2: por año y tramo, una al lado de la otra
    cols2 = ["serie", "tramo", "anio", "dias_centro_normales", "pct_dc_bajo_normales", "pct_dc_rojo_q90_normales",
             "pct_dc_rojo_q95_normales"]
    porc = (ev_c[ev_c["tramo"] != "estrés pandemia"][cols2]
            .merge(ev_t[ev_t["tramo"] != "estrés pandemia"][cols2], on=["serie", "tramo", "anio"],
                   suffixes=("_conteo", "_tasa"), how="outer", sort=False))
    porc = porc.rename(columns=lambda c: c.replace("pct_dc_rojo_q90_normales", "sobre_q90")
                       .replace("pct_dc_rojo_q95_normales", "sobre_q95").replace("pct_dc_bajo_normales", "bajo_q25")
                       .replace("dias_centro_normales", "n_dc"))
    porc = porc[["serie", "tramo", "anio", "n_dc_conteo", "n_dc_tasa", "bajo_q25_conteo", "bajo_q25_tasa",
                 "sobre_q90_conteo", "sobre_q90_tasa", "sobre_q95_conteo", "sobre_q95_tasa"]]
    porc.to_csv(DIR / "comprobacion_por_construccion.csv", index=False)

    ant = (pd.concat([ant_c.assign(version="conteo"), anticipada.assign(version="tasa")], ignore_index=True)
           [["h", "tramo", "version", "parametros", "dias_alerta_real", "dias_alerta_pronosticada", "sensibilidad_%",
             "especificidad_%", "VPP_%", "episodios_reales", "episodios_primer_dia_pronosticado"]]
           .sort_values(["tramo", "h", "version"], kind="stable"))

    md += ["## 9. Conteo vs tasa", "",
           "Conteo: `salidas/corredor/` (sin cambios en esta corrida). Tasa: esta carpeta. Cada versión con sus "
           "propios parámetros elegidos por el mismo criterio de calibración. `episodios_por_anio` = episodios del "
           "tramo ÷ (días del tramo / 365,25). `eventos_detectados`: eventos de `eventos.csv` que empiezan en el "
           "tramo y en los que sonó la alerta de red. `pct_*`: % de días-centro en días normales (nominal 25 %, "
           "10 % y 5 %). `dias_centro_normales`: días-centro con valor, corredor y peso válidos. "
           "`dias_sin_corredor`: días del tramo sin ningún centro válido (cuota_roja NaN; no pueden alertar).", "",
           "Rachas de días sin corredor, 2019 a jul-2026 (iguales en las dos series, hay `assert`):", "",
           *[f"- {x}" for x in sin_corr], ""]
    for serie in SERIES:
        md += [f"### {serie}", "", tabla(comp[comp["serie"] == serie].drop(columns="serie")), ""]
    md += ["### Comprobación por construcción, por año y tramo", "",
           "% de días-centro en días normales bajo q25, sobre q90 (≥) y sobre q95 (≥). `n_dc`: días-centro "
           "normales válidos de cada versión. Archivo: `comprobacion_por_construccion.csv`.", ""]
    for serie in SERIES:
        md += [f"#### {serie}", "", tabla(porc[porc["serie"] == serie].drop(columns="serie")), ""]
    md += ["### Versión anticipada con la GRU (total)", "", tabla(ant), "", PEND]
    nombre_md = "resultados_corredor_tasa.md"
else:
    nombre_md = "resultados_corredor.md"
(DIR / nombre_md).write_text("\n".join(md), encoding="utf-8")

pd.set_option("display.width", 250)
print("\nEvaluación (filas 'todos'):")
print(eval_all[eval_all["anio"].isin(["todos", "16-03 a 30-06-2020"])].to_string(index=False))
print("\nEventos:")
print(ev_all.to_string(index=False))
print("\nAnticipada:")
print(anticipada.to_string(index=False))
print(f"\nListo: {DIR / nombre_md}")
