"""Construye la presentación de avance.

  python presentacion/exportar_datos.py     # parquet -> datos.js (desde la raíz del repo)
  python presentacion/construir.py          # fuente.html + datos.js -> presentacion.html -> presentacion_final.html

presentacion_final.html incrusta las tipografías en base64 y funciona sin internet.
El PDF se exporta abriendo presentacion_final.html en Chrome/Edge: Ctrl+P, sin márgenes,
con gráficos de fondo (una lámina por página). Ver README de la carpeta.
"""
from pathlib import Path
import subprocess, sys

aqui = Path(__file__).resolve().parent
html = (aqui / "fuente.html").read_text(encoding="utf-8")
datos = (aqui / "datos.js").read_text(encoding="utf-8")
assert "/*__DATOS__*/" in html
(aqui / "presentacion.html").write_text(html.replace("/*__DATOS__*/", datos), encoding="utf-8")
subprocess.run([sys.executable, str(aqui / "empaquetar.py"), str(aqui / "presentacion.html"),
                str(aqui / "presentacion_final.html")], check=True)
