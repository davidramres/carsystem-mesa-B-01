"""Cálculo de precio por reglas (nunca por IA).

Garantía central: el precio unitario final nunca queda por debajo del piso de margen
    piso = costo / (1 - margen_minimo), redondeado hacia arriba a la centena.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

SEGMENTOS = ("taller_recurrente", "taller_credito", "particular")


@dataclass
class ResultadoPrecio:
    precio_lista: int
    precio_unit: int
    cantidad: int
    total: int
    descuento_pct: float
    piso_margen: int
    margen_pct: float
    reglas: list[str] = field(default_factory=list)


def _f(params: dict, clave: str, defecto: float) -> float:
    try:
        return float(params.get(clave, defecto))
    except (TypeError, ValueError):
        return defecto


def validar_margen(margen: float) -> None:
    if not (0 <= margen < 0.9):
        raise ValueError("margen_minimo debe estar entre 0 y 0.9")


def piso_por_margen(costo: int, margen_minimo: float) -> int:
    validar_margen(margen_minimo)
    return int(math.ceil(costo / (1 - margen_minimo) / 100.0) * 100)


def oferta_vigente(params: dict, hoy: date) -> bool:
    try:
        inicio = date.fromisoformat(str(params.get("oferta_inicio", "")))
        fin = date.fromisoformat(str(params.get("oferta_fin", "")))
    except ValueError:
        return False
    return inicio <= hoy <= fin and _f(params, "oferta_pct", 0) > 0


def calcular_precio(precio_lista: int, costo: int, cantidad: int, segmento: str, params: dict, hoy: date) -> ResultadoPrecio:
    if segmento not in SEGMENTOS:
        raise ValueError("Segmento inválido")
    if precio_lista <= 0 or costo <= 0 or cantidad <= 0:
        raise ValueError("Precio, costo y cantidad deben ser positivos")

    margen_min = _f(params, "margen_minimo", 0.25)
    piso = piso_por_margen(costo, margen_min)
    reglas: list[str] = []
    factor = 1.0

    d_seg = max(0.0, _f(params, f"desc_{segmento}", 0.0))
    if d_seg > 0:
        factor *= 1 - d_seg
        reglas.append(f"Segmento {segmento}: -{d_seg:.0%}")

    if segmento.startswith("taller") and cantidad >= int(_f(params, "volumen_min_unidades", 4)):
        d_vol = max(0.0, _f(params, "desc_volumen", 0.0))
        if d_vol > 0:
            factor *= 1 - d_vol
            reglas.append(f"Volumen ({cantidad} u.): -{d_vol:.0%}")

    if oferta_vigente(params, hoy):
        d_of = _f(params, "oferta_pct", 0.0)
        factor *= 1 - d_of
        reglas.append(f"{params.get('oferta_nombre', 'Oferta')}: -{d_of:.0%}")

    descuento = 1 - factor
    tope = max(0.0, _f(params, "descuento_max_total", 0.15))
    if descuento > tope:
        descuento = tope
        reglas.append(f"Tope de descuento combinado: {tope:.0%}")

    precio = int(math.floor(precio_lista * (1 - descuento) / 100.0) * 100)
    if precio < piso:
        precio = piso
        reglas.append(f"Ajustado al margen mínimo ({margen_min:.0%})")

    descuento_real = round(1 - precio / precio_lista, 4)
    margen = round((precio - costo) / precio, 4)
    return ResultadoPrecio(
        precio_lista=precio_lista, precio_unit=precio, cantidad=cantidad, total=precio * cantidad,
        descuento_pct=descuento_real, piso_margen=piso, margen_pct=margen, reglas=reglas,
    )


def vigencia(desde: datetime, params: dict) -> datetime:
    return desde + timedelta(hours=_f(params, "vigencia_horas", 48))
