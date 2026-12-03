from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import datos as d
import estilo as e


def ficha(centro):
    distancia = f'{e.numero(centro["distancia_km"], 2)} km en línea recta'
    campos = {"Tipo": centro["tipo"], "Comuna": centro["comuna"],
              "Hospital de referencia": centro["hospital_referencia"], "Distancia": distancia}
    contenido = "".join(f"<div><small>{escape(titulo)}</small><b>{escape(valor)}</b></div>" for titulo, valor in campos.items())
    st.markdown(f'<div class="ficha">{contenido}</div>', unsafe_allow_html=True)


def curva_pronostico(datos, altura=340, comparacion=False, compacto=False):
    paleta = e.paleta_actual()
    datos = datos.sort_values("h").copy()
    datos["dia"] = datos["fecha"].dt.strftime("%d-%m-%Y")
    # Los límites de la vista respetan el mínimo físico de cero atenciones.
    for campo in ("pred", "p10", "p90"):
        datos[campo] = datos[campo].clip(lower=0)
    x = alt.X("h:Q", scale=alt.Scale(domain=[1, 14.9 if not compacto else 16], nice=False), title="Días desde el corte",
              axis=alt.Axis(values=[1, 4, 7, 10, 14] if compacto else list(range(1, 15)),
                            format="d", labelExpr="'+' + datum.label", grid=False))
    y = alt.Y("pred:Q", title="Pacientes", scale=alt.Scale(zero=True))
    base = alt.Chart(datos).encode(x=x)
    detalle = [alt.Tooltip("dia:N", title="Fecha"), alt.Tooltip("pred:Q", title="Pacientes esperados", format=".1f")]
    partes = []
    if datos["p10"].notna().any():
        partes.append(base.mark_area(color=paleta.primario, opacity=0.26).encode(
            y=alt.Y("p10:Q", title="Pacientes"), y2="p90:Q",
            tooltip=detalle + [alt.Tooltip("p10:Q", title="P10", format=".1f"),
                               alt.Tooltip("p90:Q", title="P90", format=".1f")],
        ))
    if comparacion:
        partes.append(base.mark_line(strokeDash=[5, 4], strokeWidth=2, color=paleta.historico).encode(
            y=alt.Y("base_364:Q", title="Pacientes"),
            tooltip=[alt.Tooltip("dia:N", title="Fecha"), alt.Tooltip("base_364:Q", title="Hace 364 días", format=".0f")],
        ))
    partes.append(base.mark_line(strokeWidth=3, color=paleta.primario, point=alt.OverlayMarkDef(size=34, filled=True, color=paleta.primario)).encode(
        y=y, tooltip=detalle,
    ))
    partes.append(base.transform_filter(alt.datum.h == int(datos.loc[datos["pred"].notna(), "h"].max())).mark_point(
        filled=True, size=95, opacity=1, fill=paleta.primario, stroke=paleta.texto, strokeWidth=1.25,
    ).encode(y=y, tooltip=detalle))
    ultimo = base.transform_filter(alt.datum.h == int(datos.loc[datos["pred"].notna(), "h"].max()))
    partes.append(ultimo.mark_text(align="left", dx=9, fontSize=12, fontWeight=700, color=paleta.texto).encode(
        y=y, text=alt.Text("pred:Q", format=".0f")))
    if datos["y"].notna().any():
        partes.append(base.mark_point(shape="diamond", filled=True, size=57, color=paleta.texto, opacity=1).encode(
            y=alt.Y("y:Q", title="Pacientes"),
            tooltip=[alt.Tooltip("dia:N", title="Fecha"), alt.Tooltip("y:Q", title="Pacientes registrados", format=".0f")],
        ))
    return alt.layer(*partes).properties(height=altura)


def leyenda_pronostico(datos, comparacion=False, banda_red=False):
    p = e.paleta_actual()
    elementos = [f'<span class="leyenda-item"><b aria-hidden="true" style="color:{p.primario}">━</b> Pronóstico</span>']
    if datos["p10"].notna().any():
        banda = "Suma de las bandas P10–P90 por centro" if banda_red else "Banda P10–P90"
        elementos.append(f'<span class="leyenda-item"><i aria-hidden="true" class="leyenda-marca" '
                         f'style="background:{e.mezclar(p.primario, p.fondo, .2)}"></i> {banda}</span>')
    if datos["y"].notna().any():
        elementos.append('<span class="leyenda-item"><b aria-hidden="true">◆</b> Registrados</span>')
    if comparacion:
        elementos.append(f'<span class="leyenda-item"><b aria-hidden="true" style="color:{p.historico}">╌</b> '
                         'Mismo día de la semana hace 364 días</span>')
    st.markdown(f'<div class="leyenda">{"".join(elementos)}</div>', unsafe_allow_html=True)


def tabla_diaria(datos):
    lo, hi = datos["p10"].clip(lower=0), datos["p90"].clip(lower=0)
    vista = pd.DataFrame({
        "Fecha": datos["fecha"].dt.strftime("%d-%m-%Y"), "Día": datos["fecha"].dt.dayofweek.map(dict(enumerate(e.DIAS))),
        "Feriado": datos["feriado"].replace("", "—"), "Pacientes esperados": datos["pred"].map(e.numero),
        "Banda P10–P90": [f"{e.numero(a)}–{e.numero(b)}" if pd.notna(a) and pd.notna(b) else "—" for a, b in zip(lo, hi)],
    })
    if not d.es_vigente():
        vista["Registrados"] = datos["y"].map(e.numero)
    e.tabla(vista)


def pequenos_multiplos(total, respiratorio, red=False):
    grupos = {nombre: respiratorio.loc[respiratorio["serie"].eq(serie)] for serie, nombre in d.RESPIRATORIO.items()}
    grupos["Total de urgencias"] = total
    e.resumen_respiratorio("Atenciones respiratorias esperadas · 14 días",
                           respiratorio.groupby("serie")["pred"].sum(min_count=1), d.RESPIRATORIO)
    leyenda_pronostico(pd.concat(list(grupos.values()), ignore_index=True), banda_red=red)
    columnas = [*st.columns(2, gap="medium"), *st.columns(2, gap="medium")]
    for columna, (titulo, datos) in zip(columnas, grupos.items()):
        with columna:
            st.subheader(titulo)
            if datos.empty:
                e.aviso(d.PENDIENTE_RESP)
                continue
            e.grafico(curva_pronostico(datos, altura=162, compacto=True), f"{titulo}. Pacientes por día de pronóstico.")


def respiratorio(total, ident, n_centros):
    e.seccion("Qué pacientes vienen", "Atenciones totales y respiratorias de 0–4 años y de 65 años o más, día por día.")
    st.caption("Las series respiratorias usan la misma GRU con los ajustes elegidos para el total.")
    resp = d.pronostico(respiratorio=True)
    if resp.empty:
        e.aviso(d.PENDIENTE_RESP, "En esta sección estarán el pronóstico del centro y la suma del Gran Concepción.")
        return

    if resp["serie"].eq("resp_riesgo").any():
        st.caption("Pacientes de riesgo reúne ambos grupos de edad en un pronóstico entrenado directamente para esa serie.")
    if resp["p10"].isna().all():
        st.caption("La banda respiratoria de validación requiere cortes respiratorios anteriores al modelo A.")
    campos = ["pred", "y", "p10", "p90"]
    red_total = d.pronostico().groupby(["h", "fecha"], as_index=False)[campos].sum(min_count=n_centros)
    red_resp = resp.groupby(["serie", "h", "fecha"], as_index=False)[campos].sum(min_count=n_centros)
    centro, red = st.tabs(["Este centro", "Gran Concepción · suma de centros"])
    with centro:
        pequenos_multiplos(total, resp.loc[resp[d.ID].eq(ident)])
    with red:
        pequenos_multiplos(red_total, red_resp, red=True)

    if d.existe("errores_resp.csv"):
        errores = d.csv("errores_resp.csv")
        filas = errores["metodo"].eq("GRU final") & errores["grupo"].isin(["Todos los centros", "Gran Concepción sumado"])
        comparacion = errores.loc[filas, ["serie", "grupo", "WAPE_%"]].copy()
        comparacion["serie"] = comparacion["serie"].map(d.RESPIRATORIO)
        wape = (comparacion.pivot(index="serie", columns="grupo", values="WAPE_%")
                .reindex([g for g in d.RESPIRATORIO.values() if g in set(comparacion["serie"])]).reset_index())
        for col in [c for c in wape if c != "serie"]:
            wape[col] = wape[col].map(lambda n: e.porcentaje(n, 2))
        with st.expander("Error respiratorio en validación · WAPE"):
            st.caption("Error porcentual absoluto ponderado. Cada fila compara el error por centro con el de la suma de la red.")
            e.tabla(wape.rename(columns={"serie": "Serie"}))


def historia_respiratoria(ident):
    e.seccion("Cuota respiratoria histórica", "Porcentaje mensual de atenciones respiratorias dentro del total del centro. El sombreado cubre junio, julio y agosto.")
    paleta = e.paleta_actual()
    cuota = d.parquet("cuota_respiratoria.parquet", (d.ID, "==", ident)).sort_values("mes")
    if cuota.empty:
        e.aviso("Cuota respiratoria sin datos en este centro")
        return
    cuota["mes_iso"] = cuota["mes"].dt.strftime("%Y-%m-%d")
    cuota["periodo"] = cuota["mes"].map(lambda mes: f"{e.MESES[mes.month - 1]} {mes.year}")
    temporadas = pd.DataFrame([{"desde": f"{anio}-06-01", "hasta": f"{anio}-09-01"}
                               for anio in cuota["mes"].dt.year.unique()])
    x = alt.X("mes_iso:T", title="Mes", scale=alt.Scale(type="utc", nice=False),
              axis=alt.Axis(format="%Y", tickCount=9, grid=False))
    sombra = alt.Chart(temporadas).mark_rect(color=paleta.primario, opacity=.14).encode(
        x=alt.X("desde:T", scale=alt.Scale(type="utc", nice=False)), x2="hasta:T",
    )
    puntos = alt.Chart(cuota).mark_line(color=paleta.primario, strokeWidth=2.4, point=alt.OverlayMarkDef(size=22, filled=True, color=paleta.primario)).encode(
        x=x, y=alt.Y("cuota:Q", title="Cuota respiratoria", axis=alt.Axis(format=".0%")),
        tooltip=[alt.Tooltip("periodo:N", title="Mes"), alt.Tooltip("cuota:Q", title="Cuota respiratoria", format=".1%"),
                 alt.Tooltip("atenciones_respiratorias:Q", title="Atenciones respiratorias", format=".0f"),
                 alt.Tooltip("atenciones_total:Q", title="Atenciones totales", format=".0f")],
    )
    e.grafico((sombra + puntos).properties(height=220), "Cuota respiratoria mensual con los meses de invierno sombreados.")
    st.caption(f"Último registro que entra en esta serie · {cuota['ultima_fecha_real'].max():%d-%m-%Y}.")


e.seccion("Un centro", "Pronóstico diario, datos del establecimiento y atenciones respiratorias.", primera=True)
centros = d.csv("establecimientos.csv").set_index(d.ID)
opciones = centros.index.tolist()
anterior = st.session_state.get("centro")
ident = st.columns([2, 3])[0].selectbox("Centro", opciones, index=opciones.index(anterior) if anterior in opciones else 0,
                     format_func=lambda codigo: centros.at[codigo, "nombre"], key="selector_centro")
st.session_state["centro"] = ident
ficha(centros.loc[ident])

datos = d.pronostico(ident).sort_values("h")
if datos.empty:
    e.aviso("Pronóstico sin datos para este corte")
    st.stop()
e.seccion("Próximos 14 días", "Pacientes esperados por día con su banda P10–P90 y la referencia del año anterior.")
leyenda_pronostico(datos, comparacion=True)
e.grafico(curva_pronostico(datos, comparacion=True), "Pronóstico total de 14 días, banda P10–P90 y referencia del año anterior.")
if not d.es_vigente() and datos["y"].isna().any():
    st.caption("Los valores registrados de la validación llegan hasta el 05-07-2026.")

with st.expander("Detalle día por día · 14 días"):
    tabla_diaria(datos)
respiratorio(datos, ident, len(centros))
historia_respiratoria(ident)
e.nota_fuente()
