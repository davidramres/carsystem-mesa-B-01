"""CAPTCHA del portal de ingreso (equipo y clientes).

- Proveedor `local` (por defecto): desafío aritmético en SVG para probar en Docker o local sin internet.
  La respuesta solo se guarda como SHA-256; caduca (CAPTCHA_SEGUNDOS, 120 por defecto) y es de UN solo uso,
  incluso si se responde mal. Un bot podría leer el SVG: es un control para la demo, no para producción.
- Proveedor `turnstile` (publicación): Cloudflare Turnstile, verificado en el servidor con TURNSTILE_SECRET_KEY
  (la misma clave que usa el control "Soy humano" de src/antibot.py; TURNSTILE_SECRET se acepta como nombre antiguo).
  Si falta el secreto, el ingreso se rechaza (falla cerrado). No existe opción para desactivarlo.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta

import httpx
from fastapi import HTTPException

from .database import ahora, conectar

_URL_TURNSTILE = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def proveedor() -> str:
    p = (os.getenv("CAPTCHA_PROVEEDOR") or "local").strip().lower()
    return "turnstile" if p == "turnstile" else "local"


def segundos_validez() -> int:
    try:
        return max(30, min(600, int(os.getenv("CAPTCHA_SEGUNDOS", "120"))))
    except ValueError:
        return 120


def configuracion() -> dict:
    p = proveedor()
    return {"proveedor": p, "site_key": (os.getenv("TURNSTILE_SITE_KEY") or "") if p == "turnstile" else None}


def _hash(cid: str, respuesta: str) -> str:
    return hashlib.sha256(f"{cid}:{respuesta.strip()}".encode()).hexdigest()


def _svg(texto: str) -> str:
    rnd = secrets.SystemRandom()
    partes = ['<svg xmlns="http://www.w3.org/2000/svg" width="180" height="56" viewBox="0 0 180 56">',
              '<rect width="180" height="56" rx="8" fill="#f1f5f9"/>']
    for _ in range(7):
        partes.append(f'<line x1="{rnd.randint(0, 180)}" y1="{rnd.randint(0, 56)}" x2="{rnd.randint(0, 180)}" '
                      f'y2="{rnd.randint(0, 56)}" stroke="#94a3b8" stroke-width="1"/>')
    x = 14
    for ch in texto:
        partes.append(f'<text x="{x}" y="{rnd.randint(33, 42)}" font-family="monospace" font-size="26" fill="#0f172a" '
                      f'transform="rotate({rnd.randint(-15, 15)} {x} 30)">{ch}</text>')
        x += 20
    partes.append("</svg>")
    return "".join(partes)


def crear() -> dict:
    """Crea un desafío local. Nunca devuelve la respuesta."""
    if proveedor() != "local":
        raise HTTPException(400, "El CAPTCHA local está deshabilitado; use el proveedor configurado")
    rnd = secrets.SystemRandom()
    a, b = rnd.randint(2, 19), rnd.randint(2, 9)
    cid = secrets.token_urlsafe(16)
    vence = ahora() + timedelta(seconds=segundos_validez())
    con = conectar()
    try:
        with con:
            con.execute("DELETE FROM captchas WHERE expira_en < ?", ((ahora() - timedelta(hours=1)).isoformat(),))
            con.execute("INSERT INTO captchas (id, respuesta_hash, expira_en, usado) VALUES (?, ?, ?, 0)",
                        (cid, _hash(cid, str(a + b)), vence.isoformat()))
    finally:
        con.close()
    imagen = "data:image/svg+xml;base64," + base64.b64encode(_svg(f"{a}+{b}=?").encode()).decode()
    return {"proveedor": "local", "captcha_id": cid, "imagen": imagen, "expira_en": vence.isoformat(timespec="seconds")}


def _validar_local(cid: str | None, respuesta: str | None) -> None:
    if not cid or respuesta is None or not respuesta.strip():
        raise HTTPException(400, "Resuelva el CAPTCHA")
    con = conectar()
    try:
        with con:
            fila = con.execute("SELECT respuesta_hash, expira_en FROM captchas WHERE id = ?", (cid,)).fetchone()
            if fila is None:
                raise HTTPException(400, "CAPTCHA inválido; solicite uno nuevo")
            # Un solo uso: se consume antes de comparar, también si la respuesta es incorrecta.
            if con.execute("UPDATE captchas SET usado = 1 WHERE id = ? AND usado = 0", (cid,)).rowcount != 1:
                raise HTTPException(400, "CAPTCHA ya utilizado; solicite uno nuevo")
    finally:
        con.close()
    if datetime.fromisoformat(fila["expira_en"]) < ahora():
        raise HTTPException(400, "CAPTCHA vencido; solicite uno nuevo")
    if not hmac.compare_digest(fila["respuesta_hash"], _hash(cid, respuesta)):
        raise HTTPException(400, "CAPTCHA incorrecto")


def _validar_turnstile(token: str | None, ip: str | None) -> None:
    secreto = (os.getenv("TURNSTILE_SECRET_KEY") or os.getenv("TURNSTILE_SECRET") or "").strip()
    if not secreto:
        raise HTTPException(503, "CAPTCHA no configurado en el servidor")
    if not token:
        raise HTTPException(400, "Resuelva el CAPTCHA")
    try:
        r = httpx.post(_URL_TURNSTILE, data={"secret": secreto, "response": token, "remoteip": ip or ""}, timeout=8.0)
        ok = r.status_code == 200 and r.json().get("success") is True
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "No se pudo verificar el CAPTCHA; intente de nuevo")
    if not ok:
        raise HTTPException(400, "CAPTCHA rechazado")


def verificar(captcha_id: str | None, captcha_respuesta: str | None, captcha_token: str | None, ip: str | None) -> None:
    """Se llama en cada login antes de revisar la contraseña. Lanza HTTPException si no pasa."""
    if proveedor() == "turnstile":
        _validar_turnstile(captcha_token, ip)
    else:
        _validar_local(captcha_id, captcha_respuesta)
