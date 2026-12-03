"""Capa 2: alerta de «esto no es normal» para el total de atenciones, con la GRU final.

Necesita salidas/predicciones_capa1.parquet y salidas/cortes.csv (correr antes capa1_pronostico.py).
Fórmulas (detalle y ejemplos en GRU_final.md):

1. Error de cada centro c el día d, con el pronóstico de ayer (h = 1):
       r(c,d) = ln((real + 1) / (pronóstico + 1))        (= objetivo − pred_log)
2. Rango del año k para el tipo de centro T: percentiles de los r de los años ANTERIORES a k, del mismo
   tipo y SOLO de días normales según la señal de régimen (sin pandemia ni ómicron).
       P80 = percentiles 10 y 90;  P90 = 5 y 95;  P95 = 2,5 y 97,5.
   2019 no tiene año anterior: solo sirve de referencia. La validación (2025–2026) usa 2019–2024.
3. Marca: «sobre» si r > q_alto, «bajo» si r < q_bajo.
4. Alerta de red el día d: al menos N centros con la misma marca en cada uno de los días d−D+1 … d.
5. Calibración con 2020–2024 (modelos de práctica). Para cada origen d:
       S(d) = 100 · (Σ pronóstico − Σ real) / Σ real      (Gran Concepción, días d+1 … d+7)
       puntaje = [S̄ sin alerta − S̄ tras «sobre»] + [S̄ tras «bajo» − S̄ sin alerta]
   Grilla N ∈ {2…6}, D ∈ {1, 2, 3}, rango ∈ {P80, P90, P95}; solo combinaciones con alerta entre el 1 % y
   el 10 % de los días. Gana el mayor puntaje (empate: la que suena menos). Se informa también el puntaje
   solo con días normales, para ver si la pandemia decidió la elección.
6. Confirmación con el modelo A (01-01-2025 a 05-07-2026), sin cambiar nada.
7. Eventos (descriptivo): caída de la pandemia, ómicron y una señal respiratoria 0–4 de cada año
   (regla fija; el nombre lo elige el grupo).

Salidas (salidas/): cobertura_rango.csv, rango_alerta.csv, calibracion_alerta.csv, confirmacion_alerta.csv,
                    alerta_diaria.csv, eventos.csv, alertas_fuera_de_eventos.csv, linea_tiempo_eventos.txt
Correr desde esta carpeta: python capa2_alerta.py  (unos 2 min)
"""
import itertools

import numpy as np
import pandas as pd

import comun as C

RANGOS = {"P80": (0.10, 0.90), "P90": (0.05, 0.95), "P95": (0.025, 0.975)}  # rango central y sus percentiles
GRILLA_N = [2, 3, 4, 5, 6]
GRILLA_D = [1, 2, 3]
TASA_MIN, TASA_MAX = 0.01, 0.10
DIAS_SIGUIENTES = 7
MIN_CORTES_PREVIOS = 1

pred = pd.read_parquet(C.DIR_SALIDAS / "predicciones_capa1.parquet")
pred = pred[(pred["serie"] == "total") & pred["fase"].isin(["practica", "validacion"])].copy()
pred["resid"] = pred["objetivo"] - pred["pred_log"]  # = ln((y+1)/(pred+1))
cortes = pd.read_csv(C.DIR_SALIDAS / "cortes.csv", parse_dates=["entrena_hasta", "primer_origen", "ultimo_origen"])

# ---------------------------------------------------------------- 1–2. rango por año, solo con años anteriores
h1 = pred[pred["h"] == 1].copy()
cuantiles = []
for orden in sorted(h1["orden"].unique()):
    previos = h1[(h1["orden"] < orden) & h1["normal_fecha"]]
    if previos["orden"].nunique() < MIN_CORTES_PREVIOS:
        continue
    assert previos["orden"].max() < orden, "fuga: el rango usa el mismo año"
    for tipo, g in previos.groupby("tipo"):
        fila = {"orden": orden, "tipo": tipo, "n_errores": len(g),
                "anios_usados": f"{previos['anio'].min()}–{previos['anio'].max()}"}
        for nombre, (q_lo, q_hi) in RANGOS.items():
            fila[f"lo_{nombre}"], fila[f"hi_{nombre}"] = g["resid"].quantile([q_lo, q_hi]).to_numpy()
        cuantiles.append(fila)
cuantiles = pd.DataFrame(cuantiles)
cuantiles = cuantiles.merge(cortes[["orden", "etiqueta", "anio"]], on="orden", how="left")
h1 = h1.merge(cuantiles.drop(columns=["etiqueta", "anio", "n_errores", "anios_usados"]), on=["orden", "tipo"], how="inner")

cobertura = []
for (fase, solo_normal), g in h1.groupby(["fase", "normal_fecha"]):
    for nombre in RANGOS:
        dentro = g["resid"].between(g[f"lo_{nombre}"], g[f"hi_{nombre}"])
        cobertura.append({"fase": fase, "dias": "normales" if solo_normal else "no normales", "rango": nombre,
                          "n": len(g), "cobertura_%": round(100 * dentro.mean(), 1)})
cobertura = pd.DataFrame(cobertura)

# ---------------------------------------------------------------- 3–4. marcas y alerta de red
dias = pd.date_range(h1["fecha"].min(), h1["fecha"].max(), freq="D")


def alerta(rango, n_min, d_min):
    """Serie diaria con 'sobre', 'bajo' o '' (sin alerta)."""
    salida = {}
    for marca, cond in (("sobre", h1["resid"] > h1[f"hi_{rango}"]), ("bajo", h1["resid"] < h1[f"lo_{rango}"])):
        panel = (h1.assign(m=cond).pivot_table(index="fecha", columns="IdEstablecimiento", values="m", aggfunc="max")
                 .reindex(dias).fillna(False).astype(bool))
        seguidas = panel.astype(int).rolling(d_min, min_periods=d_min).sum() == d_min  # D días seguidos
        salida[marca] = seguidas.sum(axis=1) >= n_min
    out = pd.Series("", index=dias)
    out[salida["bajo"]] = "bajo"
    out[salida["sobre"]] = "sobre"  # si coinciden, manda «sobre»
    return out


# ---------------------------------------------------------------- 5. para qué sirve: sesgo de los 7 días siguientes
tot = pred[pred["h"] <= DIAS_SIGUIENTES]
agg = tot.groupby(["origen", "fase"]).agg(y=("y", "sum"), pred=("pred", "sum"),
                                          normal=("normal_origen", "first")).reset_index()
agg["sesgo_%"] = 100 * (agg["pred"] - agg["y"]) / agg["y"]
agg = agg.set_index("origen")


def evaluar(a, fase, solo_normales=False):
    """Sesgo medio de los 7 días siguientes según si el día de origen tenía alerta."""
    x = agg[agg["fase"] == fase].join(a.rename("alerta"), how="inner")
    if solo_normales:
        x = x[x["normal"]]
    res = {"dias": len(x), "tasa_alerta_%": round(100 * (x["alerta"] != "").mean(), 1)}
    for marca in ("sobre", "bajo", ""):
        sel = x[x["alerta"] == marca]
        etiqueta = marca or "sin"
        res[f"dias_{etiqueta}"] = len(sel)
        res[f"sesgo_{etiqueta}_%"] = round(sel["sesgo_%"].mean(), 2) if len(sel) else np.nan
    p = 0.0
    if res["dias_sobre"]:
        p += res["sesgo_sin_%"] - res["sesgo_sobre_%"]
    if res["dias_bajo"]:
        p += res["sesgo_bajo_%"] - res["sesgo_sin_%"]
    res["puntaje"] = round(p, 2)
    return res


calibracion = []
for rango, n_min, d_min in itertools.product(RANGOS, GRILLA_N, GRILLA_D):
    a = alerta(rango, n_min, d_min)
    fila = {"rango": rango, "N": n_min, "D": d_min, **evaluar(a, "practica")}
    fila["puntaje_solo_dias_normales"] = evaluar(a, "practica", solo_normales=True)["puntaje"]
    calibracion.append(fila)
calibracion = pd.DataFrame(calibracion)
validos = calibracion[calibracion["tasa_alerta_%"].between(100 * TASA_MIN, 100 * TASA_MAX)]
if validos.empty:
    raise SystemExit("Ninguna combinación suena entre el 1 % y el 10 % de los días: revisar la grilla.")
elegido = validos.sort_values(["puntaje", "tasa_alerta_%"], ascending=[False, True]).iloc[0]
RANGO, N_MIN, D_MIN = elegido["rango"], int(elegido["N"]), int(elegido["D"])
elegido_normales = validos.sort_values(["puntaje_solo_dias_normales", "tasa_alerta_%"], ascending=[False, True]).iloc[0]
print(f"Elegido con 2020–2024: rango {RANGO}, N = {N_MIN}, D = {D_MIN} "
      f"(alerta {elegido['tasa_alerta_%']} % de los días, puntaje {elegido['puntaje']})")
print(f"Si se calibrara solo con días normales: rango {elegido_normales['rango']}, N = {int(elegido_normales['N'])}, "
      f"D = {int(elegido_normales['D'])}")

# ---------------------------------------------------------------- 6. confirmación (parámetros fijos)
a = alerta(RANGO, N_MIN, D_MIN)
confirmacion = pd.DataFrame([
    {"tramo": "Calibración (práctica 2020–2024)", **evaluar(a, "practica")},
    {"tramo": "Calibración, solo días normales", **evaluar(a, "practica", solo_normales=True)},
    {"tramo": "Confirmación (modelo A, 2025–jul 2026)", **evaluar(a, "validacion")},
])
confirmacion.insert(1, "parametros", f"{RANGO}, N = {N_MIN}, D = {D_MIN}")

# ---------------------------------------------------------------- 7. eventos conocidos
# Señal particular (nombre por definir por el grupo): primer día entre el 1-mar y el 30-nov en que la suma de
# 7 días del respiratorio 0–4 del Gran Concepción supera 1,5 veces su mediana del 15-ene al 28-feb de ese año.
# En los datos cae entre el 11 y el 20 de marzo cada año. Ventana del evento: desde el inicio hasta su máximo.
SENAL = "Señal respiratoria 0–4 (nombre por definir)"
resp = C.cargar()[3]["resp_0_4"].sum(axis=1, min_count=1)
resp7 = resp.rolling(7, min_periods=7).sum()
eventos = [{"evento": "Pandemia: caída", "inicio": pd.Timestamp("2020-03-16"), "fin": pd.Timestamp("2020-04-30"),
            "esperado": "bajo"},
           {"evento": "Ómicron: alza", "inicio": pd.Timestamp("2022-01-01"), "fin": pd.Timestamp("2022-02-28"),
            "esperado": "sobre"}]
for anio in range(2020, 2027):
    base = resp7[f"{anio}-01-15":f"{anio}-02-28"].median()
    tramo = resp7[f"{anio}-03-01":f"{anio}-11-30"]
    sobre = tramo[tramo > 1.5 * base]
    if sobre.empty:
        eventos.append({"evento": f"{SENAL} {anio}: sin inicio según la regla", "inicio": pd.NaT, "fin": pd.NaT,
                        "esperado": "sobre"})
        continue
    inicio = sobre.index[0]
    peak = tramo[inicio:].idxmax()
    eventos.append({"evento": f"{SENAL} {anio}", "inicio": inicio, "fin": peak, "esperado": "sobre"})
eventos = pd.DataFrame(eventos)

filas = []
lineas = []
for _, e in eventos.iterrows():
    if pd.isna(e["inicio"]):
        filas.append({**e.to_dict(), "primera_alerta": pd.NaT, "dias_respecto_inicio": np.nan, "detecto": False})
        continue
    ventana = a[e["inicio"] - pd.Timedelta(days=21):e["fin"]]
    hits = ventana[ventana == e["esperado"]]
    primera = hits.index[0] if len(hits) else pd.NaT
    filas.append({**e.to_dict(), "primera_alerta": primera,
                  "dias_respecto_inicio": (primera - e["inicio"]).days if len(hits) else np.nan,
                  "detecto": bool(len(hits))})
    tramo = a[e["inicio"] - pd.Timedelta(days=28):e["inicio"] + pd.Timedelta(days=28)]
    if len(tramo):
        lineas.append(f"{e['evento']} (inicio {e['inicio']:%d-%m-%Y}):\n  " +
                      "".join({"sobre": "▲", "bajo": "▼", "": "·"}[v] for v in tramo) +
                      f"\n  {tramo.index[0]:%d-%m} … {tramo.index[-1]:%d-%m}  (▲ sobre, ▼ bajo, · sin alerta)")
eventos = pd.DataFrame(filas)
inicio_validacion = cortes.loc[cortes["fase"] == "validacion", "primer_origen"].min() + pd.Timedelta(days=1)
eventos["dentro_de_validacion"] = eventos["inicio"] >= inicio_validacion

# Días de alerta fuera de todas las ventanas de evento (± 21 días), por año (descriptivo)
en_evento = pd.Series(False, index=dias)
for _, e in eventos.dropna(subset=["inicio"]).iterrows():
    en_evento[e["inicio"] - pd.Timedelta(days=21):e["fin"] + pd.Timedelta(days=21)] = True
fuera = a[(a != "") & ~en_evento]
falsas = (fuera.groupby(fuera.index.year).size().rename("dias_alerta_fuera_de_eventos")
          .rename_axis("anio").reset_index())

C.DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
cobertura.to_csv(C.DIR_SALIDAS / "cobertura_rango.csv", index=False)
cuantiles.to_csv(C.DIR_SALIDAS / "rango_alerta.csv", index=False)
calibracion.to_csv(C.DIR_SALIDAS / "calibracion_alerta.csv", index=False)
confirmacion.to_csv(C.DIR_SALIDAS / "confirmacion_alerta.csv", index=False)
a.rename("alerta").rename_axis("fecha").to_csv(C.DIR_SALIDAS / "alerta_diaria.csv")
eventos.to_csv(C.DIR_SALIDAS / "eventos.csv", index=False)
falsas.to_csv(C.DIR_SALIDAS / "alertas_fuera_de_eventos.csv", index=False)
(C.DIR_SALIDAS / "linea_tiempo_eventos.txt").write_text("\n\n".join(lineas), encoding="utf-8")

print("\nCobertura del rango (h = 1):")
print(cobertura.pivot_table(index=["fase", "dias"], columns="rango", values="cobertura_%").to_string())
print("\nSesgo del pronóstico de los 7 días siguientes, con y sin alerta:")
print(confirmacion.to_string(index=False))
print("\nEventos:")
print(eventos.to_string(index=False))
print("\nDías de alerta fuera de eventos, por año:")
print(falsas.to_string(index=False))
