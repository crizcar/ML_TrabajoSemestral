"""GRU final del proyecto (copia de Repo GH/Modelado_Diario.ipynb, celdas 32 y 34) para el tablero.

Solo los canales base (la GRU final usa `insumos=[]`): no necesita Prophet ni el calendario escolar.
Los hiperparámetros salen de Repo GH/resultados/modelos/gru_parametros.json (Optuna, 28 ensayos).
Qué es y por qué se entrena así: ver GRU_final.md.

Uso en el PC (Modal llama a `correr_tarea`, ver modal_gru.py):
  python gru.py --corte A --solo-armar          # arma los tensores, muestra formas y fechas, no entrena
  python gru.py --corte P2024 --semilla 42      # entrena un corte con una semilla y guarda en salidas/gru/
  python gru.py --todo                          # las 3 etapas en el PC (~60–90 min con la RTX 3050)
  python gru.py --respiratorio                  # opción 1: A y B del respiratorio 0–4 y 65+ (~20 min)
"""
import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")  # antes de importar torch: resultados repetibles en GPU

import argparse
import copy
import json
import time
from types import SimpleNamespace

import numpy as np
import pandas as pd
import torch
from torch import nn

import comun as C

torch.use_deterministic_algorithms(True)
torch.backends.cudnn.benchmark = False

VENTANA_MAX = 112          # la ventana de la GRU final
TIPOS = ["Hospital", "SAR", "SAPU"]
DIAS_PARADA = 56           # últimas 8 semanas: prueba de práctica para la parada temprana
LOTE_PREDICCION = 8192


def lr_np(a, b):
    return np.log((a + 1) / (b + 1))


def tomar(arr, filas, cols):
    """arr[filas, cols], con NaN cuando la fila cae fuera del período."""
    ok = (filas >= 0) & (filas < arr.shape[0])
    return np.where(ok, arr[np.where(ok, filas, 0), cols], np.nan)


def cargar_params():
    return json.loads(C.RUTA_PARAMS_GRU.read_text(encoding="utf-8"))["params"]


# ---------------------------------------------------------------- tensores (celda 32, solo canales base)
def preparar(Y, Y_resp, senal, cal, info, dispositivo, Y_total=None):
    """Una muestra por establecimiento y origen t, con todo en `dispositivo`.

    Y es la serie objetivo (total o respiratorio por edad). La cuota respiratoria sale siempre del total
    del establecimiento (`Y_total`; si no se da, Y es el total), igual que en XGBoost.

    Pasado (112 días × 8): atenciones ÷ nivel de 28 días en t (log), día sin reporte, cuota respiratoria
    de 7 días, señal de régimen (nivel y respiratorio), día de la semana (sen, cos) y feriado.
    Futuro (14 días × 12): calendario (día de la semana, 2 armónicos anuales, feriado, víspera, post) y
    año pasado (mismo día t−364, media de 7 días centrada t−364 y t−728, relativos al nivel).
    """
    fechas = Y.index
    establecimientos = np.array(Y.columns)
    T, E = Y.shape
    H = C.HORIZONTE
    nivel = Y.rolling(28, min_periods=20).mean()
    Y_total = Y if Y_total is None else Y_total
    cuota_resp7 = Y_resp.rolling(7, min_periods=5).sum() / Y_total.rolling(7, min_periods=5).sum()
    media7_centrada = Y.rolling(7, center=True, min_periods=5).mean()

    y_arr = Y.to_numpy(dtype="float64")
    nivel_arr = nivel.to_numpy(dtype="float64")
    resp7_arr = cuota_resp7.to_numpy(dtype="float64")
    m7c_arr = media7_centrada.to_numpy(dtype="float64")
    senal_n = np.log(senal["nivel28"].reindex(fechas).to_numpy())
    senal_r = np.log(senal["resp28"].reindex(fechas).to_numpy())

    # Calendario hasta 14 días después del último día: se conoce de antemano
    fechas_ext = pd.date_range(fechas[0], fechas[-1] + pd.Timedelta(days=H), freq="D")
    cal_ext = cal.reindex(fechas_ext)
    dow_ext = fechas_ext.dayofweek.to_numpy()
    doy_ext = fechas_ext.dayofyear.to_numpy() / 365.25
    cal_arr = np.column_stack([
        np.sin(2 * np.pi * dow_ext / 7), np.cos(2 * np.pi * dow_ext / 7),
        np.sin(2 * np.pi * doy_ext), np.cos(2 * np.pi * doy_ext),
        np.sin(4 * np.pi * doy_ext), np.cos(4 * np.pi * doy_ext),
        cal_ext["feriado"], cal_ext["vispera_feriado"], cal_ext["post_feriado"],
    ]).astype("float64")

    i_idx, e_idx = np.meshgrid(np.arange(T), np.arange(E), indexing="ij")
    i_idx, e_idx = i_idx.ravel(), e_idx.ravel()
    validas = (fechas[i_idx] >= C.DESDE_ORIGEN) & (i_idx >= VENTANA_MAX - 1) & ~np.isnan(nivel_arr[i_idx, e_idx])
    i_idx, e_idx = i_idx[validas], e_idx[validas]
    N = len(i_idx)
    col = e_idx[:, None]
    niv = nivel_arr[i_idx, e_idx]
    pos = i_idx[:, None] + np.arange(-VENTANA_MAX + 1, 1)[None, :]
    d = i_idx[:, None] + np.arange(1, H + 1)[None, :]

    y_pas = y_arr[pos, col]
    canales_pasado = [
        lambda: np.where(np.isnan(y_pas), 0.0, lr_np(y_pas, niv[:, None])),  # atenciones relativas al nivel en t
        lambda: np.isnan(y_pas).astype("float64"),                           # día sin reporte
        lambda: resp7_arr[pos, col],                                         # cuota respiratoria de 7 días
        lambda: senal_n[pos], lambda: senal_r[pos],                          # señal de régimen
        lambda: cal_arr[pos, 0], lambda: cal_arr[pos, 1],                    # día de la semana
        lambda: cal_arr[pos, 6],                                             # feriado
    ]
    pasado = np.empty((N, VENTANA_MAX, len(canales_pasado)), dtype="float32")
    for k, fn in enumerate(canales_pasado):
        pasado[:, :, k] = fn()
    del y_pas

    f364 = lr_np(tomar(y_arr, d - 364, col), niv[:, None])
    fe364 = lr_np(tomar(m7c_arr, d - 364, col), tomar(nivel_arr, i_idx[:, None] - 364, col))
    fe728 = lr_np(tomar(m7c_arr, d - 728, col), tomar(nivel_arr, i_idx[:, None] - 728, col))
    futuro = np.stack([cal_arr[d, k] for k in range(cal_arr.shape[1])] + [f364, fe364, fe728], axis=2).astype("float32")
    del f364, fe364, fe728

    tipo_est = info.loc[establecimientos, "tipo"].to_numpy()
    objetivo = lr_np(tomar(y_arr, d, col), niv[:, None]).astype("float32")  # NaN si falta el día o no existe
    a_disp = lambda x, tipo=torch.float32: torch.as_tensor(x, dtype=tipo, device=dispositivo)
    datos = SimpleNamespace(
        dispositivo=dispositivo, fechas=fechas, establecimientos=establecimientos, E=E,
        origen_fecha=fechas[i_idx], i_idx=i_idx, e_idx=e_idx, niv=niv,
        PAS=a_disp(pasado), FUT=a_disp(futuro),
        EST=a_disp(pd.get_dummies(pd.Categorical(tipo_est[e_idx], categories=TIPOS)).to_numpy(dtype="float32")),
        EID=a_disp(np.eye(E, dtype="float32")[e_idx]),
        OBJ=a_disp(np.nan_to_num(objetivo)), MASCARA=a_disp(~np.isnan(objetivo)),
        D_T=a_disp(d, torch.int64),
    )
    return datos


def armar_lote(datos, idx, escala=None):
    pas, fut = datos.PAS[idx], datos.FUT[idx]
    if escala is not None:
        (mp, sp), (mf, sf) = escala
        pas = torch.nan_to_num((pas - mp) / sp)
        fut = torch.nan_to_num((fut - mf) / sf)
    return pas, fut, datos.EST[idx], datos.EID[idx]


def calcular_escala(datos, filas, trozo=8192):
    """Media y desviación de cada canal en el tramo de ajuste (ignora NaN)."""
    acum = None
    for k in range(0, len(filas), trozo):
        pas, fut, _, _ = armar_lote(datos, filas[k:k + trozo])
        partes = []
        for x in (pas.reshape(-1, pas.shape[2]), fut.reshape(-1, fut.shape[2])):
            ok = ~torch.isnan(x)
            x0 = torch.where(ok, x, 0.0).double()
            partes.append([x0.sum(0), (x0 ** 2).sum(0), ok.sum(0).double()])
        acum = partes if acum is None else [[a + b for a, b in zip(pa, pb)] for pa, pb in zip(acum, partes)]
    escala = []
    for s, s2, n in acum:
        media = s / n
        desv = torch.sqrt(torch.clamp(s2 / n - media ** 2, min=0)) + 1e-6
        escala.append((media.float(), desv.float()))
    return escala


# ---------------------------------------------------------------- red (celda 34)
class RedGRU(nn.Module):
    """GRU sobre el pasado + covariables futuras conocidas -> 14 días."""

    def __init__(self, n_pas, n_fut, n_est, E, p):
        super().__init__()
        self.p = p
        self.emb = nn.Linear(E, p["emb"], bias=False) if p["emb"] else None  # huella de cada establecimiento
        self.gru = nn.GRU(n_pas, p["oculto"], num_layers=p["capas"], batch_first=True,
                          dropout=p["dropout"] if p["capas"] > 1 else 0.0)
        n_ctx = p["oculto"] + n_est + p["emb"]
        if p["decodificador"] == "denso":
            self.cabeza = nn.Sequential(nn.Linear(n_ctx + C.HORIZONTE * n_fut, 128), nn.ReLU(),
                                        nn.Dropout(p["dropout"]), nn.Linear(128, C.HORIZONTE))
        else:  # una segunda GRU recorre los 14 días futuros
            self.dec = nn.GRU(n_fut + n_ctx, p["oculto"], batch_first=True)
            self.salida = nn.Sequential(nn.Dropout(p["dropout"]), nn.Linear(p["oculto"], 1))

    def forward(self, pas, fut, est, eid):
        _, h = self.gru(pas)
        contexto = [h[-1], est] + ([self.emb(eid)] if self.emb is not None else [])
        contexto = torch.cat(contexto, dim=1)
        if self.p["decodificador"] == "denso":
            return self.cabeza(torch.cat([contexto, fut.flatten(1)], dim=1))
        z = torch.cat([fut, contexto[:, None, :].expand(-1, C.HORIZONTE, -1)], dim=2)
        salida, _ = self.dec(z, h[-1:].contiguous())
        return self.salida(salida).squeeze(-1)


def mascara(datos, idx, i_hasta):
    """Solo cuentan los días objetivo con dato y conocidos al cierre del corte (sin fuga)."""
    return datos.MASCARA[idx] * (datos.D_T[idx] <= i_hasta)  # MASCARA es float (0/1), como en el notebook


def perdida(datos, pred, idx, tipo, i_hasta):
    obj, m = datos.OBJ[idx], mascara(datos, idx, i_hasta)
    if tipo == "Huber":
        e = nn.functional.huber_loss(pred, obj, reduction="none", delta=0.1)
    else:
        e = torch.abs(pred - obj)
    return (e * m).sum() / m.sum()


def entrenar(datos, corte, p, semilla, epocas_fijas=None, max_epocas=30, paciencia=4):
    """Entrena desde cero con lo conocido hasta `corte.entrena_hasta`.

    Sin `epocas_fijas` (práctica, A, V1): igual que el notebook. Usa los orígenes con sus 14 días ya
    conocidos; las últimas 8 semanas no se estudian y sirven para decidir cuándo parar.
    Con `epocas_fijas` (B): estudia todo, incluidas las últimas 8 semanas y los orígenes con solo parte
    de sus 14 días conocidos (los días después de `entrena_hasta` no cuentan), durante ese número de vueltas.
    """
    hasta = pd.Timestamp(corte["entrena_hasta"])
    i_hasta = datos.fechas.get_loc(hasta)
    dev = datos.dispositivo
    if epocas_fijas is None:
        limite = hasta - pd.Timedelta(days=C.HORIZONTE)  # último origen con sus 14 objetivos ya conocidos
        entrena = datos.origen_fecha <= limite
        parada = entrena & (datos.origen_fecha > limite - pd.Timedelta(days=DIAS_PARADA))
        ajuste_np, control_np = np.flatnonzero(entrena & ~parada), np.flatnonzero(parada)
        assert datos.origen_fecha[ajuste_np].max() + pd.Timedelta(days=C.HORIZONTE) <= hasta, "fuga en el ajuste"
    else:
        ajuste_np, control_np = np.flatnonzero(datos.origen_fecha < hasta), np.array([], dtype=int)
    assert datos.origen_fecha[ajuste_np].max() < hasta, "fuga: un origen de entrenamiento es posterior al corte"
    ajuste = torch.as_tensor(ajuste_np, dtype=torch.int64, device=dev)
    control = torch.as_tensor(control_np, dtype=torch.int64, device=dev)
    escala = calcular_escala(datos, ajuste)

    torch.manual_seed(semilla)
    red = RedGRU(datos.PAS.shape[2], datos.FUT.shape[2], datos.EST.shape[1], datos.E, p).to(dev)
    optimizador = torch.optim.AdamW(red.parameters(), lr=p["lr"], weight_decay=p["weight_decay"])
    generador = torch.Generator().manual_seed(semilla)
    mejor, mejor_estado, mejor_epoca, sin_mejora, historial = np.inf, None, None, 0, []
    for epoca in range(1, (epocas_fijas or max_epocas) + 1):
        red.train()
        orden = ajuste[torch.randperm(len(ajuste), generator=generador).to(dev)]
        for k in range(0, len(orden), p["lote"]):
            idx = orden[k:k + p["lote"]]
            l = perdida(datos, red(*armar_lote(datos, idx, escala)), idx, p["perdida"], i_hasta)
            optimizador.zero_grad()
            l.backward()
            optimizador.step()
        if epocas_fijas is not None:
            continue
        red.eval()
        with torch.no_grad():  # error L1 en la prueba de práctica, coherente con WAPE
            suma = cuenta = 0.0
            for k in range(0, len(control), LOTE_PREDICCION):
                idx = control[k:k + LOTE_PREDICCION]
                m = mascara(datos, idx, i_hasta)
                e = torch.abs(red(*armar_lote(datos, idx, escala)) - datos.OBJ[idx]) * m
                suma, cuenta = suma + e.sum().item(), cuenta + m.sum().item()
        val = suma / cuenta
        historial.append(round(val, 6))
        if val < mejor - 1e-5:
            mejor, mejor_estado, mejor_epoca, sin_mejora = val, copy.deepcopy(red.state_dict()), epoca, 0
        else:
            sin_mejora += 1
            if sin_mejora >= paciencia:
                break
    if epocas_fijas is None:
        red.load_state_dict(mejor_estado)
    else:
        mejor_epoca = epocas_fijas
    red.eval()
    info = {"mejor_epoca": mejor_epoca, "epocas_corridas": epoca, "historial_L1": historial,
            "muestras_ajuste": int(len(ajuste_np)), "muestras_control": int(len(control_np))}
    return red, escala, info


def predecir(datos, red, escala, corte):
    """Pronóstico de cada origen del corte, en log (relativo al nivel) y en atenciones."""
    filas = np.flatnonzero((datos.origen_fecha >= pd.Timestamp(corte["primer_origen"]))
                           & (datos.origen_fecha <= pd.Timestamp(corte["ultimo_origen"])))
    filas_t = torch.as_tensor(filas, dtype=torch.int64, device=datos.dispositivo)
    with torch.no_grad():
        pred = torch.cat([red(*armar_lote(datos, filas_t[k:k + LOTE_PREDICCION], escala))
                          for k in range(0, len(filas_t), LOTE_PREDICCION)]).cpu().numpy().astype("float64")
    H = C.HORIZONTE
    niv = np.repeat(datos.niv[filas], H)
    origen = np.repeat(datos.origen_fecha[filas], H)
    h = np.tile(np.arange(1, H + 1), len(filas))
    return pd.DataFrame({
        "origen": origen, "h": h, "fecha": origen + pd.to_timedelta(h, unit="D"),
        "IdEstablecimiento": np.repeat(datos.establecimientos[datos.e_idx[filas]], H),
        "nivel": niv, "pred_log": pred.ravel(), "pred": (niv + 1) * np.exp(pred.ravel()) - 1,
    })


# ---------------------------------------------------------------- tareas (las usa modal_gru.py)
_cache = {}


def cargar_todo():
    """Carga los datos una vez por proceso (en Modal, una vez por contenedor)."""
    modo = C.incluir_test()  # la clave incluye el modo: un contenedor nunca mezcla datos con y sin test
    if ("base", modo) not in _cache:
        info, Y_total, Y_resp, paneles = C.cargar()
        senal = C.senal_regimen(Y_total.sum(axis=1, min_count=1), Y_resp.sum(axis=1, min_count=1))
        _cache[("base", modo)] = (info, Y_total, Y_resp, senal, C.calendario_feriados())
        _cache[("paneles", modo)] = paneles
    return _cache[("base", modo)]


def panel(objetivo="total"):
    """Serie objetivo día × establecimiento: total, resp_0_4 o resp_65 (ver comun.OBJETIVOS)."""
    cargar_todo()
    return _cache[("paneles", C.incluir_test())][objetivo]


def carpeta_gru(objetivo="total"):
    """salidas/gru/ para el total (como antes); salidas/gru_<objetivo>/ para los respiratorios."""
    return "gru" if objetivo == "total" else f"gru_{objetivo}"


def datos_en(dispositivo, objetivo="total"):
    clave = (dispositivo, objetivo, C.incluir_test())
    if clave not in _cache:
        info, Y_total, Y_resp, senal, cal = cargar_todo()
        _cache[clave] = preparar(panel(objetivo), Y_resp, senal, cal, info, dispositivo, Y_total=Y_total)
    return _cache[clave]


def correr_tarea(etiqueta, semilla, epocas_fijas=None, max_epocas=30, dispositivo=None, objetivo="total"):
    """Entrena un corte con una semilla para un objetivo y devuelve (predicciones, info)."""
    dispositivo = dispositivo or C.dispositivo()
    t0 = time.time()
    _, Y_total, _, _, _ = cargar_todo()
    c = C.corte(C.fin_modelo(Y_total), etiqueta)
    datos = datos_en(dispositivo, objetivo)
    p = cargar_params()
    red, escala, info = entrenar(datos, c, p, semilla, epocas_fijas=epocas_fijas, max_epocas=max_epocas)
    pred = predecir(datos, red, escala, c)
    pred.insert(0, "semilla", semilla)
    pred.insert(0, "etiqueta", etiqueta)
    pred.insert(0, "serie", objetivo)
    info.update({"serie": objetivo, "etiqueta": etiqueta, "semilla": semilla, "dispositivo": dispositivo,
                 "gpu": torch.cuda.get_device_name(0) if dispositivo == "cuda" else "",
                 "segundos": round(time.time() - t0, 1), "filas": len(pred),
                 "entrena_hasta": str(pd.Timestamp(c["entrena_hasta"]).date())})
    return pred, info


def promediar(partes):
    """Promedio de las semillas en atenciones, como el notebook; pred_log se recalcula con ese promedio."""
    df = pd.concat(partes, ignore_index=True)
    claves = ["etiqueta", "origen", "h", "fecha", "IdEstablecimiento", "nivel"]
    out = df.groupby(claves, as_index=False).agg(pred=("pred", "mean"), pred_sd_semillas=("pred", "std"),
                                                 semillas=("semilla", "nunique"))
    out["pred_log"] = lr_np(out["pred"], out["nivel"])
    return out


def con_real(pred, objetivo="total"):
    """Agrega lo real de la serie objetivo (antes del test; en modo test, también los días del test)."""
    largo = panel(objetivo).stack().rename("y").reset_index()
    largo.columns = ["fecha", "IdEstablecimiento", "y"]
    return pred.merge(largo, on=["fecha", "IdEstablecimiento"], how="left")


def comparar_con_notebook(pred_v1):
    """V1 contra las predicciones guardadas de la GRU final del notebook (mismas filas)."""
    nb = pd.read_parquet(C.RUTA_PRED_NOTEBOOK).rename(columns={"GRU final": "pred_notebook"})
    nb["IdEstablecimiento"] = nb["IdEstablecimiento"].astype(str)
    m = con_real(pred_v1).merge(nb, on=["origen", "h", "IdEstablecimiento"], how="inner").dropna(subset=["y"])
    w_nuevo, w_nb = C.wape(m["y"], m["pred"]), C.wape(m["y"], m["pred_notebook"])
    dif = (m["pred"] - m["pred_notebook"]).abs() / (m["pred_notebook"].abs() + 1)
    res = {"filas": len(m), "WAPE_nuevo_%": round(w_nuevo, 3), "WAPE_notebook_%": round(w_nb, 3),
           "dif_WAPE_puntos": round(w_nuevo - w_nb, 3), "dif_mediana_fila_%": round(100 * dif.median(), 2),
           "dif_p90_fila_%": round(100 * dif.quantile(0.9), 2)}
    # GPU distinta (L4 vs RTX 3050) -> decimales distintos; se tolera poco en el WAPE
    res["ok"] = bool(len(m) > 0 and abs(res["dif_WAPE_puntos"]) <= 0.15 and res["dif_mediana_fila_%"] <= 3.0)
    res["aviso"] = "" if res["dif_mediana_fila_%"] <= 1.0 else "diferencia por fila > 1 %: revisar"
    return res


# ---------------------------------------------------------------- corrida completa en el PC (alternativa a Modal)
def guardar_tarea(etiqueta, semilla, epocas_fijas=None, objetivo="total"):
    """Entrena y guarda en salidas/<carpeta>/<corte>/semilla_<s>.parquet; si ya existe, solo lee su info."""
    ruta = C.DIR_SALIDAS / carpeta_gru(objetivo) / etiqueta / f"semilla_{semilla}.parquet"
    ruta_info = ruta.with_suffix(".json")
    if not (ruta.exists() and ruta_info.exists()):
        pred, info = correr_tarea(etiqueta, semilla, epocas_fijas=epocas_fijas, objetivo=objetivo)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        pred.to_parquet(ruta, index=False)
        ruta_info.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  {etiqueta} semilla {semilla}: mejor época {info['mejor_epoca']}, {info['segundos']} s", flush=True)
    return json.loads(ruta_info.read_text(encoding="utf-8"))


def correr_todo_local():
    """Mismas 3 etapas que modal_gru.py, una tarea tras otra (~60–90 min con la RTX 3050)."""
    leer = lambda e: promediar([pd.read_parquet(C.DIR_SALIDAS / "gru" / e / f"semilla_{s}.parquet") for s in C.SEMILLAS])
    for s in C.SEMILLAS:
        guardar_tarea("V1", s)
    ver = comparar_con_notebook(leer("V1"))
    print("Verificación V1:", ver, flush=True)
    if not ver["ok"]:
        raise SystemExit("gru.py no reproduce la GRU final del notebook: se detiene.")
    for e in [f"P{a}" for a in C.ANIOS_PRACTICA] + ["A"]:
        for s in C.SEMILLAS:
            guardar_tarea(e, s)
    epocas_a = [guardar_tarea("A", s)["mejor_epoca"] for s in C.SEMILLAS]
    epocas_b = int(round(float(np.median(epocas_a))))
    print(f"Modelo B: {epocas_b} épocas fijas (mejores épocas de A: {epocas_a})", flush=True)
    for s in C.SEMILLAS:
        guardar_tarea("B", s, epocas_fijas=epocas_b)


OBJETIVOS_RESP = ["resp_0_4", "resp_65", "resp_riesgo"]


def correr_respiratorio_local():
    """Opción 1: A y B para cada serie respiratoria (B con la mediana de épocas de su propio A)."""
    for obj in OBJETIVOS_RESP:
        epocas_a = [guardar_tarea("A", s, objetivo=obj)["mejor_epoca"] for s in C.SEMILLAS]
        epocas_b = int(round(float(np.median(epocas_a))))
        print(f"{obj}: B con {epocas_b} épocas fijas (mejores épocas de A: {epocas_a})", flush=True)
        for s in C.SEMILLAS:
            guardar_tarea("B", s, epocas_fijas=epocas_b, objetivo=obj)


# ---------------------------------------------------------------- uso en el PC
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corte", default="A", help="P2019…P2024, A, B o V1 (T solo con TABLERO_INCLUIR_TEST=1)")
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--epocas-fijas", type=int, default=None)
    ap.add_argument("--max-epocas", type=int, default=30)
    ap.add_argument("--solo-armar", action="store_true", help="arma los tensores y sale sin entrenar")
    ap.add_argument("--todo", action="store_true", help="corre las 3 etapas en el PC (alternativa a Modal)")
    ap.add_argument("--respiratorio", action="store_true", help="opción 1: A y B de resp_0_4 y resp_65 en el PC")
    ap.add_argument("--objetivo", default="total", help="total, resp_0_4 o resp_65 (con --corte)")
    a = ap.parse_args()
    if a.todo:
        correr_todo_local()
    elif a.respiratorio:
        correr_respiratorio_local()
    elif a.solo_armar:
        info, Y_total, Y_resp, senal, cal = cargar_todo()
        print(C.cortes(C.fin_modelo(Y_total)).to_string(index=False))
        d = preparar(Y_total, Y_resp, senal, cal, info, "cpu")
        print(f"\nMuestras: {len(d.origen_fecha):,} (orígenes {d.origen_fecha.min():%d-%m-%Y} a "
              f"{d.origen_fecha.max():%d-%m-%Y}); pasado {tuple(d.PAS.shape)}, futuro {tuple(d.FUT.shape)}, "
              f"tipo {tuple(d.EST.shape)}, establecimiento {tuple(d.EID.shape)}")
        c = C.corte(C.fin_modelo(Y_total), a.corte)
        sel = (d.origen_fecha >= c["primer_origen"]) & (d.origen_fecha <= c["ultimo_origen"])
        print(f"Corte {a.corte}: entrena hasta {c['entrena_hasta']:%d-%m-%Y}; pronostica {sel.sum():,} "
              f"orígenes × 14 días ({c['primer_origen']:%d-%m-%Y} a {c['ultimo_origen']:%d-%m-%Y})")
        print("Parámetros:", cargar_params())
    else:
        pred, info = correr_tarea(a.corte, a.semilla, epocas_fijas=a.epocas_fijas, max_epocas=a.max_epocas,
                                  objetivo=a.objetivo)
        ruta = C.DIR_SALIDAS / carpeta_gru(a.objetivo) / a.corte / f"semilla_{a.semilla}.parquet"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        pred.to_parquet(ruta, index=False)
        ruta.with_suffix(".json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: v for k, v in info.items() if k != "historial_L1"}, ensure_ascii=False))
