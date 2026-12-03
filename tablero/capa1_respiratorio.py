"""Capa 1, opción 1 («qué pacientes vienen»): respiratorio 0–4, 65+ y «de riesgo» (0–4 + 65+) con la GRU final.

Misma GRU y mismos ajustes que el total (Optuna se hizo para el total; aquí no se vuelve a ajustar).
Modelos A (validación 01-01-2025 → 05-07-2026) y B (vigente desde el 05-07-2026), 5 semillas cada uno.
Si existen los de práctica P2019…P2024 (modal_gru.py --etapa respiratorio_practica), sus predicciones también
entran a predicciones_resp.parquet con su etiqueta: solo sirven para la banda P10–P90 de los cortes de validación
del dashboard. Los errores (errores_resp.csv) siguen siendo solo del modelo A.
Necesita salidas/gru_resp_0_4/ y salidas/gru_resp_65/ (correr antes:
  modal run --detach modal_gru.py --etapa respiratorio     o     python gru.py --respiratorio).

Salidas (salidas/):
  predicciones_resp.parquet         validación (modelo A) con lo real y los 2 baselines
  pronostico_vigente_resp.parquet   modelo B: 14 días desde el 05-07-2026, sin valores reales
  errores_resp.csv                  WAPE y sesgo por serie, grupo y método
Correr desde esta carpeta: python capa1_respiratorio.py   (~1 min)
"""
import sys

import numpy as np
import pandas as pd

import comun as C
import gru

NOMBRES = {"resp_0_4": "Respiratorio 0–4 años", "resp_65": "Respiratorio 65 años o más",
           "resp_riesgo": "Respiratorio de riesgo (0–4 + 65+)"}

info, Y_total, Y_resp, senal, cal = gru.cargar_todo()
fin_modelo = C.fin_modelo(Y_total)
cortes = C.cortes(fin_modelo).set_index("etiqueta")
normal = senal["normal"]

faltan = [f"{gru.carpeta_gru(o)}/{e}/semilla_{s}" for o in gru.OBJETIVOS_RESP for e in ("A", "B") for s in C.SEMILLAS
          if not (C.DIR_SALIDAS / gru.carpeta_gru(o) / e / f"semilla_{s}.parquet").exists()]
if faltan:
    sys.exit(f"Faltan {len(faltan)} entrenamientos (p. ej. {faltan[:3]}). "
             "Correr antes: modal run --detach modal_gru.py --etapa respiratorio")


def gru_de(objetivo, etiqueta):
    d = C.DIR_SALIDAS / gru.carpeta_gru(objetivo) / etiqueta
    return gru.promediar([pd.read_parquet(d / f"semilla_{s}.parquet") for s in C.SEMILLAS])


v1 = cortes.loc["V1"]
PRACTICA = [e for e in cortes.index if cortes.loc[e, "fase"] == "practica"]


def completo(objetivo, etiqueta):
    return all((C.DIR_SALIDAS / gru.carpeta_gru(objetivo) / etiqueta / f"semilla_{s}.parquet").exists() for s in C.SEMILLAS)


COLS = ["origen", "fecha", "h", "IdEstablecimiento", "tipo", "y", "nivel", "base_dow", "base_364"]
validacion, vigente = [], []
for obj in gru.OBJETIVOS_RESP:
    Y = gru.panel(obj)
    tabla = C.construir_tabla(Y, Y_total, Y_resp, senal, cal, info)
    # Peaks: P90 por centro en días normales de 01-05-2022 al inicio de la validación del notebook
    ref = Y.loc[C.INICIO_NORMAL_POST:v1["entrena_hasta"]]
    p90 = ref[normal.reindex(ref.index).fillna(False).to_numpy()].quantile(0.90)
    for etiqueta in [e for e in PRACTICA if completo(obj, e)] + ["A"]:
        c = cortes.loc[etiqueta]
        sel = tabla[(tabla["origen"] >= c["primer_origen"]) & (tabla["origen"] <= c["ultimo_origen"])][COLS].copy()
        sel["IdEstablecimiento"] = sel["IdEstablecimiento"].astype(str)
        sel["tipo"] = sel["tipo"].astype(str)
        g = gru_de(obj, etiqueta)[["origen", "h", "IdEstablecimiento", "nivel", "pred", "pred_log", "pred_sd_semillas"]]
        g["IdEstablecimiento"] = g["IdEstablecimiento"].astype(str)
        df = sel.merge(g.rename(columns={"nivel": "nivel_gru"}), on=["origen", "h", "IdEstablecimiento"], how="inner")
        assert np.allclose(df["nivel"], df["nivel_gru"]), f"{obj} {etiqueta}: el nivel de la GRU no calza con la tabla"
        df["peak"] = df["y"] > df["IdEstablecimiento"].map(p90)
        df.insert(0, "etiqueta", etiqueta)
        df.insert(0, "serie", obj)
        validacion.append(df.drop(columns=["nivel_gru"]))

    b = gru_de(obj, "B")
    b["IdEstablecimiento"] = b["IdEstablecimiento"].astype(str)
    b = b.merge(info[["nombre", "tipo", "comuna"]], left_on="IdEstablecimiento", right_index=True, how="left")
    assert b["fecha"].min() >= C.INICIO_TEST, "el vigente debe pronosticar desde el inicio del test"
    b.insert(0, "serie", obj)
    vigente.append(b)

pred = pd.concat(validacion, ignore_index=True)
print("Cortes respiratorios por serie:", pred.groupby("serie")["etiqueta"].unique().map(list).to_dict())
vig = pd.concat(vigente, ignore_index=True)
C.DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
pred.to_parquet(C.DIR_SALIDAS / "predicciones_resp.parquet", index=False)
vig.to_parquet(C.DIR_SALIDAS / "pronostico_vigente_resp.parquet", index=False)

# ---------------------------------------------------------------- errores
METODOS = {"GRU final": "pred", "Mismo día de la semana más reciente": "base_dow",
           "Mismo día del año pasado (t−364)": "base_364"}
pares = pred[pred["etiqueta"].eq("A")].dropna(subset=["y", "base_dow", "base_364"])
TRAMO = "Validación 2025–jul 2026 (modelo A)"
filas = []


def agregar(df, serie, grupo, sumado=False):
    if sumado:  # números chicos por centro: también la suma del Gran Concepción por origen y horizonte
        df = df.groupby(["origen", "h"])[["y"] + list(METODOS.values())].sum().reset_index()
    for metodo, col in METODOS.items():
        filas.append({"serie": serie, "tramo": TRAMO, "grupo": grupo, "metodo": metodo, "n": len(df),
                      "media_real_por_fila": round(df["y"].mean(), 2),
                      "WAPE_%": round(C.wape(df["y"], df[col]), 2), "sesgo_%": round(C.sesgo(df["y"], df[col]), 2)})


for serie, t in pares.groupby("serie"):
    agregar(t, serie, "Todos los centros")
    agregar(t, serie, "Gran Concepción sumado", sumado=True)
    for tipo, g in t.groupby("tipo"):
        agregar(g, serie, f"Tipo: {tipo}")
    agregar(t[t["peak"]], serie, "Días peak (> P90)")
    for hh, g in t.groupby(pd.cut(t["h"], [0, 7, 14], labels=["+1 a +7", "+8 a +14"]), observed=True):
        agregar(g, serie, f"Horizonte {hh}")
errores = pd.DataFrame(filas)
errores.to_csv(C.DIR_SALIDAS / "errores_resp.csv", index=False)

vista = errores[errores["grupo"].isin(["Todos los centros", "Gran Concepción sumado", "Días peak (> P90)"])]
print(vista.pivot_table(index=["serie", "grupo"], columns="metodo", values="WAPE_%").round(2).to_string())
for obj in gru.OBJETIVOS_RESP:
    v = vig[vig["serie"] == obj]
    print(f"Vigente {NOMBRES[obj]}: {v['fecha'].min():%d-%m-%Y} a {v['fecha'].max():%d-%m-%Y}, "
          f"{len(v)} filas; red +1..+7 = {v[v['h'] <= 7]['pred'].sum():.0f} atenciones esperadas")
