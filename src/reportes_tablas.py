"""Reportes de solo lectura por tabla, para Power BI (Obtener datos > Web), además de /api/reportes/kpis.

- Mismo control que los demás reportes: cabecera X-Reporte-Token cuando REPORTES_TOKEN está definido.
- SIN datos personales: nunca nombre, correo, teléfono, contacto, contraseñas ni textos libres de PQR.
  Los clientes se identifican solo por cliente_id (seudónimo), como en /api/reportes/kpis.
- Cada tabla es una consulta FIJA de esta lista blanca (no se arma SQL con lo que llega en la URL).
- publicaciones no está en la base: se lee del CSV del expediente (data/publicaciones.csv), sin modificarlo.
"""
from __future__ import annotations

import csv
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from .database import DATA, get_db

router = APIRouter(prefix="/api/reportes", tags=["reportes"])

CONSULTAS: dict[str, str] = {
    "productos": """
        SELECT sku, producto, categoria, marca, referencia_fabricante, garantia_meses, proveedor, ubicacion,
               precio_lista, costo, stock, stock_registrado_hoja, stock_minimo, tiempo_reposicion_dias,
               unidades_vendidas_jul_sep,
               CASE WHEN stock <= stock_minimo THEN 'Bajo mínimo' ELSE 'OK' END AS alerta_stock
        FROM referencias ORDER BY sku""",
    "clientes": """
        SELECT cliente_id, segmento, canal_preferido, ciudad, condicion_pago, fecha_registro, origen,
               autoriza_seguimiento, CASE WHEN password_hash IS NULL THEN 0 ELSE 1 END AS tiene_cuenta
        FROM clientes ORDER BY cliente_id""",
    "cotizaciones_historicas": """
        SELECT cotizacion_id, fecha, cliente_id, sku, cantidad, canal, horas_respuesta, estado, motivo_perdida
        FROM historico_cotizaciones ORDER BY cotizacion_id""",
    "ventas": """
        SELECT venta_id, cotizacion_id, fecha, cliente_id, sku, cantidad, valor_cop, origen
        FROM ventas ORDER BY fecha, venta_id""",
    "interacciones": """
        SELECT interaccion_id, fecha, hora_entrada, canal, cliente_id, origen_contacto, campana_id, asesor_id, motivo,
               cotizacion_id, sku_consultado, minutos_primera_respuesta, minutos_envio_precio, resultado
        FROM interacciones ORDER BY interaccion_id""",
    "pqr": """
        SELECT pqr_id, fecha, cliente_id, venta_id, cotizacion_id, sku, tipo, canal, estado, dias_resolucion
        FROM pqr ORDER BY pqr_id""",
    "campanas": """
        SELECT campana_id, nombre, canal, tipo, fecha_inicio, fecha_fin, inversion_cop, alcance, clics,
               contactos_registrados, cotizaciones_con_origen, ventas_con_origen, valor_ventas_con_origen_cop
        FROM campanas ORDER BY campana_id""",
}
TABLA_CSV = {"publicaciones": "publicaciones.csv"}
PROHIBIDAS = {"nombre_cliente", "correo", "telefono", "contacto", "password_hash", "descripcion", "cliente_nombre"}


def _numero(valor: str):
    if valor is None or valor == "":
        return None
    try:
        return int(valor)
    except ValueError:
        try:
            return float(valor)
        except ValueError:
            return valor


def _leer_csv(archivo: str) -> list[dict]:
    with (DATA / archivo).open(encoding="utf-8-sig", newline="") as f:
        return [{k: _numero(v) for k, v in fila.items() if k not in PROHIBIDAS} for fila in csv.DictReader(f)]


def _token(request: Request) -> None:
    from .main import _verificar_token_reporte  # import tardío para evitar ciclo
    _verificar_token_reporte(request)


@router.get("/tablas")
def listar_tablas(request: Request):
    """Tablas disponibles para Power BI (cada una en /api/reportes/tablas/{nombre})."""
    _token(request)
    return {"tablas": sorted([*CONSULTAS, *TABLA_CSV])}


@router.get("/tablas/{nombre}")
def tabla(nombre: str, request: Request, con: sqlite3.Connection = Depends(get_db)):
    """Una tabla en JSON (una fila por registro), sin datos personales. Datos del expediente + los del MVP."""
    _token(request)
    if nombre in CONSULTAS:
        return JSONResponse([dict(f) for f in con.execute(CONSULTAS[nombre])])
    if nombre in TABLA_CSV:
        return JSONResponse(_leer_csv(TABLA_CSV[nombre]))
    raise HTTPException(404, f"Tabla no disponible. Opciones: {', '.join(sorted([*CONSULTAS, *TABLA_CSV]))}")
