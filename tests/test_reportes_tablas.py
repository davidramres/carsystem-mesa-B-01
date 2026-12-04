"""Reportes por tabla para Power BI: completos, sin datos personales y con el mismo token que /kpis."""
import pytest

ESPERADO = {"productos": 12, "cotizaciones_historicas": 96, "interacciones": 204, "pqr": 10, "publicaciones": 22}
PERSONALES = {"nombre", "correo", "telefono", "contacto", "password_hash", "descripcion", "cliente_nombre", "cliente_correo"}


def test_lista_de_tablas(client):
    tablas = client.get("/api/reportes/tablas").json()["tablas"]
    assert set(tablas) == {"productos", "clientes", "cotizaciones_historicas", "ventas", "interacciones", "pqr",
                           "campanas", "publicaciones"}


@pytest.mark.parametrize("nombre", ["productos", "clientes", "cotizaciones_historicas", "ventas", "interacciones",
                                    "pqr", "campanas", "publicaciones"])
def test_tabla_sin_datos_personales(client, nombre):
    filas = client.get(f"/api/reportes/tablas/{nombre}").json()
    assert filas, nombre
    prohibidas = PERSONALES - {"nombre"} if nombre == "campanas" else PERSONALES   # nombre de la campaña, no de una persona
    assert not prohibidas & set(filas[0]), f"{nombre} expone {prohibidas & set(filas[0])}"
    if nombre in ESPERADO:
        assert len(filas) == ESPERADO[nombre]


def test_cifras_del_caso_en_los_reportes(client):
    prod = client.get("/api/reportes/tablas/productos").json()
    assert sum(p["stock_registrado_hoja"] for p in prod) == 284
    hist = client.get("/api/reportes/tablas/cotizaciones_historicas").json()
    assert sum(1 for h in hist if h["estado"] == "Ganada") == 44
    ventas = client.get("/api/reportes/tablas/ventas").json()
    assert sum(1 for v in ventas if v["origen"] == "expediente") == 44
    assert client.get("/api/reportes/tablas/clientes").json()[0]["cliente_id"].startswith("C")


def test_tabla_inexistente_y_sin_inyeccion(client):
    assert client.get("/api/reportes/tablas/usuarios").status_code == 404
    assert client.get("/api/reportes/tablas/productos;DROP TABLE ventas").status_code == 404
    assert len(client.get("/api/reportes/tablas/ventas").json()) >= 44


def test_mismo_token_que_kpis(client, monkeypatch):
    monkeypatch.setenv("REPORTES_TOKEN", "token-de-prueba-123")
    assert client.get("/api/reportes/tablas/productos").status_code == 401
    assert client.get("/api/reportes/tablas").status_code == 401
    r = client.get("/api/reportes/tablas/productos", headers={"X-Reporte-Token": "token-de-prueba-123"})
    assert r.status_code == 200 and len(r.json()) == 12


def test_con_token_activo_el_panel_lee_indicadores_con_su_sesion(client, monkeypatch, asesor):
    """Con REPORTES_TOKEN encendido, la pestaña Indicadores (sesión del equipo) sigue funcionando."""
    monkeypatch.setenv("REPORTES_TOKEN", "token-de-prueba-123")
    assert client.get("/api/reportes/resumen").status_code == 401
    assert client.get("/api/reportes/resumen", headers={"X-Reporte-Token": "otro"}).status_code == 401
    assert client.get("/api/reportes/resumen", headers={"Authorization": "Bearer falso.token.x"}).status_code == 401
    assert client.get("/api/reportes/resumen", headers=asesor).status_code == 200
    assert client.get("/api/reportes/resumen", headers={"X-Reporte-Token": "token-de-prueba-123"}).status_code == 200


def test_token_de_reporte_solo_en_el_encabezado(client, monkeypatch):
    """El token en la dirección se rechaza: quedaría escrito en los registros del servidor."""
    monkeypatch.setenv("REPORTES_TOKEN", "token-de-prueba-123")
    assert client.get("/api/reportes/kpis", params={"token": "token-de-prueba-123"}).status_code == 401
    assert client.get("/api/reportes/kpis", headers={"X-Reporte-Token": "token-de-prueba-123"}).status_code == 200
