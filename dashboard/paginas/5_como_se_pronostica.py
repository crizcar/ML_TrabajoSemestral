import altair as alt
import pandas as pd
import streamlit as st

import datos as d
import estilo as e


FASES = {"practica": "Práctica", "validacion": "Validación", "final": "Vigente", "verificacion": "Verificación"}
UN_DIA = pd.Timedelta(days=1)


def diagrama():
    st.markdown(
        '<ol class="flujo" aria-label="Pasos del pronóstico GRU">'
        '<li><strong>Lectora</strong>Lee los últimos 112 días, con atenciones, calendario y señales de la red.</li>'
        '<li><strong>Libreta</strong>Guarda lo que la GRU aprendió del historial y del centro en dos capas de 128 unidades.</li>'
        '<li><strong>Escritora</strong>Revisa cada fecha futura con sus feriados, día de la semana y referencia del año anterior.</li>'
        '<li><strong>14 días</strong>Entrega un número de pacientes esperados por fecha. Se promedian cinco entrenamientos.</li>'
        '</ol>', unsafe_allow_html=True,
    )


def tramos(cortes):
    p = e.paleta_actual()
    inicial = cortes.loc[cortes["fase"].eq("practica")]
    a, b = cortes.loc["A"], cortes.loc["B"]
    periodos = pd.DataFrame([
        ("Práctica · P2019–P2024", inicial["primer_origen"].min() + UN_DIA, inicial["ultimo_origen"].max() + UN_DIA),
        ("Validación · A", a["primer_origen"] + UN_DIA, a["ultimo_origen"] + UN_DIA),
        ("Pronóstico vigente · B", b["primer_origen"] + UN_DIA, b["primer_origen"] + pd.Timedelta(days=14)),
        ("Test reservado", b["primer_origen"] + UN_DIA, pd.Timestamp("2026-09-27")),
    ], columns=["tramo", "desde", "hasta"])
    periodos["inicio"] = periodos["desde"].dt.strftime("%Y-%m-%d")
    periodos["limite"] = (periodos["hasta"] + UN_DIA).dt.strftime("%Y-%m-%d")
    periodos["inicio_fecha"] = periodos["desde"].dt.strftime("%d-%m-%Y")
    periodos["fin_fecha"] = periodos["hasta"].dt.strftime("%d-%m-%Y")
    x = alt.X("inicio:T", title=None, scale=alt.Scale(type="utc", nice=False),
              axis=alt.Axis(format="%Y", tickCount=8, grid=True))
    y = alt.Y("tramo:N", title=None, sort=periodos["tramo"].tolist(), axis=alt.Axis(labelLimit=180, ticks=False))
    colores = alt.Color("tramo:N", scale=alt.Scale(domain=periodos["tramo"].tolist(),
                                                   range=[p.historico, p.primario, p.normal, p.sobre]), legend=None)
    base = alt.Chart(periodos).encode(x=x, y=y, color=colores,
                                    tooltip=[alt.Tooltip("tramo:N", title="Tramo"),
                                             alt.Tooltip("inicio_fecha:N", title="Desde"),
                                             alt.Tooltip("fin_fecha:N", title="Hasta")])
    barras = base.mark_bar(size=23, cornerRadius=3).encode(x2="limite:T")
    inicio = base.mark_point(shape="diamond", size=43, filled=True, opacity=1)
    e.grafico((barras + inicio).properties(height=170), "Períodos de práctica, validación A, pronóstico vigente B y test reservado.")


def tabla_modelos(cortes):
    vista = cortes.reset_index()
    e.tabla(pd.DataFrame({
        "Modelo": vista["etiqueta"], "Uso": vista["fase"].map(FASES),
        "Entrena hasta": vista["entrena_hasta"].dt.strftime("%d-%m-%Y"),
        "Primer corte": vista["primer_origen"].dt.strftime("%d-%m-%Y"),
        "Último corte": vista["ultimo_origen"].dt.strftime("%d-%m-%Y"),
        "Épocas": vista["epocas"].str.capitalize(),
    }))


def tabla_errores_resumen(datos):
    """Una fila por grupo y una pareja WAPE / sesgo por método (los mismos números de la tabla larga)."""
    limpio = datos.assign(metodo=datos["metodo"].str.replace(" (anexo)", "", regex=False)
                          .str.replace(" (t−364)", "", regex=False),
                          grupo=datos["grupo"].str.replace("Días peak", "Días de mayor demanda", regex=False))
    metodos = limpio["metodo"].drop_duplicates().tolist()
    filas = []
    for grupo, parte in limpio.groupby("grupo", sort=False):
        fila = {"Grupo": grupo, "Observaciones": e.numero(parte["n"].iloc[0])}
        if "media_real_por_fila" in parte:
            fila["Promedio registrado"] = e.numero(parte["media_real_por_fila"].iloc[0], 2)
        for metodo in metodos:
            registro = parte.loc[parte["metodo"].eq(metodo)]
            fila[f"{metodo} · WAPE"] = e.porcentaje(registro["WAPE_%"].iloc[0], 2) if len(registro) else "—"
            fila[f"{metodo} · sesgo"] = e.porcentaje(registro["sesgo_%"].iloc[0], 2, True) if len(registro) else "—"
        filas.append(fila)
    e.tabla(pd.DataFrame(filas))


def tabla_errores(datos):
    metodo = (datos["metodo"].str.replace(" (anexo)", "", regex=False)
              .str.replace(" (t−364)", "", regex=False))
    tabla = pd.DataFrame({"Grupo": datos["grupo"].str.replace("Días peak", "Días de mayor demanda", regex=False),
                          "Método": metodo, "Observaciones": datos["n"].map(e.numero),
                          "WAPE": datos["WAPE_%"].map(lambda n: e.porcentaje(n, 2)),
                          "Sesgo": datos["sesgo_%"].map(lambda n: e.porcentaje(n, 2, True))})
    if "media_real_por_fila" in datos:
        tabla.insert(3, "Promedio registrado", datos["media_real_por_fila"].map(lambda n: e.numero(n, 2)))
    e.tabla(tabla)


e.seccion("Cómo se pronostica", "La GRU final toma el historial de cada centro y entrega un pronóstico para los próximos 14 días.", primera=True)
diagrama()
st.caption("La GRU lee de nuevo los 112 días de historial en cada corte. Los ajustes del modelo se mantienen durante su tramo.")

cortes = d.csv("cortes.csv", "entrena_hasta", "primer_origen", "ultimo_origen").set_index("etiqueta")
e.seccion("Fechas de los modelos", "Períodos pronosticados por los modelos de práctica, A y B, junto al período del test reservado.")
tramos(cortes)
with st.expander("Tabla de modelos y fechas"):
    tabla_modelos(cortes)
st.caption("El corte es el último día conocido por el modelo al emitir su pronóstico. El entrenamiento comienza el 01-02-2018.")

e.seccion("Errores del pronóstico total", "Compara la GRU final con dos referencias: el día de la semana más reciente y el mismo día hace 364 días.")
st.caption("El WAPE mide el error absoluto como porcentaje del total registrado. El sesgo conserva el signo del error. Los días de mayor demanda superan el percentil 90 de referencia del centro.")
errores = d.csv("errores_capa1.csv")
opciones = errores["tramo"].drop_duplicates().tolist()
tramo = st.selectbox("Tramo de evaluación", opciones, index=next(i for i, t in enumerate(opciones) if t.startswith("Validación")))
vista = errores.loc[errores["tramo"].eq(tramo)]
grupo = st.selectbox("Grupo de evaluación", ["Todos los grupos", *vista["grupo"].unique()])
if grupo != "Todos los grupos":
    vista = vista.loc[vista["grupo"].eq(grupo)]
tabla_errores_resumen(vista.loc[~vista["metodo"].str.contains("(anexo)", regex=False)])

with st.expander("Anexo: ensamble GRU + XGBoost"):
    st.markdown("El ensamble GRU + XGBoost es un anexo. Pondera 0,75 para la GRU y 0,25 para XGBoost.")
    tabla_errores(vista)

if d.existe("errores_resp.csv"):
    with st.expander("Errores del pronóstico respiratorio"):
        st.caption("La GRU de cada serie respiratoria usa los ajustes elegidos para el total.")
        errores_resp = d.csv("errores_resp.csv")
        opciones_resp = [s for s in d.RESPIRATORIO if s in set(errores_resp["serie"])]
        if opciones_resp:
            serie = st.selectbox("Serie respiratoria", opciones_resp, format_func=d.RESPIRATORIO.get)
            tabla_errores(errores_resp.loc[errores_resp["serie"].eq(serie)])

e.seccion("Límites del pronóstico", "Horizonte, actualización y alcance de la evaluación del modelo.")
st.markdown(
    "- La GRU entrega los próximos 14 días para cada centro. El tablero muestra atenciones registradas hasta el 05-07-2026.\n"
    "- El modelo A se evalúa sin reentrenar durante los 18 meses de validación. El notebook midió un WAPE de 10,71 % al reentrenar cada tres meses.\n"
    "- El modelo B entrena hasta el 05-07-2026. Su test queda reservado del 06-07-2026 al 27-09-2026.\n"
    "- La banda P10–P90 usa errores de días normales de cortes anteriores, por horizonte y tipo de centro.\n"
    "- La definición de alerta está en revisión."
)
st.caption("Interpretación (grupo): pendiente")
e.nota_fuente()
