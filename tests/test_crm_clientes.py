"""CRM (vendedor/gerente) y portal del cliente (cuenta + carrito)."""
from datetime import date, timedelta

import pytest

from conftest import captcha_valido

from src.crm import proxima_accion, relacion

REGISTRO = {"nombre": "Taller Las Palmas", "correo": "palmas@ejemplo.com", "password": "ClaveSegura2026",
            "tipo_cliente": "taller_credito", "canal_preferido": "WhatsApp", "acepta_ley_1581": True,
            "autoriza_seguimiento": True}


@pytest.fixture(scope="module")
def cliente(client):
    r = client.post("/api/clientes/registro", json={**REGISTRO, **captcha_valido()})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


# ---------------------------------------------------------------- cuentas de cliente
def test_registro_exige_ley_1581_y_clave_fuerte(client):
    assert client.post("/api/clientes/registro", json={**dict(REGISTRO, correo="x1@ejemplo.com", acepta_ley_1581=False), **captcha_valido()}).status_code == 422
    assert client.post("/api/clientes/registro", json={**dict(REGISTRO, correo="x2@ejemplo.com", password="1234567890"), **captcha_valido()}).status_code == 422


def test_registro_duplicado_y_login(client, cliente):
    assert client.post("/api/clientes/registro", json={**REGISTRO, **captcha_valido()}).status_code == 409
    r = client.post("/api/clientes/login", json={"email": REGISTRO["correo"], "password": REGISTRO["password"], **captcha_valido()})
    assert r.status_code == 200 and r.json()["rol"] == "cliente"
    assert client.post("/api/clientes/login", json={"email": REGISTRO["correo"], "password": "incorrecta123", **captcha_valido()}).status_code == 401
    perfil = client.get("/api/clientes/yo", headers=cliente).json()
    assert perfil["tipo_cliente"] == "taller_credito" and "password_hash" not in perfil


def test_cliente_no_entra_a_endpoints_internos(client, cliente):
    for metodo, ruta in [("get", "/api/asesor/cotizaciones"), ("get", "/api/admin/rfm"), ("get", "/api/crm/clientes"),
                         ("get", "/api/crm/pipeline"), ("get", "/api/auditoria")]:
        assert getattr(client, metodo)(ruta, headers=cliente).status_code == 401, ruta
    assert client.put("/api/admin/referencias/FR-101/precio", json={"precio_lista": 1}, headers=cliente).status_code == 401


def test_personal_no_usa_endpoints_de_cliente(client, asesor):
    assert client.get("/api/clientes/yo", headers=asesor).status_code == 401


def test_carrito_cotiza_cada_linea_con_reglas(client, cliente):
    r = client.post("/api/clientes/carrito/cotizar", headers=cliente, json={
        "items": [{"sku": "FR-102", "cantidad": 1}, {"sku": "MO-201", "cantidad": 2}], "canal": "WhatsApp",
        "codigo_campana": "WA-CMP03"})
    assert r.status_code == 201, r.text
    d = r.json()
    assert len(d["lineas"]) == 2 and all(l["rama"] == "A" for l in d["lineas"])
    assert d["total_cotizado"] == sum(l["total"] for l in d["lineas"])
    assert any("taller_credito" in regla for l in d["lineas"] for regla in l["reglas"])
    mias = client.get("/api/clientes/mis-cotizaciones", headers=cliente).json()
    assert {m["carrito_id"] for m in mias} == {d["carrito_id"]}


def test_carrito_valida_entradas(client, cliente):
    assert client.post("/api/clientes/carrito/cotizar", headers=cliente, json={"items": []}).status_code == 422
    assert client.post("/api/clientes/carrito/cotizar", headers=cliente,
                       json={"items": [{"sku": "FR-101", "cantidad": 1}, {"sku": "FR-101", "cantidad": 2}]}).status_code == 422
    assert client.post("/api/clientes/carrito/cotizar", headers=cliente, json={"items": [{"sku": "ZZ-999", "cantidad": 1}]}).status_code == 404
    assert client.post("/api/clientes/carrito/cotizar", json={"items": [{"sku": "FR-101", "cantidad": 1}]}).status_code == 401


def test_cliente_se_da_de_baja_desde_su_cuenta(client, cliente):
    assert client.put("/api/clientes/seguimiento", headers=cliente, json={"autoriza": False}).json()["autoriza_seguimiento"] is False
    assert client.get("/api/clientes/yo", headers=cliente).json()["autoriza_seguimiento"] is False
    client.put("/api/clientes/seguimiento", headers=cliente, json={"autoriza": True})


def test_cuenta_sobre_correo_anonimo_no_muestra_historial_previo(client, solicitud):
    client.post("/api/cotizaciones", json=dict(solicitud, correo="previo@ejemplo.com"))
    r = client.post("/api/clientes/registro", json={**dict(REGISTRO, correo="previo@ejemplo.com"), **captcha_valido()})
    assert r.status_code == 201
    mias = client.get("/api/clientes/mis-cotizaciones", headers={"Authorization": "Bearer " + r.json()["access_token"]}).json()
    assert mias == []


# ---------------------------------------------------------------- CRM
def test_relacion_y_recorrido_por_segmento():
    hoy = date(2026, 12, 1)
    assert relacion([], hoy)["etapa"] == "prospecto"
    rel = relacion([hoy - timedelta(days=90), hoy - timedelta(days=60), hoy - timedelta(days=30)], hoy)
    assert rel["intervalo_dias"] == 30 and rel["etapa"] == "activo"
    vencida = relacion([hoy - timedelta(days=100), hoy - timedelta(days=80)], hoy)
    assert vencida["etapa"] == "en_riesgo"
    assert "Recompra vencida" in proxima_accion("taller_recurrente", vencida, True, 0, hoy)
    assert "cupo" in proxima_accion("taller_credito", vencida, True, 0, hoy)
    assert "Sin autorización" in proxima_accion("taller_recurrente", vencida, False, 0, hoy)
    assert relacion([hoy - timedelta(days=200)], hoy)["etapa"] == "inactivo"


def test_lista_y_ficha_360(client, asesor, gerencia):
    lista = client.get("/api/crm/clientes", headers=asesor).json()
    assert len(lista["clientes"]) >= 12 and set(lista["por_etapa"]) == {"prospecto", "nuevo", "activo", "en_riesgo", "inactivo"}
    c001 = client.get("/api/crm/clientes/C001", headers=asesor).json()
    tipos = {e["tipo"] for e in c001["linea_de_tiempo"]}
    assert {"cotizacion_historica", "venta"} <= tipos and c001["proxima_accion"]
    assert "rfm" not in c001  # RFM solo para gerencia
    assert "password_hash" not in c001["cliente"]
    assert client.get("/api/crm/clientes/C001", headers=gerencia).json()["rfm"]["grupo"]
    filtrado = client.get("/api/crm/clientes", params={"q": "x' OR 1=1 --"}, headers=asesor).json()
    assert filtrado["clientes"] == []


def test_actividades_tareas_y_baja(client, asesor):
    url = "/api/crm/clientes/C004/actividades"
    assert client.post(url, json={"tipo": "tarea", "descripcion": "Llamar por recompra"}, headers=asesor).status_code == 422
    manana = (date.today() + timedelta(days=1)).isoformat()
    r = client.post(url, json={"tipo": "tarea", "descripcion": "Llamar por recompra de rótulas", "vence": manana}, headers=asesor)
    assert r.status_code == 201
    tareas = client.get("/api/crm/tareas", headers=asesor).json()
    assert any(t["id"] == r.json()["id"] for t in tareas["manuales"])
    assert client.post(f"/api/crm/actividades/{r.json()['id']}/completar", headers=asesor).status_code == 200
    assert client.post(f"/api/crm/actividades/{r.json()['id']}/completar", headers=asesor).status_code == 404

    assert client.post(url, json={"tipo": "llamada", "descripcion": "Cliente no quiere más mensajes",
                                  "resultado": "pidio_baja"}, headers=asesor).status_code == 201
    ficha = client.get("/api/crm/clientes/C004", headers=asesor).json()
    assert ficha["autoriza_seguimiento"] is False and ficha["cliente"]["seguimiento_baja_fecha"]
    assert any(e["tipo"] == "actividad" for e in ficha["linea_de_tiempo"])
    assert client.post(url, json={"tipo": "nota", "descripcion": "otra", "cotizacion_codigo": "W99999"}, headers=asesor).status_code == 422


def test_pipeline(client, asesor):
    p = client.get("/api/crm/pipeline", headers=asesor).json()
    ids = [c["id"] for c in p["columnas"]]
    assert ids == ["por_responder", "respondida", "en_seguimiento", "ganada", "perdida"]
    assert p["probabilidad_historica"] == pytest.approx(0.4583, abs=1e-4)
    assert sum(len(c["tarjetas"]) for c in p["columnas"]) > 0
    assert p["valor_ponderado"] == pytest.approx(p["valor_abierto"] * p["probabilidad_historica"], rel=1e-3)
