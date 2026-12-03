import altair as alt
import pandas as pd
import streamlit as st

import datos as d
import estilo as e

LINEAS = {"valor": "Atenciones de la semana", "curva_promedio": "Curva epidémica promedio",
          "umbral_alerta": "Umbral de alerta", "umbral_estacional": "Umbral estacional"}
COLORES = ["rojo", "amarillo", "verde"]


def grafico_control(lineas):
    p = e.paleta_actual()
    datos = lineas.loc[lineas["semana_inicio"] + pd.Timedelta(days=6) <= d.corte()].copy()
    datos["hasta"] = datos["semana_inicio"] + pd.Timedelta(days=7)
    datos["semana"] = datos["semana_inicio"].dt.strftime("%d-%m-%Y")
    datos["nivel"] = datos["color"].map(e.ESTADOS)
    fondo = alt.Chart(datos.loc[datos["color"].isin(COLORES)]).mark_rect(opacity=.30).encode(
        x=alt.X("semana_inicio:T", title=None, axis=alt.Axis(format="%Y", tickCount=8)), x2="hasta:T",
        color=alt.Color("color:N", scale=alt.Scale(domain=COLORES, range=[e.SEMAFORO[c] for c in COLORES]), legend=None),
        tooltip=[alt.Tooltip("semana:N", title="Semana desde"), alt.Tooltip("nivel:N", title="Nivel")],
    )
    largo = datos.melt(id_vars=["semana_inicio", "semana"], value_vars=list(LINEAS), var_name="linea", value_name="atenciones")
    largo["linea"] = largo["linea"].map(LINEAS)
    orden = list(LINEAS.values())
    lineas_graf = alt.Chart(largo.dropna(subset=["atenciones"])).mark_line(strokeWidth=2.3).encode(
        x="semana_inicio:T",
        y=alt.Y("atenciones:Q", title="Atenciones por semana", axis=alt.Axis(labelExpr="replace(datum.label, /,/g, '.')")),
        color=alt.Color("linea:N", sort=orden, title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=orden, range=[p.texto, p.primario, e.SEMAFORO["rojo"], p.suave])),
        strokeDash=alt.StrokeDash("linea:N", sort=orden, legend=None,
                                  scale=alt.Scale(domain=orden, range=[[1, 0], [6, 3], [1, 0], [2, 3]])),
        tooltip=[alt.Tooltip("semana:N", title="Semana desde"), alt.Tooltip("linea:N", title="Línea"),
                 alt.Tooltip("atenciones:Q", title="Atenciones", format=",.0f")],
    )
    zoom = alt.selection_interval(bind="scales", encodings=["x"])
    return (alt.layer(fondo, lineas_graf).resolve_scale(color="independent", strokeDash="independent")
            .add_params(zoom).properties(height=330))


def tarjetas_semana(nivel):
    columnas = st.columns(len(d.SERIES_ALERTA), gap="medium")
    for columna, (serie, nombre) in zip(columnas, d.SERIES_ALERTA.items()):
        fila = d.semana_alerta(serie, nivel)
        with columna:
            if fila is None or fila["color"] == "sin_linea":
                e.cifra(nombre, "Sin línea", detalle="Faltan temporadas de referencia para esa semana.", marca="sin_dato")
                continue
            inicio = fila["semana_inicio"]
            e.cifra(nombre, e.ESTADOS[fila["color"]], f'{e.numero(fila["valor"])} atenciones',
                    f'Semana del {inicio:%d-%m} al {inicio + pd.Timedelta(days=6):%d-%m-%Y}. '
                    f'Curva promedio {e.numero(fila["curva_promedio"])} · umbral de alerta {e.numero(fila["umbral_alerta"])}.',
                    fila["color"], compacta=True)


def tabla_evaluacion():
    ev = d.csv("oms_evaluacion.csv")
    ev = ev.loc[ev["nivel_calculo"].eq("red") & ev["anio"].astype(str).eq("todos")]
    e.tabla(pd.DataFrame({
        "Serie": ev["serie"].map(d.SERIES_ALERTA), "Tramo": ev["tramo"],
        "Semanas con línea": ev["semanas_con_linea"].map(e.numero),
        "Rojo": ev["semanas_rojo"].map(e.numero), "Amarillo": ev["semanas_amarillo"].map(e.numero),
        "Verde": ev["semanas_verde"].map(e.numero),
        "Rojo en semanas normales": ev["pct_rojo_semanas_normales"].map(e.porcentaje),
    }))
    st.caption("Por construcción, el umbral de alerta deja sobre él cerca de 1 de cada 20 semanas normales (5 %).")


def tabla_eventos():
    ev = d.csv("oms_eventos.csv", "inicio", "fin", "primera_semana")
    e.tabla(pd.DataFrame({
        "Serie": ev["serie"].map(d.SERIES_ALERTA), "Evento": ev["evento"],
        "Inicio": ev["inicio"].dt.strftime("%d-%m-%Y"), "Fin": ev["fin"].dt.strftime("%d-%m-%Y"),
        "Rojo o amarillo": ev["detecta_rojo_o_amarillo"].map({True: "Sí", False: "No"}),
        "Primera semana con color": ev["primera_semana"].dt.strftime("%d-%m-%Y"),
        "Color": ev["color_primera"].map(e.ESTADOS),
    }))


e.seccion("Alerta de red", "Atenciones de cada semana frente a lo esperado para esa época del año.", primera=True)
info = d.csv("establecimientos.csv")
opciones = {"red": "Red Gran Concepción"} | dict(zip(info[d.ID], info["nombre"]))
nivel = st.selectbox("Nivel", list(opciones), format_func=opciones.get, key="alerta_nivel")
st.markdown(f'<div class="leyenda">{"".join(e.chip(c, t) for c, t in (("rojo", "Rojo · sobre el umbral de alerta"), ("amarillo", "Amarillo · sobre la curva promedio y la temporada"), ("verde", "Verde · el resto")))}</div>', unsafe_allow_html=True)
tarjetas_semana(nivel)

e.seccion("Gráfico de control", "Semanas de lunes a domingo. El fondo muestra el nivel de cada semana. Usa el zoom para acercar una fecha.")
pestanas = st.tabs(list(d.SERIES_ALERTA.values()))
for pestana, serie in zip(pestanas, d.SERIES_ALERTA):
    with pestana:
        lineas = d.parquet("oms_lineas.parquet", ("serie", "==", serie), ("nivel_calculo", "==", nivel))
        e.grafico(grafico_control(lineas), f"Gráfico de control semanal de {d.SERIES_ALERTA[serie]} con las tres líneas OMS.")

if nivel == "red":
    e.seccion("Calibración y confirmación", "Semanas por nivel en la red. Calibración 2019–2024; confirmación 2025 a julio de 2026.")
    tabla_evaluacion()
    with st.expander("Eventos conocidos y cuándo se marcaron"):
        tabla_eventos()

e.seccion("Cómo se calcula", d.METODO_ALERTA + ".")
st.markdown(
    "- **Curva epidémica promedio:** promedio de las temporadas anteriores sin pandemia, alineadas por la semana de su peak.\n"
    "- **Umbral de alerta:** curva promedio + 1,645 desviaciones estándar entre temporadas.\n"
    "- **Umbral estacional:** mediana anual de la amplitud; marca el inicio de la temporada (2 semanas seguidas sobre él).\n"
    "- **Nivel:** rojo si la semana supera el umbral de alerta; amarillo si supera la curva promedio y el umbral estacional; verde en otro caso."
)
st.caption("Fuentes: OMS, Global Epidemiological Surveillance Standards for Influenza (2013), cap. 10 y anexo 8; "
           "MINSAL, Informe epidemiológico de vigilancia centinela ETI e IRAG.")
st.caption("Interpretación (grupo): pendiente")
e.nota_fuente()
