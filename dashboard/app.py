"""Punto de entrada de Streamlit y controles compartidos por las cinco páginas."""

import pandas as pd
import streamlit as st

import datos as d
import estilo as e


st.set_page_config(page_title="Urgencias Gran Concepción", layout="wide", initial_sidebar_state="auto")

pagina = st.navigation([
    st.Page("paginas/1_red_hoy.py", title="La red hoy", icon=":material/hub:", default=True),
    st.Page("paginas/2_un_centro.py", title="Un centro", icon=":material/location_on:", url_path="centro"),
    st.Page("paginas/3_alerta.py", title="Alerta de red", icon=":material/timeline:", url_path="alerta"),
    st.Page("paginas/4_calendario.py", title="Calendario del año", icon=":material/calendar_month:", url_path="calendario"),
    st.Page("paginas/5_como_se_pronostica.py", title="Cómo se pronostica", icon=":material/schema:", url_path="modelo"),
], expanded=True)

if "paleta" not in st.session_state and st.query_params.get("paleta") in e.PALETAS:
    st.session_state["paleta"] = st.query_params["paleta"]
if len(e.PALETAS) > 1:
    st.sidebar.selectbox("Paleta", list(e.PALETAS), key="paleta")
else:
    st.session_state["paleta"] = next(iter(e.PALETAS))
e.aplicar(e.paleta_actual())

if not d.existe("pronosticos.parquet"):
    e.aviso("Datos del tablero por preparar", "Ejecuta python preparar_datos.py desde dashboard/ y vuelve a cargar esta página.")
    st.stop()

cortes = d.csv("cortes.csv", "primer_origen", "ultimo_origen").set_index("etiqueta")
vigente = cortes.at["B", "primer_origen"]
inicio_a = cortes.at["A", "primer_origen"].date()
fin_a = cortes.at["A", "ultimo_origen"].date()
with st.sidebar:
    modo = st.radio("Día de corte", [f"Vigente: {vigente:%d-%m-%Y}", "Validación"], key="modo_corte")
    st.session_state["es_vigente"] = modo != "Validación"
    fecha = vigente
    if modo == "Validación":
        fecha = st.date_input("Fecha de validación", value=st.session_state.get("ultima_fecha", fin_a),
                              min_value=inicio_a, max_value=fin_a, format="DD-MM-YYYY", key="fecha_validacion")
        st.session_state["ultima_fecha"] = fecha

st.session_state["corte"] = pd.Timestamp(fecha)
e.encabezado(d.corte(), d.es_vigente())
pagina.run()
