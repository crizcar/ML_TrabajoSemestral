"""Exporta a presentacion_final/datos.js los datos reales que dibuja la presentación final.

Entradas (solo lectura):
  Repo GH/data/processed/urgencias_gc_diario_2017_2026.parquet       serie diaria por centro (causa 1)
  notas/tablero_jefatura/dashboard/datos/establecimientos.csv        coordenadas y hospital de referencia
  notas/tablero_jefatura/salidas/pronostico_vigente.parquet           modelo B: 14 días desde el 05-07-2026
  notas/interpretacion_gru/salidas/*.csv                              lámina 9: permutación, ventana y compuerta z (modelo A)
Salida: presentacion_final/datos.js  (window.DATOS = {...})

Correr desde cualquier carpeta:  python presentacion_final/exportar_datos.py
"""
import json
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
TABLERO = REPO.parent / "notas" / "tablero_jefatura"
INICIO_TEST = pd.Timestamp("2026-07-06")

diario = pd.read_parquet(REPO / "data/processed/urgencias_gc_diario_2017_2026.parquet",
                         columns=["fecha", "IdEstablecimiento", "IdCausa", "Total"])
total = diario[(diario["IdCausa"] == 1) & (diario["fecha"] < INICIO_TEST)]
red_dia = total.groupby("fecha")["Total"].sum()

# ---------------------------------------------------------------- portada: los 26 centros (como el mapa del dashboard)
est = pd.read_csv(TABLERO / "dashboard/datos/establecimientos.csv", encoding="utf-8")
vig = pd.read_parquet(TABLERO / "salidas/pronostico_vigente.parquet")
pac7 = vig[vig["h"] <= 7].groupby("IdEstablecimiento")["pred"].sum()   # pacientes esperados en 7 días (tamaño del punto)
assert set(pac7.index) == set(est["IdEstablecimiento"]), "el pronóstico vigente y el mapa deben tener los mismos 26 centros"
centros = [{"id": r.IdEstablecimiento, "nombre": r.nombre, "tipo": r.tipo, "comuna": r.comuna,
            "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5), "hosp": r.hospital_id,
            "pac7": round(float(pac7[r.IdEstablecimiento]))} for r in est.itertuples()]

# ---------------------------------------------------------------- pregunta: atenciones al día en la red
desde = pd.Timestamp("2023-01-01")   # mismo período del análisis descriptivo, sin el test
dia_medio = float(red_dia[red_dia.index >= desde].mean())

# ---------------------------------------------------------------- lámina 3: tres decisiones (datos del dashboard)
DASH = TABLERO / "dashboard/datos"
# 01 · un centro: Hospital Regional, 6 semanas reales + 14 días del modelo B con su banda P10–P90 (página «Un centro»)
CENTRO = "18-100"
real_c = total[total["IdEstablecimiento"] == CENTRO].set_index("fecha")["Total"].sort_index()
real_c = real_c[real_c.index > INICIO_TEST - pd.Timedelta(days=43)]
pr = pd.read_parquet(DASH / "pronosticos.parquet")
pr = pr[(pr["etiqueta"] == "B") & (pr["IdEstablecimiento"] == CENTRO)].sort_values("fecha")
assert len(pr) == 14 and pr["fecha"].min() == INICIO_TEST
tri_centro = {"real": [int(v) for v in real_c], "desde": f"{real_c.index.min():%Y-%m-%d}",
              "pred": [round(float(v), 1) for v in pr["pred"]], "p10": [round(float(v), 1) for v in pr["p10"]],
              "p90": [round(float(v), 1) for v in pr["p90"]]}
# 02 · alerta OMS de la red (26 centros), total, 79 semanas de confirmación (2025 a jun-2026)
oms = pd.read_parquet(DASH / "oms_lineas.parquet")
oms = oms[(oms["serie"] == "total") & (oms["nivel_calculo"] == "red") & (oms["semana_inicio"] >= "2024-12-30")]
oms = oms.sort_values("semana_inicio")
assert len(oms) == 79, len(oms)
tri_oms = {"color": oms["color"].tolist(), "anio": oms["anio_iso"].astype(int).tolist(),
           "cuenta": oms["color"].value_counts().to_dict()}
# 03 · calendario: 52 semanas del Gran Concepción (índice mediano frente al año y marca)
cal = pd.read_csv(DASH / "calendario_semanas.csv")
cal = cal[cal["grupo"] == "Gran Concepción (total)"].sort_values("semana_iso")
assert len(cal) == 52
tri_cal = {"indice": [round(float(v), 3) for v in cal["indice_mediano"]], "marca": cal["marca"].tolist()}

# ---------------------------------------------------------------- láminas 5 y 6: datos y estacionalidad
import sys
sys.path.insert(0, str(TABLERO))
import comun as C  # noqa: E402  (solo lee data/processed/)

info_c, Y_c, Yr_c, _ = C.cargar()
senal = C.senal_regimen(Y_c.sum(axis=1, min_count=1), Yr_c.sum(axis=1, min_count=1))
anormal = senal[(~senal["normal"]) & senal["nivel28"].notna()].loc["2020-03-01":"2022-01-31"]
filas_repo = len(pd.read_parquet(REPO / "data/processed/urgencias_gc_diario_2017_2026.parquet", columns=["fecha"]))
perfil = pd.read_csv(REPO / "data/processed/perfil_archivos_2017_2026.csv")
semanal = pd.DataFrame({"t": Y_c.sum(axis=1, min_count=1), "r": Yr_c.sum(axis=1, min_count=1)}).resample("W-SUN").sum(min_count=7).dropna()
ult = semanal.loc["2023-01-02":"2026-06-28"]   # mismo período del análisis descriptivo, semanas completas antes del test
mosaico = {
    "filas_repo": filas_repo, "filas_pais": int(perfil["filas_pais"].sum()), "archivos": len(perfil),
    "tipos": info_c["tipo"].value_counts().to_dict(),
    "pandemia_dias": len(anormal), "pandemia_desde": f"{anormal.index.min():%d-%m-%Y}", "pandemia_hasta": f"{anormal.index.max():%d-%m-%Y}",
    "mb_parquet": round((REPO / "data/processed/urgencias_gc_diario_2017_2026.parquet").stat().st_size / 1e6, 1),
    "semanal": [int(v) for v in semanal["t"]], "semanal_resp": [int(v) for v in semanal["r"]],
    "semanal_desde": f"{semanal.index.min() - pd.Timedelta(days=6):%Y-%m-%d}",
    "cuota_resp": round(100 * ult["r"].sum() / ult["t"].sum(), 1),
    "aporte_var_resp": round(100 * ult[["r", "t"]].cov().loc["r", "t"] / ult["t"].var(), 1),
    "n_semanas_cuota": len(ult),
}
fer = pd.read_csv(REPO / "resultados/tablas/tablad7_efecto_feriados.csv").set_index("feriado")["indice_medio"]
crudo = [l.split("|") for l in (REPO / "data/raw/README.md").read_text(encoding="utf-8").splitlines() if l.startswith("| AtencionesUrgencia20")]
mosaico["mb_crudo"] = round(sum(float(c[3]) for c in crudo))
mosaico["feriados"] = {"1-ene": int(fer["Año Nuevo"]), "18-sep": int(fer["Día de la Independencia"]),
                       "1-may": int(fer["Día Nacional del Trabajo"])}

# ---------------------------------------------------------------- lámina 8: comparador en los peaks (validación, modelo A)
H_CMP = 7   # pronóstico hecho 7 días antes
pv = pd.read_parquet(TABLERO / "salidas/predicciones_capa1.parquet",
                     columns=["fase", "h", "fecha", "y", "pred", "base_dow"])
pv = pv[(pv["fase"] == "validacion") & (pv["h"] == H_CMP)].dropna(subset=["y", "pred", "base_dow"])
red = pv.groupby("fecha")[["y", "pred", "base_dow"]].sum().sort_index()
# días peak de la red: sobre el P90 de los días normales de referencia (01-05-2022 al cierre del bloque V1), como por centro
corte_v1 = C.cortes(pd.Timestamp("2026-07-05")).set_index("etiqueta").loc["V1", "entrena_hasta"]
ref_red = red_dia.loc[C.INICIO_NORMAL_POST:corte_v1]
ref_red = ref_red[senal["normal"].reindex(ref_red.index).fillna(False).to_numpy()]
p90_red = float(ref_red.quantile(0.90))
err = pd.read_csv(TABLERO / "salidas/errores_capa1.csv")
val = err[err["tramo"].str.startswith("Validación")].set_index(["grupo", "metodo"])["WAPE_%"]
comparador = {
    "desde": f"{red.index.min():%Y-%m-%d}", "h": H_CMP,
    "y": [int(v) for v in red["y"]], "gru": [round(float(v)) for v in red["pred"]], "base": [round(float(v)) for v in red["base_dow"]],
    "p90_red": round(p90_red), "n_peak_red": int((red["y"] > p90_red).sum()),
    "wape_red_h": {"gru": round(C.wape(red["y"], red["pred"]), 1), "base": round(C.wape(red["y"], red["base_dow"]), 1)},
    "wape_centro": {"gru": val[("Todos los centros", "GRU final")], "base": val[("Todos los centros", "Mismo día de la semana más reciente")]},
    "wape_peak": {"gru": val[("Días peak (> P90)", "GRU final")], "base": val[("Días peak (> P90)", "Mismo día de la semana más reciente")]},
}
assert (red.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all(), "faltan días en la curva de la red"

# ---------------------------------------------------------------- lámina 9: qué mira la GRU (notas/interpretacion_gru, modelo A)
# Importancia por permutación (10 repeticiones, 5 semillas), bloques de la ventana de 112 días y compuerta z del codificador.
INTERP = REPO.parent / "notas" / "interpretacion_gru" / "salidas"
NOMBRES = {"atenciones_rel": "Atenciones recientes", "dia_semana": "Día de la semana", "estacion_anio": "Estación del año",
           "feriados": "Feriados", "senal_regimen": "Señal de régimen", "anio_pasado": "Año pasado", "tipo": "Tipo de centro",
           "cuota_resp": "Cuota respiratoria", "establecimiento": "Centro", "sin_reporte": "Días sin reporte"}
MOSTRAR = 6
perm = pd.read_csv(INTERP / "importancia_permutacion.csv")
base_imp = perm[perm["grupo"] == "ninguno"].set_index("metrica")["WAPE_base_%"]
# el WAPE sin desordenar debe ser el mismo de la lámina 8 (errores_capa1.csv)
assert abs(base_imp["todos_los_dias"] - comparador["wape_centro"]["gru"]) < 0.01, "la interpretación no usa el mismo modelo A"
assert abs(base_imp["dias_peak"] - comparador["wape_peak"]["gru"]) < 0.01, "la interpretación no usa los mismos días peak"
imp = (perm[perm["grupo"] != "ninguno"].pivot(index="grupo", columns="metrica", values="aumento_media_puntos")
       .sort_values("todos_los_dias", ascending=False))
resto = imp.iloc[MOSTRAR:]
blq = pd.read_csv(INTERP / "importancia_bloques.csv")
blq = blq[blq["grupo"] != "ninguno"].pivot(index="grupo", columns="metrica", values="aumento_media_puntos")
ORDEN_BLQ = ["dias_1_28", "dias_29_56", "dias_57_84", "dias_85_112"]
# el titular («mira el último mes») solo vale si el último bloque domina
assert blq.loc["dias_85_112", "todos_los_dias"] > 5 * blq.loc[ORDEN_BLQ[:3], "todos_los_dias"].max(), "el titular ya no calza"
zr = pd.read_csv(INTERP / "compuertas_resumen.csv")
zr = zr[zr["IdEstablecimiento"] == "Todos los centros"]
z = {f"capa{c}": {t: round(float(v), 4) for t, v in g.set_index("tramo")["z_media"].items()} for c, g in zr.groupby("capa")}
# el recuadro dice que z «casi no cambia» entre tramos: se exige una diferencia menor que 0,02
for capa, tr in z.items():
    assert max(tr.values()) - min(tr.values()) < 0.02, f"z de la {capa} cambia más de lo que dice el recuadro"
# z por neurona (neuronas_tramo.py, semilla 42): el cierre dice «algunas neuronas sí reaccionan, pero se compensan»
UMBRAL_NEURONA = 0.10
nr = pd.read_csv(INTERP / "compuertas_neuronas_tramo.csv")
n2 = nr[nr["capa"] == 2]
assert len(n2) == 128, "faltan neuronas de la capa 2"
neuronas = {"umbral": UMBRAL_NEURONA, "total": len(n2),
            "suben": int((n2["dif_peak"] > UMBRAL_NEURONA).sum()), "bajan": int((n2["dif_peak"] < -UMBRAL_NEURONA).sum())}
neuronas["cambian"] = neuronas["suben"] + neuronas["bajan"]
assert neuronas["cambian"] >= 5 and neuronas["suben"] >= 3 and neuronas["bajan"] >= 3, "el cierre del recuadro ya no calza"
interpretacion = {
    "grupos": [{"n": NOMBRES[g], "todos": round(float(r["todos_los_dias"]), 3), "peak": round(float(r["dias_peak"]), 3)}
               for g, r in imp.head(MOSTRAR).iterrows()],
    "resto": [NOMBRES[g] for g in resto.index],
    "resto_max": round(float(resto[["todos_los_dias", "dias_peak"]].max().max()), 3),
    "base": {"todos": round(float(base_imp["todos_los_dias"]), 2), "peak": round(float(base_imp["dias_peak"]), 2)},
    "bloques": [{"dias": g[5:].replace("_", "–"), "todos": round(float(blq.loc[g, "todos_los_dias"]), 3),
                 "peak": round(float(blq.loc[g, "dias_peak"]), 3)} for g in ORDEN_BLQ],
    "z": z,
    "neuronas": neuronas,
}

# ---------------------------------------------------------------- lámina 10: validación → test (WAPE por centro, todos los días)
tst = pd.read_csv(TABLERO / "salidas/test/errores_test.csv").set_index(["grupo", "metodo"])["WAPE_%"]
METODOS_9 = [("GRU final", "GRU final"), ("XGBoost", "XGBoost (anexo)"), ("Mismo día de la semana", "Mismo día de la semana más reciente"),
             ("t−364", "Mismo día del año pasado (t−364)")]
pendiente = [{"n": n, "a": round(float(val[("Todos los centros", m)]), 1), "b": round(float(tst[("Todos los centros", m)]), 1),
              **({"hi": True} if n == "GRU final" else {})} for n, m in METODOS_9]
test_extra = {"peak_gru": tst[("Días peak (> P90)", "GRU final")], "peak_base": tst[("Días peak (> P90)", "Mismo día de la semana más reciente")],
              "red_gru": tst[("Gran Concepción sumado", "GRU final")], "red_base": tst[("Gran Concepción sumado", "Mismo día de la semana más reciente")]}

DATOS = {
    "fuente": "DEIS/MINSAL, Atenciones de Urgencia 2017–2026 (datos.gob.cl). Elaboración propia.",
    "centros": centros,
    "n_centros": len(centros),
    "n_comunas": int(est["comuna"].nunique()),
    "pac7_red": round(float(pac7.sum())),
    "atenciones_dia": round(dia_medio),
    "atenciones_dia_periodo": f"{desde:%d-%m-%Y} a {INICIO_TEST - pd.Timedelta(days=1):%d-%m-%Y}",
    "tri_centro": tri_centro, "tri_oms": tri_oms, "tri_cal": tri_cal,
    "mosaico": mosaico,
    "comparador": comparador, "interpretacion": interpretacion, "pendiente": pendiente, "test_extra": test_extra,
}

texto = "/* Generado por exportar_datos.py: no editar a mano. */\nwindow.DATOS = " + \
        json.dumps(DATOS, ensure_ascii=False, separators=(",", ":")) + ";\n"
(AQUI / "datos.js").write_text(texto, encoding="utf-8")
print(f"datos.js: {len(texto) / 1024:.1f} KB · {len(centros)} centros, {DATOS['n_comunas']} comunas, "
      f"{DATOS['pac7_red']:,} pacientes en 7 días, {DATOS['atenciones_dia']:,} atenciones/día ({DATOS['atenciones_dia_periodo']})")
