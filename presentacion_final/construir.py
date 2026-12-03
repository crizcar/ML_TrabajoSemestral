"""Construye la presentación final.

  python presentacion_final/exportar_datos.py   # datos reales -> datos.js
  python presentacion_final/construir.py        # fuente.html + datos.js -> presentacion.html -> presentacion_final.html

presentacion_final.html incrusta tipografías e imágenes en base64 y funciona sin internet.
PDF: abrir presentacion_final.html en Chrome/Edge, Ctrl+P, sin márgenes, con gráficos de fondo.
"""
from pathlib import Path
import subprocess
import sys

aqui = Path(__file__).resolve().parent
html = (aqui / "fuente.html").read_text(encoding="utf-8")
datos = (aqui / "datos.js").read_text(encoding="utf-8")
assert "/*__DATOS__*/" in html
(aqui / "presentacion.html").write_text(html.replace("/*__DATOS__*/", datos), encoding="utf-8")
subprocess.run([sys.executable, str(aqui / "empaquetar.py"), str(aqui / "presentacion.html"),
                str(aqui / "presentacion_final.html")], check=True)
