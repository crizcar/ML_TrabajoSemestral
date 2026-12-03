"""Capa 1: pronóstico del total de atenciones, cada día de +1 a +14, con la GRU final.

Necesita salidas/gru/ completo (correr antes modal_gru.py; ver GRU_final.md).

1. Promedia las 5 semillas de cada corte y junta con lo real y los dos baselines del notebook.
2. Verifica V1 contra las predicciones guardadas de la GRU final del notebook (si no calza, se detiene).
3. Anexo: XGBoost (parámetros del notebook) en los mismos cortes y el ensamble 0,75 GRU + 0,25 XGBoost
   (peso del notebook, sin volver a elegirlo). Se entrena en el PC y se guarda en salidas/xgb/.
4. Errores (WAPE y sesgo) por tramo, año, tipo de centro, peaks y horizonte.

Salidas (salidas/):
  cortes.csv                    fechas de cada modelo
  predicciones_capa1.parquet    práctica 2019–2024 y validación (modelo A), con lo real (la usa la capa 2)
  pronostico_vigente.parquet    modelo B: 14 días desde el 05-07-2026, sin valores reales (test reservado)
  errores_capa1.csv             errores por método
Correr desde esta carpeta: python capa1_pronostico.py   (unos 10 min la primera vez, por XGBoost)
Test reservado, UNA sola vez: python capa1_pronostico.py --test   (después de modal run modal_gru.py --etapa test)
"""
import gc
import sys
import time
import warnings

import numpy as np
import pandas as pd

import comun as C
import gru

warnings.filterwarnings("ignore", message=".*mismatched device.*")

PESO_GRU = 0.75          # ensamble del notebook (README 0.9.0), solo para el anexo
REF_GRU_NOTEBOOK = 10.71  # GRU final, 8 bloques de validación reentrenando cada 3 meses (tablad8)
METODOS = {"GRU final": "pred", "XGBoost (anexo)": "pred_xgb", "Ensamble 0,75 GRU + 0,25 XGBoost (anexo)": "pred_ens",
           "Mismo día de la semana más reciente": "base_dow", "Mismo día del año pasado (t−364)": "base_364"}
COLS = ["origen", "fecha", "h", "IdEstablecimiento", "tipo", "y", "nivel", "objetivo", "base_dow", "base_364"]


def filas_error(df, tramo, grupo, sumado=False):
    """WAPE y sesgo de cada método; con `sumado`, Gran Concepción sumado por origen y horizonte."""
    if sumado:
        df = df.groupby(["origen", "h"])[["y"] + list(METODOS.values())].sum().reset_index()
    return [{"tramo": tramo, "grupo": grupo, "metodo": metodo, "n": len(df),
             "WAPE_%": round(C.wape(df["y"], df[col]), 2), "sesgo_%": round(C.sesgo(df["y"], df[col]), 2)}
            for metodo, col in METODOS.items()]


def evaluar_test():
    """Test reservado (06-07 → 27-09-2026), UNA sola vez (decisión del 2026-12-03).

    Usa el corte T de modal_gru.py --etapa test: el mismo modelo B (mismas semillas y épocas fijas),
    pronosticando cada día del test sin reentrenar. Antes comprueba que T reproduce a B en su origen 05-07.
    XGBoost (anexo) se entrena con lo conocido hasta el 05-07-2026, con los parámetros del notebook.
    Salidas en salidas/test/: verificacion_test.json, predicciones_test.parquet y errores_test.csv.
    """
    import json
    import os

    os.environ["TABLERO_INCLUIR_TEST"] = "1"
    t0 = time.time()
    info, Y_total, Y_resp, senal, cal = gru.cargar_todo()
    assert Y_total.index.max() == C.FIN_TEST, "el modo test debe cargar hasta el 27-09-2026"
    cortes_t = C.cortes(C.fin_modelo(Y_total)).set_index("etiqueta")
    c = cortes_t.loc["T"]
    dir_t, dir_b = C.DIR_SALIDAS / "gru" / "T", C.DIR_SALIDAS / "gru" / "B"
    faltan = [s for s in C.SEMILLAS if not (dir_t / f"semilla_{s}.parquet").exists()]
    if faltan:
        sys.exit(f"Faltan semillas del corte T en {dir_t}: {faltan}. Correr antes: modal run modal_gru.py --etapa test")
    salida = C.DIR_SALIDAS / "test"
    salida.mkdir(parents=True, exist_ok=True)

    # 1. T debe ser el mismo modelo que B: semilla por semilla, en el origen 05-07-2026
    claves = ["origen", "h", "IdEstablecimiento"]
    difs = []
    for s in C.SEMILLAS:
        b = pd.read_parquet(dir_b / f"semilla_{s}.parquet")
        t = pd.read_parquet(dir_t / f"semilla_{s}.parquet")
        m = b.merge(t[t["origen"] == c["primer_origen"]], on=claves, suffixes=("_b", "_t"))
        assert len(m) == len(b), f"semilla {s}: T no tiene todas las filas de B en el origen 05-07"
        difs.append(float((100 * (m["pred_b"] - m["pred_t"]).abs() / (m["pred_b"].abs() + 1)).max()))
    ver = {"dif_rel_max_por_semilla_%": [round(d, 6) for d in difs], "ok": bool(max(difs) <= 0.5)}
    (salida / "verificacion_test.json").write_text(json.dumps(ver, indent=2, ensure_ascii=False), encoding="utf-8")
    print("T frente a B (origen 05-07):", ver, flush=True)
    if not ver["ok"]:
        sys.exit("ALERTA: el corte T no reproduce al modelo B. No usar el test.")

    # 2. tabla con lo real y los baselines, peaks con el mismo P90 de la validación
    tabla = C.construir_tabla(Y_total, Y_total, Y_resp, senal, cal, info)
    normal = senal["normal"]
    ref = Y_total.loc[C.INICIO_NORMAL_POST:cortes_t.loc["V1", "entrena_hasta"]]
    p90 = ref[normal.reindex(ref.index).fillna(False).to_numpy()].quantile(0.90)
    sel = tabla[(tabla["origen"] >= c["primer_origen"]) & (tabla["origen"] <= c["ultimo_origen"])]
    assert sel["fecha"].min() >= C.INICIO_TEST and sel["fecha"].max() <= C.FIN_TEST, "el test se sale de su período"

    # 3. XGBoost (anexo), entrenado hasta el 05-07-2026
    ruta_x = C.DIR_SALIDAS / "xgb" / "T.parquet"
    if not ruta_x.exists():
        entrena = tabla[tabla["fecha"] <= c["entrena_hasta"]]
        assert entrena["fecha"].max() <= c["entrena_hasta"] < sel["fecha"].min(), "fuga en XGBoost"
        modelo = C.modelo_xgb(C.dispositivo()).fit(C.matriz_xgb(entrena), entrena["objetivo"])
        x = sel[["origen", "h", "IdEstablecimiento"]].copy()
        x["pred_log_xgb"] = modelo.predict(C.matriz_xgb(sel))
        ruta_x.parent.mkdir(parents=True, exist_ok=True)
        x.to_parquet(ruta_x, index=False)
        del entrena, modelo
        gc.collect()
        print(f"  XGBoost T listo ({time.time() - t0:.0f} s)", flush=True)
    x = pd.read_parquet(ruta_x)

    # 4. juntar y medir
    g = gru.promediar([pd.read_parquet(dir_t / f"semilla_{s}.parquet") for s in C.SEMILLAS])
    g = g[["origen", "h", "IdEstablecimiento", "nivel", "pred", "pred_log", "pred_sd_semillas"]].rename(columns={"nivel": "nivel_gru"})
    for d in (g, x):
        d["IdEstablecimiento"] = d["IdEstablecimiento"].astype(str)
    df = sel[COLS].copy()
    df["IdEstablecimiento"] = df["IdEstablecimiento"].astype(str)
    df["tipo"] = df["tipo"].astype(str)
    df = df.merge(g, on=claves, how="inner").merge(x, on=claves, how="left")
    assert np.allclose(df["nivel"], df["nivel_gru"]), "el nivel de la GRU no calza con el de la tabla"
    df["pred_xgb"] = (df["nivel"] + 1) * np.exp(df["pred_log_xgb"]) - 1
    df["pred_ens"] = PESO_GRU * df["pred"] + (1 - PESO_GRU) * df["pred_xgb"]
    df["peak"] = df["y"] > df["IdEstablecimiento"].map(p90)
    df = df.drop(columns=["nivel_gru"]).assign(serie="total", etiqueta="T", fase="test")
    df.to_parquet(salida / "predicciones_test.parquet", index=False)

    pares = df.dropna(subset=["y", "pred_xgb", "base_dow", "base_364"])
    tramo = "Test 06-07 → 27-09-2026 (modelo B)"
    filas = filas_error(pares, tramo, "Todos los centros") + filas_error(pares, tramo, "Gran Concepción sumado", sumado=True)
    for tipo, gtipo in pares.groupby("tipo"):
        filas += filas_error(gtipo, tramo, f"Tipo: {tipo}")
    filas += filas_error(pares[pares["peak"]], tramo, "Días peak (> P90)")
    for hh, gh in pares.groupby(pd.cut(pares["h"], [0, 7, 14], labels=["+1 a +7", "+8 a +14"]), observed=True):
        filas += filas_error(gh, tramo, f"Horizonte {hh}")
    errores = pd.DataFrame(filas)
    dias = Y_total.loc[C.INICIO_TEST:C.FIN_TEST]
    errores.to_csv(salida / "errores_test.csv", index=False)
    cobertura = float(dias.notna().to_numpy().mean())
    print(f"Cobertura del test: {100 * cobertura:.1f} % de los centro-días con dato; "
          f"{len(pares):,} pares (origen, día, centro); {int(pares['peak'].sum()):,} en días peak", flush=True)

    val = pd.read_csv(C.DIR_SALIDAS / "errores_capa1.csv")
    val = val[val["tramo"].str.startswith("Validación")]
    ambos = pd.concat([val, errores])
    vista = ambos[ambos["grupo"].isin(["Todos los centros", "Días peak (> P90)", "Gran Concepción sumado"])]
    print(vista.pivot_table(index=["grupo", "metodo"], columns="tramo", values="WAPE_%").round(2).to_string())
    print(f"Listo en {time.time() - t0:.0f} s")


if "--test" in sys.argv:
    evaluar_test()
    sys.exit(0)

t0 = time.time()
info, Y_total, Y_resp, senal, cal = gru.cargar_todo()
fin_modelo = C.fin_modelo(Y_total)
cortes = C.cortes(fin_modelo)
C.DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
cortes.to_csv(C.DIR_SALIDAS / "cortes.csv", index=False)
DIR_GRU = C.DIR_SALIDAS / "gru"

faltan = [f"{e}/semilla_{s}" for e in cortes["etiqueta"] for s in C.SEMILLAS
          if not (DIR_GRU / e / f"semilla_{s}.parquet").exists()]
if faltan:
    sys.exit(f"Faltan {len(faltan)} entrenamientos de la GRU en {DIR_GRU} (p. ej. {faltan[:3]}). "
             "Correr antes: modal run --detach modal_gru.py")


def gru_de(etiqueta):
    return gru.promediar([pd.read_parquet(DIR_GRU / etiqueta / f"semilla_{s}.parquet") for s in C.SEMILLAS])


# ---------------------------------------------------------------- 1. verificación contra el notebook
ver = gru.comparar_con_notebook(gru_de("V1"))
print("Verificación V1 contra el notebook:", ver, flush=True)
if not ver["ok"]:
    if "--sin-verificar" in sys.argv:  # solo para pruebas de humo con modelos de 1 época
        print("AVISO: verificación fallida ignorada (--sin-verificar). Estos resultados no sirven.")
    else:
        sys.exit("ALERTA: la GRU de gru.py no reproduce la del notebook. No usar estos resultados.")

# ---------------------------------------------------------------- 2. tabla con lo real y los baselines
tabla = C.construir_tabla(Y_total, Y_total, Y_resp, senal, cal, info)
print(f"Tabla: {len(tabla):,} filas ({time.time() - t0:.0f} s)", flush=True)
normal = senal["normal"]

# Peaks: P90 por centro en días normales de 01-05-2022 hasta el inicio de la validación del notebook (sección 6)
v1 = cortes.set_index("etiqueta").loc["V1"]
ref = Y_total.loc[C.INICIO_NORMAL_POST:v1["entrena_hasta"]]
p90 = ref[normal.reindex(ref.index).fillna(False).to_numpy()].quantile(0.90)

DIR_XGB = C.DIR_SALIDAS / "xgb"
DIR_XGB.mkdir(parents=True, exist_ok=True)
device = C.dispositivo()
partes = []
for _, c in cortes[cortes["fase"].isin(["practica", "validacion"])].iterrows():
    sel = tabla[(tabla["origen"] >= c["primer_origen"]) & (tabla["origen"] <= c["ultimo_origen"])]
    # XGBoost del anexo (se guarda por corte para no repetir)
    ruta_x = DIR_XGB / f"{c['etiqueta']}.parquet"
    if not ruta_x.exists():
        entrena = tabla[tabla["fecha"] <= c["entrena_hasta"]]
        assert entrena["fecha"].max() <= c["entrena_hasta"] < sel["fecha"].min(), "fuga en XGBoost"
        modelo = C.modelo_xgb(device).fit(C.matriz_xgb(entrena), entrena["objetivo"])
        x = sel[["origen", "h", "IdEstablecimiento"]].copy()
        x["pred_log_xgb"] = modelo.predict(C.matriz_xgb(sel))
        x.to_parquet(ruta_x, index=False)
        del entrena, modelo
        gc.collect()
        print(f"  XGBoost {c['etiqueta']} listo ({time.time() - t0:.0f} s)", flush=True)
    x = pd.read_parquet(ruta_x)
    g = gru_de(c["etiqueta"])[["origen", "h", "IdEstablecimiento", "nivel", "pred", "pred_log", "pred_sd_semillas"]]
    g = g.rename(columns={"nivel": "nivel_gru"})
    for t in (g, x):
        t["IdEstablecimiento"] = t["IdEstablecimiento"].astype(str)
    df = sel[COLS].copy()
    df["IdEstablecimiento"] = df["IdEstablecimiento"].astype(str)
    df["tipo"] = df["tipo"].astype(str)
    df = df.merge(g, on=["origen", "h", "IdEstablecimiento"], how="inner").merge(
        x, on=["origen", "h", "IdEstablecimiento"], how="left")
    assert np.allclose(df["nivel"], df["nivel_gru"]), "el nivel de la GRU no calza con el de la tabla"
    df["pred_xgb"] = (df["nivel"] + 1) * np.exp(df["pred_log_xgb"]) - 1
    df["pred_ens"] = PESO_GRU * df["pred"] + (1 - PESO_GRU) * df["pred_xgb"]
    for k in ("etiqueta", "orden", "fase", "anio"):
        df[k] = c[k]
    partes.append(df.drop(columns=["nivel_gru"]))

pred = pd.concat(partes, ignore_index=True)
pred.insert(0, "serie", "total")
pred["peak"] = pred["y"] > pred["IdEstablecimiento"].map(p90)
pred["normal_fecha"] = pred["fecha"].map(normal).fillna(False).astype(bool)
pred["normal_origen"] = pred["origen"].map(normal).fillna(False).astype(bool)
pred.to_parquet(C.DIR_SALIDAS / "predicciones_capa1.parquet", index=False)

# ---------------------------------------------------------------- 3. pronóstico vigente (modelo B)
b = gru_de("B")
b["IdEstablecimiento"] = b["IdEstablecimiento"].astype(str)
b = b.merge(info[["nombre", "tipo", "comuna"]], left_on="IdEstablecimiento", right_index=True, how="left")
assert b["fecha"].min() >= C.INICIO_TEST, "el vigente debe pronosticar desde el inicio del test"
b.drop(columns=[c for c in b.columns if c == "y"]).to_parquet(C.DIR_SALIDAS / "pronostico_vigente.parquet", index=False)

# ---------------------------------------------------------------- 4. errores
pares = pred.dropna(subset=["y", "pred_xgb", "base_dow", "base_364"])  # mismos pares para todos los métodos
pares = pares.assign(tramo=np.where(pares["fase"] == "practica", "Práctica 2019–2024", "Validación 2025–jul 2026 (modelo A)"))
filas = []


def agregar(df, tramo, grupo, sumado=False):
    if sumado:  # Gran Concepción sumado por origen y horizonte
        df = df.groupby(["origen", "h"])[["y"] + list(METODOS.values())].sum().reset_index()
    for metodo, col in METODOS.items():
        filas.append({"tramo": tramo, "grupo": grupo, "metodo": metodo, "n": len(df),
                      "WAPE_%": round(C.wape(df["y"], df[col]), 2), "sesgo_%": round(C.sesgo(df["y"], df[col]), 2)})


for tramo, t in pares.groupby("tramo"):
    agregar(t, tramo, "Todos los centros")
    agregar(t, tramo, "Gran Concepción sumado", sumado=True)
    for tipo, g in t.groupby("tipo"):
        agregar(g, tramo, f"Tipo: {tipo}")
    agregar(t[t["peak"]], tramo, "Días peak (> P90)")
    for hh, g in t.groupby(pd.cut(t["h"], [0, 7, 14], labels=["+1 a +7", "+8 a +14"])):
        agregar(g, tramo, f"Horizonte {hh}")
for etiqueta, t in pares.groupby("etiqueta"):
    agregar(t, f"Corte {etiqueta}", "Todos los centros")
errores = pd.DataFrame(filas)
errores.to_csv(C.DIR_SALIDAS / "errores_capa1.csv", index=False)

vista = errores[errores["grupo"].isin(["Todos los centros", "Días peak (> P90)"])]
print(vista.pivot_table(index=["tramo", "grupo"], columns="metodo", values="WAPE_%").round(2).to_string())
w_a = errores.query("tramo == 'Validación 2025–jul 2026 (modelo A)' and grupo == 'Todos los centros' "
                    "and metodo == 'GRU final'")["WAPE_%"].iloc[0]
print(f"\nGRU final, modelo A (sin reentrenar 18 meses): {w_a} %; notebook (reentrenando cada 3 meses): "
      f"{REF_GRU_NOTEBOOK} %. Son esquemas distintos: no tienen por qué coincidir.")
print(f"Pronóstico vigente (B): {b['fecha'].min():%d-%m-%Y} a {b['fecha'].max():%d-%m-%Y}, {len(b):,} filas")
print(f"Listo en {time.time() - t0:.0f} s")
