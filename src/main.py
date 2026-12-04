"""API FastAPI de Carsystem 360 + frontend estático.

La API es la única puerta a SQLite: el frontend solo llama a /api/*.
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
import re
import secrets
import sqlite3
import statistics
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import ahora, ahora_iso, conectar, get_db, init_db, registrar_auditoria
from .models import (
    AprobarBorrador, CierreIn, ConocimientoIn, LoginIn, ParametroIn, PrecioIn, SolicitudCotizacion, StockIn,
    MOTIVOS_GANADA, MOTIVOS_PERDIDA,
)
from .security import (
    autenticar, crear_respaldo, crear_token, crear_token_baja, equipo, leer_token, limpiar_fallos,
    registrar_fallo, restaurar_respaldo, solo_gerencia, usuario_actual, verificar_bloqueo,
)
from . import antibot, asistente, captcha, clientes, crm, reportes_tablas
from .antibot import requiere_humano
from .crm import calcular_rfm
from .services import ai_service
from .services.make_service import enviar_evento
from .services.precios import calcular_precio, piso_por_margen, validar_margen, vigencia

STATIC = Path(__file__).resolve().parent / "static"
log = logging.getLogger("carsystem")


async def _programador_recordatorios():
    """Cada 20 s envía por Make los recordatorios que ya cumplieron el plazo (parámetro plazo_recordatorio_minutos)."""
    while True:
        try:
            await asyncio.to_thread(procesar_recordatorios_automaticos)
        except Exception as e:  # el programador nunca debe tumbar la API
            log.warning("Programador de recordatorios: %s", type(e).__name__)
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    tarea = None
    if os.getenv("CARSYSTEM_PROGRAMADOR", "1") != "0":
        tarea = asyncio.create_task(_programador_recordatorios())
    yield
    if tarea:
        tarea.cancel()


app = FastAPI(
    title="Carsystem 360 API",
    version="1.0.0",
    description="MVP para reducir el tiempo de respuesta en la venta. La API es la única puerta a la base.",
    lifespan=lifespan,
)


# Política de contenido: solo se cargan scripts propios (archivos .js, ninguno en línea), Tailwind (CDN) y Cloudflare
# Turnstile; nada de terceros en marcos, formularios ni conexiones. Un script inyectado en la página no se ejecuta.
# 'unsafe-inline' queda solo en estilos porque Tailwind CDN los inyecta; el frontend nunca usa innerHTML.
_CSP = ("default-src 'self'; script-src 'self' https://cdn.tailwindcss.com https://challenges.cloudflare.com; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' https://challenges.cloudflare.com; "
        "frame-src https://challenges.cloudflare.com; object-src 'none'; base-uri 'self'; form-action 'self'; "
        "frame-ancestors 'none'")
# /docs (Swagger) tiene un script en línea propio de FastAPI: solo esa página conserva 'unsafe-inline'.
# /docs (Swagger de FastAPI) carga sus archivos desde jsDelivr.
_CSP_DOCS = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
             "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
             "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def cabeceras_seguridad(request: Request, call_next):
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    respuesta.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    respuesta.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    respuesta.headers["Content-Security-Policy"] = (
        _CSP_DOCS if request.url.path in ("/docs", "/redoc", "/docs/oauth2-redirect") else _CSP)
    if request.url.scheme == "https":  # detrás de la plataforma con HTTPS (uvicorn --proxy-headers)
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        respuesta.headers["Cache-Control"] = "no-store"
    elif "Cache-Control" not in respuesta.headers:
        # Frontend: el navegador siempre revalida con el servidor (ETag → 304 si no cambió). Sin esto, tras una
        # actualización podía mezclar un index.html nuevo con un app.js viejo de su caché y romper la página.
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


# ---------------------------------------------------------------- utilidades
def cargar_params(con: sqlite3.Connection) -> dict[str, str]:
    return {r["clave"]: r["valor"] for r in con.execute("SELECT clave, valor FROM parametros")}


_CAMPANA = re.compile(r"([A-Za-z]{2,5})-?(\d{1,3})$")


def resolver_campana(con: sqlite3.Connection, codigo: str | None) -> str | None:
    """?c=WA-CMP01 -> CMP-01 (si existe). El código crudo siempre se guarda aparte."""
    if not codigo:
        return None
    m = _CAMPANA.search(codigo.upper())
    if not m:
        return None
    candidato = f"{m.group(1)}-{int(m.group(2)):02d}"
    fila = con.execute("SELECT campana_id FROM campanas WHERE campana_id = ?", (candidato,)).fetchone()
    return fila["campana_id"] if fila else None


_peticiones: dict[str, deque] = defaultdict(deque)
_lock_rl = threading.Lock()


def limitar(request: Request, limite: int = 20, ventana: int = 60, grupo: str = "cotizar") -> None:
    """Límite simple por IP y grupo de endpoints públicos (evita abuso y costos de IA)."""
    ip = request.client.host if request.client else "?"
    t = time.time()
    with _lock_rl:
        cola = _peticiones[grupo + "|" + ip]
        while cola and t - cola[0] > ventana:
            cola.popleft()
        if len(cola) >= limite:
            raise HTTPException(429, "Demasiadas solicitudes. Intenta en un minuto.")
        cola.append(t)


def segundos_entre(inicio_iso: str, fin: datetime) -> float:
    return round((fin - datetime.fromisoformat(inicio_iso)).total_seconds(), 3)


def fmt_fecha(iso: str | None) -> str:
    if not iso:
        return ""
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %I:%M %p")


def _cotizacion(con: sqlite3.Connection, cot_id: int) -> sqlite3.Row:
    fila = con.execute(
        """SELECT c.*, cl.nombre AS cliente_nombre, cl.correo AS cliente_correo,
                  cl.autoriza_seguimiento, cl.seguimiento_baja_fecha,
                  r.producto, r.categoria, r.stock, r.costo, r.precio_lista
           FROM cotizaciones c
           JOIN clientes cl ON cl.cliente_id = c.cliente_id
           JOIN referencias r ON r.sku = c.sku
           WHERE c.id = ?""",
        (cot_id,),
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Cotización no encontrada")
    return fila


def _upsert_cliente(con: sqlite3.Connection, sol: SolicitudCotizacion) -> str:
    segmento = "Particular" if sol.tipo_cliente == "particular" else "Taller"
    condicion = "Crédito" if sol.tipo_cliente == "taller_credito" else "Contado"
    existente = con.execute("SELECT cliente_id FROM clientes WHERE correo = ?", (sol.correo,)).fetchone()
    momento = ahora_iso()
    if existente:
        con.execute(
            """UPDATE clientes SET autoriza_tratamiento_datos = 'Sí', fecha_consentimiento = ?,
                   autoriza_seguimiento = ?, seguimiento_baja_fecha = CASE WHEN ? = 1 THEN NULL ELSE seguimiento_baja_fecha END
               WHERE cliente_id = ?""",
            (momento, int(sol.autoriza_seguimiento), int(sol.autoriza_seguimiento), existente["cliente_id"]),
        )
        return existente["cliente_id"]
    cliente_id = "CW" + secrets.token_hex(3).upper()
    con.execute(
        """INSERT INTO clientes (cliente_id, nombre, segmento, canal_preferido, condicion_pago, fecha_registro,
               correo, autoriza_tratamiento_datos, fecha_consentimiento, autoriza_seguimiento, origen)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'Sí', ?, ?, 'web')""",
        (cliente_id, sol.nombre, segmento, sol.canal, condicion, momento[:10], sol.correo, momento,
         int(sol.autoriza_seguimiento)),
    )
    return cliente_id


def _url_base(request: Request | None) -> str:
    configurada = (os.getenv("PUBLIC_BASE_URL") or "").strip()
    if configurada:
        return configurada.rstrip("/") + "/"
    return str(request.base_url) if request is not None else "http://localhost:8000/"


def _enlace_baja(request: Request | None, cliente_id: str) -> str:
    return _url_base(request) + "api/seguimiento/baja?t=" + crear_token_baja(cliente_id)


# ---------------------------------------------------------------- públicos
@app.get("/api/salud", tags=["público"])
def salud():
    return {"estado": "ok", "hora": ahora_iso()}


@app.get("/api/catalogo", tags=["público"])
def catalogo(
    marca: str | None = Query(None, max_length=40, description="Marca del vehículo (ej. Chevrolet)"),
    linea: str | None = Query(None, max_length=40, description="Línea o modelo (ej. Sail)"),
    anio: int | None = Query(None, ge=1980, le=2030, description="Año del vehículo"),
    categoria: str | None = Query(None, max_length=40),
    con: sqlite3.Connection = Depends(get_db),
):
    filas = con.execute(
        """SELECT r.sku, r.producto, r.categoria, r.marca, r.especificacion, r.garantia_meses,
                  r.precio_lista, r.stock, r.tiempo_reposicion_dias, r.compatibilidad
           FROM referencias r
           WHERE (? IS NULL OR r.categoria = ?)
             AND EXISTS (
               SELECT 1 FROM compatibilidad c WHERE c.sku = r.sku AND (
                 c.marca_vehiculo = 'Varios' OR (
                   (? IS NULL OR c.marca_vehiculo = ? COLLATE NOCASE)
                   AND (? IS NULL OR instr(lower(c.linea), lower(?)) > 0)
                   AND (? IS NULL OR ((c.anio_desde IS NULL OR c.anio_desde <= ?) AND (c.anio_hasta IS NULL OR c.anio_hasta >= ?)))
                 )))
           ORDER BY r.categoria, r.sku""",
        (categoria, categoria, marca, marca, linea, linea, anio, anio, anio),
    ).fetchall()
    compat: dict[str, list] = defaultdict(list)
    for c in con.execute("SELECT sku, marca_vehiculo, linea, anio_desde, anio_hasta, nota FROM compatibilidad ORDER BY id"):
        compat[c["sku"]].append(dict(c))
    return [
        {**dict(f), "disponible": f["stock"] > 0, "compatibilidades": compat[f["sku"]]}
        for f in filas
    ]


@app.get("/api/catalogo/filtros", tags=["público"])
def filtros(con: sqlite3.Connection = Depends(get_db)):
    lineas: dict[str, list[str]] = defaultdict(list)
    for c in con.execute(
        "SELECT DISTINCT marca_vehiculo, linea FROM compatibilidad WHERE marca_vehiculo <> 'Varios' ORDER BY marca_vehiculo, linea"
    ):
        lineas[c["marca_vehiculo"]].append(c["linea"])
    categorias = [r["categoria"] for r in con.execute("SELECT DISTINCT categoria FROM referencias ORDER BY categoria")]
    rango = con.execute("SELECT MIN(anio_desde), MAX(anio_hasta) FROM compatibilidad").fetchone()
    return {"marcas": sorted(lineas), "lineas": lineas, "categorias": categorias, "anio_min": rango[0], "anio_max": rango[1]}


from dataclasses import dataclass as _dataclass


@_dataclass
class DatosCotizacion:
    cliente_id: str
    nombre: str
    correo: str
    autoriza_seguimiento: bool
    tipo_cliente: str
    canal: str
    sku: str
    cantidad: int
    vehiculo: str | None = None
    observaciones: str | None = None
    codigo_campana: str | None = None
    carrito_id: str | None = None


def registrar_cotizacion(con: sqlite3.Connection, d: DatosCotizacion, request: Request, bg: BackgroundTasks) -> dict:
    """Núcleo común (formulario anónimo y carrito): Rama A con precio por reglas o Rama B a la bandeja."""
    inicio = ahora()
    ref = con.execute("SELECT * FROM referencias WHERE sku = ?", (d.sku,)).fetchone()
    if ref is None:
        raise HTTPException(404, f"Referencia {d.sku} no encontrada")
    params = cargar_params(con)
    campana_id = resolver_campana(con, d.codigo_campana)
    rama = "A" if ref["stock"] >= d.cantidad else "B"

    ia = None
    if rama == "B":
        base = [dict(b) for b in con.execute("SELECT pregunta, respuesta FROM base_conocimiento")]
        caso = {  # solo datos técnicos del caso (control 5)
            "sku": ref["sku"], "producto": ref["producto"], "categoria": ref["categoria"],
            "compatibilidad": ref["compatibilidad"], "cantidad": d.cantidad,
            "tiempo_reposicion_dias": ref["tiempo_reposicion_dias"], "segmento": d.tipo_cliente,
            "canal": d.canal, "vehiculo": d.vehiculo, "observaciones": d.observaciones,
        }
        ia = ai_service.analizar_caso(caso, base)

    with con:
        cur = con.execute(
            """INSERT INTO cotizaciones (cliente_id, sku, cantidad, canal, segmento, vehiculo, observaciones,
                   codigo_campana, campana_id, version_ab, rama, estado, fecha_solicitud, carrito_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'A', ?, 'pendiente_asesor', ?, ?)""",
            (d.cliente_id, d.sku, d.cantidad, d.canal, d.tipo_cliente, d.vehiculo, d.observaciones,
             d.codigo_campana, campana_id, rama, inicio.isoformat(timespec="milliseconds"), d.carrito_id),
        )
        cot_id = cur.lastrowid
        codigo = f"W{cot_id:05d}"
        version_ab = "A" if cot_id % 2 else "B"
        con.execute("UPDATE cotizaciones SET codigo = ?, version_ab = ? WHERE id = ?", (codigo, version_ab, cot_id))

        if rama == "A":
            precio = calcular_precio(ref["precio_lista"], ref["costo"], d.cantidad, d.tipo_cliente, params, inicio.date())
            fin = ahora()
            vence = vigencia(fin, params)
            seg = round((fin - inicio).total_seconds(), 3)
            con.execute(
                """UPDATE cotizaciones SET precio_lista_unit = ?, precio_unit = ?, descuento_pct = ?, reglas_aplicadas = ?,
                       total = ?, vigencia_hasta = ?, estado = 'respondida_auto', es_automatica = 1,
                       fecha_respuesta = ?, segundos_respuesta = ? WHERE id = ?""",
                (precio.precio_lista, precio.precio_unit, precio.descuento_pct, "; ".join(precio.reglas), precio.total,
                 vence.isoformat(timespec="seconds"), fin.isoformat(timespec="milliseconds"), seg, cot_id),
            )
            registrar_auditoria(con, None, "cotizacion_automatica", f"{codigo}: {d.sku} x{d.cantidad} -> {precio.total} COP")
        else:
            con.execute(
                """UPDATE cotizaciones SET urgencia_ia = ?, borrador_ia = ?, fuente_ia = ?, version_instrucciones_ia = ?
                   WHERE id = ?""",
                (ia.urgencia, ia.borrador, ia.fuente, ia.version, cot_id),
            )
            registrar_auditoria(con, None, "cotizacion_a_asesor", f"{codigo}: sin existencias, urgencia {ia.urgencia} ({ia.fuente})")

    if rama == "A":
        payload = {
            "codigo": codigo, "cliente_nombre": d.nombre, "cliente_correo": d.correo,
            "producto": ref["producto"], "sku": d.sku, "cantidad": d.cantidad,
            "precio_unitario": precio.precio_unit, "total": precio.total,
            "vigencia_hasta": fmt_fecha(vence.isoformat()), "reglas": precio.reglas,
            "enlace_baja": _enlace_baja(request, d.cliente_id) if d.autoriza_seguimiento else None,
        }
        bg.add_task(enviar_evento, "cotizacion_automatica", payload, cot_id, version_ab)
        return {
            "codigo": codigo, "rama": "A", "estado": "respondida_auto", "sku": d.sku, "producto": ref["producto"],
            "cantidad": d.cantidad, "precio_lista": precio.precio_lista, "precio_unitario": precio.precio_unit,
            "total": precio.total, "descuento_pct": precio.descuento_pct, "reglas": precio.reglas,
            "vigencia_hasta": vence.isoformat(timespec="seconds"), "segundos_respuesta": seg,
            "mensaje": "Tu cotización está lista. También te la enviamos por correo.",
        }

    bg.add_task(enviar_evento, "aviso_asesor",
                {"codigo": codigo, "producto": ref["producto"], "sku": d.sku, "cantidad": d.cantidad,
                 "urgencia": ia.urgencia}, cot_id, None)
    return {
        "codigo": codigo, "rama": "B", "estado": "pendiente_asesor", "sku": d.sku, "producto": ref["producto"],
        "cantidad": d.cantidad,
        "mensaje": "No tenemos existencias suficientes en este momento. Un asesor revisará tu solicitud y te "
                   "responderá por correo con precio y disponibilidad.",
    }


@app.post("/api/cotizaciones", status_code=201, tags=["público"], dependencies=[Depends(requiere_humano)])
def crear_cotizacion(sol: SolicitudCotizacion, request: Request, bg: BackgroundTasks,
                     con: sqlite3.Connection = Depends(get_db)):
    limitar(request)
    with con:
        cliente_id = _upsert_cliente(con, sol)
    datos = DatosCotizacion(cliente_id=cliente_id, nombre=sol.nombre, correo=sol.correo,
                            autoriza_seguimiento=sol.autoriza_seguimiento, tipo_cliente=sol.tipo_cliente, canal=sol.canal,
                            sku=sol.sku, cantidad=sol.cantidad, vehiculo=sol.vehiculo, observaciones=sol.observaciones,
                            codigo_campana=sol.codigo_campana)
    return registrar_cotizacion(con, datos, request, bg)


@app.get("/api/seguimiento/baja", response_class=HTMLResponse, tags=["público"])
def baja_seguimiento(t: str = Query(min_length=10, max_length=600), con: sqlite3.Connection = Depends(get_db)):
    datos = leer_token(t, "baja")
    with con:
        con.execute("UPDATE clientes SET autoriza_seguimiento = 0, seguimiento_baja_fecha = ? WHERE cliente_id = ?",
                    (ahora_iso(), datos["sub"]))
        registrar_auditoria(con, None, "baja_seguimiento", f"Cliente {datos['sub']} se dio de baja del seguimiento")
    return HTMLResponse("<!doctype html><meta charset='utf-8'><title>Baja</title>"
                        "<p style='font-family:sans-serif'>Listo: no te enviaremos más mensajes de seguimiento.</p>")


# ---------------------------------------------------------------- autenticación
@app.get("/api/auth/captcha/config", tags=["auth"])
def captcha_config():
    return captcha.configuracion()


@app.get("/api/auth/captcha", tags=["auth"])
def nuevo_captcha(request: Request):
    limitar(request, limite=30, grupo="captcha")
    return captcha.crear()


@app.get("/login", include_in_schema=False)
def pagina_login():
    return FileResponse(STATIC / "login.html")


@app.post("/api/auth/login", tags=["auth"])
def login(datos: LoginIn, request: Request):
    ip = request.client.host if request.client else "?"
    clave_bloqueo = f"{datos.email}|{ip}"
    verificar_bloqueo(clave_bloqueo)
    captcha.verificar(datos.captcha_id, datos.captcha_respuesta, datos.captcha_token, ip)
    usuario = autenticar(datos.email, datos.password)
    if usuario is None:
        registrar_fallo(clave_bloqueo)
        raise HTTPException(401, "Correo o contraseña incorrectos")
    limpiar_fallos(clave_bloqueo)
    return {"access_token": crear_token(usuario["id"], usuario["email"], usuario["rol"]),
            "token_type": "bearer", "rol": usuario["rol"], "email": usuario["email"]}


@app.get("/api/auth/yo", tags=["auth"])
def yo(usuario: dict = Depends(usuario_actual)):
    return usuario


# ---------------------------------------------------------------- asesor
_FILTROS_ESTADO = {
    "pendientes": ("pendiente_asesor",),
    "respondidas": ("respondida_auto", "respondida_asesor"),
    "cerradas": ("ganada", "perdida"),
}


@app.get("/api/asesor/cotizaciones", tags=["asesor"])
def listar_cotizaciones(grupo: str = Query("pendientes", pattern="^(pendientes|respondidas|cerradas)$"),
                        usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    estados = _FILTROS_ESTADO[grupo]
    estado_1, estado_2 = estados[0], estados[-1]
    filas = con.execute(
        """SELECT c.*, cl.nombre AS cliente_nombre, cl.correo AS cliente_correo, cl.autoriza_seguimiento,
                  cl.seguimiento_baja_fecha, r.producto, r.stock, r.costo, r.precio_lista,
                  (SELECT COUNT(*) FROM mensajes m WHERE m.cotizacion_id = c.id AND m.tipo = 'recordatorio') AS recordatorios
           FROM cotizaciones c JOIN clientes cl ON cl.cliente_id = c.cliente_id JOIN referencias r ON r.sku = c.sku
           WHERE c.estado IN (?, ?)
           ORDER BY CASE c.urgencia_ia WHEN 'Alta' THEN 0 WHEN 'Media' THEN 1 ELSE 2 END, c.id DESC LIMIT 200""",
        (estado_1, estado_2),
    ).fetchall()
    params = cargar_params(con)
    hoy = ahora().date()
    salida = []
    for f in filas:
        d = dict(f)
        d.pop("costo", None)
        if f["estado"] == "pendiente_asesor":
            p = calcular_precio(f["precio_lista"], f["costo"], f["cantidad"], f["segmento"], params, hoy)
            d["precio_sugerido"] = {"precio_unitario": p.precio_unit, "total": p.total, "reglas": p.reglas}
        salida.append(d)
    return {"cotizaciones": salida, "motivos_ganada": MOTIVOS_GANADA, "motivos_perdida": MOTIVOS_PERDIDA,
            "max_recordatorios": int(params.get("max_mensajes_seguimiento", 2))}


@app.post("/api/asesor/cotizaciones/{cot_id}/aprobar", tags=["asesor"])
def aprobar_borrador(cot_id: int, datos: AprobarBorrador, request: Request, bg: BackgroundTasks,
                     usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    cot = _cotizacion(con, cot_id)
    if cot["estado"] != "pendiente_asesor":
        raise HTTPException(409, "La cotización ya fue respondida")
    params = cargar_params(con)
    fin = ahora()
    # El precio lo calcula la API con las reglas; ni la IA ni el texto del asesor lo fijan.
    precio = calcular_precio(cot["precio_lista"], cot["costo"], cot["cantidad"], cot["segmento"], params, fin.date())
    vence = vigencia(fin, params)
    seg = segundos_entre(cot["fecha_solicitud"], fin)
    with con:
        cur = con.execute(
            """UPDATE cotizaciones SET estado = 'respondida_asesor', respuesta_final = ?, asesor_id = ?,
                   urgencia_ia = COALESCE(?, urgencia_ia), precio_lista_unit = ?, precio_unit = ?, descuento_pct = ?,
                   reglas_aplicadas = ?, total = ?, vigencia_hasta = ?, fecha_respuesta = ?, segundos_respuesta = ?
               WHERE id = ? AND estado = 'pendiente_asesor'""",
            (datos.respuesta_final, usuario["id"], datos.urgencia, precio.precio_lista, precio.precio_unit,
             precio.descuento_pct, "; ".join(precio.reglas), precio.total, vence.isoformat(timespec="seconds"),
             fin.isoformat(timespec="milliseconds"), seg, cot_id),
        )
        if cur.rowcount != 1:
            raise HTTPException(409, "La cotización ya fue respondida")
        registrar_auditoria(con, usuario["id"], "aprobar_borrador",
                            f"{cot['codigo']}: pendiente_asesor -> respondida_asesor, total {precio.total} COP")
    payload = {
        "codigo": cot["codigo"], "cliente_nombre": cot["cliente_nombre"], "cliente_correo": cot["cliente_correo"],
        "producto": cot["producto"], "sku": cot["sku"], "cantidad": cot["cantidad"], "mensaje": datos.respuesta_final,
        "precio_unitario": precio.precio_unit, "total": precio.total, "vigencia_hasta": fmt_fecha(vence.isoformat()),
        "enlace_baja": _enlace_baja(request, cot["cliente_id"]) if cot["autoriza_seguimiento"] else None,
    }
    bg.add_task(enviar_evento, "respuesta_asesor", payload, cot_id, cot["version_ab"])
    return {"ok": True, "codigo": cot["codigo"], "total": precio.total, "segundos_respuesta": seg}


@app.post("/api/asesor/cotizaciones/{cot_id}/cerrar", tags=["asesor"])
def cerrar_cotizacion(cot_id: int, datos: CierreIn, usuario: dict = Depends(equipo),
                      con: sqlite3.Connection = Depends(get_db)):
    cot = _cotizacion(con, cot_id)
    if cot["estado"] not in ("respondida_auto", "respondida_asesor"):
        raise HTTPException(409, "Solo se cierran cotizaciones ya respondidas al cliente")
    params = cargar_params(con)
    hoy = ahora().date()
    recordatorios = con.execute("SELECT COUNT(*) FROM mensajes WHERE cotizacion_id = ? AND tipo = 'recordatorio'",
                                (cot_id,)).fetchone()[0]
    try:
        with con:  # transacción atómica: estado + existencias + venta + auditoría, o nada
            cur = con.execute(
                """UPDATE cotizaciones SET estado = ?, motivo_cierre = ?, detalle_cierre = ?, fecha_cierre = ?,
                       asesor_id = COALESCE(asesor_id, ?), recuperada = ?, venta_cruzada = ?
                   WHERE id = ? AND estado IN ('respondida_auto', 'respondida_asesor')""",
                (datos.estado, datos.motivo_cierre, datos.detalle, ahora_iso(), usuario["id"],
                 int(datos.estado == "ganada" and recordatorios > 0), int(bool(datos.adicionales)), cot_id),
            )
            if cur.rowcount != 1:
                raise HTTPException(409, "La cotización cambió de estado; recarga la bandeja")
            registrar_auditoria(con, usuario["id"], "cierre_cotizacion",
                                f"{cot['codigo']}: {cot['estado']} -> {datos.estado} ({datos.motivo_cierre})")
            if datos.estado == "ganada":
                lineas = [(cot["sku"], cot["cantidad"], cot["precio_unit"])]
                for item in datos.adicionales:
                    ref = con.execute("SELECT precio_lista, costo FROM referencias WHERE sku = ?", (item.sku,)).fetchone()
                    if ref is None:
                        raise HTTPException(404, f"Referencia {item.sku} no existe")
                    p = calcular_precio(ref["precio_lista"], ref["costo"], item.cantidad, cot["segmento"], params, hoy)
                    con.execute("INSERT INTO cotizacion_adicionales (cotizacion_id, sku, cantidad, precio_unit) VALUES (?, ?, ?, ?)",
                                (cot_id, item.sku, item.cantidad, p.precio_unit))
                    lineas.append((item.sku, item.cantidad, p.precio_unit))
                valor = 0
                for sku, cantidad, precio_unit in lineas:
                    cur = con.execute("UPDATE referencias SET stock = stock - ? WHERE sku = ? AND stock >= ?",
                                      (cantidad, sku, cantidad))
                    if cur.rowcount != 1:
                        raise HTTPException(409, f"Existencias insuficientes de {sku}. Registra la reposición antes de cerrar como ganada.")
                    nuevo = con.execute("SELECT stock FROM referencias WHERE sku = ?", (sku,)).fetchone()[0]
                    registrar_auditoria(con, usuario["id"], "descuento_stock",
                                        f"{sku}: -{cantidad} por {cot['codigo']} (queda {nuevo})")
                    valor += cantidad * precio_unit
                con.execute(
                    "INSERT INTO ventas (venta_id, cotizacion_id, fecha, cliente_id, sku, cantidad, valor_cop, origen) VALUES (?, ?, ?, ?, ?, ?, ?, 'mvp')",
                    ("V-" + cot["codigo"], cot["codigo"], ahora_iso()[:10], cot["cliente_id"], cot["sku"], cot["cantidad"], valor),
                )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "No se pudo cerrar la cotización (conflicto de datos)")
    return {"ok": True, "codigo": cot["codigo"], "estado": datos.estado}


@app.post("/api/asesor/cotizaciones/{cot_id}/recordatorio", tags=["asesor"])
def enviar_recordatorio(cot_id: int, request: Request, bg: BackgroundTasks, usuario: dict = Depends(equipo),
                        con: sqlite3.Connection = Depends(get_db)):
    cot = _cotizacion(con, cot_id)
    if cot["estado"] not in ("respondida_auto", "respondida_asesor"):
        raise HTTPException(409, "Solo se recuerdan cotizaciones respondidas y abiertas")
    if not cot["autoriza_seguimiento"]:
        raise HTTPException(403, "El cliente no autorizó seguimiento o se dio de baja")
    params = cargar_params(con)
    maximo = int(params.get("max_mensajes_seguimiento", 2))
    enviados = con.execute("SELECT COUNT(*) FROM mensajes WHERE cotizacion_id = ? AND tipo = 'recordatorio'",
                           (cot_id,)).fetchone()[0]
    if enviados >= maximo:
        raise HTTPException(409, f"Ya se enviaron {enviados} recordatorios (máximo {maximo})")
    _enviar_recordatorio(con, cot, params, enviados + 1, maximo, usuario["id"], request)
    return {"ok": True, "enviados": enviados + 1, "maximo": maximo}


def _enviar_recordatorio(con: sqlite3.Connection, cot: sqlite3.Row, params: dict, numero: int, maximo: int,
                         usuario_id: int | None, request: Request | None) -> None:
    plantilla = params.get(f"recordatorio_texto_{cot['version_ab']}", "")
    texto = (plantilla.replace("{codigo}", cot["codigo"]).replace("{producto}", cot["producto"])
             .replace("{vigencia}", fmt_fecha(cot["vigencia_hasta"])))
    with con:
        registrar_auditoria(con, usuario_id, "recordatorio" if usuario_id else "recordatorio_automatico",
                            f"{cot['codigo']}: recordatorio {numero}/{maximo} versión {cot['version_ab']}")
    payload = {"codigo": cot["codigo"], "cliente_nombre": cot["cliente_nombre"], "cliente_correo": cot["cliente_correo"],
               "producto": cot["producto"], "total": cot["total"], "vigencia_hasta": fmt_fecha(cot["vigencia_hasta"]),
               "mensaje": texto, "version_ab": cot["version_ab"], "numero": numero, "maximo": maximo,
               "automatico": usuario_id is None, "enlace_baja": _enlace_baja(request, cot["cliente_id"])}
    # Se registra de inmediato para que el conteo del máximo no dependa de un envío en segundo plano.
    enviar_evento("recordatorio", payload, cot["id"], cot["version_ab"])


def procesar_recordatorios_automaticos() -> int:
    """Seguimiento automático: la API avisa a Make cuando una cotización respondida y abierta cumple el plazo
    (desde la respuesta o el último recordatorio), si el cliente lo autorizó y sin pasar del máximo.
    Para la prueba del jurado el plazo es 2 minutos (parámetro plazo_recordatorio_minutos)."""
    con = conectar()
    try:
        params = cargar_params(con)
        if params.get("recordatorio_automatico", "1") != "1":
            return 0
        plazo = float(params.get("plazo_recordatorio_minutos", 2))
        maximo = int(params.get("max_mensajes_seguimiento", 2))
        momento = ahora()
        candidatas = con.execute(
            """SELECT c.id, COUNT(m.id) AS enviados, MAX(m.timestamp) AS ultimo
               FROM cotizaciones c
               JOIN clientes cl ON cl.cliente_id = c.cliente_id
               LEFT JOIN mensajes m ON m.cotizacion_id = c.id AND m.tipo = 'recordatorio'
               WHERE c.estado IN ('respondida_auto', 'respondida_asesor') AND cl.autoriza_seguimiento = 1
                 AND c.vigencia_hasta IS NOT NULL
               GROUP BY c.id HAVING COUNT(m.id) < ?""",
            (maximo,),
        ).fetchall()
        enviados = 0
        for c in candidatas:
            cot = _cotizacion(con, c["id"])
            if datetime.fromisoformat(cot["vigencia_hasta"]) < momento:
                continue
            desde = datetime.fromisoformat(c["ultimo"] or cot["fecha_respuesta"])
            if (momento - desde).total_seconds() / 60 < plazo:
                continue
            _enviar_recordatorio(con, cot, params, c["enviados"] + 1, maximo, None, None)
            enviados += 1
        return enviados
    finally:
        con.close()


@app.get("/api/asesor/base-conocimiento", tags=["asesor"])
def ver_base(usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    return [dict(r) for r in con.execute("SELECT * FROM base_conocimiento ORDER BY id")]


# ---------------------------------------------------------------- gerencia
@app.get("/api/admin/referencias", tags=["gerencia"])
def admin_referencias(usuario: dict = Depends(solo_gerencia), con: sqlite3.Connection = Depends(get_db)):
    margen_min = float(cargar_params(con).get("margen_minimo", 0.25))
    salida = []
    for r in con.execute("SELECT * FROM referencias ORDER BY sku"):
        demanda_dia = r["unidades_vendidas_jul_sep"] / 92  # jul-sep = 92 días
        punto_reorden = math.ceil(demanda_dia * r["tiempo_reposicion_dias"]) + r["stock_minimo"]
        salida.append({
            **dict(r),
            "margen_actual": round((r["precio_lista"] - r["costo"]) / r["precio_lista"], 4),
            "precio_minimo_por_margen": piso_por_margen(r["costo"], margen_min),
            "punto_reorden": punto_reorden,
            "alerta_reorden": r["stock"] <= punto_reorden,
            "diferencia_hoja": r["stock"] - (r["stock_registrado_hoja"] or 0),
        })
    return salida


@app.put("/api/admin/referencias/{sku}/precio", tags=["gerencia"])
def cambiar_precio(sku: str, datos: PrecioIn, usuario: dict = Depends(solo_gerencia),
                   con: sqlite3.Connection = Depends(get_db)):
    ref = con.execute("SELECT precio_lista, costo FROM referencias WHERE sku = ?", (sku,)).fetchone()
    if ref is None:
        raise HTTPException(404, "Referencia no encontrada")
    piso = piso_por_margen(ref["costo"], float(cargar_params(con).get("margen_minimo", 0.25)))
    if datos.precio_lista < piso:
        raise HTTPException(422, f"El precio no respeta el margen mínimo. Mínimo permitido: {piso} COP")
    with con:
        con.execute("UPDATE referencias SET precio_lista = ? WHERE sku = ?", (datos.precio_lista, sku))
        registrar_auditoria(con, usuario["id"], "cambio_precio", f"{sku}: {ref['precio_lista']} -> {datos.precio_lista} COP")
    return {"ok": True, "sku": sku, "precio_lista": datos.precio_lista}


@app.put("/api/admin/referencias/{sku}/stock", tags=["gerencia"])
def ajustar_stock(sku: str, datos: StockIn, usuario: dict = Depends(solo_gerencia),
                  con: sqlite3.Connection = Depends(get_db)):
    ref = con.execute("SELECT stock FROM referencias WHERE sku = ?", (sku,)).fetchone()
    if ref is None:
        raise HTTPException(404, "Referencia no encontrada")
    with con:
        con.execute("UPDATE referencias SET stock = ? WHERE sku = ?", (datos.stock, sku))
        registrar_auditoria(con, usuario["id"], "ajuste_stock", f"{sku}: {ref['stock']} -> {datos.stock} ({datos.motivo})")
    return {"ok": True, "sku": sku, "stock": datos.stock}


_PARAM_FRACCION = {"margen_minimo", "desc_taller_recurrente", "desc_taller_credito", "desc_particular",
                   "desc_volumen", "descuento_max_total", "oferta_pct", "meta_tasa_cierre",
                   "meta_pct_automaticas", "meta_pct_con_canal", "meta_conversion_segmento", "meta_conversion_ab"}
# clave -> (mínimo, máximo)
_PARAM_ENTERO = {"volumen_min_unidades": (1, 1000), "vigencia_horas": (1, 720), "max_mensajes_seguimiento": (0, 2),
                 "recordatorio_automatico": (0, 1), "plazo_recordatorio_minutos": (1, 10080),
                 "meta_recuperadas": (0, 100000), "meta_ventas_cruzadas": (0, 100000),
                 "costo_maximo_por_venta": (0, 100_000_000)}
_PARAM_DECIMAL = {"meta_mediana_horas", "roas_minimo"}
_PARAM_FECHA = {"oferta_inicio", "oferta_fin"}


def _validar_parametro(clave: str, valor: str) -> str:
    try:
        if clave in _PARAM_FRACCION:
            v = float(valor)
            if clave == "margen_minimo":
                validar_margen(v)
            elif not 0 <= v <= 1:
                raise ValueError
            return str(v)
        if clave in _PARAM_ENTERO:
            v = int(valor)
            minimo, maximo = _PARAM_ENTERO[clave]
            if not minimo <= v <= maximo:
                raise ValueError
            return str(v)
        if clave in _PARAM_DECIMAL:
            v = float(valor)
            if v < 0:
                raise ValueError
            return str(v)
        if clave in _PARAM_FECHA:
            return date.fromisoformat(valor).isoformat()
    except ValueError:
        raise HTTPException(422, f"Valor inválido para {clave}")
    return valor


@app.get("/api/admin/parametros", tags=["gerencia"])
def ver_parametros(usuario: dict = Depends(solo_gerencia), con: sqlite3.Connection = Depends(get_db)):
    return [dict(r) for r in con.execute("SELECT * FROM parametros ORDER BY clave")]


@app.put("/api/admin/parametros/{clave}", tags=["gerencia"])
def cambiar_parametro(clave: str, datos: ParametroIn, usuario: dict = Depends(solo_gerencia),
                      con: sqlite3.Connection = Depends(get_db)):
    actual = con.execute("SELECT valor FROM parametros WHERE clave = ?", (clave,)).fetchone()
    if actual is None:
        raise HTTPException(404, "Parámetro no existe")
    valor = _validar_parametro(clave, datos.valor)
    with con:
        con.execute("UPDATE parametros SET valor = ? WHERE clave = ?", (valor, clave))
        registrar_auditoria(con, usuario["id"], "cambio_parametro", f"{clave}: {actual['valor']} -> {valor}")
    return {"ok": True, "clave": clave, "valor": valor}


@app.post("/api/admin/base-conocimiento", status_code=201, tags=["gerencia"])
def agregar_conocimiento(datos: ConocimientoIn, usuario: dict = Depends(solo_gerencia),
                         con: sqlite3.Connection = Depends(get_db)):
    with con:
        cur = con.execute("INSERT INTO base_conocimiento (pregunta, respuesta, categoria) VALUES (?, ?, ?)",
                          (datos.pregunta, datos.respuesta, datos.categoria))
        registrar_auditoria(con, usuario["id"], "base_conocimiento", f"Nueva pregunta #{cur.lastrowid}")
    return {"ok": True, "id": cur.lastrowid}


@app.get("/api/admin/rfm", tags=["gerencia"])
def cartera_rfm(usuario: dict = Depends(solo_gerencia), con: sqlite3.Connection = Depends(get_db)):
    return calcular_rfm(con)


@app.get("/api/auditoria", tags=["gerencia"])
def ver_auditoria(limite: int = Query(200, ge=1, le=2000), usuario: dict = Depends(solo_gerencia),
                  con: sqlite3.Connection = Depends(get_db)):
    return [dict(r) for r in con.execute(
        """SELECT a.id, a.timestamp, a.accion, a.detalle, a.usuario_id, COALESCE(u.email, 'sistema') AS usuario
           FROM auditoria a LEFT JOIN usuarios u ON u.id = a.usuario_id ORDER BY a.id DESC LIMIT ?""", (limite,))]


@app.get("/api/admin/backup", tags=["gerencia"])
def descargar_respaldo(usuario: dict = Depends(solo_gerencia), con: sqlite3.Connection = Depends(get_db)):
    ruta = crear_respaldo()
    with con:
        registrar_auditoria(con, usuario["id"], "respaldo", f"Respaldo descargado: {ruta.name}")
    return FileResponse(ruta, media_type="application/vnd.sqlite3", filename=ruta.name)


@app.post("/api/admin/restore", tags=["gerencia"])
async def restaurar(request: Request, usuario: dict = Depends(solo_gerencia)):
    """Cuerpo: el archivo .db en bruto (Content-Type: application/octet-stream)."""
    contenido = await request.body()
    try:
        previo = restaurar_respaldo(contenido)
    except ValueError as e:
        raise HTTPException(422, str(e))
    init_db()  # completa tablas o columnas nuevas si el respaldo es de una versión anterior
    con = conectar()
    try:
        with con:
            registrar_auditoria(con, usuario["id"], "restauracion",
                                f"Base restaurada ({len(contenido)} bytes). Respaldo previo: {previo.name}")
    finally:
        con.close()
    return {"ok": True, "respaldo_previo": previo.name}


# ---------------------------------------------------------------- reportes (Power BI)
def _verificar_token_reporte(request: Request) -> None:
    esperado = os.getenv("REPORTES_TOKEN", "")
    if not esperado:
        return
    # Solo en el encabezado: un token en la dirección (?token=) quedaría escrito en los registros del servidor.
    recibido = request.headers.get("X-Reporte-Token") or ""
    if recibido and secrets.compare_digest(recibido, esperado):
        return
    # La pestaña Indicadores del panel lee los mismos reportes con la sesión del equipo (asesor o gerencia).
    autorizacion = request.headers.get("Authorization", "")
    if autorizacion.lower().startswith("bearer "):
        try:
            usuario_actual(HTTPAuthorizationCredentials(scheme="Bearer", credentials=autorizacion[7:].strip()))
            return
        except HTTPException:
            pass
    raise HTTPException(401, "Token de reporte inválido")


def _segmento_historico(cliente: sqlite3.Row | None, recurrentes: set[str]) -> str | None:
    if cliente is None:
        return None
    if cliente["segmento"] == "Particular":
        return "particular"
    if (cliente["condicion_pago"] or "").startswith("Crédito"):
        return "taller_credito"
    return "taller_recurrente" if cliente["cliente_id"] in recurrentes else "taller_contado"


def _registros_kpi(con: sqlite3.Connection) -> list[dict]:
    clientes = {c["cliente_id"]: c for c in con.execute("SELECT * FROM clientes")}
    recurrentes = {r[0] for r in con.execute(
        "SELECT cliente_id FROM ventas WHERE origen = 'expediente' GROUP BY cliente_id HAVING COUNT(*) >= 2")}
    categorias = {r["sku"]: r["categoria"] for r in con.execute("SELECT sku, categoria FROM referencias")}
    valores = {v["cotizacion_id"]: v["valor_cop"] for v in con.execute("SELECT cotizacion_id, valor_cop FROM ventas")}
    # Atribución del histórico: una cotización tiene origen si alguna de sus interacciones registró por dónde
    # llegó el cliente (origen_contacto distinto de "No registrado"); la campaña sale de la misma interacción.
    origen_hist: dict[str, str] = {}
    campana_hist: dict[str, str] = {}
    for x in con.execute("SELECT cotizacion_id, origen_contacto, campana_id FROM interacciones "
                         "WHERE cotizacion_id IS NOT NULL ORDER BY fecha, hora_entrada"):
        if x["origen_contacto"] and x["origen_contacto"] != "No registrado":
            origen_hist.setdefault(x["cotizacion_id"], x["origen_contacto"])
        if x["campana_id"]:
            campana_hist.setdefault(x["cotizacion_id"], x["campana_id"])
    salida = []
    for h in con.execute("SELECT * FROM historico_cotizaciones ORDER BY fecha"):
        salida.append({
            "origen": "historico", "cotizacion_id": h["cotizacion_id"], "fecha": h["fecha"], "cliente_id": h["cliente_id"],
            "segmento": _segmento_historico(clientes.get(h["cliente_id"]), recurrentes), "sku": h["sku"],
            "categoria": categorias.get(h["sku"]), "cantidad": h["cantidad"], "canal": h["canal"],
            "con_canal": h["cotizacion_id"] in origen_hist, "origen_contacto": origen_hist.get(h["cotizacion_id"]),
            "campana_id": campana_hist.get(h["cotizacion_id"]), "codigo_campana": None,
            "horas_respuesta": h["horas_respuesta"], "segundos_respuesta": round(h["horas_respuesta"] * 3600, 1) if h["horas_respuesta"] is not None else None,
            "respondida": h["horas_respuesta"] is not None, "es_automatica": False, "rama": None,
            "estado": h["estado"], "cerrada": True, "motivo": h["motivo_perdida"], "version_ab": None,
            "recordatorios": 0, "recuperada": False, "venta_cruzada": False, "valor_cop": valores.get(h["cotizacion_id"]),
        })
    recs = {r[0]: r[1] for r in con.execute(
        "SELECT cotizacion_id, COUNT(*) FROM mensajes WHERE tipo = 'recordatorio' GROUP BY cotizacion_id")}
    nombres_estado = {"ganada": "Ganada", "perdida": "Perdida", "pendiente_asesor": "Pendiente asesor",
                      "respondida_auto": "Abierta", "respondida_asesor": "Abierta"}
    for c in con.execute("SELECT * FROM cotizaciones ORDER BY id"):
        seg = c["segundos_respuesta"]
        salida.append({
            "origen": "mvp", "cotizacion_id": c["codigo"], "fecha": c["fecha_solicitud"][:10], "cliente_id": c["cliente_id"],
            "segmento": c["segmento"], "sku": c["sku"], "categoria": categorias.get(c["sku"]), "cantidad": c["cantidad"],
            "canal": c["canal"], "con_canal": bool(c["canal"]), "origen_contacto": c["canal"], "campana_id": c["campana_id"],
            "codigo_campana": c["codigo_campana"], "horas_respuesta": round(seg / 3600, 6) if seg is not None else None,
            "segundos_respuesta": seg, "respondida": seg is not None, "es_automatica": bool(c["es_automatica"]),
            "rama": c["rama"], "estado": nombres_estado[c["estado"]], "cerrada": c["estado"] in ("ganada", "perdida"),
            "motivo": c["motivo_cierre"], "version_ab": c["version_ab"], "recordatorios": recs.get(c["id"], 0),
            "recuperada": bool(c["recuperada"]), "venta_cruzada": bool(c["venta_cruzada"]),
            "valor_cop": valores.get(c["codigo"]),
        })
    return salida


@app.get("/api/reportes/kpis", tags=["reportes"])
def reporte_kpis(request: Request, con: sqlite3.Connection = Depends(get_db)):
    """Solo lectura para Power BI (Obtener datos > Web). Una fila por cotización: histórico + MVP. Sin datos personales."""
    _verificar_token_reporte(request)
    return JSONResponse(_registros_kpi(con))


def _tasa(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def _indicadores(regs: list[dict]) -> dict:
    horas = [r["horas_respuesta"] for r in regs if r["horas_respuesta"] is not None]
    respondidas = [r for r in regs if r["respondida"]]
    cerradas = [r for r in regs if r["cerrada"]]
    ganadas = [r for r in cerradas if r["estado"] == "Ganada"]
    return {
        "cotizaciones": len(regs),
        "mediana_horas_respuesta": round(statistics.median(horas), 4) if horas else None,
        "pct_respuestas_automaticas": _tasa(sum(r["es_automatica"] for r in respondidas), len(respondidas)),
        "tasa_cierre": _tasa(len(ganadas), len(cerradas)),
        "pct_con_canal": _tasa(sum(r["con_canal"] for r in regs), len(regs)),
        "recuperadas_tras_recordatorio": sum(r["recuperada"] for r in regs),
        "ventas_cruzadas": sum(r["venta_cruzada"] for r in regs),
    }


@app.get("/api/reportes/resumen", tags=["reportes"])
def reporte_resumen(request: Request, con: sqlite3.Connection = Depends(get_db)):
    """Los 9 indicadores frente a su línea base y su meta."""
    _verificar_token_reporte(request)
    regs = _registros_kpi(con)
    params = cargar_params(con)
    hist = [r for r in regs if r["origen"] == "historico"]
    mvp = [r for r in regs if r["origen"] == "mvp"]
    meta_seg = float(params.get("meta_conversion_segmento", 0.5))

    por_segmento = {}
    for seg in sorted({r["segmento"] for r in regs if r["segmento"]}):
        cerr = [r for r in regs if r["segmento"] == seg and r["cerrada"]]
        ganadas = [r for r in cerr if r["estado"] == "Ganada"]
        conv = _tasa(len(ganadas), len(cerr))
        por_segmento[seg] = {
            "cerradas": len(cerr), "conversion": conv,
            "conversion_linea_base": _tasa(sum(r["estado"] == "Ganada" for r in cerr if r["origen"] == "historico"),
                                           sum(1 for r in cerr if r["origen"] == "historico")),
            "valor_ventas_cop": sum(r["valor_cop"] or 0 for r in ganadas),
            "meta": meta_seg, "cumple_meta": conv is not None and conv >= meta_seg,
        }

    por_version = {}
    for v in ("A", "B"):
        con_rec = [r for r in mvp if r["version_ab"] == v and r["recordatorios"] > 0]
        cerradas = [r for r in con_rec if r["cerrada"]]
        por_version[v] = {"con_recordatorio": len(con_rec), "cerradas": len(cerradas),
                          "convertidas": sum(r["estado"] == "Ganada" for r in cerradas),
                          "conversion": _tasa(sum(r["estado"] == "Ganada" for r in cerradas), len(cerradas))}
    conv_ab = {v: d["conversion"] for v, d in por_version.items() if d["conversion"] is not None}
    ganadora = max(conv_ab, key=conv_ab.get) if len(conv_ab) == 2 and conv_ab["A"] != conv_ab["B"] else None

    metas = {k: float(params[k]) for k in params if k.startswith("meta_")}
    metas["roas_minimo"] = float(params.get("roas_minimo", 2))
    metas["costo_maximo_por_venta"] = float(params.get("costo_maximo_por_venta", 0))
    return {
        "linea_base": _indicadores(hist),
        "mvp": _indicadores(mvp),
        "total": _indicadores(regs),
        "conversion_por_segmento": por_segmento,
        "conversion_por_version_ab": por_version,
        "version_ab_ganadora": ganadora,
        "roas_por_campana": reporte_campanas(request, con),
        "metas": metas,
    }


@app.get("/api/reportes/campanas", tags=["reportes"])
def reporte_campanas(request: Request, con: sqlite3.Connection = Depends(get_db)):
    """ROAS y costo por venta por campaña (expediente + ventas del MVP), escenario con 20 % menos de inversión."""
    _verificar_token_reporte(request)
    params = cargar_params(con)
    umbral = float(params.get("roas_minimo", 2))
    costo_max = float(params.get("costo_maximo_por_venta", 0))
    mvp = {r["campana_id"]: (r["n"], r["ventas"], r["valor"]) for r in con.execute(
        """SELECT c.campana_id, COUNT(*) AS n, COUNT(v.venta_id) AS ventas, COALESCE(SUM(v.valor_cop), 0) AS valor
           FROM cotizaciones c LEFT JOIN ventas v ON v.cotizacion_id = c.codigo
           WHERE c.campana_id IS NOT NULL GROUP BY c.campana_id""")}
    salida = []
    for c in con.execute("SELECT * FROM campanas ORDER BY campana_id"):
        n_mvp, ventas_mvp, valor_mvp = mvp.get(c["campana_id"], (0, 0, 0))
        valor = (c["valor_ventas_con_origen_cop"] or 0) + valor_mvp
        n_ventas = (c["ventas_con_origen"] or 0) + ventas_mvp
        inv = c["inversion_cop"] or 0
        roas = round(valor / inv, 2) if inv else None
        costo_venta = round(inv / n_ventas) if inv and n_ventas else None
        inv_20 = round(inv * 0.8)
        salida.append({
            "campana_id": c["campana_id"], "nombre": c["nombre"], "canal": c["canal"], "inversion_cop": inv,
            "ventas_con_origen": n_ventas, "valor_ventas_cop": valor,
            "roas": roas, "roas_minimo": umbral, "alerta_roas": roas is not None and roas < umbral,
            "costo_por_venta": costo_venta, "costo_maximo_por_venta": costo_max or None,
            "supera_costo_maximo": bool(costo_max and costo_venta and costo_venta > costo_max),
            # Escenario -20 %: rango entre "las ventas se mantienen" y "las ventas caen en la misma proporción".
            "escenario_menos_20_inversion": inv_20,
            "escenario_roas_si_ventas_se_mantienen": round(valor / inv_20, 2) if inv_20 else None,
            "escenario_roas_si_ventas_caen_20": roas,
            "escenario_ahorro_cop": inv - inv_20,
            "cotizaciones_mvp": n_mvp, "valor_ventas_mvp_cop": valor_mvp,
        })
    return salida


@app.post("/api/admin/alertas/roas", tags=["gerencia"])
def alertar_roas(request: Request, usuario: dict = Depends(solo_gerencia), con: sqlite3.Connection = Depends(get_db)):
    """Envía a Make las campañas con ROAS bajo el umbral (Make decide a quién avisar)."""
    bajas = [c for c in reporte_campanas(request, con) if c["alerta_roas"]]
    estado = enviar_evento("alerta_roas", {"campanas": bajas, "roas_minimo": float(cargar_params(con).get("roas_minimo", 2))})
    with con:
        registrar_auditoria(con, usuario["id"], "alerta_roas", f"{len(bajas)} campaña(s) bajo el umbral; envío {estado}")
    return {"campanas_en_alerta": bajas, "envio": estado}


# ---------------------------------------------------------------- CRM y portal del cliente
app.include_router(crm.router)
app.include_router(clientes.router)
app.include_router(asistente.router)
app.include_router(antibot.router)
app.include_router(reportes_tablas.router)

# ---------------------------------------------------------------- frontend
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
