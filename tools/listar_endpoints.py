"""Genera docs/api.md: la lista de endpoints tal como la expone /docs, sacada del código (OpenAPI).

    python tools/listar_endpoints.py

Así la referencia del repositorio nunca se desactualiza. La explicación completa con ejemplos está en
docs/api_referencia.pdf.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
os.environ.setdefault("CARSYSTEM_DB", str(Path(tempfile.mkdtemp()) / "openapi.db"))
os.environ.setdefault("SECRET_KEY", "solo-para-generar-la-documentacion-0123456789")
os.environ.setdefault("CARSYSTEM_PROGRAMADOR", "0")
sys.path.insert(0, str(RAIZ))

from src.main import app  # noqa: E402

ACCESO = {"público": "Libre", "auth": "CAPTCHA / sesión", "asesor": "Equipo (JWT)", "gerencia": "Solo gerencia",
          "reportes": "Token de reporte", "crm": "Equipo (JWT)", "cliente": "Cliente / CAPTCHA", "asistente": "Libre (límite por IP)"}


def main() -> None:
    esquema = app.openapi()
    filas = []
    for ruta, ops in esquema["paths"].items():
        for metodo, op in ops.items():
            grupo = (op.get("tags") or ["—"])[0]
            desc = (op.get("description") or op.get("summary") or "").strip().split("\n")[0]
            filas.append(f"| {grupo} | {metodo.upper()} | `{ruta}` | {ACCESO.get(grupo, '—')} | {desc} |")
    md = ["# Endpoints de la API (generado)", "",
          f"{len(filas)} endpoints, generados de `src/` con `python tools/listar_endpoints.py`. "
          "Detalle, ejemplos y esquemas: [api_referencia.pdf](api_referencia.pdf). En la app: `/docs`.", "",
          "| Grupo | Método | Ruta | Acceso | Descripción |", "| --- | --- | --- | --- | --- |", *filas, ""]
    (RAIZ / "docs" / "api.md").write_text("\n".join(md), encoding="utf-8")
    print(f"docs/api.md: {len(filas)} endpoints")


if __name__ == "__main__":
    main()
