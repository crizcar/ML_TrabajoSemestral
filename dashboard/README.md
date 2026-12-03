# Dashboard de la jefatura de urgencias · Gran Concepción

Tablero Streamlit con el pronóstico de atenciones a 14 días por centro, el respiratorio «de riesgo» (0–4 y 65+), la alerta de red y el calendario de semanas tranquilas y de riesgo. Cubre los 26 centros de urgencia de las 7 comunas del Gran Concepción.

## Cómo abrirlo

Desde la carpeta del repo, en una terminal:

```bash
pip install -r requirements.txt
cd dashboard
streamlit run app.py
```

Se abre en el navegador, en `http://localhost:8501`. La app solo lee `datos/`, que ya viene preparada en el repo. Necesita internet para el fondo del mapa (CARTO) y las tipografías (Google Fonts).

## Páginas

1. **La red hoy:** cifras de los próximos 7 días, mapa de los centros y lista ordenada por nivel esperado.
2. **Un centro:** pronóstico diario +1…+14 con banda P10–P90, respiratorio 0–4 / 65+ / de riesgo, y hospital de referencia.
3. **Alerta de red:** umbrales de alerta OMS (el método de la vigilancia ETI/IRAG del MINSAL), semanales, para el total y el respiratorio 0–4; rojo, amarillo y verde.
4. **Calendario del año:** semanas tranquilas y de riesgo, para vacaciones y capacitación.
5. **Cómo se pronostica:** el modelo (GRU final) y sus errores de validación; el ensamble GRU + XGBoost va como anexo.

En la barra lateral, «Día de corte» cambia entre el **vigente** (05-07-2026, modelo B) y los cortes de **validación** (2025 a julio de 2026, modelo A).

## De dónde salen los datos

- **Datos:** Atenciones de Urgencia 2017–2026 (DEIS-MINSAL, datos.gob.cl) y registro de establecimientos para las coordenadas. No hay datos reales desde el 06-07-2026: ese tramo es el test reservado.
- **Archivos de `datos/`:** los genera el *pipeline* del tablero (GRU final reimplementada, entrenada en Modal; capas de alerta y calendario). Ese código todavía vive fuera del repo, en `notas/tablero_jefatura/`, y se incorporará más adelante. Esta carpeta es una copia preparada para poder abrir el tablero.
- **Hospital de referencia:** se asigna por Servicio de Salud y comuna: Concepción, Chiguayante, San Pedro de la Paz y Coronel pertenecen al SS Concepción, y Talcahuano, Hualpén y Penco al SS Talcahuano. Es un supuesto, no el protocolo oficial de derivación.

## Pruebas

```bash
cd dashboard
python -m pytest tests/test_app.py
```

Requiere `pytest`. Son 8 pruebas: arranque de las 5 páginas, corte vigente y de validación, mapa, datos sin el test reservado y contraste de la paleta.
