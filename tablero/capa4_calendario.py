"""Capa 4: calendario del año con semanas tranquilas y semanas de riesgo.

Índice semanal = atenciones de la semana ISO ÷ media semanal de su año ISO (solo semanas completas).
Se arma con los años completos y normales anteriores a la validación: 2017, 2018, 2019 y 2023
(2020–2021 pandemia; 2022 con invierno atípico y respiratorio de vuelta recién en mayo).
Se confirma con 2024 y 2025, que no se usan para armarlo.

Marca de cada semana (con los 4 años de armado):
  tranquila: índice ≤ 0,95 en al menos 3 de 4 años
  de riesgo: índice ≥ 1,05 en al menos 3 de 4 años

Salidas (salidas/): calendario_semanas.csv, ventanas_calendario.csv, confirmacion_calendario.csv
Correr desde esta carpeta: python capa4_calendario.py  (unos 2 min)
"""
import numpy as np
import pandas as pd

import comun as C

ANIOS_ARMADO = [2017, 2018, 2019, 2023]
ANIOS_CONFIRMACION = [2024, 2025]
UMBRAL_BAJO, UMBRAL_ALTO, MIN_ANIOS = 0.95, 1.05, 3

info, Y_total, Y_resp, paneles = C.cargar()
tipo = info["tipo"]  # tipo actual de cada establecimiento

series = {"Gran Concepción (total)": Y_total.sum(axis=1, min_count=1),
          "Respiratorio 0–4 años (Gran Concepción)": paneles["resp_0_4"].sum(axis=1, min_count=1)}
for t in ("Hospital", "SAR", "SAPU"):
    series[f"{t} (total)"] = Y_total.loc[:, tipo[tipo == t].index].sum(axis=1, min_count=1)


def indice_semanal(s):
    """Índice por (año ISO, semana ISO) con semanas completas de 7 días reportados."""
    iso = s.index.isocalendar()
    df = pd.DataFrame({"y": s.to_numpy(), "anio": iso["year"].to_numpy(), "semana": iso["week"].to_numpy()})
    sem = df.groupby(["anio", "semana"])["y"].agg(["sum", "count"])
    sem = sem[sem["count"] == 7]["sum"]
    sem = sem[sem.index.get_level_values("semana") <= 52]
    return sem / sem.groupby(level="anio").transform("mean")


filas, confirmacion = [], []
for grupo, s in series.items():
    idx = indice_semanal(s).unstack("anio")
    armado = idx[[a for a in ANIOS_ARMADO if a in idx.columns]]
    n_bajo = (armado <= UMBRAL_BAJO).sum(axis=1)
    n_alto = (armado >= UMBRAL_ALTO).sum(axis=1)
    marca = np.select([n_bajo >= MIN_ANIOS, n_alto >= MIN_ANIOS], ["tranquila", "de riesgo"], "normal")
    tabla = pd.DataFrame({"grupo": grupo, "semana_iso": armado.index, "indice_mediano": armado.median(axis=1).round(3),
                          "indice_min": armado.min(axis=1).round(3), "indice_max": armado.max(axis=1).round(3),
                          "anios_bajo": n_bajo, "anios_alto": n_alto, "marca": marca})
    # Fechas de referencia de cada semana ISO (calendario 2027, para leer el mes)
    tabla["lunes_ref"] = [pd.Timestamp.fromisocalendar(2027, int(w), 1).strftime("%d-%m") for w in tabla["semana_iso"]]
    filas.append(tabla)
    for anio in ANIOS_CONFIRMACION:
        real = idx[anio].reindex(tabla["semana_iso"].to_numpy())
        ok = real.notna().to_numpy()
        m = tabla["marca"].to_numpy()[ok]
        r = real.to_numpy()[ok]
        confirmacion.append({
            "grupo": grupo, "anio": anio, "semanas": int(ok.sum()),
            "correlacion_indice": round(float(np.corrcoef(tabla["indice_mediano"].to_numpy()[ok], r)[0, 1]), 3),
            "tranquilas": int((m == "tranquila").sum()),
            "tranquilas_bajo_1": int(((m == "tranquila") & (r < 1)).sum()),
            "de_riesgo": int((m == "de riesgo").sum()),
            "de_riesgo_sobre_1": int(((m == "de riesgo") & (r > 1)).sum()),
        })

calendario = pd.concat(filas, ignore_index=True)
confirmacion = pd.DataFrame(confirmacion)

# Ventanas: semanas seguidas con la misma marca
ventanas = []
for grupo, g in calendario.groupby("grupo", sort=False):
    g = g.sort_values("semana_iso")
    corte = (g["marca"] != g["marca"].shift()).cumsum()
    for _, v in g[g["marca"] != "normal"].groupby(corte[g["marca"] != "normal"]):
        ventanas.append({"grupo": grupo, "marca": v["marca"].iloc[0], "semana_desde": v["semana_iso"].min(),
                         "semana_hasta": v["semana_iso"].max(), "desde_aprox": v["lunes_ref"].iloc[0],
                         "semanas": len(v), "indice_mediano_prom": round(v["indice_mediano"].mean(), 3)})
ventanas = pd.DataFrame(ventanas)

C.DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
calendario.to_csv(C.DIR_SALIDAS / "calendario_semanas.csv", index=False)
ventanas.to_csv(C.DIR_SALIDAS / "ventanas_calendario.csv", index=False)
confirmacion.to_csv(C.DIR_SALIDAS / "confirmacion_calendario.csv", index=False)
print("Ventanas (años de armado:", ANIOS_ARMADO, ")")
print(ventanas.to_string(index=False))
print("\nConfirmación con", ANIOS_CONFIRMACION)
print(confirmacion.to_string(index=False))
