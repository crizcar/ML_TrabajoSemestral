"""Exporta a presentacion/datos.js los datos reales que dibuja la presentación de avance.

Entrada (solo lectura): data/processed/urgencias_gc_semanal.parquet
Salida: presentacion/datos.js  (const DATOS = {...}); por establecimiento: serie semanal, MAE del baseline y mezcla por rango de edad (%)
Correr desde la raíz del repo:  python presentacion/exportar_datos.py
El baseline y la banda de la maqueta salen de TimeSeriesSplit(n_splits=6, test_size=8) sobre las
183 semanas de modelado, igual que en Trabajo_V2.ipynb (naive = último valor conocido, 4 semanas antes de la que se pronostica).
"""
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit

d = pd.read_parquet("data/processed/urgencias_gc_semanal.parquet")
P = d.pivot(index="semana_inicio", columns="IdEstablecimiento", values="atenciones").sort_index()
P = P.dropna(axis=1)                      # 26 establecimientos con serie completa (SAPU los Cerros abre en 2026)
meta = d.drop_duplicates("IdEstablecimiento").set_index("IdEstablecimiento")
BANDAS = ["Menores_1", "De_1_a_4", "De_5_a_14", "De_15_a_64", "De_65_y_mas"]
edad = d.groupby("IdEstablecimiento")[BANDAS].sum()                   # atenciones 2023-2026 por rango de edad
assert (edad.sum(axis=1) == d.groupby("IdEstablecimiento")["atenciones"].sum()).all()   # las 5 bandas suman el total
edad = edad.div(edad.sum(axis=1), axis=0) * 100                       # % de las atenciones de cada establecimiento

NOMBRES = {"18-100": "Hospital Clínico Regional (Concepción)", "19-100": "Hospital Las Higueras",
           "201078": "SAPU O'Higgins", "19-102": "Hospital Penco Lirquén"}
ORDEN_TIPO = {"Hospital": 0, "SAR": 1, "SAPU": 2}

N_MODELO = int((d[d.conjunto == "entrenamiento"].semana_inicio.nunique()))   # 183
Y = P.iloc[:N_MODELO].T.values
HOR = 4   # horizonte en semanas, igual que HORIZONTE en Trabajo_V2.ipynb
mae_folds = []
for _, te in TimeSeriesSplit(n_splits=6, test_size=8).split(np.arange(Y.shape[1])):
    mae_folds.append(np.abs(Y[:, te] - Y[:, te - HOR]).mean(axis=1))
mae = np.mean(mae_folds, axis=0)

est = []
for i, eid in enumerate(P.columns):
    s = P[eid].astype(int).tolist()
    est.append({"id": eid, "nombre": NOMBRES.get(eid, meta.loc[eid, "establecimiento"]),
                "tipo": meta.loc[eid, "tipo"], "comuna": meta.loc[eid, "comuna"],
                "serie": s, "media": round(float(np.mean(s)), 1), "mae": round(float(mae[i]), 1),
                "edad": [round(float(x), 2) for x in edad.loc[eid]]})

tot = P.sum(axis=1)
bandas = {}                                   # atenciones semanales por rango de edad (suma de los 26 establecimientos)
for b in BANDAS:
    bandas[b] = d.pivot(index="semana_inicio", columns="IdEstablecimiento", values=b)[P.columns].loc[P.index].sum(axis=1)
assert (sum(bandas.values()) == tot).all(), "las 5 bandas deben sumar el total cada semana"
iso = d.drop_duplicates("semana_inicio").set_index("semana_inicio").loc[P.index, ["anio_iso", "semana_iso"]]
out = {"semanas": [x.strftime("%Y-%m-%d") for x in P.index], "n_modelo": N_MODELO,
       "total": [int(v) for v in tot], "bandas": {k: [int(v) for v in x] for k, x in bandas.items()}, "iso": iso.values.tolist(), "est": est}
with open("presentacion/datos.js", "w", encoding="utf-8") as f:
    f.write("/* Generado por exportar_datos.py desde data/processed/urgencias_gc_semanal.parquet */\n")
    f.write("const DATOS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(len(est), "establecimientos;", len(P), "semanas;", N_MODELO, "de modelado")
