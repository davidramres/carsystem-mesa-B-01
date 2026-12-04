"""Campañas de Girletza integradas: cada enlace de las piezas queda asociado a su campaña y la página es segura."""
import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src" / "static"


@pytest.mark.parametrize("codigo, campana", [("WA-TALL01", "TALL-01"), ("IG-PART01", "PART-01"),
                                             ("WA-EXPR01", "EXPR-01"), ("WA-LAN01", "LAN-01")])
def test_enlaces_de_las_piezas_se_atribuyen(client, solicitud, codigo, campana):
    d = client.post("/api/cotizaciones", json=dict(solicitud, correo=f"{campana.lower()}@example.com",
                                                   codigo_campana=codigo)).json()
    fila = next(r for r in client.get("/api/reportes/kpis").json() if r["cotizacion_id"] == d["codigo"])
    assert fila["campana_id"] == campana and fila["codigo_campana"] == codigo


def test_pagina_de_campanas_coherente_y_segura(client):
    r = client.get("/campanas.html")
    assert r.status_code == 200 and "content-security-policy" in r.headers
    html = r.text
    # Solo scripts propios o los que la CSP ya permite; nada de innerHTML ni almacenamiento de datos personales.
    for src in re.findall(r'<script[^>]+src="([^"]+)"', html):
        assert src.startswith("/") or src.startswith("https://cdn.tailwindcss.com"), src
    assert "innerHTML" not in html and "localStorage" not in html
    # Enlaces con código de campaña que el sistema reconoce, y la meta oficial coherente con los parámetros.
    for codigo in ("WA-TALL01", "IG-PART01", "WA-EXPR01", "WA-LAN01"):
        assert f"/?c={codigo}" in html
    assert "Meta oficial del MVP" in html and "meta_tasa_cierre" in html
    for img in re.findall(r'src="(/img/[^"]+)"', html):
        assert client.get(img).status_code == 200, img


def test_logo_en_todas_las_paginas(client):
    for pagina in ("/", "/cuenta.html", "/login.html", "/dashboard.html", "/privacidad.html", "/campanas.html"):
        html = client.get(pagina).text
        assert "/img/logo_carsystem.png" in html and "/img/favicon.png" in html, pagina
