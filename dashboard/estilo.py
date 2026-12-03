"""Paletas, contraste y componentes de presentación del tablero."""

from dataclasses import dataclass
from html import escape

import pandas as pd
import streamlit as st


FUENTE = (
    'Fuente: DEIS/MINSAL, <a href="https://datos.gob.cl/dataset/be2a922f-8ea4-4ebc-8828-0c713b702cd2" '
    'target="_blank" rel="noopener noreferrer">Atenciones de Urgencia 2017–2026</a> (datos.gob.cl), '
    '7 comunas del Gran Concepción. Pronóstico: GRU final. Elaboración propia.'
)
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
SIMBOLOS = {"sobre": "▲", "alto": "▲", "de riesgo": "▲", "bajo": "▼", "tranquila": "▼",
            "normal": "●", "sin_dato": "○", "rojo": "●", "amarillo": "●", "verde": "●", "sin_linea": "○"}
ESTADOS = {"sobre": "Sobre lo esperado", "alto": "Alto frente al nivel", "bajo": "Bajo lo esperado",
           "normal": "Normal", "sin_dato": "Sin dato", "tranquila": "Tranquila", "de riesgo": "De riesgo",
           "rojo": "Rojo", "amarillo": "Amarillo", "verde": "Verde", "sin_linea": "Sin línea"}
TONOS = {"sobre": "sobre", "alto": "sobre", "de riesgo": "sobre", "bajo": "bajo", "tranquila": "bajo",
         "normal": "normal", "sin_dato": "sin-dato", "rojo": "rojo", "amarillo": "amarillo", "verde": "verde",
         "sin_linea": "sin-dato"}
# Semáforo de la alerta OMS: colores fijos en las 3 paletas, porque rojo, amarillo y verde tienen significado propio.
SEMAFORO = {"rojo": "#C62828", "amarillo": "#E0A100", "verde": "#2E7D32", "sin_linea": "#9AA0A6"}
TIPOS = {"Hospital": 4.0, "SAR": 2.8, "SAPU": 1.4}


def rgb(color):
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def mezclar(color, fondo, peso):
    return "#" + "".join(f"{round(a * peso + b * (1 - peso)):02X}" for a, b in zip(rgb(color), rgb(fondo)))


def luminancia(color):
    srgb = [n / 255 for n in rgb(color)]
    lineal = [n / 12.92 if n <= 0.04045 else ((n + 0.055) / 1.055) ** 2.4 for n in srgb]
    return sum(k * n for k, n in zip((0.2126, 0.7152, 0.0722), lineal))


def contraste(color, fondo):
    oscuro, claro = sorted([luminancia(color), luminancia(fondo)])
    return (claro + 0.05) / (oscuro + 0.05)


@dataclass(frozen=True)
class Paleta:
    fondo: str
    superficie: str
    texto: str
    primario: str
    normal: str
    sobre: str
    bajo: str
    acento: str
    alfa_normal: int = 212

    @property
    def suave(self):
        return mezclar(self.texto, self.fondo, 0.84)

    @property
    def linea(self):
        return mezclar(self.texto, self.fondo, 0.17)

    @property
    def panel(self):
        return mezclar(self.superficie, "#FFFFFF", 0.28)

    @property
    def historico(self):
        return mezclar(self.texto, self.fondo, 0.68)

    def relleno(self, marca):
        return {"sobre": self.sobre, "bajo": self.bajo,
                "normal": self.normal, "sin-dato": self.historico}[TONOS[marca]]

    def mapa(self, marca):
        return rgb(self.relleno(marca)) + [self.alfa_normal if marca == "normal" else 224]

    def borde_tipo(self, tipo, marca="normal"):
        if self.alfa_normal == 128 and marca == "bajo":
            return self.texto
        return {"Hospital": self.texto, "SAR": mezclar(self.primario, self.texto, 0.5),
                "SAPU": self.suave}[tipo]

    def variables(self):
        return {"fondo": self.fondo, "superficie": self.superficie, "texto": self.texto, "suave": self.suave,
                "panel": self.panel, "linea": self.linea, "primario": self.primario, "acento": self.acento,
                "normal": self.normal, "sobre": self.sobre, "bajo": self.bajo, "comparacion": self.historico,
                "chip-sobre": mezclar(self.sobre, self.panel, 0.15),
                "chip-bajo": mezclar(self.bajo, self.panel, 0.19),
                "chip-normal": mezclar(self.normal, self.panel, 0.14)}


# Paleta única «Lila» (elegida por el usuario el 2026-12-02), versión de alto contraste: neutros zinc, violeta de
# marca oscurecido para líneas y cifras (6,1:1 sobre el fondo), «normal» en gris medio y «sobre»/«bajo» saturados
# (naranja y azul, ≥ 3:1 como objetos gráficos; se distinguen con daltonismo). El lila claro queda solo de acento.
PALETAS = {
    "Lila": Paleta("#FAFAFA", "#F3F2F7", "#18181B", "#5B47D6", "#71717A", "#D9480F", "#0284C7", "#A78BFA"),
}

for _nombre, _paleta in PALETAS.items():
    _v = _paleta.variables()
    for _fondo in ("fondo", "superficie", "panel", "chip-sobre", "chip-bajo", "chip-normal"):
        for _texto in ("texto", "suave"):
            assert contraste(_v[_texto], _v[_fondo]) >= 4.5, f"Contraste insuficiente en {_nombre}: {_texto}/{_fondo}"
    assert contraste(_v["fondo"], _v["texto"]) >= 4.5, f"Contraste insuficiente en la cabecera de {_nombre}"
    # Figuras y cifras: el color de marca se lee como texto (≥ 4,5) y los estados como objetos gráficos (≥ 3).
    assert contraste(_paleta.primario, _v["panel"]) >= 4.5, f"Marca con poco contraste en {_nombre}"
    for _estado in ("sobre", "bajo", "normal"):
        assert contraste(_v[_estado], _v["fondo"]) >= 3, f"{_estado} con poco contraste en {_nombre}"


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

:root { --cuerpo: 'Inter', system-ui, sans-serif; --titular: 'Space Grotesk', var(--cuerpo); }
#MainMenu, footer, [data-testid='stDecoration'], [data-testid='stStatusWidget'],
[data-testid='stToolbarActions'], [data-testid='stMainMenu'], [data-testid='stAppDeployButton'] {
  display: none !important;
}
/* El botón de abrir el menú vive DENTRO de stToolbar: no se puede ocultar el toolbar con display:none. */
header[data-testid='stHeader'], [data-testid='stToolbar'] { background: transparent !important; pointer-events: none; }
[data-testid='stExpandSidebarButton'], [data-testid='stSidebarCollapseButton'] button {
  pointer-events: auto; visibility: visible; opacity: 1;
  color: var(--texto); background: var(--panel); border: 1px solid var(--linea); border-radius: .5rem;
}
[data-testid='stExpandSidebarButton'] *, [data-testid='stSidebarCollapseButton'] button * { color: var(--texto) !important; }
[data-testid='stExpandSidebarButton']:hover, [data-testid='stSidebarCollapseButton'] button:hover {
  background: var(--superficie); border-color: var(--texto);
}
.stApp, [data-testid='stAppViewContainer'] { color: var(--texto); background: var(--fondo); font-family: var(--cuerpo); }
.stApp p, .stApp label, .stApp button, .stApp input, .stApp li, .stApp table {
  font-family: var(--cuerpo); font-variant-numeric: tabular-nums;
}
.stApp, .stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--texto); font-variant-numeric: tabular-nums; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { font-family: var(--titular); letter-spacing: -.02em; }
.stApp h3 { font-size: 1.02rem; font-weight: 650; padding: .1rem 0 .2rem; }
.stApp a { color: var(--suave); text-underline-offset: .18em; }
[data-testid='stCaptionContainer'] p { color: var(--suave); font-size: .78rem; line-height: 1.5; }
[data-testid='stWidgetLabel'] p { color: var(--suave); font-size: .8rem; }
.block-container { max-width: 1440px; padding: 3.4rem clamp(1rem, 3vw, 3rem) 3rem; }
[data-testid='stSidebar'], [data-testid='stSidebarContent'] { background: var(--superficie); }
[data-testid='stSidebar'] { border-right: 1px solid var(--linea); }
[data-testid='stSidebarNav'] a { border-radius: .5rem; color: var(--texto); }
[data-testid='stSidebarNav'] a[aria-current='page'] { background: var(--panel); font-weight: 700; box-shadow: inset 3px 0 0 var(--primario); }
[data-testid='stSidebarNav'] a:hover, [data-testid='stSidebarNav'] a:focus-visible { background: var(--panel); }
[data-testid='stSidebar'] label p { color: var(--texto); font-weight: 650; }
.stApp [data-baseweb='select'] > div, .stApp [data-baseweb='input'], .stApp [data-baseweb='input'] input {
  background: var(--panel); color: var(--texto); border-color: var(--linea); border-radius: .55rem;
}
.stApp [data-baseweb='popover'] [role='listbox'], .stApp [data-baseweb='popover'] li {
  background: var(--panel); color: var(--texto);
}
.stApp [data-baseweb='popover'] [role='option']:hover, .stApp [data-baseweb='popover'] [aria-selected='true'] {
  background: var(--superficie);
}
[data-testid='stButton'] button { color: var(--texto); background: var(--panel); border-color: var(--linea); border-radius: .55rem; }
[data-testid='stButton'] button:hover { color: var(--texto); border-color: var(--primario); }
[data-testid='stExpander'] { margin-top: .7rem; }
[data-testid='stExpander'] details { background: var(--panel); border-color: var(--linea); border-radius: .7rem; }
[data-testid='stExpander'] summary { color: var(--texto); font-weight: 600; font-size: .88rem; }
/* Streamlit 1.67 dibuja selectores y radios con react-aria (ya no con baseweb): se pintan con la paleta. */
[data-testid='stSelectbox'] [role='group'], [data-testid='stDateInput'] [role='group'] {
  background: var(--panel) !important; border: 1px solid var(--linea) !important; border-radius: .55rem !important; }
[data-testid='stSelectbox'] input, [data-testid='stDateInput'] input { color: var(--texto) !important; background: transparent !important; }
[data-testid='stRadioOption'] p { color: var(--texto); }
[data-testid='stRadioOption'] > div > div:first-child { background: var(--panel) !important; border-color: var(--suave) !important; }
[data-testid='stRadioOption'][data-selected='true'] > div > div:first-child { background: var(--primario) !important; border-color: var(--primario) !important; }
[data-baseweb='tab-list'] { gap: .4rem; }
button[data-baseweb='tab'] { font-size: .88rem; font-weight: 600; color: var(--suave); background: transparent; }
button[data-baseweb='tab'][aria-selected='true'] { color: var(--texto); }
[data-baseweb='tab-highlight'] { background: var(--primario) !important; }
[data-baseweb='tab-border'] { background: var(--linea) !important; }
:is(a, button, input, summary, select, [role='button'], [role='combobox']):focus-visible {
  outline: 2px solid var(--texto) !important; outline-offset: 3px;
}
[data-testid='stVegaLiteChart'] canvas, [data-testid='stDeckGlJsonChart'] canvas { font-variant-numeric: tabular-nums; }
[data-testid='stDeckGlJsonChart'] { border: 1px solid var(--linea); border-radius: .75rem; overflow: hidden; }

.cabecera { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .35rem 1rem;
  color: var(--fondo); background: var(--texto); border-radius: .8rem; border-bottom: 3px solid var(--acento);
  padding: .72rem 1.15rem; }
.stApp .cabecera h1 { color: inherit; font: 650 1.2rem/1.25 var(--titular); letter-spacing: -.02em; margin: 0; padding: 0; }
.cabecera h1 small { font: 500 .84rem/1.3 var(--cuerpo); letter-spacing: 0; opacity: .82; margin-left: .55rem; }
.cabecera-fecha { display: flex; flex-wrap: wrap; align-items: center; gap: .15rem .7rem; font-size: .76rem; }
.cabecera-fecha time { font: 650 .98rem/1.2 var(--titular); border: 1px solid color-mix(in srgb, var(--fondo) 40%, transparent);
  border-radius: 999px; padding: .14rem .75rem; }
.seccion { margin-top: 1.9rem; padding-top: .8rem; border-top: 1px solid var(--linea); }
.seccion.primera { margin-top: 1.1rem; border-top: 0; padding-top: 0; }
.stApp .seccion h2 { font-size: 1.18rem; line-height: 1.25; font-weight: 650; padding: 0; margin: 0; }
.seccion p { margin: .2rem 0 .55rem; color: var(--suave); font-size: .86rem; line-height: 1.5; }
.cifra { display: flex; height: 100%; min-height: 11.4rem; flex-direction: column; align-items: flex-start; gap: .3rem;
  padding: .9rem 1rem .85rem; border: 1px solid var(--linea); border-top: 3px solid var(--primario);
  border-radius: .75rem; background: var(--panel); }
.cifra.compacta { min-height: 7.2rem; }
.cifra-titulo { font-weight: 650; font-size: .8rem; line-height: 1.3; color: var(--texto); }
.cifra-dato { display: flex; gap: .15rem .5rem; flex-wrap: wrap; align-items: baseline; }
.cifra-valor { font: 700 clamp(1.9rem, 2.9vw, 2.6rem)/1.05 var(--titular); letter-spacing: -.03em; color: var(--texto); }
.cifra-palabra { font-size: clamp(1.1rem, 1.7vw, 1.4rem); line-height: 1.2; letter-spacing: -.02em; }
.cifra-unidad { font-size: .82rem; font-weight: 500; color: var(--suave); }
.cifra-detalle { font-size: .78rem; color: var(--suave); line-height: 1.4; }
.cifra .chip { margin-top: auto; }
.nota-fuente { color: var(--suave); font: 400 .72rem/1.45 var(--cuerpo); margin: .5rem 0 0; }
.chip { display: inline-flex; align-items: center; width: fit-content; border-radius: 999px; max-width: 100%;
  font: 650 .72rem/1.28 var(--cuerpo); gap: .37rem; border: 1px solid var(--linea); padding: .22rem .55rem;
  color: var(--texto); background: var(--panel); }
.chip-sobre { background: var(--chip-sobre); }
.chip-bajo { background: var(--chip-bajo); }
.chip-normal { background: var(--chip-normal); }
.chip-rojo { background: #F6D6D4; border-color: #C62828; }
.chip-amarillo { background: #FBEDC4; border-color: #E0A100; }
.chip-verde { background: #D9ECDA; border-color: #2E7D32; }
.chip-rojo, .chip-amarillo, .chip-verde { color: #1D1D1D; }
.chip-simbolo { font-size: .74rem; }
.marca { display: inline-grid; place-items: center; width: 1.4rem; height: 1.4rem; border-radius: 50%; font-size: .62rem;
  border: 1px solid var(--linea); background: var(--panel); }
.marca-sobre { background: var(--chip-sobre); border-color: var(--sobre); }
.marca-bajo { background: var(--chip-bajo); border-color: var(--bajo); }
.marca-normal { background: var(--chip-normal); border-color: var(--normal); }
.aviso { display: flex; flex-wrap: wrap; align-items: baseline; gap: .1rem .7rem; background: var(--panel);
  border: 1px solid var(--linea); border-left: 4px solid var(--acento); border-radius: .6rem; padding: .55rem .95rem; margin: .5rem 0 1rem; }
.aviso strong { font: 650 .94rem/1.3 var(--titular); }
.aviso p { color: var(--suave); font-size: .8rem; margin: 0; line-height: 1.45; }
.leyenda { display: flex; gap: .35rem .9rem; flex-wrap: wrap; align-items: center; font-size: .75rem; margin: .1rem 0 .35rem; }
.leyenda-item { display: inline-flex; gap: .38rem; align-items: center; }
.leyenda-marca { display: inline-block; width: 1.25rem; height: .55rem; border-radius: .18rem; }
.leyenda-circulo { display: inline-block; width: .8rem; height: .8rem; border-radius: 50%; }
.centros-lista { list-style: none; padding: 0 .5rem 0 0; margin: .3rem 0 0; max-height: 33rem; overflow-y: auto;
  scrollbar-color: var(--comparacion) transparent; }
.centro-fila { display: grid; grid-template-columns: 1.4rem minmax(0, 1fr) auto; align-items: center; gap: .1rem .65rem;
  border-bottom: 1px solid var(--linea); padding: .5rem 0; font-size: .82rem; }
.centro-nombre { display: grid; min-width: 0; line-height: 1.28; }
.centro-nombre strong { font-weight: 650; font-size: .84rem; }
.centro-fila small { color: var(--suave); font-size: .72rem; }
.centro-dato { display: grid; text-align: right; white-space: nowrap; line-height: 1.25; }
.centro-dato b { font: 650 .98rem/1.2 var(--titular); }
.resp-resumen { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1.5rem; padding: .6rem .9rem; margin-bottom: .4rem;
  background: var(--panel); border: 1px solid var(--linea); border-radius: .7rem; font-size: .8rem; }
.resp-resumen strong { font: 650 1.15rem/1.1 var(--titular); }
.resp-resumen .resp-principal { font-weight: 700; padding-right: 1.2rem; border-right: 1px solid var(--linea); }
.resp-resumen .resp-principal strong { font-size: 1.45rem; }
.ficha { display: flex; flex-wrap: wrap; gap: .5rem 0; padding: .6rem 0 0; border-top: 1px solid var(--linea); margin: .4rem 0 0; }
.ficha div { display: grid; gap: .12rem; font-size: .88rem; line-height: 1.3; padding: 0 1.4rem 0 0; margin-right: 1.4rem;
  border-right: 1px solid var(--linea); }
.ficha div:last-child { border-right: 0; }
.ficha small { color: var(--suave); font-size: .72rem; }
.tabla-contenedor { overflow: auto; border: 1px solid var(--linea); border-radius: .65rem; }
.tabla { border: 0 !important; margin: 0 !important; width: 100%; font-size: .8rem; }
.tabla thead th { background: var(--superficie); color: var(--texto); text-align: left; font-weight: 700; }
.tabla tr:nth-child(even) td { background: color-mix(in srgb, var(--superficie) 30%, var(--panel)); }
.tabla :is(th, td) { padding: .42rem .7rem !important; border: 0 !important; border-bottom: 1px solid var(--linea) !important;
  vertical-align: top; }
.tabla tbody tr:last-child td { border-bottom: 0 !important; }
.flujo { margin: 0; padding: 0; list-style: none; display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.4rem; }
.flujo li { position: relative; padding: .8rem 1rem; background: var(--panel); border: 1px solid var(--linea);
  border-top: 3px solid var(--primario); border-radius: .6rem; font-size: .83rem; line-height: 1.45; }
.flujo li:not(:last-child)::after { content: '→'; position: absolute; left: calc(100% + .3rem); top: 42%; font-size: 1.05rem; }
.flujo strong { display: block; font: 650 1.1rem var(--titular); margin-bottom: .3rem; }
@media (max-width: 840px) {
  .centros-lista { max-height: 22rem; }
  .flujo { grid-template-columns: 1fr; gap: .5rem; }
  .flujo li:not(:last-child)::after { display: none; }
}
@media (max-width: 640px) {
  .block-container { padding: 3.4rem 1rem 2rem; }
  .cifra { min-height: 0; }
  .cabecera h1 small { display: block; margin: .1rem 0 0; }
  .ficha div { border-right: 0; margin-right: 0; padding-right: 1.2rem; }
}
@media (prefers-reduced-motion: reduce) {
  .stApp *, .stApp *::before, .stApp *::after {
    animation-duration: .01ms !important; transition-duration: .01ms !important; scroll-behavior: auto !important;
  }
}
"""


def aplicar(paleta):
    variables = ";".join(f"--{nombre}:{color}" for nombre, color in paleta.variables().items())
    st.markdown(f"<style>{CSS}\n:root {{{variables}}}</style>", unsafe_allow_html=True)


def paleta_actual():
    return PALETAS[st.session_state["paleta"]]


def encabezado(corte, vigente):
    contexto = "Corte vigente · modelo B" if vigente else "Corte de validación · modelo A"
    st.markdown(
        '<div class="cabecera"><h1>Urgencias Gran Concepción<small>pronóstico a 14 días</small></h1>'
        f'<div class="cabecera-fecha"><span>{contexto}</span><time datetime="{corte:%Y-%m-%d}">{corte:%d-%m-%Y}</time>'
        '</div></div>', unsafe_allow_html=True,
    )


def seccion(titulo, descripcion, primera=False):
    clase = "seccion primera" if primera else "seccion"
    st.markdown(f'<div class="{clase}"><h2>{escape(titulo)}</h2><p>{escape(descripcion)}</p></div>', unsafe_allow_html=True)


def aviso(titulo, detalle=""):
    nota = f"<p>{escape(detalle)}</p>" if detalle else ""
    st.markdown(f'<div class="aviso"><strong>{escape(titulo)}</strong>{nota}</div>', unsafe_allow_html=True)


def chip(marca, etiqueta=None):
    return (f'<span class="chip chip-{TONOS[marca]}"><span class="chip-simbolo" aria-hidden="true">'
            f'{SIMBOLOS[marca]}</span>{escape(etiqueta or ESTADOS[marca])}</span>')


def marca_corta(marca, etiqueta=None):
    """Símbolo ▲ ▼ ● en un círculo; el texto del estado queda en el título y para lectores de pantalla."""
    texto = escape(etiqueta or ESTADOS[marca])
    return f'<span class="marca marca-{TONOS[marca]}" role="img" aria-label="{texto}" title="{texto}">{SIMBOLOS[marca]}</span>'


def cifra(titulo, valor, unidad="", detalle="", marca=None, etiqueta=None, compacta=False):
    sello = chip(marca, etiqueta) if marca else ""
    clase = "cifra-valor cifra-palabra" if any(c.isalpha() for c in str(valor)) else "cifra-valor"
    st.markdown(
        f'<div class="cifra{" compacta" if compacta else ""}"><div class="cifra-titulo">{escape(titulo)}</div><div class="cifra-dato">'
        f'<strong class="{clase}">{escape(str(valor))}</strong><span class="cifra-unidad">{escape(unidad)}</span>'
        f'</div><div class="cifra-detalle">{escape(detalle)}</div>{sello}</div>', unsafe_allow_html=True,
    )


def resumen_respiratorio(titulo, totales, grupos):
    elementos = []
    for serie, grupo in grupos.items():
        clase = ' class="resp-principal"' if serie == "resp_riesgo" else ""
        elementos.append(f'<span{clase}><strong>{numero(totales.get(serie))}</strong> {escape(grupo)}</span>')
    st.markdown(f'<div class="resp-resumen"><b>{escape(titulo)}</b>{"".join(elementos)}</div>', unsafe_allow_html=True)


def nota_fuente():
    st.markdown(f'<div class="nota-fuente">{FUENTE}</div>', unsafe_allow_html=True)


def tabla(datos):
    html = datos.to_html(index=False, border=0, classes="tabla", na_rep="—", justify="left")
    st.markdown(f'<div class="tabla-contenedor" tabindex="0" aria-label="Tabla de datos">{html}</div>', unsafe_allow_html=True)


def numero(valor, decimales=0):
    if pd.isna(valor):
        return "—"
    return f"{valor:,.{decimales}f}".translate(str.maketrans(",.", ".,"))


def porcentaje(valor, decimales=1, signo=False):
    if pd.isna(valor):
        return "—"
    return f"{'+' if signo and valor > 0 else ''}{numero(valor, decimales)} %"


def tema_altair(paleta):
    return {
        "background": paleta.fondo, "font": "Inter, sans-serif", "view": {"stroke": None},
        "axis": {"labelColor": paleta.suave, "titleColor": paleta.texto, "domain": False,
                 "tickColor": paleta.linea, "gridColor": paleta.linea, "gridOpacity": 0.9, "gridWidth": 1,
                 "labelFontSize": 12, "titleFontSize": 12, "titleFontWeight": 600, "labelPadding": 6, "titlePadding": 10},
        "axisX": {"grid": False, "domain": True, "domainColor": paleta.historico, "domainWidth": 1.2},
        "axisY": {"grid": True},
        "legend": {"labelColor": paleta.texto, "titleColor": paleta.texto, "labelFontSize": 12, "titleFontSize": 12},
        "title": {"color": paleta.texto, "font": "Space Grotesk, sans-serif", "fontSize": 14},
        "range": {"category": [paleta.primario, paleta.sobre, paleta.normal, paleta.bajo]},
    }


def grafico(chart, descripcion, fuente=False):
    st.altair_chart(chart.configure(**tema_altair(paleta_actual())), theme=None, width="stretch", alt=descripcion)
    if fuente:
        nota_fuente()
