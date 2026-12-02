"""Cliente HTTP hacia el webhook de Make (correos al cliente y avisos al asesor).

Se ejecuta en segundo plano (BackgroundTasks): la respuesta al cliente no espera a Make.
Cada envío queda registrado en la tabla `mensajes` (enviado / simulado / error).
"""
from __future__ import annotations

import logging
import os

import httpx

from ..database import ahora_iso, conectar

log = logging.getLogger("carsystem")
_URL_EJEMPLO = "https://hook.us1.make.com/tu_webhook_aqui"


def _url_webhook() -> str | None:
    url = (os.getenv("MAKE_WEBHOOK_URL") or "").strip()
    if not url or url == _URL_EJEMPLO:
        return None
    if not url.startswith("https://"):
        log.warning("MAKE_WEBHOOK_URL debe usar HTTPS; no se envía.")
        return None
    return url


def enviar_evento(tipo: str, payload: dict, cotizacion_id: int | None = None, version_ab: str | None = None) -> str:
    """Envía el evento a Make y lo registra. Devuelve el estado del envío."""
    url = _url_webhook()
    cuerpo = {"tipo": tipo, "enviado_en": ahora_iso(), **payload}
    if url is None:
        estado, detalle = "simulado", "MAKE_WEBHOOK_URL no configurada (modo local)"
    else:
        try:
            r = httpx.post(url, json=cuerpo, timeout=10.0)
            estado = "enviado" if r.status_code < 300 else "error"
            detalle = f"HTTP {r.status_code}"
        except httpx.HTTPError as e:
            estado, detalle = "error", type(e).__name__
    con = conectar()
    try:
        with con:
            con.execute(
                "INSERT INTO mensajes (cotizacion_id, tipo, version_ab, estado_envio, detalle, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (cotizacion_id, tipo, version_ab, estado, detalle, ahora_iso()),
            )
    finally:
        con.close()
    if estado == "error":
        log.warning("Make: fallo al enviar %s (%s)", tipo, detalle)
    return estado
