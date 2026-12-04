"""Cliente HTTP hacia el webhook de Make (correos al cliente y avisos al asesor).

Se ejecuta en segundo plano (BackgroundTasks): la respuesta al cliente no espera a Make.
Cada envío queda registrado en la tabla `mensajes` (enviado / simulado / error).
"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from html import escape

import httpx

from ..database import ahora, ahora_iso, conectar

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


def _cop(valor) -> str:
    return "$" + f"{int(valor or 0):,}".replace(",", ".")


def _fila(etiqueta: str, valor: str) -> str:
    return f"<tr><td style='padding:4px 12px 4px 0;color:#475569'>{escape(etiqueta)}</td><td><strong>{escape(valor)}</strong></td></tr>"


def _plantilla(titulo: str, cuerpo: str, enlace_baja: str | None) -> str:
    baja = (f"<p style='font-size:12px;color:#64748b'>¿No quieres más mensajes de seguimiento? "
            f"<a href='{escape(enlace_baja, quote=True)}'>Darme de baja</a></p>") if enlace_baja else ""
    return (f"<div style='font-family:Segoe UI,Arial,sans-serif;max-width:560px;color:#0f172a'>"
            f"<h2 style='color:#0F294A;margin:0 0 12px'>Carsystem 360 · {escape(titulo)}</h2>{cuerpo}"
            f"<p style='font-size:12px;color:#64748b'>Precios en pesos colombianos (COP). Respuesta generada por el sistema "
            f"de cotización de Carsystem.</p>{baja}</div>")


def componer_correo(tipo: str, p: dict) -> dict:
    """La API arma el correo completo; Make solo lo envía (escenario de 2 módulos: webhook -> correo).
    Devuelve correo_para / asunto / cuerpo_html. Si no hay destinatario, Make no envía nada (filtro)."""
    equipo = (os.getenv("CORREO_EQUIPO") or "").strip()
    if tipo in ("cotizacion_automatica", "respuesta_asesor"):
        filas = (_fila("Producto", f"{p.get('producto')} ({p.get('sku')}) × {p.get('cantidad')}")
                 + _fila("Precio unitario", _cop(p.get("precio_unitario"))) + _fila("Total", _cop(p.get("total")))
                 + _fila("Vigente hasta", str(p.get("vigencia_hasta") or "")))
        intro = escape(p.get("mensaje") or "Esta es tu cotización, calculada con tus condiciones de cliente.")
        cuerpo = (f"<p>Hola {escape(str(p.get('cliente_nombre') or ''))},</p><p>{intro}</p><table>{filas}</table>"
                  + (f"<p style='font-size:12px;color:#475569'>Condiciones aplicadas: {escape(' · '.join(p.get('reglas') or []))}</p>"
                     if p.get("reglas") else ""))
        return {"correo_para": p.get("cliente_correo"), "asunto": f"Tu cotización {p.get('codigo')} · Carsystem",
                "cuerpo_html": _plantilla(f"Cotización {p.get('codigo')}", cuerpo, p.get("enlace_baja"))}
    if tipo == "recordatorio":
        cuerpo = (f"<p>Hola {escape(str(p.get('cliente_nombre') or ''))},</p><p>{escape(p.get('mensaje') or '')}</p>"
                  f"<table>{_fila('Total cotizado', _cop(p.get('total')))}{_fila('Vigente hasta', str(p.get('vigencia_hasta') or ''))}</table>")
        return {"correo_para": p.get("cliente_correo"), "asunto": f"Tu cotización {p.get('codigo')} sigue vigente",
                "cuerpo_html": _plantilla("Recordatorio", cuerpo, p.get("enlace_baja"))}
    if tipo == "aviso_asesor":
        producto = "{} × {}".format(p.get("producto"), p.get("cantidad"))
        cuerpo = (f"<p>Nueva solicitud <strong>{escape(str(p.get('codigo')))}</strong> sin existencias.</p><table>"
                  + _fila("Producto", producto) + _fila("Urgencia (IA)", str(p.get("urgencia")))
                  + "</table><p>Revísala en la Bandeja del panel y confirma el borrador.</p>")
        return {"correo_para": equipo or None, "asunto": f"[{p.get('urgencia')}] Solicitud {p.get('codigo')} en la bandeja",
                "cuerpo_html": _plantilla("Bandeja del vendedor", cuerpo, None)}
    if tipo == "alerta_roas":
        filas = "".join(_fila(f"{c['campana_id']} · {c['nombre']}", f"ROAS {c['roas']}") for c in p.get("campanas") or [])
        cuerpo = (f"<p>{len(p.get('campanas') or [])} campaña(s) con ROAS por debajo de {p.get('roas_minimo')}.</p>"
                  f"<table>{filas}</table>")
        return {"correo_para": equipo or None, "asunto": "Alerta de ROAS · Carsystem",
                "cuerpo_html": _plantilla("Alerta de ROAS", cuerpo, None)}
    return {"correo_para": None, "asunto": None, "cuerpo_html": None}


# Eventos que son la respuesta de la cotización al cliente (no avisos internos ni recordatorios).
EVENTOS_RESPUESTA_CLIENTE = ("cotizacion_automatica", "respuesta_asesor")


def _registrar_respuesta_cliente(con, cotizacion_id: int, estado: str, momento) -> None:
    """Guarda el estado del envío al cliente y, la primera vez que sale (enviado o simulado), el tiempo desde la
    solicitud hasta esa primera respuesta enviada. Un reintento posterior no cambia la primera marca."""
    con.execute("UPDATE cotizaciones SET estado_envio_cliente = ? WHERE id = ?", (estado, cotizacion_id))
    if estado not in ("enviado", "simulado"):
        return
    fila = con.execute("SELECT fecha_solicitud, fecha_primer_envio FROM cotizaciones WHERE id = ?", (cotizacion_id,)).fetchone()
    if fila is None or fila["fecha_primer_envio"]:
        return
    segundos = round((momento - datetime.fromisoformat(fila["fecha_solicitud"])).total_seconds(), 3)
    con.execute("UPDATE cotizaciones SET fecha_primer_envio = ?, segundos_primer_envio = ? WHERE id = ? AND fecha_primer_envio IS NULL",
                (momento.isoformat(timespec="milliseconds"), segundos, cotizacion_id))


def enviar_evento(tipo: str, payload: dict, cotizacion_id: int | None = None, version_ab: str | None = None) -> str:
    """Envía el evento a Make y lo registra. Devuelve el estado del envío."""
    url = _url_webhook()
    cuerpo = {"tipo": tipo, "enviado_en": ahora_iso(), **payload, **componer_correo(tipo, payload)}
    if url is None:
        estado, detalle = "simulado", "MAKE_WEBHOOK_URL no configurada (modo local)"
    else:
        try:
            r = httpx.post(url, json=cuerpo, timeout=10.0)
            estado = "enviado" if r.status_code < 300 else "error"
            detalle = f"HTTP {r.status_code}"
        except httpx.HTTPError as e:
            estado, detalle = "error", type(e).__name__
    momento = ahora()
    con = conectar()
    try:
        with con:
            con.execute(
                "INSERT INTO mensajes (cotizacion_id, tipo, version_ab, estado_envio, detalle, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (cotizacion_id, tipo, version_ab, estado, detalle, momento.isoformat(timespec="milliseconds")),
            )
            if cotizacion_id and tipo in EVENTOS_RESPUESTA_CLIENTE:
                _registrar_respuesta_cliente(con, cotizacion_id, estado, momento)
    finally:
        con.close()
    if estado == "error":
        log.warning("Make: fallo al enviar %s (%s)", tipo, detalle)
    return estado
