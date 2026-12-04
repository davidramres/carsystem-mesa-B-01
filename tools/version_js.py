"""Actualiza la versión (?v=huella) de todos los .js propios (app.js, asistente.js, captcha.js y js/*.js) en las páginas.

Uso:  python tools/version_js.py
Correr después de cambiar cualquier .js de src/static/. La huella son los primeros 8 caracteres del SHA-256 del
archivo: si el archivo cambia, cambia la URL y ningún navegador usa una copia vieja de su caché.
La prueba tests/test_validacion.py::test_javascript_versionado falla si se olvida.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "static"
# Todos los .js propios (raíz y js/), como rutas relativas a src/static.
SCRIPTS = tuple(sorted(p.relative_to(STATIC).as_posix() for p in STATIC.rglob("*.js")))


def huella(nombre: str) -> str:
    # Fin de línea normalizado: la huella es la misma en Windows (CRLF) y en Linux/CI (LF).
    return hashlib.sha256((STATIC / nombre).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]


def actualizar() -> list[str]:
    cambiados = []
    for html in sorted(STATIC.glob("*.html")):
        texto = html.read_text(encoding="utf-8")
        nuevo = texto
        for js in SCRIPTS:
            nuevo = re.sub(rf'src="/{re.escape(js)}(\?v=[0-9a-f]*)?"', f'src="/{js}?v={huella(js)}"', nuevo)
        if nuevo != texto:
            html.write_text(nuevo, encoding="utf-8")
            cambiados.append(html.name)
    return cambiados


if __name__ == "__main__":
    print("Actualizados:", ", ".join(actualizar()) or "ninguno (ya estaban al día)")
