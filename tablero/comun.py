"""Código compartido por las 3 capas del tablero de la jefatura (y por gru.py / modal_gru.py).

Las fechas de cada modelo de la GRU final están en `cortes()` (ver GRU_final.md).

Copia de Repo GH/Modelado_Diario.ipynb (celdas 4, 7, 12, 14, 25, 28 y 30) con la serie objetivo
como parámetro. El notebook no se modifica: si este enfoque se aprueba, el código vuelve allá.
Solo lee data/processed/; escribe únicamente en notas/tablero_jefatura/salidas/.
"""
import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
# En notas/tablero_jefatura el repo está en ../../Repo GH; en la copia del repo (Repo GH/tablero), en ..
REPO = AQUI.parent if (AQUI.parent / "data/processed").exists() else AQUI.parents[1] / "Repo GH"
# Las rutas se pueden cambiar con variables de entorno (las usa el contenedor de Modal, ver modal_gru.py)
RUTA_DIARIO = Path(os.environ.get("TABLERO_RUTA_DIARIO", REPO / "data/processed/urgencias_gc_diario_2017_2026.parquet"))
DIR_SALIDAS = Path(os.environ.get("TABLERO_SALIDAS", AQUI / "salidas"))
RUTA_PARAMS_GRU = Path(os.environ.get("TABLERO_PARAMS_GRU", REPO / "resultados/modelos/gru_parametros.json"))
RUTA_PRED_NOTEBOOK = Path(os.environ.get("TABLERO_PRED_NOTEBOOK",
                                         REPO / "resultados/modelos/predicciones_gru_final.parquet"))
SEMILLAS = [42, 43, 44, 45, 46]  # las mismas 5 de la GRU final del notebook

RANDOM_STATE = 42
INICIO_TEST = pd.Timestamp("2026-07-06")          # test reservado: no se mira
FIN_TEST = pd.Timestamp("2026-09-27")             # último día del test (12 semanas)
HORIZONTE = 14
N_BLOQUES = 8
DIAS_BLOQUE = 91
INICIO_NORMAL_POST = pd.Timestamp("2022-05-01")
DESDE_ORIGEN = pd.Timestamp("2018-02-01")         # antes no hay señal de régimen ni año anterior
INICIO_PRUEBA_ATRAS = pd.Timestamp("2019-01-01")  # primer bloque hacia atrás: ≥ 11 meses de orígenes para entrenar

# Serie objetivo: (IdCausa, columnas de edad que se suman)
OBJETIVOS = {
    "total": (1, ["Total"]),
    "resp_0_4": (2, ["Menores_1", "De_1_a_4"]),
    "resp_65": (2, ["De_65_y_mas"]),
    "resp_riesgo": (2, ["Menores_1", "De_1_a_4", "De_65_y_mas"]),  # «de riesgo»: respiratorio 0–4 + 65+
}
COLUMNAS = ["fecha", "IdEstablecimiento", "establecimiento", "tipo", "NombreComuna", "IdCausa",
            "Total", "Menores_1", "De_1_a_4", "De_5_a_14", "De_15_a_64", "De_65_y_mas"]


def incluir_test():
    """Modo test (decisión del 2026-12-03, una sola vez): TABLERO_INCLUIR_TEST=1 carga hasta FIN_TEST.

    Sin la variable, todo sigue como antes: los datos se cortan antes de INICIO_TEST.
    """
    return os.environ.get("TABLERO_INCLUIR_TEST") == "1"


def fin_modelo(Y):
    """Último día con que aprenden los modelos (05-07-2026), aunque el modo test cargue más días."""
    return min(Y.index.max(), INICIO_TEST - pd.Timedelta(days=1))


# ---------------------------------------------------------------- carga (celda 4)
def cargar():
    """Paneles día × establecimiento: total (causa 1), respiratorio (causa 2) y cada objetivo."""
    d = pd.read_parquet(RUTA_DIARIO, columns=COLUMNAS)
    hasta = (d["fecha"] <= FIN_TEST) if incluir_test() else (d["fecha"] < INICIO_TEST)
    d = d[hasta & d["IdCausa"].isin([1, 2])]
    total = d[d["IdCausa"] == 1]
    info = (total.sort_values("fecha").groupby("IdEstablecimiento")
            .agg(nombre=("establecimiento", "last"), tipo=("tipo", "last"), comuna=("NombreComuna", "last"),
                 primer_dia=("fecha", "min"), ultimo_dia=("fecha", "max")))
    Y_total = total.pivot_table(index="fecha", columns="IdEstablecimiento", values="Total", aggfunc="sum").asfreq("D")
    Y_resp = (d[d["IdCausa"] == 2].pivot_table(index="fecha", columns="IdEstablecimiento", values="Total", aggfunc="sum")
              .reindex(index=Y_total.index, columns=Y_total.columns))
    paneles = {}
    for nombre, (causa, cols) in OBJETIVOS.items():
        sub = d[d["IdCausa"] == causa]
        paneles[nombre] = (sub.assign(_n=sub[cols].sum(axis=1))
                           .pivot_table(index="fecha", columns="IdEstablecimiento", values="_n", aggfunc="sum")
                           .reindex(index=Y_total.index, columns=Y_total.columns))
    assert np.allclose(paneles["total"].fillna(-1), Y_total.fillna(-1)), "el objetivo total debe ser la causa 1"
    return info, Y_total, Y_resp, paneles


# ---------------------------------------------------------------- señal de régimen (celda 7)
def senal_regimen(total_dia, resp_dia, ventana=28, anios_ref=3,
                  banda_nivel=(0.8, 1.25), banda_resp=(0.67, 1.5)):
    """Señal de régimen causal: en el día t solo usa días <= t."""
    media = total_dia.rolling(ventana).mean().to_numpy()
    cuota = (resp_dia.rolling(ventana).sum() / total_dia.rolling(ventana).sum()).to_numpy()
    n = len(total_dia)
    nivel = np.full(n, np.nan)
    resp = np.full(n, np.nan)
    normal = np.ones(n, dtype=bool)
    n_ref = np.zeros(n, dtype=int)
    for t in range(n):
        if np.isnan(media[t]):
            continue
        refs_media, refs_cuota = [], []
        k = 1
        while t - 364 * k >= 0 and len(refs_media) < anios_ref:
            u = t - 364 * k
            if normal[u] and not np.isnan(media[u]):
                refs_media.append(media[u])
                refs_cuota.append(cuota[u])
            k += 1
        n_ref[t] = len(refs_media)
        if refs_media:
            nivel[t] = media[t] / np.median(refs_media)
            resp[t] = cuota[t] / np.median(refs_cuota)
            normal[t] = (banda_nivel[0] <= nivel[t] <= banda_nivel[1]) and (banda_resp[0] <= resp[t] <= banda_resp[1])
    return pd.DataFrame({"nivel28": nivel, "resp28": resp, "normal": normal, "n_ref": n_ref}, index=total_dia.index)


# ---------------------------------------------------------------- feriados (celda 25)
def calendario_feriados():
    import holidays

    feriados_cl = holidays.Chile(years=range(2016, 2028))
    grupo = {
        "Año Nuevo": "Año Nuevo",
        "Viernes Santo": "Semana Santa", "Sábado Santo": "Semana Santa",
        "Día Nacional del Trabajo": "1 de mayo",
        "Día de la Independencia": "Fiestas Patrias", "Día de las Glorias del Ejército": "Fiestas Patrias",
        "Navidad": "Navidad",
        "Fiestas Patrias": "Fiestas Patrias",
    }
    cal = pd.DataFrame(index=pd.date_range("2016-01-01", "2027-12-31", freq="D"))
    cal["nombre_feriado"] = [feriados_cl.get(d) for d in cal.index]
    cal["feriado"] = cal["nombre_feriado"].notna().astype(int)
    cal["grupo_feriado"] = cal["nombre_feriado"].map(lambda n: grupo.get(n, "Otro feriado") if n else "Ninguno")
    cal["vispera_feriado"] = cal["feriado"].shift(-1, fill_value=0)
    cal["post_feriado"] = cal["feriado"].shift(1, fill_value=0)
    return cal


# ---------------------------------------------------------------- bloques (celda 12 + prueba hacia atrás)
def bloques_todos(fin_modelo):
    """Bloques de 91 días alineados con la validación del notebook.

    fase = 'atras' (prueba hacia atrás, desde 2019) o 'validacion' (los 8 del notebook, bloque_val 1..8).
    `orden` es correlativo en el tiempo.
    """
    inicio_validacion = fin_modelo - pd.Timedelta(days=N_BLOQUES * DIAS_BLOQUE - 1)
    inicios = []
    k = 1
    while inicio_validacion - pd.Timedelta(days=k * DIAS_BLOQUE) >= INICIO_PRUEBA_ATRAS:
        inicios.append((inicio_validacion - pd.Timedelta(days=k * DIAS_BLOQUE), "atras", None))
        k += 1
    inicios = sorted(inicios)
    inicios += [(inicio_validacion + pd.Timedelta(days=b * DIAS_BLOQUE), "validacion", b + 1) for b in range(N_BLOQUES)]
    filas = []
    for orden, (inicio, fase, bval) in enumerate(inicios, start=1):
        fin = inicio + pd.Timedelta(days=DIAS_BLOQUE - 1)
        filas.append({"orden": orden, "fase": fase, "bloque_val": bval,
                      "etiqueta": f"V{bval}" if bval else f"A{orden:02d}",
                      "entrena_hasta": inicio - pd.Timedelta(days=1),
                      "primer_origen": inicio - pd.Timedelta(days=1), "ultimo_origen": fin - pd.Timedelta(days=1),
                      "primer_objetivo": inicio, "fin_bloque": fin})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- cortes de la GRU final (decisión 2026-12-02)
ANIOS_PRACTICA = range(2019, 2025)


def cortes(fin_modelo):
    """Modelos que se entrenan (ver GRU_final.md).

    P2019…P2024  práctica: aprende hasta el 31-12 del año anterior y pronostica ese año (calibran la alerta).
    A            validación: aprende hasta el 31-12-2024 y pronostica 01-01-2025 → fin_modelo.
    B            final: aprende con todo hasta fin_modelo y pronostica desde fin_modelo (vigente, sin valores reales).
    V1           verificación: igual al bloque 1 del notebook, para comprobar que gru.py reproduce el notebook.

    origen = último día conocido; cada origen pronostica +1 … +14. `orden` es correlativo en el tiempo
    (V1 queda fuera del orden: solo sirve para verificar).
    """
    un_dia = pd.Timedelta(days=1)
    filas = []
    for k, anio in enumerate(ANIOS_PRACTICA, start=1):
        hasta = pd.Timestamp(f"{anio - 1}-12-31")
        filas.append({"etiqueta": f"P{anio}", "orden": k, "fase": "practica", "anio": anio,
                      "entrena_hasta": hasta, "primer_origen": hasta,
                      "ultimo_origen": pd.Timestamp(f"{anio}-12-30"), "epocas": "parada temprana"})
    hasta_a = pd.Timestamp("2024-12-31")
    filas.append({"etiqueta": "A", "orden": len(filas) + 1, "fase": "validacion", "anio": 2025,
                  "entrena_hasta": hasta_a, "primer_origen": hasta_a, "ultimo_origen": fin_modelo - un_dia,
                  "epocas": "parada temprana"})
    filas.append({"etiqueta": "B", "orden": len(filas) + 1, "fase": "final", "anio": fin_modelo.year,
                  "entrena_hasta": fin_modelo, "primer_origen": fin_modelo, "ultimo_origen": fin_modelo,
                  "epocas": "fijas (mediana de A)"})
    inicio_v1 = fin_modelo - pd.Timedelta(days=N_BLOQUES * DIAS_BLOQUE - 1)
    filas.append({"etiqueta": "V1", "orden": 0, "fase": "verificacion", "anio": inicio_v1.year,
                  "entrena_hasta": inicio_v1 - un_dia, "primer_origen": inicio_v1 - un_dia,
                  "ultimo_origen": inicio_v1 + pd.Timedelta(days=DIAS_BLOQUE - 2), "epocas": "parada temprana"})
    c = pd.DataFrame(filas)
    assert (c["primer_origen"] >= c["entrena_hasta"]).all(), "un corte pronostica días que ya estudió"
    assert (c["ultimo_origen"] < INICIO_TEST).all(), "un corte toca el test reservado"
    if incluir_test():
        # T: el mismo modelo B (aprende hasta fin_modelo, épocas fijas), pronosticando cada día del test sin
        # reentrenar. Último origen = FIN_TEST − 14, para que sus 14 días caigan dentro del test.
        t = {"etiqueta": "T", "orden": len(c) + 1, "fase": "test", "anio": fin_modelo.year,
             "entrena_hasta": fin_modelo, "primer_origen": fin_modelo,
             "ultimo_origen": FIN_TEST - pd.Timedelta(days=HORIZONTE), "epocas": "fijas (= B)"}
        c = pd.concat([c, pd.DataFrame([t])], ignore_index=True)
    return c


def corte(fin_modelo, etiqueta):
    return cortes(fin_modelo).set_index("etiqueta").loc[etiqueta]


# ---------------------------------------------------------------- variables (celda 28)
def lr(a, b):
    """Log-razón suavizada."""
    return np.log((a + 1) / (b + 1))


def construir_tabla(Y, Y_total, Y_resp, senal, cal, info):
    """Tabla de variables para una serie objetivo Y (día × establecimiento).

    Los rezagos, el nivel y el objetivo salen de Y. La cuota respiratoria sale del total del
    establecimiento y la señal de régimen del total del Gran Concepción, igual que en el notebook.
    Agrega los dos baselines del notebook en escala original (base_dow, base_364).
    """
    nivel = Y.rolling(28, min_periods=20).mean()
    media7 = Y.rolling(7, min_periods=5).mean()
    media7_centrada = Y.rolling(7, center=True, min_periods=5).mean()
    cuota_resp28 = Y_resp.rolling(28, min_periods=20).sum() / Y_total.rolling(28, min_periods=20).sum()
    cuota_resp7 = Y_resp.rolling(7, min_periods=5).sum() / Y_total.rolling(7, min_periods=5).sum()
    senal_panel = {c: pd.DataFrame({e: senal[c] for e in Y.columns}) for c in ("nivel28", "resp28")}

    def variables_para_h(h):
        k = 7 * int(np.ceil(h / 7))  # mismo día de la semana más reciente ya conocido
        niv = nivel.shift(h)
        paneles = {
            "y": Y,
            "nivel": niv,
            "base_dow": Y.shift(k),
            "base_364": Y.shift(364),
            "f_dow_rec": lr(Y.shift(k), niv),
            "f_dow_prev": lr(Y.shift(k + 7), niv),
            "f_dow4": lr((Y.shift(k) + Y.shift(k + 7) + Y.shift(k + 14) + Y.shift(k + 21)) / 4, niv),
            "f_y_t": lr(Y.shift(h), niv),
            "f_m7": lr(media7.shift(h), niv),
            "f_364": lr(Y.shift(364), niv),
            "f_estac_364": lr(media7_centrada.shift(364), nivel.shift(h + 364)),
            "f_estac_728": lr(media7_centrada.shift(728), nivel.shift(h + 728)),
            "f_tend_anual": lr(niv, nivel.shift(h + 364)),
            "resp_cuota28": cuota_resp28.shift(h),
            "resp_tend": (cuota_resp7 - cuota_resp28).shift(h),
            "log_nivel28": np.log(senal_panel["nivel28"].shift(h)),
            "log_resp28": np.log(senal_panel["resp28"].shift(h)),
        }
        df = pd.concat({n: p.stack(future_stack=True) for n, p in paneles.items()}, axis=1)
        df.index.names = ["fecha", "IdEstablecimiento"]
        df = df.reset_index()
        df["h"] = h
        df["origen"] = df["fecha"] - pd.Timedelta(days=h)
        return df

    tabla = pd.concat([variables_para_h(h) for h in range(1, HORIZONTE + 1)], ignore_index=True)
    tabla = tabla[(tabla["origen"] >= DESDE_ORIGEN) & tabla["y"].notna() & tabla["nivel"].notna()].reset_index(drop=True)
    c = cal.reindex(tabla["fecha"]).reset_index(drop=True)
    tabla["dow"] = tabla["fecha"].dt.dayofweek
    tabla["mes"] = tabla["fecha"].dt.month
    dia_anio = tabla["fecha"].dt.dayofyear / 365.25
    for a in (1, 2):
        tabla[f"sen{a}"] = np.sin(2 * np.pi * a * dia_anio)
        tabla[f"cos{a}"] = np.cos(2 * np.pi * a * dia_anio)
    for col in ("feriado", "vispera_feriado", "post_feriado", "grupo_feriado"):
        tabla[col] = c[col].to_numpy()
    tabla["tipo"] = tabla["IdEstablecimiento"].map(info["tipo"])
    tabla["objetivo"] = lr(tabla["y"], tabla["nivel"])
    flotantes = tabla.select_dtypes("float64").columns.difference(["y", "nivel", "objetivo", "base_dow", "base_364"])
    tabla[flotantes] = tabla[flotantes].astype("float32")
    for col in CATEGORICAS:  # categorías fijas para todos los bloques
        tabla[col] = pd.Categorical(tabla[col])
    return tabla


# ---------------------------------------------------------------- XGBoost (celda 30)
NUMERICAS = ["f_dow_rec", "f_dow_prev", "f_dow4", "f_y_t", "f_m7", "f_364", "f_estac_364", "f_estac_728",
             "f_tend_anual", "resp_cuota28", "resp_tend", "log_nivel28", "log_resp28",
             "sen1", "cos1", "sen2", "cos2", "feriado", "vispera_feriado", "post_feriado", "h"]
CATEGORICAS = ["dow", "mes", "grupo_feriado", "tipo"]


def dispositivo():
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def matriz_xgb(df):
    X = df[NUMERICAS].copy()
    for c in CATEGORICAS:
        X[c] = df[c].astype("category")
    return X


def modelo_xgb(device):
    from xgboost import XGBRegressor

    return XGBRegressor(n_estimators=600, max_depth=6, learning_rate=0.05, subsample=0.8,
                        colsample_bytree=0.8, min_child_weight=20, tree_method="hist",
                        enable_categorical=True, random_state=RANDOM_STATE, n_jobs=-1, device=device)


# ---------------------------------------------------------------- métricas
def wape(y, pred):
    return 100 * np.abs(pred - y).sum() / y.sum()


def sesgo(y, pred):
    return 100 * (pred - y).sum() / y.sum()
