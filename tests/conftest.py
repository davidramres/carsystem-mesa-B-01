import os
import sys
import tempfile
from pathlib import Path

import pytest

# Entorno aislado ANTES de importar la app: base temporal, sin Gemini ni Make reales.
_TMP = Path(tempfile.mkdtemp(prefix="carsystem_test_"))
os.environ.update({
    "CARSYSTEM_DB": str(_TMP / "test.db"),
    "CARSYSTEM_RESPALDOS": str(_TMP / "respaldos"),
    "SECRET_KEY": "clave-de-pruebas-solo-para-pytest-0123456789",
    "ADMIN_USER": "gerencia@test.local",
    "ADMIN_PASS": "GerenciaPrueba2026!x",
    "ASESOR_USER": "asesor@test.local",
    "ASESOR_PASS": "AsesorPrueba2026!x",
    "GEMINI_API_KEY": "",
    "MAKE_WEBHOOK_URL": "",
    "REPORTES_TOKEN": "",
    "CARSYSTEM_PROGRAMADOR": "0",
    "CARSYSTEM_ANTIBOT": "1",
    "ANTIBOT_MIN_MS": "0",
    "TURNSTILE_SITE_KEY": "",
    "TURNSTILE_SECRET_KEY": "",
})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from src.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _reiniciar_limites():
    from src import main
    main._peticiones.clear()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        # Como un navegador: pide el desafío, marca "Soy humano" y envía el pase en cada petición.
        desafio = c.get("/api/antibot/config").json()["desafio"]
        pase = c.post("/api/antibot/verificar", json={"desafio": desafio, "casilla": True}).json()["pase"]
        c.headers["X-Humano"] = pase
        yield c


def captcha_valido(respuesta: str = "7", vencido: bool = False) -> dict:
    """Desafío con respuesta conocida (el real solo guarda el hash). Devuelve los campos para el login."""
    import secrets
    from datetime import timedelta
    from src import captcha
    from src.database import ahora, conectar
    cid = secrets.token_urlsafe(16)
    vence = ahora() + timedelta(seconds=-5 if vencido else 120)
    con = conectar()
    with con:
        con.execute("INSERT INTO captchas (id, respuesta_hash, expira_en, usado) VALUES (?, ?, ?, 0)",
                    (cid, captcha._hash(cid, respuesta), vence.isoformat()))
    con.close()
    return {"captcha_id": cid, "captcha_respuesta": respuesta}


def _token(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password, **captcha_valido()})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def gerencia(client):
    return _token(client, "gerencia@test.local", "GerenciaPrueba2026!x")


@pytest.fixture(scope="session")
def asesor(client):
    return _token(client, "asesor@test.local", "AsesorPrueba2026!x")


@pytest.fixture
def solicitud():
    return {
        "nombre": "Cliente Prueba", "correo": "cliente@ejemplo.com", "tipo_cliente": "particular",
        "canal": "Web", "sku": "FI-601", "cantidad": 1, "acepta_ley_1581": True,
        "autoriza_seguimiento": True, "codigo_campana": "WA-CMP01",
    }
