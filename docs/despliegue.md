# Despliegue y controles de seguridad

## Dónde quedó

> **Pendiente de decisión del equipo.** Opción actual: **local con un comando** (`iniciar.bat` / `iniciar.sh`),
> verificado desde cero en Windows con Python 3.14. Si se publica (Render/Railway con el `Dockerfile`), completar:
> URL pública HTTPS, plataforma, por qué se eligió y fecha de retiro tras la calificación.

- **Cómo se entra**: portal `http://localhost:8000/`, equipo `http://localhost:8000/login` (con CAPTCHA), API `/docs`.
  Si se publica: `CAPTCHA_PROVEEDOR=turnstile` con `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET` (el CAPTCHA local es solo para la demo).
  Usuarios de prueba (uno por rol) solo en el formulario docente.
- **Por qué**: cero costo, sin tarjeta, la base y las claves nunca salen del equipo, arranque reproducible.
- **Docker (decisión del equipo)**: `docker compose up --build`. La imagen (`python:3.12-slim`) lleva el código y los
  CSV; las claves entran por `env_file: .env` y nunca quedan en la imagen; `carsystem.db` y los respaldos viven en el
  volumen `datos`; el contenedor corre con un usuario sin privilegios y tiene *healthcheck* sobre `/api/salud`. El
  mismo `Dockerfile` sirve para publicar en Render o Railway (toman el puerto de `$PORT`; definir las variables de
  `.env.example` en el panel y un disco persistente montado en `/app/datos`). Se corre **un solo proceso** para que el
  programador de recordatorios no se duplique.
- **Sin Docker**: `iniciar.bat` / `iniciar.sh` (verificado desde copia limpia el 2026-12-01).
- **Puerto solo local**: `docker-compose.yml` publica `127.0.0.1:8000`; nadie de la misma red (wifi del bootcamp) entra.
- **Mostrarlo desde otro equipo sin publicar** (por ejemplo, Power BI de otra integrante): túnel HTTPS temporal
  `cloudflared tunnel --url http://localhost:8000`, con `REPORTES_TOKEN` definido (los reportes exigen
  `X-Reporte-Token`). Mientras está abierto todo el MVP es alcanzable por internet: abrirlo solo durante la prueba,
  cerrarlo con Ctrl + C y cambiar el token al terminar (el token que circuló deja de servir).

### Si se publica en la nube
- Solo HTTPS (lo da la plataforma); variables de entorno en el panel de la plataforma, nunca en el repositorio.
- La base es un archivo del servidor (disco/volumen persistente), nunca en el navegador ni en un sitio estático.
- `SECRET_KEY` aleatoria de 32+ caracteres; contraseñas de prueba propias (la app se niega a crear usuarios con las
  de ejemplo); doble factor en la cuenta de la plataforma y alerta de presupuesto.
- Tras la calificación: retirar la publicación y revocar `GEMINI_API_KEY` y el webhook de Make.

## Verificación con Docker (2026-12-01, Docker 29.10.1 · Compose v5.8.1)

| Prueba | Resultado |
|---|---|
| `docker compose up --build -d` | Imagen `carsystem-mesa-b01` (≈272 MB) construida; contenedor **healthy** |
| Carga inicial | 12 referencias, 26 compatibilidades, 6 campañas (incluida LAN-01), 96 históricas, 44 ventas, 10 PQR, 12 preguntas, 2 usuarios |
| Seguridad del contenedor | Corre como usuario `carsystem` (sin privilegios); la imagen no contiene `.env` ni ninguna `.db` |
| Flujo | Catálogo Mazda 2018 → FR-101; cotización Rama A con reglas; vendedor cambia precio → 403; gerencia ve RFM → 200; asistente sugiere solo FR-101 |
| Persistencia | `docker compose down` + `up -d`: la cotización, el ajuste de existencias y la auditoría siguen (los CSV no se recargan) |
| Seguimiento automático | El recordatorio salió solo a los 2 minutos dentro del contenedor (`recordatorio_automatico` en auditoría) |
| Portal | `evidencias/docker_portal_en_contenedor.jpg`, sin errores en consola |

Comandos útiles: `docker compose logs -f` (registros) · `docker compose down` (detener, conserva datos) ·
`docker compose down -v` (borra también la base para empezar de cero).

## Los 8 controles y su evidencia

| # | Control | Dónde está | Cómo se verifica |
|---|---|---|---|
| 1 | Autenticación con hash | `src/security.py` (`passlib` + bcrypt), tabla `usuarios.password_hash` | `SELECT password_hash FROM usuarios` muestra `$2b$…`; bloqueo tras 5 intentos fallidos (HTTP 429) |
| 2 | Rol verificado en la API; solo gerencia cambia precios y ve RFM | `requiere_rol` / `solo_gerencia` en `src/security.py`; rutas `/api/admin/*`, `/api/auditoria` | Prueba `test_asesor_no_puede_cambiar_precio` y `test_asesor_no_puede_ver_rfm` → 403 |
| 3 | Validación y SQL parametrizado | `src/models.py` (Pydantic, `extra="forbid"`); todas las consultas con `?` | `test_entrada_invalida_y_sql_injection_en_filtros` |
| 4 | Claves en variables de entorno | `os.getenv` en `security.py`, `ai_service.py`, `make_service.py`; `.env` en `.gitignore` | `git ls-files` no lista `.env` ni `*.db` |
| 5 | Solo datos del caso a la IA | `ai_service.construir_contenido` (sku, producto, cantidad, segmento, canal, observaciones) | `test_a_gemini_no_van_datos_personales` |
| 6 | Usuario y hora de cada cambio | tabla `auditoria`; `registrar_auditoria` dentro de la misma transacción | Pestaña *Auditoría* (precio, existencias, estado, parámetros, respaldo) |
| 7 | Respaldo y restauración de SQLite | `/api/admin/backup` y `/api/admin/restore` (gerencia); valida integridad y respalda antes de restaurar | `test_respaldo_y_restauracion`; pestaña *Respaldo* |
| 8 | Clave de Gemini solo en la API y el asesor confirma | La IA solo da urgencia + borrador; cifras de dinero se eliminan; el precio lo calcula `precios.py`; nada sale sin *Confirmar y enviar* | `test_inyeccion_no_altera_precio_ni_reglas` (3 ataques) |

Roles: gerente (`gerencia`), vendedor (`asesor`) y cliente. El cliente se autentica con bcrypt igual que el personal,
pero su token es de tipo `cliente`: los endpoints internos lo rechazan (pruebas en `tests/test_crm_clientes.py`). La
ficha CRM no muestra RFM al vendedor. Registro de clientes limitado a 5 por minuto por IP.

Asistente con IA (`src/asistente.py`): la verdad de existencias y compatibilidad sale de la base; a Gemini no van
precios, costos ni datos personales; la salida pasa por un esquema, se eliminan cifras de dinero y referencias
inventadas; límite de 15 mensajes por minuto por IP. Pruebas: `tests/test_asistente.py` (3 ataques más).

**Control de bots ("Soy humano")** (`src/antibot.py`): cotizar, registrarse, iniciar sesión (cliente y equipo) y usar
el asistente exigen un pase de humano firmado (30 min) en el encabezado `X-Humano`; sin él la API responde 403. El pase
se obtiene con tres capas: desafío firmado por el servidor con tiempo mínimo (`ANTIBOT_MIN_MS`), trampa invisible
(honeypot) y la casilla: **Cloudflare Turnstile** si `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET_KEY` están en el entorno
(verificado en el servidor), o una casilla propia sin claves (copia local del jurado sin internet). El navegador abre la
verificación solo cuando la API la pide y repite la petición. **Al publicar**: crear las claves gratis en Cloudflare
(*Turnstile → Add site*, con el dominio de la plataforma) y ponerlas en las variables del servidor.
Pruebas: `tests/test_antibot.py`.

Otros: cabeceras `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; límite de 20 cotizaciones por minuto
por IP; el frontend inserta todo texto con `textContent` (sin `innerHTML`); seguimiento con autorización separada,
máximo 2 mensajes y enlace de baja firmado.

## Capturas de evidencia

Guardar en `docs/evidencias/` (una por control): login, 403 del asesor, auditoría, respaldo, bandeja con borrador IA,
`git ls-files` sin `.env`, resultado de `pytest`.
