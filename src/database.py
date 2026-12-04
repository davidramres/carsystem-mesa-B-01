"""Conexión SQLite, esquema, auditoría y carga inicial de los CSV del expediente.

Reglas:
- Todas las consultas usan parámetros `?`. El SQL de este archivo son constantes.
- init_db() es idempotente: crea tablas si no existen y carga cada CSV solo si su
  tabla está vacía, para no sobrescribir datos en reinicios.
"""
from __future__ import annotations

import csv
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DATA = RAIZ / "data"
TZ_CO = timezone(timedelta(hours=-5))  # Colombia no tiene horario de verano
log = logging.getLogger("carsystem")


def ruta_db() -> Path:
    return Path(os.getenv("CARSYSTEM_DB", str(RAIZ / "carsystem.db")))


def ahora() -> datetime:
    return datetime.now(TZ_CO)


def ahora_iso() -> str:
    return ahora().isoformat(timespec="seconds")


def conectar() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI puede abrir y cerrar la conexión de una petición en hilos distintos.
    # Cada petición usa su propia conexión (nunca se comparte entre peticiones).
    con = sqlite3.connect(ruta_db(), timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_db():
    """Dependencia de FastAPI: una conexión por petición."""
    con = conectar()
    try:
        yield con
    finally:
        con.close()


def registrar_auditoria(con: sqlite3.Connection, usuario_id: int | None, accion: str, detalle: str) -> None:
    """Control 6: quién, qué y cuándo. Se llama dentro de la misma transacción del cambio."""
    con.execute(
        "INSERT INTO auditoria (usuario_id, accion, detalle, timestamp) VALUES (?, ?, ?, ?)",
        (usuario_id, accion, detalle, ahora_iso()),
    )


ESQUEMA = """
CREATE TABLE IF NOT EXISTS referencias (
    sku TEXT PRIMARY KEY,
    producto TEXT NOT NULL,
    categoria TEXT NOT NULL,
    marca TEXT NOT NULL,
    referencia_fabricante TEXT,
    compatibilidad TEXT,
    especificacion TEXT,
    garantia_meses INTEGER,
    proveedor TEXT,
    ubicacion TEXT,
    precio_lista INTEGER NOT NULL CHECK (precio_lista > 0),
    costo INTEGER NOT NULL CHECK (costo > 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    stock_registrado_hoja INTEGER,
    stock_minimo INTEGER NOT NULL DEFAULT 0,
    tiempo_reposicion_dias INTEGER NOT NULL DEFAULT 0,
    unidades_vendidas_jul_sep INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS compatibilidad (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL REFERENCES referencias(sku),
    marca_vehiculo TEXT NOT NULL,
    linea TEXT NOT NULL,
    anio_desde INTEGER,
    anio_hasta INTEGER,
    nota TEXT
);
CREATE INDEX IF NOT EXISTS ix_compat_sku ON compatibilidad(sku);

CREATE TABLE IF NOT EXISTS clientes (
    cliente_id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    segmento TEXT NOT NULL,
    canal_preferido TEXT,
    ciudad TEXT,
    condicion_pago TEXT,
    fecha_registro TEXT,
    correo TEXT,
    autoriza_tratamiento_datos TEXT,
    fecha_consentimiento TEXT,
    autoriza_seguimiento INTEGER NOT NULL DEFAULT 0,
    seguimiento_baja_fecha TEXT,
    origen TEXT NOT NULL DEFAULT 'expediente',
    password_hash TEXT,
    cuenta_creada TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_clientes_correo ON clientes(correo) WHERE correo IS NOT NULL;

CREATE TABLE IF NOT EXISTS campanas (
    campana_id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    canal TEXT,
    tipo TEXT,
    fecha_inicio TEXT,
    fecha_fin TEXT,
    inversion_cop INTEGER NOT NULL DEFAULT 0,
    alcance INTEGER,
    clics INTEGER,
    contactos_registrados INTEGER,
    cotizaciones_con_origen INTEGER,
    ventas_con_origen INTEGER,
    valor_ventas_con_origen_cop INTEGER
);

CREATE TABLE IF NOT EXISTS historico_cotizaciones (
    cotizacion_id TEXT PRIMARY KEY,
    fecha TEXT NOT NULL,
    cliente_id TEXT,
    sku TEXT,
    cantidad INTEGER,
    canal TEXT,
    horas_respuesta REAL,
    estado TEXT,
    motivo_perdida TEXT
);

CREATE TABLE IF NOT EXISTS ventas (
    venta_id TEXT PRIMARY KEY,
    cotizacion_id TEXT,
    fecha TEXT NOT NULL,
    cliente_id TEXT,
    sku TEXT,
    cantidad INTEGER,
    valor_cop INTEGER,
    origen TEXT NOT NULL DEFAULT 'expediente'
);

-- Contactos del expediente (origen y campaña de cada conversación): línea base de atribución.
CREATE TABLE IF NOT EXISTS interacciones (
    interaccion_id TEXT PRIMARY KEY,
    fecha TEXT,
    hora_entrada TEXT,
    canal TEXT,
    cliente_id TEXT,
    origen_contacto TEXT,
    campana_id TEXT,
    asesor_id TEXT,
    motivo TEXT,
    cotizacion_id TEXT,
    sku_consultado TEXT,
    minutos_primera_respuesta REAL,
    minutos_envio_precio REAL,
    resultado TEXT
);
CREATE INDEX IF NOT EXISTS ix_inter_cot ON interacciones(cotizacion_id);

CREATE TABLE IF NOT EXISTS pqr (
    pqr_id TEXT PRIMARY KEY,
    fecha TEXT,
    cliente_id TEXT,
    venta_id TEXT,
    cotizacion_id TEXT,
    sku TEXT,
    tipo TEXT,
    canal TEXT,
    descripcion TEXT,
    estado TEXT,
    dias_resolucion INTEGER,
    responsable TEXT
);

CREATE TABLE IF NOT EXISTS base_conocimiento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pregunta TEXT NOT NULL,
    respuesta TEXT NOT NULL,
    categoria TEXT
);

CREATE TABLE IF NOT EXISTS parametros (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    descripcion TEXT
);

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('asesor', 'gerencia')),
    activo INTEGER NOT NULL DEFAULT 1,
    creado TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cotizaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT UNIQUE,
    cliente_id TEXT NOT NULL REFERENCES clientes(cliente_id),
    sku TEXT NOT NULL REFERENCES referencias(sku),
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    canal TEXT NOT NULL,
    segmento TEXT NOT NULL,
    vehiculo TEXT,
    observaciones TEXT,
    codigo_campana TEXT,
    campana_id TEXT,
    version_ab TEXT NOT NULL,
    rama TEXT NOT NULL CHECK (rama IN ('A', 'B')),
    precio_lista_unit INTEGER,
    precio_unit INTEGER,
    descuento_pct REAL,
    reglas_aplicadas TEXT,
    total INTEGER,
    vigencia_hasta TEXT,
    estado TEXT NOT NULL CHECK (estado IN
        ('respondida_auto', 'pendiente_asesor', 'respondida_asesor', 'ganada', 'perdida')),
    es_automatica INTEGER NOT NULL DEFAULT 0,
    fecha_solicitud TEXT NOT NULL,
    fecha_respuesta TEXT,
    segundos_respuesta REAL,
    urgencia_ia TEXT,
    borrador_ia TEXT,
    fuente_ia TEXT,
    version_instrucciones_ia TEXT,
    respuesta_final TEXT,
    asesor_id INTEGER REFERENCES usuarios(id),
    motivo_cierre TEXT,
    detalle_cierre TEXT,
    fecha_cierre TEXT,
    recuperada INTEGER NOT NULL DEFAULT 0,
    venta_cruzada INTEGER NOT NULL DEFAULT 0,
    carrito_id TEXT
);
CREATE INDEX IF NOT EXISTS ix_cot_estado ON cotizaciones(estado);

CREATE TABLE IF NOT EXISTS cotizacion_adicionales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cotizacion_id INTEGER NOT NULL REFERENCES cotizaciones(id),
    sku TEXT NOT NULL REFERENCES referencias(sku),
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unit INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS mensajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cotizacion_id INTEGER REFERENCES cotizaciones(id),
    tipo TEXT NOT NULL,
    version_ab TEXT,
    estado_envio TEXT NOT NULL,
    detalle TEXT,
    timestamp TEXT NOT NULL
);

-- CRM: interacciones registradas por el equipo y tareas con vencimiento.
CREATE TABLE IF NOT EXISTS actividades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id TEXT NOT NULL REFERENCES clientes(cliente_id),
    cotizacion_id INTEGER REFERENCES cotizaciones(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('llamada', 'whatsapp', 'correo', 'visita', 'nota', 'tarea')),
    descripcion TEXT NOT NULL,
    resultado TEXT CHECK (resultado IS NULL OR resultado IN
        ('contactado', 'no_contesta', 'interesado', 'no_interesado', 'pidio_baja')),
    vence TEXT,
    completada INTEGER NOT NULL DEFAULT 0,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    creado TEXT NOT NULL,
    completada_en TEXT
);
CREATE INDEX IF NOT EXISTS ix_act_cliente ON actividades(cliente_id);
CREATE INDEX IF NOT EXISTS ix_act_tareas ON actividades(tipo, completada);

-- Métrica anónima del asistente (sin texto ni datos del cliente).
CREATE TABLE IF NOT EXISTS consultas_asistente (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    fuente TEXT NOT NULL,
    productos_encontrados INTEGER NOT NULL,
    skus_sugeridos TEXT,
    derivada INTEGER NOT NULL DEFAULT 0,
    version TEXT
);

-- CAPTCHA del ingreso: solo el hash de la respuesta; caduca y es de un solo uso.
CREATE TABLE IF NOT EXISTS captchas (
    id TEXT PRIMARY KEY,
    respuesta_hash TEXT NOT NULL,
    expira_en TEXT NOT NULL,
    usado INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    accion TEXT NOT NULL,
    detalle TEXT NOT NULL,
    timestamp TEXT NOT NULL
);
"""

# Valores provisionales: el equipo de negocio (E-Commerce) los ajusta en
# data/parametros.csv o gerencia los edita desde el panel (queda en auditoría).
PARAMETROS_POR_DEFECTO: list[tuple[str, str, str]] = [
    ("margen_minimo", "0.25", "Margen mínimo sobre precio de venta (0-1). Ninguna regla ni oferta lo rompe."),
    ("desc_taller_recurrente", "0.05", "Descuento segmento taller recurrente (contado)"),
    ("desc_taller_credito", "0.03", "Descuento segmento taller a crédito"),
    ("desc_particular", "0.00", "Descuento segmento particular"),
    ("desc_volumen", "0.03", "Descuento adicional por volumen para talleres"),
    ("volumen_min_unidades", "4", "Unidades mínimas para descuento por volumen"),
    ("descuento_max_total", "0.15", "Tope de descuento combinado"),
    ("oferta_nombre", "Oferta de inauguración", "Nombre de la oferta vigente"),
    ("oferta_pct", "0.05", "Descuento de la oferta de inauguración"),
    ("oferta_inicio", "2026-12-01", "Inicio de la oferta (AAAA-MM-DD)"),
    ("oferta_fin", "2026-12-31", "Fin de la oferta (AAAA-MM-DD)"),
    ("vigencia_horas", "48", "Horas de vigencia de una cotización"),
    ("meta_mediana_horas", "0.5", "Meta: mediana del tiempo de respuesta (horas)"),
    ("meta_tasa_cierre", "0.50", "Meta: tasa de cierre"),
    ("meta_pct_automaticas", "0.60", "Meta: porcentaje de respuestas automáticas"),
    ("meta_pct_con_canal", "1.00", "Meta: cotizaciones con canal registrado"),
    ("recordatorio_texto_A",
     "Hola, tu cotización {codigo} de {producto} sigue vigente hasta {vigencia}. ¿Te ayudamos a confirmarla?",
     "Recordatorio versión A (Contenidos)"),
    ("recordatorio_texto_B",
     "Aún tenemos reservado el precio de {producto} (cotización {codigo}) hasta {vigencia}. Responde este correo y lo despachamos.",
     "Recordatorio versión B (Contenidos)"),
    ("max_mensajes_seguimiento", "2", "Máximo de mensajes de seguimiento por cotización"),
    ("recordatorio_automatico", "1", "1 = la API envía los recordatorios sola por Make; 0 = solo manuales"),
    ("plazo_recordatorio_minutos", "2", "Minutos desde la respuesta (o el último recordatorio) para recordar. 2 para la prueba del jurado; 1440 (24 h) en operación"),
    ("meta_recuperadas", "3", "Meta: cotizaciones ganadas después de un recordatorio"),
    ("meta_ventas_cruzadas", "3", "Meta: cierres con producto adicional (venta cruzada)"),
    ("meta_conversion_segmento", "0.50", "Meta: conversión mínima de cada segmento"),
    ("meta_conversion_ab", "0.30", "Meta: conversión de la versión ganadora del recordatorio"),
    ("roas_minimo", "2.0", "Umbral de ROAS: por debajo, la API marca la campaña y puede alertar a Make"),
    ("costo_maximo_por_venta", "150000", "Costo máximo aceptable por venta (COP), Marketing"),
]

TABLAS_REQUERIDAS = {
    "referencias", "compatibilidad", "clientes", "campanas", "historico_cotizaciones",
    "ventas", "pqr", "base_conocimiento", "parametros", "usuarios", "cotizaciones",
    "cotizacion_adicionales", "mensajes", "auditoria", "actividades",
}

_DEFAULT_PASSWORDS = {"CambiarPorClaveSegura123!", "CambiarPorClaveSegura456!", ""}


def _leer_csv(nombre: str) -> list[dict[str, str]]:
    ruta = DATA / nombre
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in fila.items()} for fila in csv.DictReader(f)]


def _int(valor: str | None) -> int | None:
    if valor is None or valor == "":
        return None
    return int(float(valor))


def _float(valor: str | None) -> float | None:
    if valor is None or valor == "":
        return None
    return float(valor)


# Tablas que no exige la validación de un respaldo (se crean solas al restaurar con init_db).
TABLAS_OPCIONALES = {"interacciones", "consultas_asistente"}


def _vacia(con: sqlite3.Connection, tabla: str) -> bool:
    # `tabla` siempre es una constante de este módulo, nunca entrada del usuario. La lista blanca se valida con
    # if (no con assert, que Python desactiva al ejecutar con -O).
    if tabla not in TABLAS_REQUERIDAS | TABLAS_OPCIONALES:
        raise ValueError(f"Tabla no permitida: {tabla!r}")
    return con.execute("SELECT COUNT(*) FROM " + tabla).fetchone()[0] == 0


def _cargar_referencias(con: sqlite3.Connection) -> int:
    productos = {p["sku"]: p for p in _leer_csv("productos.csv")}
    filas = 0
    for inv in _leer_csv("inventario.csv"):
        p = productos.get(inv["sku"])
        if not p:
            continue
        con.execute(
            """INSERT INTO referencias (sku, producto, categoria, marca, referencia_fabricante,
                   compatibilidad, especificacion, garantia_meses, proveedor, ubicacion,
                   precio_lista, costo, stock, stock_registrado_hoja, stock_minimo,
                   tiempo_reposicion_dias, unidades_vendidas_jul_sep)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                p["sku"], p["producto"], p["categoria"], p["marca"], p["referencia_fabricante"],
                p["compatibilidad"], p["especificacion"], _int(p["garantia_meses"]), p["proveedor"],
                inv["ubicacion"], _int(p["precio_cop"]), _int(inv["costo_promedio_cop"]),
                _int(inv["stock_fisico"]), _int(inv["stock_registrado"]), _int(inv["stock_minimo"]) or 0,
                _int(inv["tiempo_reposicion_dias"]) or 0, _int(inv["unidades_vendidas_jul_sep"]) or 0,
            ),
        )
        filas += 1
    return filas


def _cargar_compatibilidad(con: sqlite3.Connection) -> int:
    filas = _leer_csv("compatibilidad.csv")
    for c in filas:
        con.execute(
            "INSERT INTO compatibilidad (sku, marca_vehiculo, linea, anio_desde, anio_hasta, nota) VALUES (?, ?, ?, ?, ?, ?)",
            (c["sku"], c["marca_vehiculo"], c["linea"], _int(c["anio_desde"]), _int(c["anio_hasta"]), c["nota"] or None),
        )
    return len(filas)


def _cargar_clientes(con: sqlite3.Connection) -> int:
    filas = _leer_csv("clientes.csv")
    for c in filas:
        con.execute(
            """INSERT INTO clientes (cliente_id, nombre, segmento, canal_preferido, ciudad, condicion_pago,
                   fecha_registro, autoriza_tratamiento_datos, origen)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'expediente')""",
            (c["cliente_id"], c["nombre"], c["segmento"], c["canal_preferido"], c["ciudad"] or None,
             c["condicion_pago"], c["fecha_registro"], c["autoriza_tratamiento_datos"]),
        )
    return len(filas)


def _cargar_campanas(con: sqlite3.Connection, solo_equipo: bool = False) -> int:
    """Expediente (solo con la tabla vacía) + campañas propias del equipo (se agregan si faltan, en cada arranque)."""
    filas = ([] if solo_equipo else _leer_csv("campanas.csv")) + _leer_csv("campanas_equipo.csv")
    for c in filas:
        con.execute(
            """INSERT OR IGNORE INTO campanas (campana_id, nombre, canal, tipo, fecha_inicio, fecha_fin,
                   inversion_cop, alcance, clics, contactos_registrados, cotizaciones_con_origen,
                   ventas_con_origen, valor_ventas_con_origen_cop)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (c["campana_id"], c["nombre"], c.get("canal"), c.get("tipo"), c.get("fecha_inicio"), c.get("fecha_fin"),
             _int(c.get("inversion_cop")) or 0, _int(c.get("alcance")), _int(c.get("clics")),
             _int(c.get("contactos_registrados")), _int(c.get("cotizaciones_con_origen")),
             _int(c.get("ventas_con_origen")), _int(c.get("valor_ventas_con_origen_cop"))),
        )
    return len(filas)


def _cargar_historico(con: sqlite3.Connection) -> int:
    filas = _leer_csv("cotizaciones.csv")
    for c in filas:
        con.execute(
            """INSERT INTO historico_cotizaciones (cotizacion_id, fecha, cliente_id, sku, cantidad, canal,
                   horas_respuesta, estado, motivo_perdida) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (c["cotizacion_id"], c["fecha"], c["cliente_id"], c["sku"], _int(c["cantidad"]), c["canal"] or None,
             _float(c["horas_respuesta"]), c["estado"], c["motivo_perdida"] or None),
        )
    return len(filas)


def _cargar_ventas(con: sqlite3.Connection) -> int:
    filas = _leer_csv("ventas.csv")
    for v in filas:
        con.execute(
            "INSERT INTO ventas (venta_id, cotizacion_id, fecha, cliente_id, sku, cantidad, valor_cop) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (v["venta_id"], v["cotizacion_id"] or None, v["fecha"], v["cliente_id"], v["sku"],
             _int(v["cantidad"]), _int(v["valor_cop"])),
        )
    return len(filas)


def _cargar_pqr(con: sqlite3.Connection) -> int:
    filas = _leer_csv("pqr.csv")
    for p in filas:
        con.execute(
            """INSERT INTO pqr (pqr_id, fecha, cliente_id, venta_id, cotizacion_id, sku, tipo, canal,
                   descripcion, estado, dias_resolucion, responsable) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (p["pqr_id"], p["fecha"], p["cliente_id"], p["venta_id"] or None, p["cotizacion_id"] or None, p["sku"],
             p["tipo"], p["canal"], p["descripcion"], p["estado"], _int(p["dias_resolucion"]), p["responsable"]),
        )
    return len(filas)


def _cargar_base_conocimiento(con: sqlite3.Connection) -> int:
    filas = _leer_csv("base_conocimiento.csv")
    for b in filas:
        con.execute(
            "INSERT INTO base_conocimiento (pregunta, respuesta, categoria) VALUES (?, ?, ?)",
            (b["pregunta"], b["respuesta"], b.get("categoria") or None),
        )
    return len(filas)


def _cargar_parametros(con: sqlite3.Connection) -> None:
    # Primero los del equipo de negocio (si existen) y luego los valores por defecto.
    # INSERT OR IGNORE: nunca pisa un valor ya guardado o editado por gerencia.
    for p in _leer_csv("parametros.csv"):
        con.execute(
            "INSERT OR IGNORE INTO parametros (clave, valor, descripcion) VALUES (?, ?, ?)",
            (p["clave"], p["valor"], p.get("descripcion")),
        )
    for clave, valor, descripcion in PARAMETROS_POR_DEFECTO:
        con.execute(
            "INSERT OR IGNORE INTO parametros (clave, valor, descripcion) VALUES (?, ?, ?)",
            (clave, valor, descripcion),
        )


def _crear_usuarios_iniciales(con: sqlite3.Connection) -> None:
    from .security import hash_password  # import tardío para evitar ciclo

    for var_user, var_pass, rol in (("ADMIN_USER", "ADMIN_PASS", "gerencia"), ("ASESOR_USER", "ASESOR_PASS", "asesor")):
        email = (os.getenv(var_user) or "").strip().lower()
        clave = os.getenv(var_pass) or ""
        if not email:
            continue
        if clave in _DEFAULT_PASSWORDS or len(clave) < 10:
            log.warning("No se crea %s: %s vacía, por defecto o con menos de 10 caracteres. Cámbiala en .env.", email, var_pass)
            continue
        existe = con.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
        if existe:
            continue
        con.execute(
            "INSERT INTO usuarios (email, password_hash, rol, activo, creado) VALUES (?, ?, ?, 1, ?)",
            (email, hash_password(clave), rol, ahora_iso()),
        )
        log.info("Usuario inicial creado: %s (%s)", email, rol)


def _cargar_interacciones(con: sqlite3.Connection) -> int:
    filas = _leer_csv("interacciones.csv")
    for x in filas:
        con.execute(
            """INSERT INTO interacciones (interaccion_id, fecha, hora_entrada, canal, cliente_id, origen_contacto,
                   campana_id, asesor_id, motivo, cotizacion_id, sku_consultado, minutos_primera_respuesta,
                   minutos_envio_precio, resultado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (x["interaccion_id"], x["fecha"], x["hora_entrada"], x["canal"] or None, x["cliente_id"] or None,
             x["origen_contacto"] or None, x["campana_id"] or None, x["asesor_id"] or None, x["motivo"] or None,
             x["cotizacion_id"] or None, x["sku_consultado"] or None, _float(x["minutos_primera_respuesta"]),
             _float(x["minutos_envio_precio"]), x["resultado"] or None),
        )
    return len(filas)


CARGAS = [
    ("referencias", _cargar_referencias),
    ("compatibilidad", _cargar_compatibilidad),
    ("clientes", _cargar_clientes),
    ("campanas", _cargar_campanas),
    ("historico_cotizaciones", _cargar_historico),
    ("ventas", _cargar_ventas),
    ("pqr", _cargar_pqr),
    ("base_conocimiento", _cargar_base_conocimiento),
    ("interacciones", _cargar_interacciones),
]


# Columnas agregadas después de la primera versión: se añaden a bases ya creadas sin perder datos.
MIGRACIONES = [
    ("clientes", "password_hash", "ALTER TABLE clientes ADD COLUMN password_hash TEXT"),
    ("clientes", "cuenta_creada", "ALTER TABLE clientes ADD COLUMN cuenta_creada TEXT"),
    ("cotizaciones", "carrito_id", "ALTER TABLE cotizaciones ADD COLUMN carrito_id TEXT"),
    # Hito 3: primera respuesta ENVIADA al cliente (cuando Make confirma o se simula), distinta de la generación.
    ("cotizaciones", "fecha_primer_envio", "ALTER TABLE cotizaciones ADD COLUMN fecha_primer_envio TEXT"),
    ("cotizaciones", "segundos_primer_envio", "ALTER TABLE cotizaciones ADD COLUMN segundos_primer_envio REAL"),
    ("cotizaciones", "estado_envio_cliente", "ALTER TABLE cotizaciones ADD COLUMN estado_envio_cliente TEXT"),
]


def _migrar(con: sqlite3.Connection) -> None:
    for tabla, columna, sql in MIGRACIONES:
        if tabla not in TABLAS_REQUERIDAS:
            raise ValueError(f"Tabla no permitida: {tabla!r}")
        columnas = {r[1] for r in con.execute("SELECT * FROM pragma_table_info(?)", (tabla,))}
        if columna not in columnas:
            con.execute(sql)
            log.info("Migración: %s.%s agregada", tabla, columna)


def _rellenar_primer_envio(con: sqlite3.Connection) -> int:
    """Cotizaciones anteriores a la columna fecha_primer_envio: la toma del primer mensaje de respuesta al cliente
    ya registrado en `mensajes` (enviado o simulado). Idempotente: solo toca filas sin marca."""
    filas = con.execute(
        """SELECT c.id, c.fecha_solicitud,
                  (SELECT m.timestamp FROM mensajes m WHERE m.cotizacion_id = c.id
                     AND m.tipo IN ('cotizacion_automatica', 'respuesta_asesor') AND m.estado_envio IN ('enviado', 'simulado')
                   ORDER BY m.id LIMIT 1) AS primer,
                  (SELECT m.estado_envio FROM mensajes m WHERE m.cotizacion_id = c.id
                     AND m.tipo IN ('cotizacion_automatica', 'respuesta_asesor')
                   ORDER BY m.id DESC LIMIT 1) AS ultimo
           FROM cotizaciones c WHERE c.fecha_primer_envio IS NULL"""
    ).fetchall()
    n = 0
    for f in filas:
        if not f["primer"]:
            continue
        seg = max(0.0, round((datetime.fromisoformat(f["primer"]) - datetime.fromisoformat(f["fecha_solicitud"])).total_seconds(), 3))
        con.execute("UPDATE cotizaciones SET fecha_primer_envio = ?, segundos_primer_envio = ?, estado_envio_cliente = ? "
                    "WHERE id = ? AND fecha_primer_envio IS NULL", (f["primer"], seg, f["ultimo"], f["id"]))
        n += 1
    return n


def init_db() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    con = conectar()
    try:
        with con:
            con.executescript(ESQUEMA)
        with con:
            _migrar(con)
            if (n := _rellenar_primer_envio(con)):
                log.info("Migración: primera respuesta enviada rellenada en %d cotizaciones anteriores", n)
            con.execute("CREATE INDEX IF NOT EXISTS ix_cot_carrito ON cotizaciones(carrito_id)")
        with con:
            for tabla, cargar in CARGAS:
                if _vacia(con, tabla):
                    n = cargar(con)
                    if n:
                        log.info("Cargados %d registros en %s", n, tabla)
            _cargar_parametros(con)
            _cargar_campanas(con, solo_equipo=True)
            _crear_usuarios_iniciales(con)
        total = con.execute("SELECT COUNT(*) FROM referencias").fetchone()[0]
        log.info("Base lista en %s: %d referencias", ruta_db(), total)
    finally:
        con.close()


if __name__ == "__main__":
    init_db()
