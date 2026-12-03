from html import escape

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

import datos as d
import estilo as e


RUTA_CENTRO = "paginas/2_un_centro.py"
MAPA_CARTO = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"


def etiqueta_estado(marca):
    if d.es_vigente():
        return {"bajo": "Bajo frente al nivel", "normal": "Dentro del nivel"}.get(marca, e.ESTADOS[marca])
    return e.ESTADOS[marca]


def resumen_centros(semana, info):
    resumen = semana.groupby(d.ID, as_index=False).agg(pacientes=("pred", "sum"), reciente=("nivel", "sum"))
    resumen = info.merge(resumen, on=d.ID, how="left", validate="one_to_one")
    resumen["razon"] = resumen["pacientes"] / resumen["reciente"].where(resumen["reciente"].gt(0))
    if d.es_vigente():
        razon = resumen["razon"]
        resumen["marca"] = np.select([razon.gt(1.10), razon.lt(0.90), razon.notna()],
                                     ["alto", "bajo", "normal"], default="sin_dato")
    else:
        marcas = d.parquet("marcas_diarias.parquet", ("fecha", "==", d.corte()))
        resumen = resumen.merge(marcas[[d.ID, "marca", "y"]], on=d.ID, how="left", validate="one_to_one")
        resumen["marca"] = resumen["marca"].fillna("sin_dato")
    return resumen.sort_values(["razon", "nombre"], ascending=[False, True])


def tarjetas(centros):
    esperados = centros["pacientes"].sum(min_count=1)
    nivel = centros["reciente"].sum(min_count=1)
    cambio = (esperados / nivel - 1) * 100 if nivel > 0 else np.nan
    marca_total = "sin_dato" if pd.isna(cambio) else "alto" if cambio > 10 else "bajo" if cambio < -10 else "normal"
    estado = {"alto": "Sobre el nivel reciente", "bajo": "Bajo el nivel reciente", "normal": "Dentro del nivel reciente"}
    marca = "alto" if d.es_vigente() else "sobre"
    n_centros = centros["marca"].eq(marca).sum()
    uno, dos, tres, cuatro = st.columns(4, gap="medium")
    with cuatro:
        tarjeta_respiratoria()
    with uno:
        e.cifra("Próximos 7 días en la red", e.numero(esperados), "pacientes esperados",
                f"{e.porcentaje(cambio, signo=True)} frente al nivel de 28 días ({e.numero(nivel)} pacientes).",
                marca_total, estado.get(marca_total))
    with dos:
        titulo = "Centros altos frente a su nivel" if d.es_vigente() else "Centros sobre lo esperado en el corte"
        detalle = ("Pronóstico de 7 días frente al nivel reciente." if d.es_vigente()
                   else "Atenciones del corte frente al pronóstico del día anterior.")
        if n_centros > 0:
            e.cifra(titulo, n_centros, f"de {len(centros)} centros", detalle, marca, etiqueta_estado(marca))
        else:
            e.cifra(titulo, n_centros, f"de {len(centros)} centros", detalle, "normal", "Ninguno")
    with tres:
        tarjeta_alerta()


def tarjeta_alerta():
    total, resp = d.semana_alerta("total"), d.semana_alerta("resp_0_4")
    if total is None:
        e.cifra("Alerta de red", "Sin dato", detalle=d.METODO_ALERTA, marca="sin_dato")
        return
    color = str(total["color"])
    inicio = total["semana_inicio"]
    semana = f'Semana del {inicio:%d-%m} al {inicio + pd.Timedelta(days=6):%d-%m-%Y}.'
    resp_txt = "sin dato" if resp is None else e.ESTADOS[str(resp["color"])].lower()
    e.cifra("Alerta de red · semana completa", e.ESTADOS[color], "total de la red",
            f"{semana} Respiratorio 0–4 años: {resp_txt}. Umbrales OMS (MINSAL).", color)


def tarjeta_respiratoria():
    resp = d.pronostico(respiratorio=True)
    if resp.empty:
        e.cifra("Respiratorio · próximos 7 días", "En preparación", "", d.PENDIENTE_RESP)
        return
    totales = resp.loc[resp["h"].le(7)].groupby("serie")["pred"].sum()
    grupos = " · ".join(f"{nombre}: {e.numero(totales.get(serie))}"
                        for serie, nombre in d.RESPIRATORIO.items() if serie != "resp_riesgo")
    e.cifra("Respiratorio esperado · próximos 7 días en la red", e.numero(totales.get("resp_riesgo")),
            "pacientes de riesgo", grupos)


def abrir_centro(ident):
    st.session_state["centro"] = ident
    st.switch_page(RUTA_CENTRO)


def encuadre(info, pitch):
    """Vista que deja los 26 centros dentro del mapa, con un margen."""
    lon, lat = info["lon"], info["lat"]
    centro_lat = (lat.min() + lat.max()) / 2
    # Un mapa de 512 px cubre 360° / 2^zoom; se toma el menor zoom entre ancho (≈600 px) y alto (560 px).
    zoom_lon = np.log2(360 * 600 / 512 / ((lon.max() - lon.min()) * 1.3))
    zoom_lat = np.log2(360 * 560 / 512 / ((lat.max() - lat.min()) / np.cos(np.radians(centro_lat)) * 1.3))
    zoom = float(np.clip(min(zoom_lon, zoom_lat), 8.5, 12))
    return pdk.ViewState(latitude=float((lat.min() + lat.max()) / 2), longitude=float((lon.min() + lon.max()) / 2),
                         zoom=zoom, pitch=pitch)


def mapa(centros, semana, info, en_3d, con_lineas):
    paleta = e.paleta_actual()
    datos = centros[[d.ID, "nombre", "comuna", "tipo", "lat", "lon", "marca", "pacientes"]].copy()
    datos["relleno"] = datos["marca"].map(paleta.mapa)
    datos["borde"] = [e.rgb(paleta.borde_tipo(tipo, marca)) + [255] for tipo, marca in zip(datos["tipo"], datos["marca"])]
    datos["grosor"] = datos["tipo"].map(e.TIPOS)
    datos["radio"] = datos["pacientes"].fillna(0).clip(lower=0) * 0.34
    datos["altura"] = datos["pacientes"].fillna(0).clip(lower=0)
    datos["total"] = datos["pacientes"].map(e.numero)
    datos["estado"] = datos["marca"].map(lambda marca: f"{e.SIMBOLOS[marca]} {etiqueta_estado(marca)}")
    for col in ("nombre", "tipo", "comuna", "estado"):
        datos[col] = datos[col].map(escape)

    tabla = semana.set_index([d.ID, "h"])
    filas = []
    for h in range(1, 8):
        previsto = f"prev_{h}"
        datos[previsto] = datos[d.ID].map(tabla["pred"].xs(h, level="h") if h in tabla.index.levels[1] else {}).map(e.numero)
        real = f"real_{h}"
        dia = d.corte() + pd.Timedelta(days=h)
        if not d.es_vigente():
            datos[real] = datos[d.ID].map(tabla["y"].xs(h, level="h") if h in tabla.index.levels[1] else {}).map(e.numero)
        celdas_real = "" if d.es_vigente() else f"<td align='right'>{{{real}}}</td>"
        filas.append(f"<tr><td>{dia:%d-%m}</td><td align='right'>{{{previsto}}}</td>{celdas_real}</tr>")

    capas = []
    if con_lineas:
        lineas = info.loc[info[d.ID].ne(info["hospital_id"])].copy()
        puntos = info.set_index(d.ID)
        lineas["origen"] = lineas[["lon", "lat"]].to_numpy().tolist()
        lineas["destino"] = puntos.loc[lineas["hospital_id"], ["lon", "lat"]].to_numpy().tolist()
        capas.append(pdk.Layer("LineLayer", id="hospitales-cercanos", data=lineas[["origen", "destino"]].to_dict("records"),
                               get_source_position="origen", get_target_position="destino",
                               get_color=e.rgb(paleta.historico) + [145], get_width=1.4))

    comun = dict(id="centros", data=datos.drop(columns="pacientes").to_dict("records"),
                 get_position="[lon, lat]", get_fill_color="relleno", get_line_color="borde",
                 get_line_width="grosor", line_width_units="'pixels'", pickable=True, auto_highlight=True)
    if en_3d:
        capas.append(pdk.Layer("ColumnLayer", **comun, radius=155, disk_resolution=14,
                               elevation_scale=1.65, get_elevation="altura", extruded=True, stroked=True))
    else:
        capas.append(pdk.Layer("ScatterplotLayer", **comun, get_radius="radio",
                               radius_min_pixels=5, radius_max_pixels=27, stroked=True))

    tooltip = {
        "html": ("<strong>{nombre}</strong><br>{tipo} · {comuna}<br>{estado}<br>"
                 "<b>{total}</b> esperados en 7 días"
                 "<table style='margin-top:6px;width:100%'><thead><tr><th>Día</th><th>Esperados</th>"
                 + ("" if d.es_vigente() else "<th>Registrados</th>") + "</tr></thead><tbody>"
                 + "".join(filas) + "</tbody></table>"),
        "style": {"backgroundColor": paleta.panel, "color": paleta.texto, "fontFamily": "Inter, sans-serif",
                  "fontSize": "12px", "fontVariantNumeric": "tabular-nums", "borderRadius": "8px", "padding": "12px"},
    }
    deck = pdk.Deck(capas, map_style=MAPA_CARTO, map_provider="carto", tooltip=tooltip,
                    initial_view_state=encuadre(info, pitch=22 if en_3d else 0))
    evento = st.pydeck_chart(deck, height=560, key=f"mapa_{d.corte():%Y%m%d}_{en_3d}_{con_lineas}",
                            on_select="rerun", selection_mode="single-object",
                            alt="Mapa de los centros de urgencia. El tamaño indica pacientes esperados en siete días.")
    seleccion = evento.selection.objects.get("centros", [])
    ident = seleccion[0].get(d.ID) if seleccion else None
    if ident != st.session_state.get("ultimo_clic_mapa"):
        st.session_state["ultimo_clic_mapa"] = ident
        if ident in set(info[d.ID]):
            abrir_centro(ident)


def leyenda(con_lineas):
    paleta = e.paleta_actual()
    marcas = ["alto" if d.es_vigente() else "sobre", "bajo", "normal", "sin_dato"]
    estados = []
    for marca in marcas:
        r, g, b, alfa = paleta.mapa(marca)
        estados.append(f'<span class="leyenda-item"><span aria-hidden="true" class="leyenda-circulo" '
                       f'style="background:rgba({r},{g},{b},{alfa / 255:.3f});border:1px solid {paleta.texto}"></span>'
                       f'{e.SIMBOLOS[marca]} {escape(etiqueta_estado(marca))}</span>')
    bordes = "".join(f'<span class="leyenda-item"><span aria-hidden="true" class="leyenda-circulo" '
                     f'style="border:{ancho}px solid {paleta.borde_tipo(tipo)}"></span>{tipo}</span>'
                     for tipo, ancho in e.TIPOS.items())
    st.markdown(f'<div class="leyenda" aria-label="Estados de los centros">{"".join(estados)}</div>'
                f'<div class="leyenda" aria-label="Tipo según el borde"><b>Borde:</b>{bordes}</div>',
                unsafe_allow_html=True)
    if con_lineas:
        st.caption("Líneas al hospital de referencia de cada centro según su Servicio de Salud (Concepción o Talcahuano). Es un supuesto por Servicio y comuna, no el protocolo oficial de derivación.")


def lista(centros):
    filas = []
    for _, centro in centros.iterrows():
        cambio = e.porcentaje((centro["razon"] - 1) * 100, signo=True)
        real = "" if d.es_vigente() else f' · {e.numero(centro["y"])} registrados en el corte'
        estado = etiqueta_estado(centro["marca"])
        filas.append(f'<li class="centro-fila">{e.marca_corta(centro["marca"], estado)}'
                     f'<span class="centro-nombre"><strong>{escape(centro["nombre"])}</strong>'
                     f'<small>{escape(centro["comuna"])} · {escape(centro["tipo"])}{real}</small></span>'
                     f'<span class="centro-dato"><b>{e.numero(centro["pacientes"])}</b><small>{cambio}</small></span></li>')
    st.markdown(f'<ol class="centros-lista" tabindex="0" aria-label="Centros por cambio frente al nivel reciente">'
                f'{"".join(filas)}</ol>', unsafe_allow_html=True)


e.seccion("La red hoy", "Pacientes esperados y estado de los centros de urgencia del Gran Concepción en el corte seleccionado.",
          primera=True)
establecimientos = d.csv("establecimientos.csv")
pronostico = d.pronostico()
semana = pronostico.loc[pronostico["h"].le(7)]
centros = resumen_centros(semana, establecimientos)
tarjetas(centros)

detalle = ("El color indica lo esperado frente a su nivel reciente. " if d.es_vigente()
           else "El color compara lo registrado en el corte con lo que se esperaba para ese día. ")
e.seccion("Mapa de centros", detalle + "El tamaño muestra los pacientes esperados en los próximos 7 días.")
izq, der = st.columns([3, 2], gap="large")
with izq:
    controles = st.columns(2)
    en_3d = controles[0].toggle("Columnas 3D", key="mapa_3d")
    con_lineas = controles[1].toggle("Hospital de referencia", key="mapa_hospitales")
    mapa(centros, semana, establecimientos, en_3d, con_lineas)
    leyenda(con_lineas)
with der:
    st.markdown("### Centros por nivel esperado")
    st.caption("Pacientes en 7 días y variación frente al nivel reciente de cada centro.")
    nombres = centros.set_index(d.ID)["nombre"].to_dict()
    opciones = list(nombres)
    elegir, abrir = st.columns([3, 1], vertical_alignment="bottom")
    elegido = elegir.selectbox("Centro para abrir su ficha", opciones, format_func=nombres.get,
                               index=opciones.index(st.session_state["centro"]) if st.session_state.get("centro") in opciones else 0)
    if abrir.button("Abrir ficha", use_container_width=True):
        abrir_centro(elegido)
    lista(centros)
e.nota_fuente()
