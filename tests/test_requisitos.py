"""Requisitos de la guía que dependen del frente de negocio y del seguimiento automático."""
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from src.database import PARAMETROS_POR_DEFECTO, conectar
from src.services.precios import calcular_precio, piso_por_margen

DATA = Path(__file__).resolve().parents[1] / "data"


def _leer(nombre):
    with (DATA / nombre).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


PRODUCTOS = {p["sku"]: int(p["precio_cop"]) for p in _leer("productos.csv")}
COSTOS = {i["sku"]: int(i["costo_promedio_cop"]) for i in _leer("inventario.csv")}
PARAMS = {clave: valor for clave, valor, _ in PARAMETROS_POR_DEFECTO}


# ---------------------------------------------------------------- casos de precio de E-Commerce (data/casos_precio.csv)
@pytest.mark.parametrize("caso", _leer("casos_precio.csv"), ids=lambda c: f"caso{c['caso']}-{c['sku']}")
def test_casos_de_precio_del_equipo(caso):
    params = dict(PARAMS)
    if caso["margen_minimo"]:
        params["margen_minimo"] = caso["margen_minimo"]
    r = calcular_precio(PRODUCTOS[caso["sku"]], COSTOS[caso["sku"]], int(caso["cantidad"]), caso["segmento"],
                        params, date.fromisoformat(caso["fecha"]))
    assert r.precio_unit == int(caso["precio_unitario_esperado"]), caso["descripcion"]
    assert r.precio_unit >= piso_por_margen(COSTOS[caso["sku"]], float(params["margen_minimo"]))


def test_hay_al_menos_cinco_casos_de_precio():
    assert len(_leer("casos_precio.csv")) >= 5


# ---------------------------------------------------------------- seguimiento automático (la API avisa a Make)
def _envejecer(cot_id, minutos):
    con = conectar()
    try:
        with con:
            fila = con.execute("SELECT fecha_respuesta FROM cotizaciones WHERE id = ?", (cot_id,)).fetchone()
            nueva = (datetime.fromisoformat(fila[0]) - timedelta(minutes=minutos)).isoformat(timespec="milliseconds")
            con.execute("UPDATE cotizaciones SET fecha_respuesta = ? WHERE id = ?", (nueva, cot_id))
            con.execute("UPDATE mensajes SET timestamp = ? WHERE cotizacion_id = ? AND tipo = 'recordatorio'", (nueva, cot_id))
    finally:
        con.close()


def test_recordatorio_automatico_respeta_plazo_maximo_y_autorizacion(client, asesor, gerencia, solicitud):
    from src.main import procesar_recordatorios_automaticos

    con_permiso = client.post("/api/cotizaciones", json=dict(solicitud, correo="auto1@ejemplo.com")).json()["codigo"]
    sin_permiso = client.post("/api/cotizaciones", json=dict(solicitud, correo="auto2@ejemplo.com",
                                                             autoriza_seguimiento=False)).json()["codigo"]

    def fila(codigo):
        lista = client.get("/api/asesor/cotizaciones", params={"grupo": "respondidas"}, headers=asesor).json()["cotizaciones"]
        return next(c for c in lista if c["codigo"] == codigo)

    procesar_recordatorios_automaticos()
    assert fila(con_permiso)["recordatorios"] == 0  # aún no se cumple el plazo de 2 minutos

    _envejecer(fila(con_permiso)["id"], 3)
    _envejecer(fila(sin_permiso)["id"], 3)
    procesar_recordatorios_automaticos()
    assert fila(con_permiso)["recordatorios"] == 1 and fila(sin_permiso)["recordatorios"] == 0

    procesar_recordatorios_automaticos()
    assert fila(con_permiso)["recordatorios"] == 1  # el siguiente espera otro plazo
    _envejecer(fila(con_permiso)["id"], 3)
    procesar_recordatorios_automaticos()
    _envejecer(fila(con_permiso)["id"], 3)
    procesar_recordatorios_automaticos()
    assert fila(con_permiso)["recordatorios"] == 2  # máximo 2 mensajes

    acciones = [a["accion"] for a in client.get("/api/auditoria", headers=gerencia).json()]
    assert "recordatorio_automatico" in acciones


def test_plazo_configurable_por_gerencia(client, gerencia, asesor):
    url = "/api/admin/parametros/plazo_recordatorio_minutos"
    assert client.put(url, json={"valor": "1440"}, headers=gerencia).status_code == 200
    assert client.put(url, json={"valor": "0"}, headers=gerencia).status_code == 422
    assert client.put("/api/admin/parametros/max_mensajes_seguimiento", json={"valor": "3"}, headers=gerencia).status_code == 422
    assert client.put(url, json={"valor": "2"}, headers=asesor).status_code == 403
    client.put(url, json={"valor": "2"}, headers=gerencia)


# ---------------------------------------------------------------- 9 indicadores con línea base y meta
def test_nueve_indicadores_con_linea_base_y_meta(client):
    r = client.get("/api/reportes/resumen").json()
    for clave in ("mediana_horas_respuesta", "pct_respuestas_automaticas", "tasa_cierre", "pct_con_canal",
                  "recuperadas_tras_recordatorio", "ventas_cruzadas"):
        assert clave in r["linea_base"] and clave in r["mvp"]
    for meta in ("meta_mediana_horas", "meta_pct_automaticas", "meta_tasa_cierre", "meta_pct_con_canal",
                 "meta_recuperadas", "meta_ventas_cruzadas", "meta_conversion_segmento", "meta_conversion_ab", "roas_minimo"):
        assert meta in r["metas"], meta
    assert {"taller_credito", "particular"} <= set(r["conversion_por_segmento"])
    assert {"conversion_linea_base", "valor_ventas_cop", "cumple_meta"} <= set(r["conversion_por_segmento"]["particular"])
    assert set(r["conversion_por_version_ab"]) == {"A", "B"}
    campanas = r["roas_por_campana"]
    assert len([c for c in campanas if c["roas"] is not None]) >= 2
    c1 = next(c for c in campanas if c["campana_id"] == "CMP-01")
    assert c1["escenario_menos_20_inversion"] == 520000 and c1["alerta_roas"] is True


def test_alerta_roas_solo_gerencia(client, gerencia, asesor):
    assert client.post("/api/admin/alertas/roas", headers=asesor).status_code == 403
    r = client.post("/api/admin/alertas/roas", headers=gerencia).json()
    assert r["envio"] == "simulado" and all(c["alerta_roas"] for c in r["campanas_en_alerta"])


def test_campana_propia_de_lanzamiento(client, solicitud):
    assert any(c["campana_id"] == "LAN-01" for c in client.get("/api/reportes/campanas").json())
    d = client.post("/api/cotizaciones", json=dict(solicitud, correo="lanz@ejemplo.com", codigo_campana="WA-LAN01")).json()
    regs = client.get("/api/reportes/kpis").json()
    assert next(r for r in regs if r["cotizacion_id"] == d["codigo"])["campana_id"] == "LAN-01"


def test_casos_gemini_versionados_en_instrucciones():
    from src.services import ai_service
    texto = ai_service.instrucciones()
    assert f"CASOS DE REFERENCIA ({ai_service.VERSION_INSTRUCCIONES}" in texto
    assert sum(1 for linea in texto.splitlines() if linea.startswith('- "')) == 8


def test_linea_base_de_origen_viene_de_interacciones(client):
    """La guía: muchas cotizaciones no tienen canal de origen. La línea base sale de interacciones.csv."""
    r = client.get("/api/reportes/resumen").json()
    assert r["linea_base"]["pct_con_canal"] == pytest.approx(79 / 96, abs=1e-4)  # 82,3 %
    regs = [x for x in client.get("/api/reportes/kpis").json() if x["origen"] == "historico"]
    assert sum(1 for x in regs if x["campana_id"]) == 27
    assert all(x["origen_contacto"] != "No registrado" for x in regs if x["con_canal"])
    mvp = [x for x in client.get("/api/reportes/kpis").json() if x["origen"] == "mvp"]
    assert all(x["con_canal"] and x["origen_contacto"] for x in mvp)


# ---------------------------------------------------------------- Hito 3: primera respuesta enviada
def _fila(cot_codigo):
    from src.database import conectar
    con = conectar()
    try:
        return dict(con.execute("SELECT * FROM cotizaciones WHERE codigo = ?", (cot_codigo,)).fetchone())
    finally:
        con.close()


def test_rama_a_registra_primera_respuesta_enviada(client, solicitud):
    r = client.post("/api/cotizaciones", json=dict(solicitud, sku="FI-602", cantidad=1)).json()
    f = _fila(r["codigo"])   # TestClient ejecuta la tarea de Make al terminar la respuesta
    assert f["estado_envio_cliente"] == "simulado" and f["fecha_primer_envio"]
    assert f["segundos_primer_envio"] >= f["segundos_respuesta"] >= 0


def test_rama_b_solo_registra_envio_al_aprobar(client, asesor, solicitud):
    r = client.post("/api/cotizaciones", json=dict(solicitud, sku="EL-402", cantidad=40)).json()
    assert r["rama"] == "B"
    f = _fila(r["codigo"])
    assert f["fecha_primer_envio"] is None and f["estado_envio_cliente"] is None   # el aviso al asesor no cuenta
    ok = client.post(f"/api/asesor/cotizaciones/{f['id']}/aprobar", headers=asesor,
                     json={"respuesta_final": "Hola, reponemos el faltante en 7 días hábiles."})
    assert ok.status_code == 200
    f = _fila(r["codigo"])
    assert f["estado_envio_cliente"] == "simulado" and f["segundos_primer_envio"] >= f["segundos_respuesta"]


def test_reintento_no_cambia_la_primera_marca():
    from src.services.make_service import enviar_evento
    from src.database import conectar
    con = conectar()
    cot_id = con.execute("SELECT id FROM cotizaciones WHERE fecha_primer_envio IS NOT NULL ORDER BY id LIMIT 1").fetchone()[0]
    con.close()
    antes = _fila_id(cot_id)
    enviar_evento("cotizacion_automatica", {"codigo": antes["codigo"]}, cot_id, "A")
    despues = _fila_id(cot_id)
    assert despues["fecha_primer_envio"] == antes["fecha_primer_envio"]
    assert despues["segundos_primer_envio"] == antes["segundos_primer_envio"]


def _fila_id(cot_id):
    from src.database import conectar
    con = conectar()
    try:
        return dict(con.execute("SELECT * FROM cotizaciones WHERE id = ?", (cot_id,)).fetchone())
    finally:
        con.close()


def test_migracion_rellena_primer_envio_de_cotizaciones_anteriores(client, solicitud):
    """Una base creada antes de la columna: la marca se toma del mensaje ya registrado, sin inventar."""
    from src.database import _rellenar_primer_envio, conectar
    r = client.post("/api/cotizaciones", json=dict(solicitud, sku="SU-302", cantidad=1)).json()
    con = conectar()
    with con:
        con.execute("UPDATE cotizaciones SET fecha_primer_envio = NULL, segundos_primer_envio = NULL, "
                    "estado_envio_cliente = NULL WHERE codigo = ?", (r["codigo"],))
        assert _rellenar_primer_envio(con) >= 1
        assert _rellenar_primer_envio(con) == 0          # idempotente
    con.close()
    f = _fila(r["codigo"])
    assert f["estado_envio_cliente"] == "simulado" and f["segundos_primer_envio"] >= 0
