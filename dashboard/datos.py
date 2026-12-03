"""Lectura de las tablas preparadas y estado compartido entre páginas."""

from pathlib import Path

import pandas as pd
import streamlit as st


DIR = Path(__file__).resolve().parent / "datos"
ID = "IdEstablecimiento"
METODO_ALERTA = "Umbrales de alerta OMS, el método de la vigilancia ETI/IRAG del MINSAL"
SERIES_ALERTA = {"total": "Total de la red", "resp_0_4": "Respiratorio 0–4 años"}
RESPIRATORIO = {"resp_riesgo": "Pacientes de riesgo", "resp_0_4": "Respiratorio 0–4 años",
                "resp_65": "Respiratorio 65 años o más"}
PENDIENTE_RESP = "Pronóstico respiratorio en preparación"


def existe(nombre):
    return (DIR / nombre).is_file()


@st.cache_data(show_spinner=False, max_entries=32)
def _csv(ruta, modificado, fechas):
    tabla = pd.read_csv(ruta, dtype={ID: str, "hospital_id": str})
    for campo in fechas:
        tabla[campo] = pd.to_datetime(tabla[campo])
    return tabla


def csv(nombre, *fechas):
    ruta = DIR / nombre
    return _csv(ruta, ruta.stat().st_mtime_ns, fechas)


@st.cache_data(show_spinner=False, max_entries=36)
def _parquet(ruta, modificado, filtros):
    return pd.read_parquet(ruta, filters=list(filtros) or None)


def parquet(nombre, *filtros):
    ruta = DIR / nombre
    return _parquet(ruta, ruta.stat().st_mtime_ns, filtros)


def corte():
    return st.session_state["corte"]


def es_vigente():
    return st.session_state["es_vigente"]


def pronostico(centro=None, respiratorio=False):
    archivo = "pronosticos_resp.parquet" if respiratorio else "pronosticos.parquet"
    if respiratorio and not existe(archivo):
        return pd.DataFrame()
    filtros = [("origen", "==", corte())]
    if centro is not None:
        filtros.append((ID, "==", centro))
    return parquet(archivo, *filtros)


def semana_alerta(serie, nivel="red"):
    """Última semana completa (lunes a domingo) que termina en o antes del corte; None si no hay."""
    lineas = parquet("oms_lineas.parquet", ("serie", "==", serie), ("nivel_calculo", "==", nivel))
    completas = lineas.loc[lineas["semana_inicio"] + pd.Timedelta(days=6) <= corte()]
    if completas.empty:
        return None
    return completas.sort_values("semana_inicio").iloc[-1]
