"""Convierte una presentación con recursos locales en un solo .html autocontenido.

Uso:
    python empaquetar.py entrada.html [salida.html]

Busca rutas relativas a archivos locales (fuentes, imágenes, logos) dentro de
url(...), src="...", href="..." y strings de JS ('...' o "..."), y las reemplaza
por data URIs en base64. Las rutas que no existen o que ya son http/data se dejan igual.
"""
import base64
import mimetypes
import re
import sys
from pathlib import Path

EXT = r"(?:woff2|woff|ttf|otf|png|jpe?g|webp|gif|svg|avif)"
PATTERN = re.compile(r"""(?P<q>["'(])(?P<p>(?!data:|https?:|//)[^"'()<>\s]+\.""" + EXT + r""")(?P<q2>["')])""", re.I)
MIME = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf",
        ".svg": "image/svg+xml", ".webp": "image/webp", ".avif": "image/avif"}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else src.with_name(src.stem + "_final.html")
    base = src.parent
    html = src.read_text(encoding="utf-8")
    cache, missing = {}, set()

    def repl(m):
        rel = m.group("p")
        f = (base / rel).resolve()
        if not f.is_file():
            missing.add(rel)
            return m.group(0)
        if rel not in cache:
            mime = MIME.get(f.suffix.lower()) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            cache[rel] = f"data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"
        return m.group("q") + cache[rel] + m.group("q2")

    html = PATTERN.sub(repl, html)
    out.write_text(html, encoding="utf-8")
    kb = out.stat().st_size / 1024
    print(f"Listo: {out}  ({kb:,.0f} KB)")
    for rel in cache:
        print(f"  incrustado  {rel}")
    for rel in sorted(missing):
        print(f"  NO ENCONTRADO  {rel}")
    if kb > 15000:
        print("  Aviso: sobre 15 MB. Reduce las fotos (1200px de ancho, JPG calidad 80 basta).")


if __name__ == "__main__":
    main()
