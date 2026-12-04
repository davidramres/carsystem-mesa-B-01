"""Portal del cliente: cuenta con autenticación, carrito de cotización y seguimiento.

El cliente es un rol aparte del personal (gerente y vendedor): su token es de tipo "cliente" y los endpoints
internos lo rechazan. El carrito NO reserva inventario (fuera de alcance): genera una cotización por línea,
agrupadas por `carrito_id`, cada una por la Rama A o B según existencias.
"""
from __future__ import annotations

import secrets
import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from . import captcha
from .antibot import requiere_humano
from .database import ahora, ahora_iso, get_db, registrar_auditoria
from .models import CarritoIn, LoginIn, RegistroClienteIn, SeguimientoIn
from .security import (
    autenticar_cliente, cliente_actual, crear_token_cliente, hash_password, limpiar_fallos, registrar_fallo,
    verificar_bloqueo,
)

router = APIRouter(prefix="/api/clientes", tags=["cliente"])


def tipo_cliente(c: dict | sqlite3.Row) -> str:
    if c["segmento"] == "Particular":
        return "particular"
    return "taller_credito" if (c["condicion_pago"] or "").startswith("Crédito") else "taller_recurrente"


def _perfil(c: dict) -> dict:
    return {"cliente_id": c["cliente_id"], "nombre": c["nombre"], "correo": c["correo"], "tipo_cliente": tipo_cliente(c),
            "canal_preferido": c["canal_preferido"], "autoriza_seguimiento": bool(c["autoriza_seguimiento"]),
            "fecha_consentimiento": c["fecha_consentimiento"], "cuenta_creada": c["cuenta_creada"]}


@router.post("/registro", status_code=201, dependencies=[Depends(requiere_humano)])
def registro(datos: RegistroClienteIn, request: Request, con: sqlite3.Connection = Depends(get_db)):
    from .main import limitar
    limitar(request, limite=5, grupo="registro")
    captcha.verificar(datos.captcha_id, datos.captcha_respuesta, datos.captcha_token,
                      request.client.host if request.client else "?")
    segmento = "Particular" if datos.tipo_cliente == "particular" else "Taller"
    condicion = "Crédito" if datos.tipo_cliente == "taller_credito" else "Contado"
    momento = ahora().isoformat(timespec="milliseconds")
    existente = con.execute("SELECT cliente_id, password_hash FROM clientes WHERE correo = ?", (datos.correo,)).fetchone()
    if existente and existente["password_hash"]:
        raise HTTPException(409, "Ya existe una cuenta con ese correo. Inicia sesión.")
    with con:
        if existente:
            # Correo usado antes en el formulario anónimo: se crea la cuenta sobre ese cliente.
            # Por privacidad, en "Mis cotizaciones" solo se ven las creadas desde que existe la cuenta.
            cliente_id = existente["cliente_id"]
            con.execute(
                """UPDATE clientes SET password_hash = ?, cuenta_creada = ?, autoriza_tratamiento_datos = 'Sí',
                       fecha_consentimiento = ?, autoriza_seguimiento = ? WHERE cliente_id = ?""",
                (hash_password(datos.password), momento, momento, int(datos.autoriza_seguimiento), cliente_id))
        else:
            cliente_id = "CW" + secrets.token_hex(3).upper()
            con.execute(
                """INSERT INTO clientes (cliente_id, nombre, segmento, canal_preferido, condicion_pago, fecha_registro,
                       correo, autoriza_tratamiento_datos, fecha_consentimiento, autoriza_seguimiento, origen,
                       password_hash, cuenta_creada)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'Sí', ?, ?, 'web', ?, ?)""",
                (cliente_id, datos.nombre, segmento, datos.canal_preferido, condicion, momento[:10], datos.correo, momento,
                 int(datos.autoriza_seguimiento), hash_password(datos.password), momento))
        registrar_auditoria(con, None, "registro_cliente", f"Cuenta de cliente {cliente_id} creada (Ley 1581 aceptada)")
    return {"access_token": crear_token_cliente(cliente_id), "token_type": "bearer", "rol": "cliente"}


@router.post("/login", dependencies=[Depends(requiere_humano)])
def login_cliente(datos: LoginIn, request: Request):
    ip = request.client.host if request.client else "?"
    clave = f"cliente|{datos.email}|{ip}"
    verificar_bloqueo(clave)
    captcha.verificar(datos.captcha_id, datos.captcha_respuesta, datos.captcha_token, ip)
    c = autenticar_cliente(datos.email, datos.password)
    if c is None:
        registrar_fallo(clave)
        raise HTTPException(401, "Correo o contraseña incorrectos")
    limpiar_fallos(clave)
    return {"access_token": crear_token_cliente(c["cliente_id"]), "token_type": "bearer", "rol": "cliente",
            "nombre": c["nombre"]}


@router.get("/yo")
def mi_perfil(cliente: dict = Depends(cliente_actual)):
    return _perfil(cliente)


@router.get("/mis-cotizaciones")
def mis_cotizaciones(cliente: dict = Depends(cliente_actual), con: sqlite3.Connection = Depends(get_db)):
    filas = con.execute(
        """SELECT q.codigo, q.carrito_id, q.sku, r.producto, q.cantidad, q.estado, q.precio_unit, q.total,
                  q.vigencia_hasta, q.fecha_solicitud, q.fecha_respuesta, q.respuesta_final,
                  q.segundos_respuesta, q.fecha_primer_envio, q.segundos_primer_envio, q.estado_envio_cliente
           FROM cotizaciones q JOIN referencias r ON r.sku = q.sku
           WHERE q.cliente_id = ? AND q.fecha_solicitud > ?
           ORDER BY q.id DESC LIMIT 100""",
        (cliente["cliente_id"], cliente["cuenta_creada"]),
    ).fetchall()
    estados = {"pendiente_asesor": "En revisión por un vendedor", "respondida_auto": "Cotizada",
               "respondida_asesor": "Cotizada por un vendedor", "ganada": "Comprada", "perdida": "Cerrada"}
    return [{**dict(f), "estado_cliente": estados[f["estado"]]} for f in filas]


@router.put("/seguimiento")
def cambiar_seguimiento(datos: SeguimientoIn, cliente: dict = Depends(cliente_actual),
                        con: sqlite3.Connection = Depends(get_db)):
    momento = ahora_iso()
    with con:
        con.execute(
            """UPDATE clientes SET autoriza_seguimiento = ?,
                   seguimiento_baja_fecha = CASE WHEN ? = 1 THEN NULL ELSE ? END,
                   fecha_consentimiento = CASE WHEN ? = 1 THEN ? ELSE fecha_consentimiento END
               WHERE cliente_id = ?""",
            (int(datos.autoriza), int(datos.autoriza), momento, int(datos.autoriza), momento, cliente["cliente_id"]))
        registrar_auditoria(con, None, "alta_seguimiento" if datos.autoriza else "baja_seguimiento",
                            f"Cliente {cliente['cliente_id']} desde su cuenta")
    return {"ok": True, "autoriza_seguimiento": datos.autoriza}


@router.post("/carrito/cotizar", status_code=201)
def cotizar_carrito(datos: CarritoIn, request: Request, bg: BackgroundTasks, cliente: dict = Depends(cliente_actual),
                    con: sqlite3.Connection = Depends(get_db)):
    from .main import DatosCotizacion, limitar, registrar_cotizacion
    limitar(request)
    skus = [i.sku for i in datos.items]
    existentes = {r[0] for r in con.execute(
        "SELECT sku FROM referencias WHERE sku IN (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (skus + [None] * 10)[:10])}
    faltan = [s for s in skus if s not in existentes]
    if faltan:
        raise HTTPException(404, "Referencias no encontradas: " + ", ".join(faltan))
    carrito_id = "K" + secrets.token_hex(4).upper()
    resultados = []
    for item in datos.items:
        d = DatosCotizacion(
            cliente_id=cliente["cliente_id"], nombre=cliente["nombre"], correo=cliente["correo"],
            autoriza_seguimiento=bool(cliente["autoriza_seguimiento"]), tipo_cliente=tipo_cliente(cliente),
            canal=datos.canal, sku=item.sku, cantidad=item.cantidad, vehiculo=datos.vehiculo,
            observaciones=datos.observaciones, codigo_campana=datos.codigo_campana, carrito_id=carrito_id)
        resultados.append(registrar_cotizacion(con, d, request, bg))
    automaticas = [r for r in resultados if r["rama"] == "A"]
    return {
        "carrito_id": carrito_id, "lineas": resultados,
        "total_cotizado": sum(r["total"] for r in automaticas),
        "lineas_en_revision": len(resultados) - len(automaticas),
        "mensaje": "Tu carrito fue cotizado. Las referencias sin existencias las revisa un vendedor y te responde por correo."
                   if len(automaticas) < len(resultados) else "Tu carrito fue cotizado. También te lo enviamos por correo.",
    }
