"""Prophet que pronostica: el mismo modelo del anexo F (Modelado_Diario.ipynb, celda 33), reentrenado en cada origen.

No importa nada del tablero, para que corra igual en el PC y en Modal.

Diferencias con el Prophet explicativo del anexo F, todas para que sea un pronóstico honesto:
- uno por centro (la GRU se evalúa por centro), no por tipo ni de la red;
- en el origen t solo ve los días <= t;
- en los 14 días futuros, la señal de régimen vale lo último conocido en t (en el anexo F se usaba el valor real
  de cada día, que en un pronóstico todavía no se conoce).
"""
import logging

import numpy as np
import pandas as pd

HORIZONTE = 14
REGRESORES = ["log_nivel28", "log_resp28"]


def _silenciar():
    logging.getLogger("prophet").setLevel(logging.ERROR)
    logging.getLogger("prophet.plot").disabled = True
    logging.getLogger("cmdstanpy").disabled = True


def ajustar_y_pronosticar(y, regresores, feriados, origen, horizonte=HORIZONTE):
    """y: Serie diaria del centro (índice fecha). regresores: DataFrame por fecha con REGRESORES (sin NaN).
    feriados: DataFrame ds/holiday. Devuelve un DataFrame con origen, h, fecha, yhat."""
    from prophet import Prophet

    _silenciar()
    origen = pd.Timestamp(origen)
    hist = y.loc[:origen].dropna()
    datos = pd.DataFrame({"ds": hist.index, "y": hist.to_numpy()}).join(regresores, on="ds")
    datos[REGRESORES] = datos[REGRESORES].fillna(0.0)
    assert datos["ds"].max() <= origen, "Prophet vería días después del origen"
    modelo = Prophet(seasonality_mode="multiplicative", yearly_seasonality=10, weekly_seasonality=True,
                     daily_seasonality=False, holidays=feriados, changepoint_range=0.95)
    for r in REGRESORES:
        modelo.add_regressor(r, mode="multiplicative", standardize=False)
    modelo.fit(datos)
    fechas = pd.date_range(origen + pd.Timedelta(days=1), periods=horizonte, freq="D")
    ultimo = regresores.loc[:origen, REGRESORES].iloc[-1]          # lo último conocido en t
    futuro = pd.DataFrame({"ds": fechas, **{r: float(ultimo[r]) for r in REGRESORES}})
    pred = modelo.predict(futuro)
    return pd.DataFrame({"origen": origen, "h": np.arange(1, horizonte + 1), "fecha": fechas,
                         "yhat": pred["yhat"].to_numpy()})
