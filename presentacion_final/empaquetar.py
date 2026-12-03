"""Convierte una presentación con recursos locales en un solo .html autocontenido.

Uso:
    python empaquetar.py entrada.html [salida.html]

1. Busca rutas relativas a archivos locales (fuentes, imágenes, logos, modelos .glb, videos) dentro de
   url(...), src="...", href="...", data-src="...", data-glb="..." y strings de JS ('...' o "..."),
   y las reemplaza por data URIs en base64.
2. Mete en línea cada <script src="ruta-local.js"></script> (por ejemplo vendor/visor3d.js).
Las rutas que no existen o que ya son http/data se dejan igual.
"""
import base64
import mimetypes
import re
import sys
from pathlib import Path

EXT = r"(?:woff2|woff|ttf|otf|png|jpe?g|webp|gif|svg|avif|glb|gltf|webm|mp4)"
PATTERN = re.compile(r"""(?P<q>["'(])(?P<p>(?!data:|https?:|//)[^"'()<>\s]+\.""" + EXT + r""")(?P<q2>["')])""", re.I)
SCRIPT = re.compile(r"""<script\s+src=["'](?P<p>(?!data:|https?:|//)[^"']+\.js)["']\s*>\s*</script>""", re.I)
MIME = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf",
        ".svg": "image/svg+xml", ".webp": "image/webp", ".avif": "image/avif",
        ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".webm": "video/webm", ".mp4": "video/mp4"}
AVISO_VIDEO_MB = 8


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # tildes bien en la consola de Windows
    except (AttributeError, ValueError):
        pass
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else src.with_name(src.stem + "_final.html")
    base = src.parent
    html = src.read_text(encoding="utf-8")
    cache, missing, scripts, pesados = {}, set(), [], []

    def repl(m):
        rel = m.group("p")
        f = (base / rel).resolve()
        if not f.is_file():
            missing.add(rel)
            return m.group(0)
        if rel not in cache:
            mime = MIME.get(f.suffix.lower()) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            cache[rel] = f"data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"
            mb = f.stat().st_size / 1024 / 1024
            if f.suffix.lower() in (".webm", ".mp4", ".glb") and mb > AVISO_VIDEO_MB:
                pesados.append((rel, mb))
        return m.group("q") + cache[rel] + m.group("q2")

    def repl_script(m):
        rel = m.group("p")
        f = (base / rel).resolve()
        if not f.is_file():
            missing.add(rel)
            return m.group(0)
        js = f.read_text(encoding="utf-8").replace("</script", "<\\/script")
        scripts.append((rel, f.stat().st_size / 1024))
        return "<script>" + js + "</script>"

    html = PATTERN.sub(repl, html)
    html = SCRIPT.sub(repl_script, html)     # después de las rutas: el JS incrustado no se toca
    out.write_text(html, encoding="utf-8")
    kb = out.stat().st_size / 1024
    print(f"Listo: {out}  ({kb:,.0f} KB)")
    for rel in cache:
        print(f"  incrustado  {rel}")
    for rel, k in scripts:
        print(f"  script en línea  {rel}  ({k:,.0f} KB)")
    for rel in sorted(missing):
        print(f"  NO ENCONTRADO  {rel}")
    for rel, mb in pesados:
        print(f"  Aviso: {rel} pesa {mb:,.1f} MB. Baja la resolución (1280×720) o la duración del render.")
    if kb > 15000:
        print("  Aviso: sobre 15 MB. Reduce las fotos (1200px de ancho, JPG calidad 80 basta) y los videos.")


if __name__ == "__main__":
    main()
