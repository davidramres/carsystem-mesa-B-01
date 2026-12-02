"""CRM de Carsystem (componente 8: relacionamiento).

Vive dentro del MVP: reutiliza clientes, cotizaciones, ventas, PQR y mensajes, y solo agrega `actividades`.
- Ficha 360 con línea de tiempo y próxima acción según el recorrido del segmento.
- Pipeline de cotizaciones (5 etapas con criterio de salida verificable).
- Tareas: manuales + sugeridas automáticamente.
- RFM solo para gerencia (en la ficha el vendedor no ve puntajes).
"""
from __future__ import annotations

import sqlite3
import statistics
from collections import defaultdict
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from .database import ahora, ahora_iso, get_db, registrar_auditoria
from .models import ActividadIn, BajaIn
from .security import equipo

router = APIRouter(prefix="/api/crm", tags=["crm"])

ETAPAS_PIPELINE = [
    ("por_responder", "Por responder", "El vendedor confirma el borrador y la API envía precio"),
    ("respondida", "Respondida", "Se envía un recordatorio o el cliente decide"),
    ("en_seguimiento", "En seguimiento", "Cierre como ganada o perdida con motivo"),
    ("ganada", "Ganada", None),
    ("perdida", "Perdida", None),
]
ETAPAS_RELACION = ("prospecto", "nuevo", "activo", "en_riesgo", "inactivo")


# ---------------------------------------------------------------- cálculos
def segmento_crm(cliente: sqlite3.Row | dict, n_ventas: int) -> str:
    if cliente["segmento"] == "Particular":
        return "particular"
    if (cliente["condicion_pago"] or "").startswith("Crédito"):
        return "taller_credito"
    return "taller_recurrente" if n_ventas >= 2 else "taller_contado"


def _terciles(valores: list[float], invertido: bool = False) -> dict[float, int]:
    orden = sorted(set(valores))
    n = len(orden)
    puntaje = {}
    for i, v in enumerate(orden):
        s = 1 + int(3 * i / n) if n else 1
        puntaje[v] = 4 - s if invertido else s
    return puntaje


def calcular_rfm(con: sqlite3.Connection) -> list[dict]:
    filas = con.execute(
        """SELECT v.cliente_id, cl.nombre, cl.segmento, cl.condicion_pago,
                  MAX(v.fecha) AS ultima_compra, COUNT(*) AS frecuencia, SUM(v.valor_cop) AS monto
           FROM ventas v JOIN clientes cl ON cl.cliente_id = v.cliente_id
           GROUP BY v.cliente_id ORDER BY monto DESC"""
    ).fetchall()
    hoy = ahora().date()
    datos = [{**dict(f), "recencia_dias": (hoy - date.fromisoformat(f["ultima_compra"][:10])).days} for f in filas]
    pr = _terciles([d["recencia_dias"] for d in datos], invertido=True)
    pf = _terciles([d["frecuencia"] for d in datos])
    pm = _terciles([d["monto"] for d in datos])
    for d in datos:
        d["R"], d["F"], d["M"] = pr[d["recencia_dias"]], pf[d["frecuencia"]], pm[d["monto"]]
        total = d["R"] + d["F"] + d["M"]
        d["grupo"] = "Campeón" if total >= 8 else "Leal" if total >= 6 else "En riesgo" if d["R"] == 1 else "Ocasional"
    return datos


def _compras(con: sqlite3.Connection) -> dict[str, list[date]]:
    compras: dict[str, list[date]] = defaultdict(list)
    for v in con.execute("SELECT cliente_id, fecha FROM ventas ORDER BY fecha"):
        compras[v["cliente_id"]].append(date.fromisoformat(v["fecha"][:10]))
    return compras


def relacion(fechas: list[date], hoy: date) -> dict:
    """Etapa de relación (lista cerrada) y recompra esperada a partir de las compras."""
    if not fechas:
        return {"etapa": "prospecto", "ultima_compra": None, "dias_sin_comprar": None,
                "intervalo_dias": None, "recompra_esperada": None}
    ultima = fechas[-1]
    dias = (hoy - ultima).days
    intervalo = round(statistics.mean((b - a).days for a, b in zip(fechas, fechas[1:]))) if len(fechas) >= 2 else None
    esperada = date.fromordinal(ultima.toordinal() + intervalo) if intervalo else None
    if len(fechas) == 1 and dias <= 60:
        etapa = "nuevo"
    elif dias <= 60 and not (esperada and esperada < hoy):
        etapa = "activo"
    elif dias <= 120:
        etapa = "en_riesgo"
    else:
        etapa = "inactivo"
    return {"etapa": etapa, "ultima_compra": ultima.isoformat(), "dias_sin_comprar": dias,
            "intervalo_dias": intervalo, "recompra_esperada": esperada.isoformat() if esperada else None}


def proxima_accion(segmento: str, rel: dict, autoriza: bool, abiertas: int, hoy: date) -> str:
    """Recorrido por segmento: qué debería hacer el vendedor con este cliente ahora."""
    if abiertas:
        return f"Dar seguimiento a {abiertas} cotización(es) abierta(s) antes de su vigencia."
    sin_permiso = "" if autoriza else " Sin autorización de seguimiento: contactar solo si el cliente escribe."
    if segmento in ("taller_recurrente", "taller_credito", "taller_contado"):
        credito = " Revisar cupo y estado de cartera antes de cotizar." if segmento == "taller_credito" else ""
        if rel["recompra_esperada"] and date.fromisoformat(rel["recompra_esperada"]) < hoy:
            return f"Recompra vencida (compra cada ~{rel['intervalo_dias']} días): ofrecer referencias habituales.{credito}{sin_permiso}"
        if rel["recompra_esperada"]:
            return f"Próxima recompra esperada el {rel['recompra_esperada']}.{credito}"
        if rel["etapa"] in ("en_riesgo", "inactivo"):
            return f"Taller {rel['etapa'].replace('_', ' ')}: llamada de reactivación con descuento por volumen.{credito}{sin_permiso}"
        return f"Consolidar la relación: proponer compra recurrente.{credito}"
    if rel["etapa"] == "prospecto":
        return "Particular sin compras: responder rápido por su canal preferido."
    if rel["etapa"] == "nuevo":
        return "Postventa: confirmar instalación y garantía del repuesto." + sin_permiso
    return "Particular de una compra: no insistir; recordar garantía si escribe." + sin_permiso


# ---------------------------------------------------------------- endpoints
@router.get("/clientes")
def listar_clientes(q: str | None = Query(None, max_length=60),
                    segmento: str | None = Query(None, pattern="^(particular|taller_credito|taller_recurrente|taller_contado)$"),
                    etapa: str | None = Query(None, pattern="^(prospecto|nuevo|activo|en_riesgo|inactivo)$"),
                    usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    hoy = ahora().date()
    compras = _compras(con)
    abiertas = {r[0]: r[1] for r in con.execute(
        """SELECT cliente_id, COUNT(*) FROM cotizaciones
           WHERE estado IN ('pendiente_asesor', 'respondida_auto', 'respondida_asesor') GROUP BY cliente_id""")}
    cot = {r[0]: r[1] for r in con.execute(
        """SELECT cliente_id, SUM(n) FROM (
             SELECT cliente_id, COUNT(*) AS n FROM historico_cotizaciones GROUP BY cliente_id
             UNION ALL SELECT cliente_id, COUNT(*) FROM cotizaciones GROUP BY cliente_id) GROUP BY cliente_id""")}
    valor = {r[0]: r[1] for r in con.execute("SELECT cliente_id, SUM(valor_cop) FROM ventas GROUP BY cliente_id")}
    salida = []
    filas = con.execute(
        """SELECT cliente_id, nombre, segmento, condicion_pago, canal_preferido, ciudad, correo,
                  autoriza_seguimiento, origen
           FROM clientes
           WHERE (? IS NULL OR instr(lower(nombre), lower(?)) > 0 OR instr(lower(COALESCE(correo, '')), lower(?)) > 0
                  OR cliente_id = upper(?))
           ORDER BY nombre""",
        (q, q, q, q),
    ).fetchall()
    for c in filas:
        fechas = compras.get(c["cliente_id"], [])
        seg = segmento_crm(c, len(fechas))
        rel = relacion(fechas, hoy)
        if (segmento and seg != segmento) or (etapa and rel["etapa"] != etapa):
            continue
        salida.append({
            **dict(c), "segmento_crm": seg, **rel, "compras": len(fechas), "valor_compras": valor.get(c["cliente_id"], 0),
            "cotizaciones": cot.get(c["cliente_id"], 0), "abiertas": abiertas.get(c["cliente_id"], 0),
            "autoriza_seguimiento": bool(c["autoriza_seguimiento"]),
        })
    resumen = defaultdict(int)
    for s in salida:
        resumen[s["etapa"]] += 1
    return {"clientes": salida, "por_etapa": {e: resumen.get(e, 0) for e in ETAPAS_RELACION}}


@router.get("/clientes/{cliente_id}")
def ficha_cliente(cliente_id: str, usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    c = con.execute("SELECT * FROM clientes WHERE cliente_id = ?", (cliente_id,)).fetchone()
    if c is None:
        raise HTTPException(404, "Cliente no encontrado")
    hoy = ahora().date()
    fechas = _compras(con).get(cliente_id, [])
    seg = segmento_crm(c, len(fechas))
    rel = relacion(fechas, hoy)
    linea: list[dict] = []
    productos = {r["sku"]: r["producto"] for r in con.execute("SELECT sku, producto FROM referencias")}

    for h in con.execute("SELECT * FROM historico_cotizaciones WHERE cliente_id = ?", (cliente_id,)):
        linea.append({"fecha": h["fecha"], "tipo": "cotizacion_historica", "titulo": f"Cotización {h['cotizacion_id']} · {h['estado']}",
                      "detalle": f"{productos.get(h['sku'], h['sku'])} × {h['cantidad']} · {h['canal'] or 'sin canal'} · "
                                 f"respuesta en {h['horas_respuesta']} h" + (f" · motivo: {h['motivo_perdida']}" if h['motivo_perdida'] else "")})
    cotizaciones = []
    for q in con.execute(
        """SELECT q.*, (SELECT COUNT(*) FROM mensajes m WHERE m.cotizacion_id = q.id AND m.tipo = 'recordatorio') AS recordatorios
           FROM cotizaciones q WHERE q.cliente_id = ? ORDER BY q.id DESC""", (cliente_id,)):
        cotizaciones.append({k: q[k] for k in ("id", "codigo", "sku", "cantidad", "total", "estado", "vigencia_hasta",
                                                "urgencia_ia", "recordatorios", "version_ab", "fecha_solicitud", "carrito_id")})
        linea.append({"fecha": q["fecha_solicitud"], "tipo": "cotizacion", "titulo": f"Cotización {q['codigo']} · {q['estado'].replace('_', ' ')}",
                      "detalle": f"{productos.get(q['sku'], q['sku'])} × {q['cantidad']} · {q['canal']}"
                                 + (f" · total {q['total']:,} COP".replace(",", ".") if q["total"] else "")
                                 + (f" · motivo: {q['motivo_cierre']}" if q["motivo_cierre"] else "")})
    for v in con.execute("SELECT * FROM ventas WHERE cliente_id = ?", (cliente_id,)):
        linea.append({"fecha": v["fecha"], "tipo": "venta", "titulo": f"Venta {v['venta_id']}",
                      "detalle": f"{productos.get(v['sku'], v['sku'])} × {v['cantidad']} · {v['valor_cop']:,} COP".replace(",", ".")})
    for p in con.execute("SELECT * FROM pqr WHERE cliente_id = ?", (cliente_id,)):
        linea.append({"fecha": p["fecha"], "tipo": "pqr", "titulo": f"{p['tipo']} {p['pqr_id']} · {p['estado']}", "detalle": p["descripcion"]})
    for m in con.execute(
        """SELECT m.*, q.codigo FROM mensajes m JOIN cotizaciones q ON q.id = m.cotizacion_id
           WHERE q.cliente_id = ? AND m.tipo <> 'aviso_asesor'""", (cliente_id,)):
        linea.append({"fecha": m["timestamp"], "tipo": "mensaje", "titulo": f"Mensaje {m['tipo'].replace('_', ' ')} · {m['codigo']}",
                      "detalle": f"Envío {m['estado_envio']}" + (f" · versión {m['version_ab']}" if m["version_ab"] else "")})
    actividades = []
    for a in con.execute(
        """SELECT a.*, u.email AS usuario FROM actividades a JOIN usuarios u ON u.id = a.usuario_id
           WHERE a.cliente_id = ? ORDER BY a.id DESC""", (cliente_id,)):
        actividades.append(dict(a))
        if a["tipo"] != "tarea":
            linea.append({"fecha": a["creado"], "tipo": "actividad", "titulo": f"{a['tipo'].capitalize()} · {a['usuario']}",
                          "detalle": a["descripcion"] + (f" · resultado: {a['resultado'].replace('_', ' ')}" if a["resultado"] else "")})
    linea.sort(key=lambda x: x["fecha"], reverse=True)
    abiertas = sum(1 for q in cotizaciones if q["estado"] in ("pendiente_asesor", "respondida_auto", "respondida_asesor"))

    ficha = {
        "cliente": {k: c[k] for k in ("cliente_id", "nombre", "segmento", "condicion_pago", "canal_preferido", "ciudad",
                                       "correo", "fecha_registro", "autoriza_tratamiento_datos", "fecha_consentimiento",
                                       "seguimiento_baja_fecha", "origen")},
        "cuenta_web": bool(c["password_hash"]),
        "autoriza_seguimiento": bool(c["autoriza_seguimiento"]),
        "segmento_crm": seg, "relacion": rel,
        "proxima_accion": proxima_accion(seg, rel, bool(c["autoriza_seguimiento"]), abiertas, hoy),
        "cotizaciones": cotizaciones, "actividades": actividades, "linea_de_tiempo": linea[:150],
    }
    if usuario["rol"] == "gerencia":  # la cartera RFM solo la ve gerencia
        ficha["rfm"] = next((r for r in calcular_rfm(con) if r["cliente_id"] == cliente_id), None)
    return ficha


def _cotizacion_de_cliente(con: sqlite3.Connection, codigo: str | None, cliente_id: str) -> int | None:
    if not codigo:
        return None
    fila = con.execute("SELECT id FROM cotizaciones WHERE codigo = ? AND cliente_id = ?", (codigo, cliente_id)).fetchone()
    if fila is None:
        raise HTTPException(422, "La cotización no pertenece a este cliente")
    return fila["id"]


@router.post("/clientes/{cliente_id}/actividades", status_code=201)
def registrar_actividad(cliente_id: str, datos: ActividadIn, usuario: dict = Depends(equipo),
                        con: sqlite3.Connection = Depends(get_db)):
    if con.execute("SELECT 1 FROM clientes WHERE cliente_id = ?", (cliente_id,)).fetchone() is None:
        raise HTTPException(404, "Cliente no encontrado")
    cot_id = _cotizacion_de_cliente(con, datos.cotizacion_codigo, cliente_id)
    with con:
        cur = con.execute(
            """INSERT INTO actividades (cliente_id, cotizacion_id, tipo, descripcion, resultado, vence, usuario_id, creado)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (cliente_id, cot_id, datos.tipo, datos.descripcion, datos.resultado,
             datos.vence.isoformat() if datos.vence else None, usuario["id"], ahora_iso()),
        )
        if datos.resultado == "pidio_baja":
            con.execute("UPDATE clientes SET autoriza_seguimiento = 0, seguimiento_baja_fecha = ? WHERE cliente_id = ?",
                        (ahora_iso(), cliente_id))
            registrar_auditoria(con, usuario["id"], "baja_seguimiento", f"Cliente {cliente_id} pidió la baja ({datos.tipo})")
    return {"ok": True, "id": cur.lastrowid}


@router.post("/actividades/{act_id}/completar")
def completar_tarea(act_id: int, usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    with con:
        cur = con.execute(
            "UPDATE actividades SET completada = 1, completada_en = ? WHERE id = ? AND tipo = 'tarea' AND completada = 0",
            (ahora_iso(), act_id))
    if cur.rowcount != 1:
        raise HTTPException(404, "Tarea no encontrada o ya completada")
    return {"ok": True}


@router.post("/clientes/{cliente_id}/baja")
def baja_manual(cliente_id: str, datos: BajaIn, usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    with con:
        cur = con.execute("UPDATE clientes SET autoriza_seguimiento = 0, seguimiento_baja_fecha = ? WHERE cliente_id = ?",
                          (ahora_iso(), cliente_id))
        if cur.rowcount != 1:
            raise HTTPException(404, "Cliente no encontrado")
        registrar_auditoria(con, usuario["id"], "baja_seguimiento", f"Cliente {cliente_id}: {datos.motivo}")
    return {"ok": True}


def _etapa(q: sqlite3.Row) -> str:
    if q["estado"] == "pendiente_asesor":
        return "por_responder"
    if q["estado"] in ("ganada", "perdida"):
        return q["estado"]
    return "en_seguimiento" if q["recordatorios"] else "respondida"


@router.get("/pipeline")
def pipeline(dias_cerradas: int = Query(30, ge=1, le=365), usuario: dict = Depends(equipo),
             con: sqlite3.Connection = Depends(get_db)):
    hoy = ahora()
    hist = con.execute("SELECT SUM(estado = 'Ganada'), COUNT(*) FROM historico_cotizaciones").fetchone()
    prob = (hist[0] or 0) / hist[1] if hist[1] else 0.0
    columnas = {e: {"id": e, "nombre": n, "criterio_salida": c, "tarjetas": [], "valor": 0} for e, n, c in ETAPAS_PIPELINE}
    for q in con.execute(
        """SELECT q.*, cl.nombre AS cliente_nombre, r.producto,
                  (SELECT COUNT(*) FROM mensajes m WHERE m.cotizacion_id = q.id AND m.tipo = 'recordatorio') AS recordatorios
           FROM cotizaciones q JOIN clientes cl ON cl.cliente_id = q.cliente_id JOIN referencias r ON r.sku = q.sku
           ORDER BY q.id DESC"""):
        etapa = _etapa(q)
        if etapa in ("ganada", "perdida") and q["fecha_cierre"]:
            if (hoy - datetime.fromisoformat(q["fecha_cierre"])).days > dias_cerradas:
                continue
        vencida = bool(q["vigencia_hasta"]) and datetime.fromisoformat(q["vigencia_hasta"]) < hoy
        columnas[etapa]["tarjetas"].append({
            "id": q["id"], "codigo": q["codigo"], "cliente_id": q["cliente_id"], "cliente": q["cliente_nombre"],
            "producto": q["producto"], "cantidad": q["cantidad"], "total": q["total"], "urgencia": q["urgencia_ia"],
            "segmento": q["segmento"], "vigencia_hasta": q["vigencia_hasta"], "vencida": vencida,
            "recordatorios": q["recordatorios"], "carrito_id": q["carrito_id"],
            "horas_abierta": round((hoy - datetime.fromisoformat(q["fecha_solicitud"])).total_seconds() / 3600, 1),
        })
        columnas[etapa]["valor"] += q["total"] or 0
    abiertas = sum(columnas[e]["valor"] for e in ("respondida", "en_seguimiento"))
    return {"columnas": list(columnas.values()), "valor_abierto": abiertas,
            "probabilidad_historica": round(prob, 4), "valor_ponderado": round(abiertas * prob)}


@router.get("/tareas")
def tareas(usuario: dict = Depends(equipo), con: sqlite3.Connection = Depends(get_db)):
    hoy = ahora()
    manuales = [dict(a) for a in con.execute(
        """SELECT a.id, a.cliente_id, cl.nombre AS cliente, a.descripcion, a.vence, u.email AS creada_por
           FROM actividades a JOIN clientes cl ON cl.cliente_id = a.cliente_id JOIN usuarios u ON u.id = a.usuario_id
           WHERE a.tipo = 'tarea' AND a.completada = 0 ORDER BY a.vence""")]
    for t in manuales:
        t["vencida"] = t["vence"] < hoy.date().isoformat()

    sugeridas = []
    maximo = int((con.execute("SELECT valor FROM parametros WHERE clave = 'max_mensajes_seguimiento'").fetchone() or ["2"])[0])
    for q in con.execute(
        """SELECT q.id, q.codigo, q.cliente_id, q.estado, q.urgencia_ia, q.vigencia_hasta, q.fecha_solicitud,
                  cl.nombre, cl.autoriza_seguimiento,
                  (SELECT COUNT(*) FROM mensajes m WHERE m.cotizacion_id = q.id AND m.tipo = 'recordatorio') AS recordatorios
           FROM cotizaciones q JOIN clientes cl ON cl.cliente_id = q.cliente_id
           WHERE q.estado IN ('pendiente_asesor', 'respondida_auto', 'respondida_asesor')"""):
        if q["estado"] == "pendiente_asesor":
            horas = (hoy - datetime.fromisoformat(q["fecha_solicitud"])).total_seconds() / 3600
            sugeridas.append({"prioridad": {"Alta": 0, "Media": 1}.get(q["urgencia_ia"], 2), "cliente_id": q["cliente_id"],
                              "cliente": q["nombre"], "accion": f"Responder {q['codigo']} (urgencia {q['urgencia_ia']}, "
                                                                 f"esperando {horas:.1f} h)", "tipo": "responder"})
            continue
        restante = (datetime.fromisoformat(q["vigencia_hasta"]) - hoy).total_seconds() / 3600 if q["vigencia_hasta"] else 999
        if restante < 0:
            sugeridas.append({"prioridad": 1, "cliente_id": q["cliente_id"], "cliente": q["nombre"], "tipo": "cerrar",
                              "accion": f"Vigencia vencida de {q['codigo']}: cerrar con motivo o recotizar"})
        elif restante < 24 and q["autoriza_seguimiento"] and q["recordatorios"] < maximo:
            sugeridas.append({"prioridad": 1, "cliente_id": q["cliente_id"], "cliente": q["nombre"], "tipo": "recordar",
                              "accion": f"{q['codigo']} vence en {restante:.0f} h: enviar recordatorio"})
    compras = _compras(con)
    for c in con.execute("SELECT * FROM clientes WHERE autoriza_seguimiento = 1"):
        fechas = compras.get(c["cliente_id"], [])
        rel = relacion(fechas, hoy.date())
        if rel["etapa"] in ("en_riesgo", "inactivo") or (rel["recompra_esperada"] and rel["recompra_esperada"] < hoy.date().isoformat()):
            sugeridas.append({"prioridad": 2, "cliente_id": c["cliente_id"], "cliente": c["nombre"], "tipo": "reactivar",
                              "accion": proxima_accion(segmento_crm(c, len(fechas)), rel, True, 0, hoy.date())})
    sugeridas.sort(key=lambda s: s["prioridad"])
    return {"manuales": manuales, "sugeridas": sugeridas}
