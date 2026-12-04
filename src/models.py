"""Esquemas Pydantic (control 3): toda entrada se valida y se rechazan campos extra."""
from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_CORREO = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

Segmento = Literal["taller_recurrente", "taller_credito", "particular"]
Canal = Literal["WhatsApp", "Teléfono", "Correo", "Mostrador", "Instagram", "Facebook", "Google", "Web"]
SKU = Field(pattern=r"^[A-Z]{2}-\d{3}$")

MOTIVOS_GANADA = ("Precio aceptado", "Disponibilidad inmediata", "Rapidez de respuesta", "Relación con el cliente", "Otro")
MOTIVOS_PERDIDA = ("Precio", "Compró a competidor", "Respuesta tardía", "Sin seguimiento", "Sin disponibilidad", "Otro")


def _limpiar(texto: str) -> str:
    return _CONTROL.sub("", texto).strip()


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginIn(Estricto):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=1, max_length=128)
    # CAPTCHA: local (id + respuesta) o Turnstile (token). La API lo valida en src/captcha.py.
    captcha_id: str | None = Field(default=None, max_length=64)
    captcha_respuesta: str | None = Field(default=None, max_length=8)
    captcha_token: str | None = Field(default=None, max_length=4096)

    @field_validator("email")
    @classmethod
    def _correo(cls, v: str) -> str:
        if not _CORREO.match(v):
            raise ValueError("Correo inválido")
        return v.lower()


class SolicitudCotizacion(Estricto):
    nombre: str = Field(min_length=2, max_length=80)
    correo: str = Field(min_length=5, max_length=120)
    tipo_cliente: Segmento
    canal: Canal
    sku: str = SKU
    cantidad: int = Field(ge=1, le=50)
    vehiculo: str | None = Field(default=None, max_length=80)
    observaciones: str | None = Field(default=None, max_length=500)
    codigo_campana: str | None = Field(default=None, pattern=r"^[A-Za-z0-9\-]{1,20}$")
    acepta_ley_1581: bool
    autoriza_seguimiento: bool = False

    @field_validator("correo")
    @classmethod
    def _correo(cls, v: str) -> str:
        if not _CORREO.match(v):
            raise ValueError("Correo inválido")
        return v.lower()

    @field_validator("nombre", "vehiculo", "observaciones")
    @classmethod
    def _texto(cls, v: str | None) -> str | None:
        return _limpiar(v) if v else v

    @field_validator("acepta_ley_1581")
    @classmethod
    def _ley(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("Debes aceptar el tratamiento de datos (Ley 1581 de 2012)")
        return v


class AprobarBorrador(Estricto):
    respuesta_final: str = Field(min_length=10, max_length=2000)
    urgencia: Literal["Alta", "Media", "Baja"] | None = None

    @field_validator("respuesta_final")
    @classmethod
    def _texto(cls, v: str) -> str:
        return _limpiar(v)


class ItemAdicional(Estricto):
    sku: str = SKU
    cantidad: int = Field(ge=1, le=50)


class CierreIn(Estricto):
    estado: Literal["ganada", "perdida"]
    motivo_cierre: str = Field(min_length=3, max_length=40)
    detalle: str | None = Field(default=None, max_length=300)
    adicionales: list[ItemAdicional] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _coherente(self):
        validos = MOTIVOS_GANADA if self.estado == "ganada" else MOTIVOS_PERDIDA
        if self.motivo_cierre not in validos:
            raise ValueError(f"Motivo inválido para '{self.estado}'. Opciones: {', '.join(validos)}")
        if self.motivo_cierre == "Otro" and not (self.detalle and len(self.detalle) >= 5):
            raise ValueError("Con motivo 'Otro' describe el detalle")
        if self.estado == "perdida" and self.adicionales:
            raise ValueError("Una cotización perdida no lleva productos adicionales")
        return self


class PrecioIn(Estricto):
    precio_lista: int = Field(gt=0, le=100_000_000)


class StockIn(Estricto):
    stock: int = Field(ge=0, le=100_000)
    motivo: str = Field(min_length=3, max_length=200)


class ParametroIn(Estricto):
    valor: str = Field(min_length=1, max_length=300)


class RegistroClienteIn(Estricto):
    nombre: str = Field(min_length=2, max_length=80)
    correo: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    tipo_cliente: Segmento
    canal_preferido: Canal = "Web"
    acepta_ley_1581: bool
    autoriza_seguimiento: bool = False
    # El registro entrega una sesión: exige el mismo CAPTCHA que el ingreso (src/captcha.py).
    captcha_id: str | None = Field(default=None, max_length=64)
    captcha_respuesta: str | None = Field(default=None, max_length=8)
    captcha_token: str | None = Field(default=None, max_length=4096)

    @field_validator("correo")
    @classmethod
    def _correo(cls, v: str) -> str:
        if not _CORREO.match(v):
            raise ValueError("Correo inválido")
        return v.lower()

    @field_validator("acepta_ley_1581")
    @classmethod
    def _ley(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("Debes aceptar el tratamiento de datos (Ley 1581 de 2012)")
        return v

    @field_validator("nombre")
    @classmethod
    def _texto(cls, v: str) -> str:
        return _limpiar(v)

    @field_validator("password")
    @classmethod
    def _clave(cls, v: str) -> str:
        if v.isdigit() or v.isalpha() or len(set(v)) < 5:
            raise ValueError("La contraseña debe combinar letras y números (mínimo 10 caracteres)")
        return v


class ItemCarrito(Estricto):
    sku: str = SKU
    cantidad: int = Field(ge=1, le=50)


class CarritoIn(Estricto):
    items: list[ItemCarrito] = Field(min_length=1, max_length=10)
    canal: Canal = "Web"
    vehiculo: str | None = Field(default=None, max_length=80)
    observaciones: str | None = Field(default=None, max_length=500)
    codigo_campana: str | None = Field(default=None, pattern=r"^[A-Za-z0-9\-]{1,20}$")

    @field_validator("vehiculo", "observaciones")
    @classmethod
    def _texto(cls, v: str | None) -> str | None:
        return _limpiar(v) if v else v

    @model_validator(mode="after")
    def _sin_repetidos(self):
        skus = [i.sku for i in self.items]
        if len(skus) != len(set(skus)):
            raise ValueError("Cada referencia va una sola vez en el carrito (ajusta la cantidad)")
        return self


class SeguimientoIn(Estricto):
    autoriza: bool


class ActividadIn(Estricto):
    tipo: Literal["llamada", "whatsapp", "correo", "visita", "nota", "tarea"]
    descripcion: str = Field(min_length=3, max_length=500)
    resultado: Literal["contactado", "no_contesta", "interesado", "no_interesado", "pidio_baja"] | None = None
    vence: date | None = None
    cotizacion_codigo: str | None = Field(default=None, pattern=r"^W\d{5}$")

    @field_validator("descripcion")
    @classmethod
    def _texto(cls, v: str) -> str:
        return _limpiar(v)

    @model_validator(mode="after")
    def _coherente(self):
        if self.tipo == "tarea" and self.vence is None:
            raise ValueError("Una tarea necesita fecha de vencimiento")
        if self.tipo != "tarea" and self.vence is not None:
            raise ValueError("Solo las tareas llevan vencimiento")
        return self


class BajaIn(Estricto):
    motivo: str = Field(min_length=3, max_length=200)


class ConocimientoIn(Estricto):
    pregunta: str = Field(min_length=5, max_length=300)
    respuesta: str = Field(min_length=5, max_length=1500)
    categoria: str | None = Field(default=None, max_length=60)
