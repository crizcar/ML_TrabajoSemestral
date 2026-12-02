# Datos crudos (no versionados)

Estos archivos no se suben a GitHub por su tamaño. `ETL_2017_2026.ipynb` (sección 2) los descarga si faltan y reescribe este manifiesto. Si el SHA-256 de un archivo no coincide, el DEIS publicó una versión nueva.

| Archivo | URL | MB | Fecha de descarga | SHA-256 |
|---|---|---|---|---|
| AtencionesUrgencia2017.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2017.zip | 68.3 | 2026-11-29 20:59 | 7ab07a885465191e2111d11da3067e397fff26578e4672140ea9668d6d563b17 |
| AtencionesUrgencia2018.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2018.zip | 68.6 | 2026-11-29 20:59 | 3f36b315fc999c28587615d207f35da06c170554f782bc7f71637d6ad259e32f |
| AtencionesUrgencia2019.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2019.zip | 70.6 | 2026-11-29 21:00 | c4f424009837b69c6bf37cdeaa7d92ba6840923bb654d95bd6502d6e7f0d8a14 |
| AtencionesUrgencia2020.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2020.zip | 61.5 | 2026-11-29 21:00 | 9799062ae424123f2935276b02b0941fa69e6b3f85599a3794e0167e5850ba71 |
| AtencionesUrgencia2021.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2021.zip | 49.0 | 2026-11-29 21:00 | d0b45ef5e5252118aaedfa6c10dc50311046e082821d69df2d8df9ef4bda47b0 |
| AtencionesUrgencia2022.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2022.zip | 134.5 | 2026-11-29 21:00 | 4692daf266caef6564e159724990252b292148d180085e2b57afe6caa45904f7 |
| AtencionesUrgencia2023.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2023.zip | 138.9 | 2026-10-05 23:46 | b11e6214a381843904632e3aed75c4f04b7d7fc2c275b2da418eac6451192836 |
| AtencionesUrgencia2024.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2024.zip | 49.9 | 2026-10-05 23:46 | aabe39d2f0f121aaf222f1d60b38bbaa34aabf9adf306f31d449834e8c6ca8f0 |
| AtencionesUrgencia2025.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2025.zip | 55.3 | 2026-10-05 23:46 | 8faed3267e8f9e51de83c65598d55c32be7b1aab8839007ac449cb1160abf06c |
| AtencionesUrgencia2026.zip | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2026.zip | 42.4 | 2026-10-05 23:46 | 7befd83e0b1b774c0be82e18eb18fe445eb39b118290d9f075d3b4ada75fc2ae |
| diccionario-de-datos-atencionesurgencia.xlsx | https://datos.gob.cl/dataset/be2a922f-8ea4-4ebc-8828-0c713b702cd2/resource/79c05b22-391b-4dbd-a362-ba088fecabab/download/diccionario-de-datos-atencionesurgencia.xlsx | 0.4 | 2026-10-05 23:46 | f179a826b7a8e903a5cc44381dcf0fb1f5f6ff21beceebf434e07bb0d1e1a105 |
| establecimientos_20261125.csv | https://datos.gob.cl/dataset/3bf4cf7c-f638-4735-9a01-f65faae4beca/resource/2c44d782-3365-44e3-aefb-2c8b8363a1bc/download/establecimientos_20261125.csv | 2.6 | 2026-11-29 21:25 | 93fbeda3283ad012246e4ba443b16a8c9b1287d2f7ce39d7d13711c6d78c6cea |

- 2017–2019: cada zip trae una base Access (`.mdb`) y el diccionario DEIS (`ATENCIONES_DE_URGENCIA.xlsx`).
- 2020: CSV sin encabezado, con fechas del tipo `Wed Sep 23 00:00:00 GMT-04:00 2020`.
- 2020–2022: CSV de 15 columnas, sin región, dependencia ni comuna. 2023–2026: 21 columnas.
- `AtencionesUrgencia2026.zip` es una foto del año en curso (el DEIS lo actualiza a diario).
- `establecimientos_20261125.csv`: registro de Establecimientos de Salud del DEIS (datos.gob.cl), foto del 25-11-2026. Se usa para la comuna de cada código y para confirmar los cambios de código.
- `AtencionesUrgencia2024/` (si existe) es una descarga anterior ya descomprimida; no se usa.
