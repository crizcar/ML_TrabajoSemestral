from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

import datos as d
import estilo as e


GRUPOS = {"Gran Concepción (total)": "Gran Concepción", "Respiratorio 0–4 años (Gran Concepción)": "Respiratorio 0–4 años",
          "Hospital (total)": "Hospital", "SAR (total)": "SAR", "SAPU (total)": "SAPU"}
MARCAS = ["tranquila", "de riesgo"]


def calor(datos):
    p = e.paleta_actual()
    datos = datos.assign(grupo_corto=datos["grupo"].replace(GRUPOS))
    x = alt.X("semana_iso:O", title="Semana ISO", sort="ascending",
              axis=alt.Axis(values=[1, *range(4, 53, 4)], labelAngle=0, grid=False))
    y = alt.Y("grupo_corto:N", title=None, sort=list(GRUPOS.values()), axis=alt.Axis(labelLimit=156, ticks=False))
    detalle = [alt.Tooltip("grupo:N", title="Grupo"), alt.Tooltip("semana_iso:O", title="Semana ISO"),
               alt.Tooltip("lunes_ref:N", title="Lunes aproximado"),
               alt.Tooltip("indice_mediano:Q", title="Índice mediano", format=".3f"), alt.Tooltip("marca:N", title="Marca")]
    extremos = [min(datos["indice_mediano"].min(), .9), 1, max(datos["indice_mediano"].max(), 1.1)]
    colores = [e.mezclar(p.bajo, p.fondo, .82), p.panel, e.mezclar(p.sobre, p.fondo, .76)]
    base = alt.Chart(datos).encode(x=x, y=y, tooltip=detalle)
    celdas = base.mark_rect(stroke=p.fondo, strokeWidth=1, cornerRadius=1).encode(
        color=alt.Color("indice_mediano:Q", title="Índice mediano", scale=alt.Scale(domain=extremos, range=colores),
                        legend=alt.Legend(orient="bottom", format=".2f"))
    )
    marcas = base.transform_filter(alt.FieldOneOfPredicate(field="marca", oneOf=MARCAS)).mark_point(
        fill=p.texto, stroke=p.panel, strokeWidth=1, opacity=1, size=30, filled=True,
    ).encode(shape=alt.Shape("marca:N", scale=alt.Scale(domain=MARCAS, range=["triangle-down", "triangle-up"]), legend=None))
    return (celdas + marcas).properties(height=250)


def ventanas_anuales(ventanas):
    p = e.paleta_actual()
    ventanas = ventanas.assign(grupo_corto=ventanas["grupo"].replace(GRUPOS), limite=ventanas["semana_hasta"] + 1)
    x = alt.X("semana_desde:Q", title="Semana ISO", scale=alt.Scale(domain=[1, 53], nice=False),
              axis=alt.Axis(values=[1, *range(4, 53, 4)], format="d", grid=True))
    y = alt.Y("grupo_corto:N", title=None, sort=list(GRUPOS.values()), axis=alt.Axis(labelLimit=156, ticks=False))
    detalles = [alt.Tooltip("grupo:N", title="Grupo"), alt.Tooltip("marca:N", title="Marca"),
                alt.Tooltip("semana_desde:Q", title="Semana desde", format="d"),
                alt.Tooltip("semana_hasta:Q", title="Semana hasta", format="d"),
                alt.Tooltip("desde_aprox:N", title="Inicio aprox."), alt.Tooltip("hasta_aprox:N", title="Fin aprox.")]
    bloques = alt.Chart(ventanas).mark_bar(size=24, cornerRadius=3).encode(
        x=x, x2="limite:Q", y=y,
        color=alt.Color("marca:N", scale=alt.Scale(domain=MARCAS, range=[e.mezclar(p.bajo, p.panel, .35),
                                                                      e.mezclar(p.sobre, p.panel, .33)]), legend=None),
        stroke=alt.Stroke("marca:N", scale=alt.Scale(domain=MARCAS, range=[p.bajo, p.sobre]), legend=None),
        tooltip=detalles,
    )
    fechas = alt.Chart(ventanas).transform_filter(alt.datum.semanas >= 4).mark_text(
        align="left", dx=4, fontSize=10, fontWeight=600, color=p.texto,
    ).encode(x=x, y=y, text="desde_aprox:N", tooltip=detalles)
    return (bloques + fechas).properties(height=188)


def tabla_ventanas(ventanas):
    grupo = st.selectbox("Grupo para consultar sus fechas", ventanas["grupo"].drop_duplicates(), format_func=lambda g: GRUPOS.get(g, g))
    vista = ventanas.loc[ventanas["grupo"].eq(grupo)]
    e.tabla(pd.DataFrame({"Marca": vista["marca"].map(lambda m: f"{e.SIMBOLOS[m]} {e.ESTADOS[m]}"),
                          "Semanas ISO": [str(a) if a == b else f"{a}–{b}" for a, b in zip(vista["semana_desde"], vista["semana_hasta"])],
                          "Período aproximado": vista["desde_aprox"] + " al " + vista["hasta_aprox"],
                          "Índice mediano promedio": vista["indice_mediano_prom"].map(lambda n: e.numero(n, 3))}))


e.seccion("Calendario del año", "Semanas que sirven de referencia para planificar vacaciones y capacitaciones.", primera=True)
semanas = d.csv("calendario_semanas.csv")
ventanas = d.csv("ventanas_calendario.csv")
ventanas["hasta_aprox"] = ventanas["semana_hasta"].map(lambda s: date.fromisocalendar(2027, int(s), 7).strftime("%d-%m"))

e.seccion("52 semanas por grupo", "El índice compara las atenciones de la semana con el promedio semanal del mismo año. Se muestra la mediana de 2017, 2018, 2019 y 2023.")
st.markdown(f'<div class="leyenda">{e.chip("tranquila")}{e.chip("de riesgo")}</div>', unsafe_allow_html=True)
e.grafico(calor(semanas), "Mapa de calor con 52 semanas ISO y cinco grupos. Los triángulos señalan semanas tranquilas o de riesgo.")

e.seccion("Ventanas del año", "Cada bloque reúne semanas seguidas con la misma marca. Las fechas aproximadas usan el calendario de 2027 como referencia.")
e.grafico(ventanas_anuales(ventanas), "Bloques de semanas tranquilas y de riesgo con su fecha de inicio aproximada.")
tabla_ventanas(ventanas)

e.seccion("Confirmación 2024–2025", "Semanas comparadas, correlación del índice y coincidencias de las marcas con los años de confirmación.")
confirmacion = d.csv("confirmacion_calendario.csv")
with st.expander("Tabla de confirmación 2024–2025"):
  e.tabla(pd.DataFrame({
    "Grupo": confirmacion["grupo"].replace(GRUPOS), "Año": confirmacion["anio"], "Semanas": confirmacion["semanas"],
    "Correlación": confirmacion["correlacion_indice"].map(lambda n: e.numero(n, 3)),
    "Tranquilas bajo 1": confirmacion["tranquilas_bajo_1"].astype(str) + " de " + confirmacion["tranquilas"].astype(str),
    "De riesgo sobre 1": confirmacion["de_riesgo_sobre_1"].astype(str) + " de " + confirmacion["de_riesgo"].astype(str),
}))
st.caption("Interpretación (grupo): pendiente")
e.nota_fuente()
