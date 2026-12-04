"""CAPTCHA del ingreso (Hito 3): válido, incorrecto, vencido y reutilizado, en el ingreso del equipo y del cliente."""
import pytest

from conftest import captcha_valido

EQUIPO = {"email": "asesor@test.local", "password": "AsesorPrueba2026!x"}
LOGIN_EQUIPO = "/api/auth/login"


def test_config_y_desafio_no_revelan_la_respuesta(client):
    assert client.get("/api/auth/captcha/config").json() == {"proveedor": "local", "site_key": None}
    c = client.get("/api/auth/captcha").json()
    assert c["imagen"].startswith("data:image/svg+xml;base64,") and c["captcha_id"] and c["expira_en"]
    assert not {"respuesta", "captcha_respuesta", "respuesta_hash"} & set(c)


def test_portal_login_sirve_la_pagina_con_captcha(client):
    r = client.get("/login")
    assert r.status_code == 200 and "captcha.js" in r.text
    assert client.get("/captcha.js").status_code == 200


def test_captcha_valido_permite_ingresar(client):
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | captcha_valido())
    assert r.status_code == 200 and r.json()["rol"] == "asesor"


def test_sin_captcha_se_rechaza(client):
    r = client.post(LOGIN_EQUIPO, json=EQUIPO)
    assert r.status_code == 400 and "CAPTCHA" in r.json()["detail"]


def test_captcha_incorrecto(client):
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | captcha_valido() | {"captcha_respuesta": "8"})
    assert r.status_code == 400 and "incorrecto" in r.json()["detail"]


def test_captcha_vencido(client):
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | captcha_valido(vencido=True))
    assert r.status_code == 400 and "vencido" in r.json()["detail"]


def test_captcha_reutilizado_aunque_sea_correcto(client):
    cap = captcha_valido()
    assert client.post(LOGIN_EQUIPO, json=EQUIPO | cap).status_code == 200
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | cap)
    assert r.status_code == 400 and "ya utilizado" in r.json()["detail"]


def test_respuesta_incorrecta_consume_el_desafio(client):
    cap = captcha_valido()
    client.post(LOGIN_EQUIPO, json=EQUIPO | cap | {"captcha_respuesta": "1"})
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | cap)
    assert r.status_code == 400 and "ya utilizado" in r.json()["detail"]


def test_captcha_inexistente(client):
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | {"captcha_id": "no-existe", "captcha_respuesta": "7"})
    assert r.status_code == 400


def test_captcha_fallido_no_revela_si_la_clave_era_correcta(client):
    """El CAPTCHA se valida antes de la contraseña: con un desafío inválido no se sabe nada de la clave."""
    buena = client.post(LOGIN_EQUIPO, json=EQUIPO | captcha_valido(vencido=True))
    mala = client.post(LOGIN_EQUIPO, json={"email": EQUIPO["email"], "password": "otra-clave-123"} | captcha_valido(vencido=True))
    assert buena.status_code == mala.status_code == 400 and buena.json() == mala.json()


def test_ingreso_de_cliente_tambien_exige_captcha(client):
    from test_crm_clientes import REGISTRO
    registro = REGISTRO | {"correo": "captcha.cliente@ejemplo.com"}
    assert client.post("/api/clientes/registro", json=registro | captcha_valido()).status_code == 201
    datos = {"email": registro["correo"], "password": registro["password"]}
    assert client.post("/api/clientes/login", json=datos).status_code == 400
    assert client.post("/api/clientes/login", json=datos | captcha_valido(vencido=True)).status_code == 400
    r = client.post("/api/clientes/login", json=datos | captcha_valido())
    assert r.status_code == 200 and r.json()["rol"] == "cliente"


def test_turnstile_sin_secreto_falla_cerrado(client, monkeypatch):
    monkeypatch.setenv("CAPTCHA_PROVEEDOR", "turnstile")
    monkeypatch.delenv("TURNSTILE_SECRET", raising=False)
    assert client.get("/api/auth/captcha/config").json()["proveedor"] == "turnstile"
    assert client.get("/api/auth/captcha").status_code == 400          # el local queda deshabilitado
    r = client.post(LOGIN_EQUIPO, json=EQUIPO | {"captcha_token": "x"})
    assert r.status_code == 503


def test_registro_de_cliente_exige_captcha(client):
    """Crear cuenta entrega una sesión: sin CAPTCHA válido no se crea nada."""
    from test_crm_clientes import REGISTRO
    datos = REGISTRO | {"correo": "registro.captcha@ejemplo.com"}
    assert client.post("/api/clientes/registro", json=datos).status_code == 400
    assert client.post("/api/clientes/registro", json=datos | captcha_valido(vencido=True)).status_code == 400
    r = client.post("/api/clientes/registro", json=datos | captcha_valido())
    assert r.status_code == 201 and r.json()["rol"] == "cliente"
