"""Control de bots ("Soy humano") para los formularios públicos.

Tres capas:
1. Desafío firmado por el servidor + tiempo mínimo: el pase solo se entrega si pasaron al menos ANTIBOT_MIN_MS
   desde que la página pidió el desafío (un bot que llama directo a la API tiene que esperar y gastar cupo).
2. Trampa invisible (honeypot): un campo oculto que una persona nunca llena; si llega con texto, se rechaza.
3. Casilla "Soy humano":
   - Con TURNSTILE_SITE_KEY y TURNSTILE_SECRET_KEY en .env: widget de Cloudflare Turnstile verificado en el servidor.
   - Sin claves (modo local, por ejemplo la copia del jurado sin internet): casilla propia.
Quien pasa recibe un "pase de humano" firmado (JWT, 30 min) que el navegador envía en el encabezado X-Humano.
Sin pase, la API rechaza cotizar y usar el asistente (403 humano_requerido): formularios abiertos al público donde
importa no frenar al cliente.
Los formularios con contraseña (ingreso del equipo, ingreso y registro de clientes) usan en su lugar el CAPTCHA de
un solo uso de src/captcha.py (Laura Vélez, Hito 3), que es más estricto. Las dos capas comparten las claves de
Cloudflare Turnstile cuando se publica.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import timedelta

import httpx
import jwt
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .database import ahora
from .security import _algoritmo, _clave_jwt

log = logging.getLogger("carsystem")
router = APIRouter(prefix="/api/antibot", tags=["público"])

PASE_MINUTOS = 30
_VERIFICAR_TURNSTILE = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def activo() -> bool:
    return os.getenv("CARSYSTEM_ANTIBOT", "1") != "0"


def _min_ms() -> int:
    try:
        return max(0, int(os.getenv("ANTIBOT_MIN_MS", "1500")))
    except ValueError:
        return 1500


def _claves_turnstile() -> tuple[str, str] | None:
    sitio = (os.getenv("TURNSTILE_SITE_KEY") or "").strip()
    secreto = (os.getenv("TURNSTILE_SECRET_KEY") or "").strip()
    return (sitio, secreto) if sitio and secreto else None


def _firmar(payload: dict, minutos: int) -> str:
    momento = ahora()
    datos = {**payload, "iat_ms": int(momento.timestamp() * 1000),
             "exp": int((momento + timedelta(minutes=minutos)).timestamp()), "jti": secrets.token_hex(8)}
    return jwt.encode(datos, _clave_jwt(), algorithm=_algoritmo())


def _leer(token: str, tipo: str) -> dict | None:
    try:
        datos = jwt.decode(token, _clave_jwt(), algorithms=[_algoritmo()])
    except jwt.PyJWTError:
        return None
    return datos if datos.get("tipo") == tipo else None


class VerificacionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    desafio: str = Field(min_length=10, max_length=1000)
    casilla: bool = False
    turnstile: str | None = Field(default=None, max_length=4096)
    trampa: str | None = Field(default=None, max_length=200)   # campo oculto: debe llegar vacío


def _rechazo() -> HTTPException:
    # Mismo mensaje para todas las causas: no le decimos al bot qué capa lo detuvo.
    return HTTPException(400, "No pudimos verificar que eres humano. Intenta de nuevo.")


def verificar_turnstile(token: str, secreto: str, ip: str | None) -> bool:
    try:
        r = httpx.post(_VERIFICAR_TURNSTILE, data={"secret": secreto, "response": token, "remoteip": ip or ""}, timeout=8.0)
        return r.json().get("success") is True
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Turnstile no respondió (%s)", type(e).__name__)
        return False


@router.get("/config")
def configuracion():
    """El navegador pide esto al abrir la verificación: modo, clave pública de Turnstile (si hay) y un desafío firmado."""
    claves = _claves_turnstile()
    return {"activo": activo(), "modo": "turnstile" if claves else "local",
            "sitekey": claves[0] if claves else None, "min_ms": _min_ms(), "pase_minutos": PASE_MINUTOS,
            "desafio": _firmar({"tipo": "desafio"}, 60)}


@router.post("/verificar")
def verificar(datos: VerificacionIn, request: Request):
    from .main import limitar
    limitar(request, limite=10, grupo="antibot")
    desafio = _leer(datos.desafio, "desafio")
    if desafio is None or datos.trampa:
        raise _rechazo()
    transcurrido = int(ahora().timestamp() * 1000) - int(desafio["iat_ms"])
    if transcurrido < _min_ms():
        raise _rechazo()
    claves = _claves_turnstile()
    if claves:
        ip = request.client.host if request.client else None
        if not datos.turnstile or not verificar_turnstile(datos.turnstile, claves[1], ip):
            raise _rechazo()
    elif not datos.casilla:
        raise _rechazo()
    return {"pase": _firmar({"tipo": "humano"}, PASE_MINUTOS), "expira_en_s": PASE_MINUTOS * 60}


def requiere_humano(x_humano: str | None = Header(default=None, alias="X-Humano")) -> None:
    """Dependencia para los endpoints públicos sensibles."""
    if not activo():
        return
    if not x_humano or _leer(x_humano, "humano") is None:
        raise HTTPException(403, {"codigo": "humano_requerido", "mensaje": "Confirma que eres humano para continuar."})
