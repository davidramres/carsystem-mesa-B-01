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


def _con_pase_humano() -> set[tuple[str, str]]:
    """Rutas que exigen el pase "Soy humano" (dependencia requiere_humano de src/antibot.py)."""
    from fastapi.routing import APIRoute
    from src.antibot import requiere_humano

    def usa(dep) -> bool:
        return dep.call is requiere_humano or any(usa(d) for d in dep.dependencies)

    def rutas(lista, prefijo=""):
        # FastAPI 0.16x guarda cada include_router como un envoltorio (original_router) en lugar de copiar las rutas.
        for r in lista:
            if isinstance(r, APIRoute):
                yield prefijo + r.path if not r.path.startswith(prefijo) else r.path, r
            elif hasattr(r, "original_router"):
                sub = r.original_router
                yield from rutas(sub.routes, prefijo + getattr(sub, "prefix", ""))

    return {(ruta, m.lower()) for ruta, r in rutas(app.routes) if usa(r.dependant) for m in r.methods}


def main() -> None:
    esquema = app.openapi()
    humano = _con_pase_humano()
    filas = []
    for ruta, ops in esquema["paths"].items():
        for metodo, op in ops.items():
            grupo = (op.get("tags") or ["—"])[0]
            desc = (op.get("description") or op.get("summary") or "").strip().split("\n")[0]
            acceso = ACCESO.get(grupo, "—")
            if (ruta, metodo) in humano:
                acceso = "Pase \"Soy humano\" + límite por IP"
            elif ruta in ("/api/auth/login", "/api/clientes/login", "/api/clientes/registro"):
                acceso = "CAPTCHA de un solo uso + límite"
            elif ruta.startswith("/api/antibot"):
                acceso = "Libre (entrega el pase)"
            filas.append(f"| {grupo} | {metodo.upper()} | `{ruta}` | {acceso} | {desc} |")
    md = ["# Endpoints de la API (generado)", "",
          f"{len(filas)} endpoints, generados de `src/` con `python tools/listar_endpoints.py`. "
          "Detalle, ejemplos y esquemas: [api_referencia.pdf](api_referencia.pdf) (Hito 3, Laura; los endpoints "
          "`/api/antibot/*` se agregaron después y están aquí y en `/docs`). En la app: `/docs`.", "",
          "| Grupo | Método | Ruta | Acceso | Descripción |", "| --- | --- | --- | --- | --- |", *filas, ""]
    (RAIZ / "docs" / "api.md").write_text("\n".join(md), encoding="utf-8")
    print(f"docs/api.md: {len(filas)} endpoints")


if __name__ == "__main__":
    main()
