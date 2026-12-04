"""Control de bots: sin pase de humano no se cotiza ni se usa el asistente; los formularios con contraseña usan el CAPTCHA."""
import pytest

from src import antibot

PROTEGIDOS = [
    ("/api/cotizaciones", {"nombre": "Bot", "correo": "bot@example.com", "tipo_cliente": "particular", "canal": "Web",
                           "sku": "FI-601", "cantidad": 1, "acepta_ley_1581": True}),
    ("/api/asistente/chat", {"mensajes": [{"rol": "cliente", "texto": "hola"}]}),
]


def _sin_pase(client):
    return {k: v for k, v in client.headers.items() if k.lower() != "x-humano"}


@pytest.mark.parametrize("ruta, cuerpo", PROTEGIDOS, ids=[r for r, _ in PROTEGIDOS])
def test_sin_pase_se_rechaza(client, ruta, cuerpo):
    r = client.post(ruta, json=cuerpo, headers={"X-Humano": ""})
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "humano_requerido"
    r = client.post(ruta, json=cuerpo, headers={"X-Humano": "pase.falso.inventado"})
    assert r.status_code == 403


def test_catalogo_y_reportes_siguen_abiertos(client):
    assert client.get("/api/catalogo", headers={"X-Humano": ""}).status_code == 200
    assert client.get("/api/reportes/kpis", headers={"X-Humano": ""}).status_code == 200


def _desafio(client):
    cfg = client.get("/api/antibot/config").json()
    assert cfg["modo"] == "local" and cfg["sitekey"] is None
    return cfg["desafio"]


def test_trampa_y_casilla(client):
    d = _desafio(client)
    assert client.post("/api/antibot/verificar", json={"desafio": d, "casilla": True, "trampa": "http://spam"}).status_code == 400
    assert client.post("/api/antibot/verificar", json={"desafio": d, "casilla": False}).status_code == 400
    assert client.post("/api/antibot/verificar", json={"desafio": "desafio.falso.inventado", "casilla": True}).status_code == 400
    assert client.post("/api/antibot/verificar", json={"desafio": d, "casilla": True}).status_code == 200


def test_demasiado_rapido_es_bot(client, monkeypatch):
    monkeypatch.setenv("ANTIBOT_MIN_MS", "60000")
    d = _desafio(client)
    assert client.post("/api/antibot/verificar", json={"desafio": d, "casilla": True}).status_code == 400


def test_pase_de_humano_no_sirve_como_sesion(client):
    pase = client.headers["X-Humano"]
    assert client.get("/api/asesor/cotizaciones", headers={"Authorization": "Bearer " + pase}).status_code == 401


def test_modo_turnstile_verifica_en_el_servidor(client, monkeypatch):
    monkeypatch.setenv("TURNSTILE_SITE_KEY", "sitio-de-prueba")
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "secreto-de-prueba")
    llamadas = []

    def falso(token, secreto, ip):
        llamadas.append((token, secreto))
        return token == "token-valido"

    monkeypatch.setattr(antibot, "verificar_turnstile", falso)
    cfg = client.get("/api/antibot/config").json()
    assert cfg["modo"] == "turnstile" and cfg["sitekey"] == "sitio-de-prueba"
    d = cfg["desafio"]
    # La casilla local no basta en modo Turnstile.
    assert client.post("/api/antibot/verificar", json={"desafio": d, "casilla": True}).status_code == 400
    assert client.post("/api/antibot/verificar", json={"desafio": d, "turnstile": "token-falso"}).status_code == 400
    assert client.post("/api/antibot/verificar", json={"desafio": d, "turnstile": "token-valido"}).status_code == 200
    assert ("token-valido", "secreto-de-prueba") in llamadas


CON_CONTRASENA = [
    ("/api/clientes/registro", {"nombre": "Bot", "correo": "bot3@example.com", "password": "ClaveBot20261",
                                "tipo_cliente": "particular", "acepta_ley_1581": True}),
    ("/api/clientes/login", {"email": "bot@example.com", "password": "x"}),
    ("/api/auth/login", {"email": "gerencia@test.local", "password": "x"}),
]


@pytest.mark.parametrize("ruta, cuerpo", CON_CONTRASENA, ids=[r for r, _ in CON_CONTRASENA])
def test_formularios_con_contrasena_piden_captcha_no_pase(client, ruta, cuerpo):
    """Integración Laura + David: una sola verificación por formulario. Sin pase de humano no hay 403, pero sin
    CAPTCHA la API responde 400 antes de revisar la contraseña."""
    r = client.post(ruta, json=cuerpo, headers={"X-Humano": ""})
    assert r.status_code == 400 and "CAPTCHA" in r.json()["detail"]
