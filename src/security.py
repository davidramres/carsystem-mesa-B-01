"""Hash bcrypt, tokens JWT, verificación de roles y respaldos de SQLite.

Controles: 1 (hash), 2 (roles en la API), 4 (secretos en .env), 7 (respaldo y restauración).
"""
from __future__ import annotations

import logging
import os
import secrets
import sqlite3
import tempfile
import threading
import time
from datetime import timedelta
from pathlib import Path

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from .database import RAIZ, TABLAS_REQUERIDAS, ahora, conectar, ruta_db

log = logging.getLogger("carsystem")

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
_SECRET_EJEMPLO = "cambia_esta_clave_secreta_en_produccion"
_ALGORITMOS_PERMITIDOS = {"HS256", "HS384", "HS512"}
TOKEN_HORAS = 8


def hash_password(clave: str) -> str:
    return _pwd.hash(clave)


def verificar_password(clave: str, hash_guardado: str) -> bool:
    try:
        return _pwd.verify(clave, hash_guardado)
    except ValueError:
        return False


# Hash de relleno para que un correo inexistente tarde lo mismo que uno real.
_HASH_RELLENO = _pwd.hash(secrets.token_urlsafe(16))


def _clave_jwt() -> str:
    clave = os.getenv("SECRET_KEY", "")
    if not clave or clave == _SECRET_EJEMPLO or len(clave) < 32:
        global _CLAVE_EFIMERA
        if _CLAVE_EFIMERA is None:
            log.warning("SECRET_KEY ausente, de ejemplo o corta (<32). Se usa una clave aleatoria temporal: "
                        "las sesiones se cierran al reiniciar. Define SECRET_KEY en .env.")
            _CLAVE_EFIMERA = secrets.token_urlsafe(48)
        return _CLAVE_EFIMERA
    return clave


_CLAVE_EFIMERA: str | None = None


def _algoritmo() -> str:
    alg = os.getenv("ALGORITHM", "HS256")
    return alg if alg in _ALGORITMOS_PERMITIDOS else "HS256"


def crear_token(usuario_id: int, email: str, rol: str) -> str:
    momento = ahora()
    payload = {
        "sub": str(usuario_id),
        "email": email,
        "rol": rol,
        "iat": int(momento.timestamp()),
        "exp": int((momento + timedelta(hours=TOKEN_HORAS)).timestamp()),
        "tipo": "sesion",
    }
    return jwt.encode(payload, _clave_jwt(), algorithm=_algoritmo())


def crear_token_baja(cliente_id: str) -> str:
    """Enlace de baja del seguimiento (sin vencimiento corto: el cliente puede usarlo cuando quiera)."""
    momento = ahora()
    payload = {"sub": cliente_id, "tipo": "baja", "iat": int(momento.timestamp()),
               "exp": int((momento + timedelta(days=365)).timestamp())}
    return jwt.encode(payload, _clave_jwt(), algorithm=_algoritmo())


def crear_token_cliente(cliente_id: str) -> str:
    """Token de cliente (tipo distinto al del personal: nunca abre endpoints internos)."""
    momento = ahora()
    payload = {"sub": cliente_id, "tipo": "cliente", "rol": "cliente", "iat": int(momento.timestamp()),
               "exp": int((momento + timedelta(hours=TOKEN_HORAS)).timestamp())}
    return jwt.encode(payload, _clave_jwt(), algorithm=_algoritmo())


def autenticar_cliente(correo: str, clave: str) -> sqlite3.Row | None:
    con = conectar()
    try:
        fila = con.execute("SELECT * FROM clientes WHERE correo = ? AND password_hash IS NOT NULL",
                           (correo.lower(),)).fetchone()
    finally:
        con.close()
    if fila is None:
        verificar_password(clave, _HASH_RELLENO)
        return None
    return fila if verificar_password(clave, fila["password_hash"]) else None


def cliente_actual(cred: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> dict:
    if cred is None or cred.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión con tu cuenta de cliente")
    datos = leer_token(cred.credentials, "cliente")
    con = conectar()
    try:
        fila = con.execute("SELECT * FROM clientes WHERE cliente_id = ? AND password_hash IS NOT NULL",
                           (datos["sub"],)).fetchone()
    finally:
        con.close()
    if fila is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Cuenta no encontrada")
    return dict(fila)


def leer_token(token: str, tipo: str) -> dict:
    try:
        datos = jwt.decode(token, _clave_jwt(), algorithms=[_algoritmo()])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido o vencido")
    if datos.get("tipo") != tipo:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido")
    return datos


# ---------- Bloqueo por intentos fallidos de inicio de sesión ----------
_MAX_INTENTOS = 5
_BLOQUEO_SEG = 300
_intentos: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()


def verificar_bloqueo(clave: str) -> None:
    with _lock:
        fallos, hasta = _intentos.get(clave, (0, 0.0))
        if hasta and time.time() < hasta:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                "Demasiados intentos. Espera unos minutos e inténtalo de nuevo.")


def registrar_fallo(clave: str) -> None:
    with _lock:
        fallos, _ = _intentos.get(clave, (0, 0.0))
        fallos += 1
        hasta = time.time() + _BLOQUEO_SEG if fallos >= _MAX_INTENTOS else 0.0
        _intentos[clave] = (0 if hasta else fallos, hasta)


def limpiar_fallos(clave: str) -> None:
    with _lock:
        _intentos.pop(clave, None)


def autenticar(email: str, clave: str) -> sqlite3.Row | None:
    con = conectar()
    try:
        fila = con.execute(
            "SELECT id, email, password_hash, rol, activo FROM usuarios WHERE email = ?", (email.lower(),)
        ).fetchone()
    finally:
        con.close()
    if fila is None:
        verificar_password(clave, _HASH_RELLENO)
        return None
    if not fila["activo"] or not verificar_password(clave, fila["password_hash"]):
        return None
    return fila


# ---------- Dependencias de rol (control 2) ----------
_bearer = HTTPBearer(auto_error=False)


def usuario_actual(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if cred is None or cred.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión", headers={"WWW-Authenticate": "Bearer"})
    datos = leer_token(cred.credentials, "sesion")
    con = conectar()
    try:
        # El rol se toma de la base (no solo del token): si gerencia desactiva o cambia a alguien, aplica de inmediato.
        fila = con.execute("SELECT id, email, rol, activo FROM usuarios WHERE id = ?", (int(datos["sub"]),)).fetchone()
    finally:
        con.close()
    if fila is None or not fila["activo"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario inactivo")
    return {"id": fila["id"], "email": fila["email"], "rol": fila["rol"]}


def requiere_rol(*roles: str):
    def _dep(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu rol no tiene permiso para esta acción")
        return usuario
    return _dep


solo_gerencia = requiere_rol("gerencia")
equipo = requiere_rol("asesor", "gerencia")


# ---------- Respaldo y restauración (control 7) ----------
DIR_RESPALDOS = Path(os.getenv("CARSYSTEM_RESPALDOS", str(RAIZ / "respaldos")))
_SQLITE_CABECERA = b"SQLite format 3\x00"
_lock_db = threading.Lock()


def crear_respaldo() -> Path:
    """Copia consistente con la API de backup de SQLite (no un copy del archivo en caliente)."""
    DIR_RESPALDOS.mkdir(parents=True, exist_ok=True)
    destino = DIR_RESPALDOS / f"carsystem_{ahora().strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}.db"
    with _lock_db:
        origen = sqlite3.connect(ruta_db())
        copia = sqlite3.connect(destino)
        try:
            origen.backup(copia)
        finally:
            copia.close()
            origen.close()
    return destino


def validar_archivo_sqlite(ruta: Path) -> None:
    with ruta.open("rb") as f:
        if f.read(16) != _SQLITE_CABECERA:
            raise ValueError("El archivo no es una base SQLite")
    con = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("La base está dañada (integrity_check)")
        tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        faltan = TABLAS_REQUERIDAS - tablas
        if faltan:
            raise ValueError("Faltan tablas: " + ", ".join(sorted(faltan)))
        if con.execute("SELECT COUNT(*) FROM usuarios WHERE rol = 'gerencia' AND activo = 1").fetchone()[0] == 0:
            raise ValueError("El respaldo no tiene ningún usuario de gerencia activo")
    finally:
        con.close()


def restaurar_respaldo(contenido: bytes) -> Path:
    """Valida el archivo, respalda la base actual y la reemplaza. Devuelve el respaldo previo."""
    if len(contenido) > 50 * 1024 * 1024:
        raise ValueError("Archivo demasiado grande (máx. 50 MB)")
    with tempfile.TemporaryDirectory() as tmp:
        ruta_tmp = Path(tmp) / "restaurar.db"
        ruta_tmp.write_bytes(contenido)
        validar_archivo_sqlite(ruta_tmp)
        previo = crear_respaldo()
        with _lock_db:
            origen = sqlite3.connect(ruta_tmp)
            destino = sqlite3.connect(ruta_db())
            try:
                origen.backup(destino)
            finally:
                destino.close()
                origen.close()
    return previo
