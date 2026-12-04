"""Genera datos de demostración contra la API en marcha, como lo haría una persona en el portal.

    python3 tools/generar_datos_demo.py            # API en http://localhost:8000
    CARSYSTEM_URL=http://localhost:8010 python3 tools/generar_datos_demo.py

Crea (todo marcado como prueba: nombres "Prueba demo …", correos @example.com, dominio reservado que no recibe correo):
  - 3 cotizaciones con existencias, de distintos productos, segmentos y canales (Rama A, automáticas)
  - 2 solicitudes sin existencias suficientes de EL-402 (Rama B) que el asesor confirma con el borrador de la IA
  - 2 cierres como ganada y 1 como perdida, con motivo
Las credenciales se leen de .env (ADMIN_USER/ADMIN_PASS, ASESOR_USER/ASESOR_PASS); nunca se imprimen.

CAPTCHA: con el proveedor local el script resuelve la suma leyendo el SVG. Eso demuestra a propósito que el
desafío local es solo para la demo: un programa lo supera. Para publicar se usa Turnstile (CAPTCHA_PROVEEDOR=turnstile),
y con Turnstile este script se detiene. Las cotizaciones piden el pase "Soy humano" (src/antibot.py): el script
espera el tiempo mínimo y marca la casilla, igual que una persona; con Turnstile también se detiene.
Solo stdlib: no requiere instalar nada.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.getenv("CARSYSTEM_URL", "http://localhost:8000").rstrip("/")
MARCA = "Dato de prueba generado por tools/generar_datos_demo.py"


def leer_env() -> dict:
    valores = {}
    ruta = Path(__file__).resolve().parent.parent / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                k, v = linea.split("=", 1)
                valores[k.strip()] = v.strip()
    for k in ("ADMIN_USER", "ADMIN_PASS", "ASESOR_USER", "ASESOR_PASS"):
        if os.getenv(k):
            valores[k] = os.environ[k]
    return valores


def llamar(metodo: str, ruta: str, cuerpo=None, token: str | None = None, humano: str | None = None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if humano:
        req.add_header("X-Humano", humano)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def resolver_captcha() -> dict:
    estado, cfg = llamar("GET", "/api/auth/captcha/config")
    if estado == 404:
        return {}                                   # versión sin CAPTCHA
    if cfg.get("proveedor") != "local":
        sys.exit("El ingreso usa Turnstile: este script no puede (ni debe) resolverlo. Genere los datos a mano.")
    _, c = llamar("GET", "/api/auth/captcha")
    svg = base64.b64decode(c["imagen"].split(",", 1)[1]).decode()
    expresion = "".join(re.findall(r">([^<])</text>", svg))      # p. ej. "12+7=?"
    a, b = expresion.split("=")[0].split("+")
    return {"captcha_id": c["captcha_id"], "captcha_respuesta": str(int(a) + int(b))}


_PASE: str | None = None


def pase_humano() -> str | None:
    """Pase "Soy humano" para cotizar (30 min). None si la API no tiene ese control."""
    global _PASE
    if _PASE:
        return _PASE
    estado, cfg = llamar("GET", "/api/antibot/config")
    if estado == 404 or not cfg.get("activo", True):
        return None
    if cfg.get("modo") != "local":
        sys.exit("El portal usa Turnstile: este script no puede (ni debe) resolverlo. Genere los datos a mano.")
    time.sleep(cfg.get("min_ms", 1500) / 1000 + 0.2)          # como una persona: no es instantáneo
    estado, r = llamar("POST", "/api/antibot/verificar", {"desafio": cfg["desafio"], "casilla": True})
    if estado != 200:
        sys.exit(f"No se obtuvo el pase de humano ({estado}): {r.get('detail')}")
    _PASE = r["pase"]
    return _PASE


def ingresar(email: str, clave: str) -> str:
    estado, r = llamar("POST", "/api/auth/login", {"email": email, "password": clave, **resolver_captcha()})
    if estado != 200:
        sys.exit(f"No se pudo ingresar como {email}: {r.get('detail')}")
    return r["access_token"]


def cotizar(nombre, correo, segmento, canal, sku, cantidad, campana=None, seguimiento=False) -> dict:
    estado, r = llamar("POST", "/api/cotizaciones", {
        "nombre": nombre, "correo": correo, "tipo_cliente": segmento, "canal": canal, "sku": sku,
        "cantidad": cantidad, "codigo_campana": campana, "acepta_ley_1581": True,
        "autoriza_seguimiento": seguimiento, "observaciones": MARCA}, humano=pase_humano())
    if estado != 201:
        sys.exit(f"Cotización {sku} falló ({estado}): {r.get('detail')}")
    return r


def buscar(token: str, grupo: str, codigo: str) -> dict:
    _, r = llamar("GET", f"/api/asesor/cotizaciones?grupo={grupo}", token=token)
    for c in r.get("cotizaciones", []):
        if c["codigo"] == codigo:
            return c
    sys.exit(f"No encontré {codigo} en '{grupo}'")


def cerrar(token: str, codigo: str, estado_cierre: str, motivo: str) -> None:
    c = buscar(token, "respondidas", codigo)
    estado, r = llamar("POST", f"/api/asesor/cotizaciones/{c['id']}/cerrar",
                       {"estado": estado_cierre, "motivo_cierre": motivo}, token=token)
    if estado != 200:
        sys.exit(f"Cierre de {codigo} falló ({estado}): {r.get('detail')}")
    print(f"  {codigo}: cerrada como {estado_cierre} ({motivo})")


def main() -> None:
    env = leer_env()
    faltan = [k for k in ("ASESOR_USER", "ASESOR_PASS") if not env.get(k)]
    if faltan:
        sys.exit(f"Faltan {faltan} en .env")
    estado, salud = llamar("GET", "/api/salud")
    if estado != 200:
        sys.exit(f"La API no responde en {BASE}. ¿Está corriendo (docker compose ps)?")
    print(f"API en {BASE}: {salud.get('estado')}\n")

    print("1) Tres cotizaciones con existencias (respuesta automática)")
    automaticas = [
        cotizar("Prueba demo Taller Norte", "demo.taller.norte@example.com", "taller_recurrente", "WhatsApp",
                "FR-101", 1, campana="WA-CMP01", seguimiento=True),
        cotizar("Prueba demo Taller Crédito", "demo.taller.credito@example.com", "taller_credito", "Teléfono",
                "FI-601", 4),
        cotizar("Prueba demo Particular", "demo.particular@example.com", "particular", "Instagram",
                "RE-502", 2, seguimiento=True),
    ]
    for c in automaticas:
        print(f"  {c['codigo']}: {c['producto']} x{c['cantidad']} → {c['total']:,} COP en {c['segundos_respuesta']} s")

    print("\n2) Dos solicitudes sin existencias suficientes de EL-402 (a la bandeja)")
    _, cat = llamar("GET", "/api/catalogo")
    lista = cat if isinstance(cat, list) else cat.get("referencias", cat.get("productos", []))
    stock = next((p.get("stock", p.get("existencias", 5)) for p in lista if p.get("sku") == "EL-402"), 5)
    cantidad_b = max(6, int(stock) + 1)
    pendientes = [
        cotizar("Prueba demo Flota Sur", "demo.flota.sur@example.com", "taller_recurrente", "Correo",
                "EL-402", cantidad_b, seguimiento=True),
        cotizar("Prueba demo Particular Dos", "demo.particular.dos@example.com", "particular", "Web",
                "EL-402", cantidad_b),
    ]
    for c in pendientes:
        print(f"  {c['codigo']}: {c['producto']} x{c['cantidad']} (hay {stock}) → {c['estado']}")

    print("\n3) El asesor revisa el borrador de la IA y confirma")
    asesor = ingresar(env["ASESOR_USER"], env["ASESOR_PASS"])
    for c in pendientes:
        p = buscar(asesor, "pendientes", c["codigo"])
        texto = (p.get("borrador_ia") or "Hola, gracias por escribirnos.") + " Quedamos atentos a tu confirmación."
        estado, r = llamar("POST", f"/api/asesor/cotizaciones/{p['id']}/aprobar", {"respuesta_final": texto[:2000]},
                           token=asesor)
        if estado != 200:
            sys.exit(f"Aprobación de {c['codigo']} falló ({estado}): {r.get('detail')}")
        print(f"  {c['codigo']}: urgencia {p.get('urgencia_ia')} ({p.get('fuente_ia')}) → confirmada, "
              f"total {r['total']:,} COP, respuesta en {r['segundos_respuesta']} s")

    print("\n4) Cierres con motivo")
    cerrar(asesor, automaticas[0]["codigo"], "ganada", "Rapidez de respuesta")
    cerrar(asesor, automaticas[1]["codigo"], "ganada", "Precio aceptado")
    cerrar(asesor, automaticas[2]["codigo"], "perdida", "Precio")

    print("\nListo. Quedan abiertas las 2 de EL-402 (respondidas por el asesor) para el seguimiento a los 2 minutos.")
    print("Revise Indicadores y Auditoría en el panel, o actualice Power BI.")


if __name__ == "__main__":
    main()
