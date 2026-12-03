from datetime import date
from pathlib import Path
import json

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1]
DATOS = APP / "datos"
INICIO_TEST = pd.Timestamp("2026-07-06")
PAGINAS = (
    ("1_red_hoy.py", "La red hoy", "deck_gl_json_chart"),
    ("2_un_centro.py", "Un centro", "vega_lite_chart"),
    ("3_alerta.py", "Alerta de red", "vega_lite_chart"),
    ("4_calendario.py", "Calendario del año", "vega_lite_chart"),
    ("5_como_se_pronostica.py", "Cómo se pronostica", "vega_lite_chart"),
)


def iniciar():
    app = AppTest.from_file(str(APP / "app.py"), default_timeout=30).run()
    assert not app.exception
    return app


def markdown(app):
    return "\n".join(elemento.value for elemento in app.markdown)


def mapa(app):
    return json.loads(app.get("deck_gl_json_chart")[0].proto.json)


def test_cinco_paginas_con_la_paleta_lila():
    app = iniciar()
    assert app.session_state["paleta"] == "Lila"
    for archivo, titulo, grafico in PAGINAS:
        app.switch_page(f"paginas/{archivo}").run()
        assert not app.exception, (titulo, app.exception)
        assert "--primario:#5B47D6" in markdown(app)
        assert f"<h2>{titulo}</h2>" in markdown(app)
        assert app.get(grafico)


def test_portada_vigente_y_validacion():
    app = iniciar()
    assert app.session_state["corte"] == pd.Timestamp("2026-07-05")
    assert "Semana del 29-06 al 05-07-2026" in markdown(app)
    assert "Umbrales OMS (MINSAL)" in markdown(app)
    inicial = mapa(app)
    assert inicial["mapStyle"].startswith("https://basemaps.cartocdn.com/")
    marcadores = inicial["layers"][0]["data"]
    assert len(marcadores) == 26
    assert all("real_1" not in centro for centro in marcadores)

    app.toggle(key="mapa_3d").set_value(True).run()
    app.toggle(key="mapa_hospitales").set_value(True).run()
    assert not app.exception
    assert [capa["@@type"] for capa in mapa(app)["layers"]] == ["LineLayer", "ColumnLayer"]

    app.radio(key="modo_corte").set_value("Validación").run()
    app.date_input(key="fecha_validacion").set_value(date(2024, 12, 31)).run()
    assert not app.exception
    assert app.session_state["corte"] == pd.Timestamp("2024-12-31")
    assert all(centro["real_1"] != "—" for centro in mapa(app)["layers"][-1]["data"])

    app.date_input(key="fecha_validacion").set_value(date(2026, 7, 4)).run()
    assert not app.exception
    for centro in mapa(app)["layers"][-1]["data"]:
        assert centro["prev_7"] != "—"
        assert all(centro[f"real_{h}"] == "—" for h in range(2, 8))


def test_clic_del_mapa_abre_el_centro():
    app = iniciar()
    grafico = app.get("deck_gl_json_chart")[0].proto
    objeto = json.loads(grafico.json)["layers"][0]["data"][2]
    # AppTest aún expone PyDeck como UnknownElement; se envía el evento del widget.
    estado = app._tree.get_widget_states()
    evento = {"selection": {"indices": {"centros": [2]}, "objects": {"centros": [objeto]}}}
    estado.widgets.add(id=grafico.id, string_value=json.dumps(evento))
    app._run(estado)
    assert not app.exception
    assert app.selectbox(key="selector_centro").value == objeto["IdEstablecimiento"]
    assert "Próximos 14 días" in markdown(app)


def test_sin_respiratorio_muestra_el_estado_pendiente(monkeypatch):
    app = iniciar()
    import datos

    existe = datos.existe
    monkeypatch.setattr(datos, "existe", lambda nombre: nombre != "pronosticos_resp.parquet" and existe(nombre))
    app.run()
    assert not app.exception
    assert "Pronóstico respiratorio en preparación" in markdown(app)
    app.switch_page("paginas/2_un_centro.py").run()
    assert not app.exception
    assert "Pronóstico respiratorio en preparación" in markdown(app)


def test_datos_sin_observaciones_del_test_reservado():
    for archivo in ("pronosticos.parquet", "pronosticos_resp.parquet"):
        ruta = DATOS / archivo
        if archivo == "pronosticos_resp.parquet" and not ruta.exists():
            continue
        pronostico = pd.read_parquet(ruta)
        assert pronostico.loc[pronostico["fecha"].ge(INICIO_TEST), "y"].isna().all()
        assert pronostico.loc[pronostico["etiqueta"].eq("B"), "y"].isna().all()
        if "base_364" in pronostico:
            assert pronostico.loc[pronostico["base_364"].notna(), "fecha_base_364"].lt(INICIO_TEST).all()

    for archivo, campos in {
        "marcas_diarias.parquet": ["fecha"], "cuota_respiratoria.parquet": ["mes", "ultima_fecha_real"],
        "alerta_diaria.csv": ["fecha"], "eventos.csv": ["inicio", "fin", "primera_alerta"],
    }.items():
        datos = pd.read_parquet(DATOS / archivo) if archivo.endswith(".parquet") else pd.read_csv(DATOS / archivo)
        for campo in campos:
            assert pd.to_datetime(datos[campo].dropna()).lt(INICIO_TEST).all(), (archivo, campo)


def test_cobertura_y_bandas_del_pronostico_preparado():
    centros = pd.read_csv(DATOS / "establecimientos.csv")
    assert len(centros) == 26
    assert centros[["lat", "lon", "hospital_id", "distancia_km"]].notna().all().all()
    total = pd.read_parquet(DATOS / "pronosticos.parquet")
    assert total.groupby(["origen", "IdEstablecimiento"])["h"].nunique().eq(14).all()
    assert total.groupby("origen")["IdEstablecimiento"].nunique().eq(len(centros)).all()
    assert total["p10"].le(total["p90"]).all()

    ruta = DATOS / "pronosticos_resp.parquet"
    if ruta.exists():
        resp = pd.read_parquet(ruta)
        assert resp.groupby(["serie", "origen", "IdEstablecimiento"])["h"].nunique().eq(14).all()
        assert resp.groupby(["serie", "origen"])["IdEstablecimiento"].nunique().eq(len(centros)).all()
        vigente = resp.loc[resp["etiqueta"].eq("B")]
        if resp["etiqueta"].eq("A").any():
            assert vigente["p10"].le(vigente["p90"]).all()


def test_mapa_no_serializa_las_unidades_como_expresion():
    # 'pixels' sin comillas internas llega como '@@=pixels': la capa falla y el mapa queda gris.
    capa = mapa(iniciar())["layers"][0]
    assert capa["lineWidthUnits"] == "pixels"
    vista = mapa(iniciar())["initialViewState"]
    assert 8.5 <= vista["zoom"] <= 12 and -37.2 < vista["latitude"] < -36.6


def test_paleta_lila_con_contraste_alto():
    import sys

    sys.path.insert(0, str(APP))
    import estilo

    assert list(estilo.PALETAS) == ["Lila"]
    p = estilo.PALETAS["Lila"]
    assert estilo.contraste(p.primario, p.panel) >= 4.5
    assert estilo.contraste(p.texto, p.fondo) >= 12
    for estado in (p.sobre, p.bajo, p.normal):
        assert estilo.contraste(estado, p.fondo) >= 3
