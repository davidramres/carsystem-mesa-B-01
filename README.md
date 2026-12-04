# Carsystem 360 – MVP (Bootcamp 2, nivel alto · mesa B-01)

MVP para **reducir el tiempo de respuesta en la venta** de Carsystem: catálogo por marca, línea y año, cotización
automática en segundos cuando hay existencias, bandeja del asesor con IA (Gemini) cuando no las hay, cierre con
motivo que descuenta inventario, indicadores para Power BI y ocho controles de seguridad.

Stack: Python 3.11+ · FastAPI · SQLite · HTML + Tailwind (CDN) + JavaScript servido por la misma API · Gemini · Make.

**Manual de usuario** (clientes, vendedor y gerente, con capturas): [docs/manual_usuario.md](docs/manual_usuario.md) ·
**Seguridad** (8 controles, OWASP Top 10, Ley 1581, lista antes de publicar): [docs/seguridad.md](docs/seguridad.md) ·
**Campañas** (Girletza): `/campanas.html` y [docs/marketing/campanas.md](docs/marketing/campanas.md) ·
**Quién hizo qué**: [docs/aportes.md](docs/aportes.md)

## Arranque en 1 comando

1. Copia `.env.example` a `.env` y define al menos `SECRET_KEY` (32+ caracteres), `ADMIN_PASS` y `ASESOR_PASS`
   (10+ caracteres; con los valores de ejemplo **no** se crean usuarios). Las credenciales de prueba del jurado están
   en el formulario docente, nunca en este repositorio.
2. Ejecuta **uno** de estos comandos:
   - Docker (cualquier sistema con Docker Desktop): `docker compose up --build`
   - Windows sin Docker: `iniciar.bat`
   - Linux/Mac sin Docker: `./iniciar.sh`

Cualquiera de los tres instala dependencias, crea `carsystem.db`, carga los CSV de `data/` (solo si las tablas están
vacías) y levanta la API en http://localhost:8000. Con Docker la base vive en el volumen `datos` (sobrevive a
reinicios); para empezar de cero: `docker compose down -v`.

| Qué | URL |
|---|---|
| Portal de clientes | http://localhost:8000/ (con campaña: `/?c=WA-CMP01`) |
| Cuenta del cliente y carrito | http://localhost:8000/cuenta.html |
| Ingreso del equipo (gerente / vendedor), con CAPTCHA | http://localhost:8000/login |
| Documentación de la API | http://localhost:8000/docs |
| Datos para Power BI | http://localhost:8000/api/reportes/kpis y `/api/reportes/tablas/{nombre}` |
| Referencia de la API | [docs/api.md](docs/api.md) (generada del código) · [docs/api_referencia.pdf](docs/api_referencia.pdf) |

Sin `GEMINI_API_KEY` la bandeja usa un clasificador por reglas de respaldo; sin `MAKE_WEBHOOK_URL` los envíos quedan
registrados como "simulado" en la tabla `mensajes`. El flujo completo funciona igual.

## Cómo probar el flujo (guía para el jurado)

1. **Catálogo**: en el portal filtra por marca *Mazda*, línea *Mazda 3*, año *2018* → aparecen las pastillas FR-101
   (y la batería, que aplica a varios modelos).
2. **Respuesta automática (con existencias)**: pulsa *Cotizar*, llena nombre, correo, tipo de cliente, canal y acepta
   la Ley 1581. Recibes precio, total y vigencia en menos de un segundo; Make envía el correo.
3. **Bandeja del asesor (sin existencias)**: como gerencia, en *Precios e inventario* pon una referencia en 0 (o pide
   más unidades de las que hay). Cotízala desde el portal → queda *pendiente*. Como asesor, en *Bandeja* verás la
   urgencia y el borrador de Gemini; edítalo y pulsa *Confirmar y enviar*. El precio lo calcula la API, no la IA.
4. **Cierre**: en *Respondidas* elige Ganada/Perdida y el motivo (obligatorio). Ganada descuenta existencias en una
   transacción y queda en *Auditoría*.
5. **Seguimiento**: si el cliente lo autorizó, la API envía sola el recordatorio A o B por Make a los **2 minutos**
   (parámetro `plazo_recordatorio_minutos`; máximo 2, con enlace de baja). También hay botón *Recordar* manual.
6. **Indicadores**: pestaña *Indicadores* o Power BI → la mediana del tiempo de respuesta baja con cada cotización nueva.
7. **Controles de gerencia**: *Cartera RFM*, *Reglas*, *Auditoría* y *Respaldo* solo existen para gerencia; un asesor
   recibe HTTP 403 en esos endpoints.
8. **Campañas**: en `/campanas.html` pulsa *Cotizar ahora* → el portal muestra "Llegaste por la campaña WA-EXPR01" y
   la cotización queda atribuida a `EXPR-01` (ROAS en *Indicadores*).
9. **Seguridad visible**: cotizar pide "Soy humano"; ingresar o crear cuenta pide la suma (CAPTCHA de un solo uso);
   `/api/reportes/kpis` sin el encabezado `X-Reporte-Token` responde 401 si el token está configurado.

## Ingreso con CAPTCHA

Los dos ingresos (`/login` para el equipo y *Ya tengo cuenta* en `cuenta.html` para clientes) piden usuario,
contraseña y un CAPTCHA que **valida la API** (`src/captcha.py`): el desafío caduca a los 120 s
(`CAPTCHA_SEGUNDOS`) y es de **un solo uso**, aunque se responda mal; la pantalla pide uno nuevo tras cada intento.
Se valida antes de la contraseña y se suma al bloqueo por intentos fallidos.

- **Local** (`CAPTCHA_PROVEEDOR=local`, por defecto): suma en SVG para probar en Docker o sin internet. Un bot podría
  leerla: es un control de demostración.
- **Publicación** (`CAPTCHA_PROVEEDOR=turnstile` + `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET`): Cloudflare Turnstile,
  verificado en el servidor. Si falta el secreto, el ingreso se rechaza (falla cerrado).

El registro de clientes (*Crear cuenta*) también pide CAPTCHA, porque entrega una sesión.

Pruebas: `tests/test_captcha.py` (válido, incorrecto, vencido, reutilizado, equipo, cliente y registro, Turnstile sin secreto).

**Datos de demostración**: con la API en marcha, `python3 tools/generar_datos_demo.py` crea 3 cotizaciones
automáticas, 2 por bandeja confirmadas por el asesor y 3 cierres (datos marcados como prueba, `@example.com`).

## Roles y CRM

| Rol | Cómo entra | Qué puede hacer |
|---|---|---|
| Cliente | `cuenta.html` (registro con Ley 1581) | Carrito de cotización, Mis cotizaciones, activar o dar de baja el seguimiento |
| Vendedor (`asesor`) | `login.html` | Mis tareas, Bandeja (IA), Pipeline, Clientes CRM (ficha 360 sin RFM), cierre, recordatorios |
| Gerente (`gerencia`) | `login.html` | Todo lo del vendedor + precios, existencias, reglas, Cartera RFM, auditoría, respaldo |

El token del cliente es de otro tipo que el del personal: un cliente nunca entra a endpoints internos (401) y el
personal no usa los del cliente. El carrito no aparta inventario: genera una cotización por referencia (Rama A o B),
agrupadas por `carrito_id`.

**CRM (componente 8, relacionamiento)**: ficha 360 del cliente (cotizaciones históricas y nuevas, ventas, PQR,
mensajes y actividades en una línea de tiempo), etapa de relación (prospecto, nuevo, activo, en riesgo, inactivo),
recompra esperada según su frecuencia, próxima acción según el recorrido del segmento (taller recurrente, taller a
crédito, particular) y el consentimiento, registro de llamadas/WhatsApp/visitas, tareas con vencimiento, tareas
sugeridas automáticamente y pipeline de 5 etapas con valor abierto y ponderado.

## Control de bots ("Soy humano")

Al cotizar, registrarse, iniciar sesión o usar el asistente, el portal pide una verificación rápida "Soy humano" (una
vez cada 30 minutos). Localmente es una casilla propia con trampa invisible y tiempo mínimo; con
`TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET_KEY` en `.env` se usa Cloudflare Turnstile. La API rechaza con 403 a quien
llame sin el pase (un bot que se salte el formulario).

## Asistente con IA (portal)

Botón *¿Te ayudo?* en el portal. Responde dudas con la base de conocimiento y consulta **existencias, compatibilidad y
garantía reales en la base** (la IA no las inventa). Sugiere referencias con botones *+ Carrito* y *Cotizar*. **No da
precios ni cierra ventas**: el precio lo calcula la API con las reglas al cotizar, y si no sabe o el cliente lo pide,
deriva al vendedor. Gemini recibe solo los productos encontrados (sin precios ni costos) y la conversación sin datos
personales; la API descarta cifras de dinero y referencias que no vengan de la base. Sin `GEMINI_API_KEY` responde con
reglas. Solo se guarda una métrica anónima por consulta (`consultas_asistente`).

## Power BI

*Obtener datos → Web →* `http://localhost:8000/api/reportes/kpis` (una fila por cotización, histórico + MVP, sin datos
personales). Con `REPORTES_TOKEN` definido, `docs/carsystem.pbix` envía el encabezado `X-Reporte-Token`: en *Transformar datos →
Editar parámetros* se pega el token en `Token` y la dirección de la API va en `BaseUrl` (por defecto `http://localhost:8000`).
Medidas sugeridas: `Mediana horas = MEDIAN(kpis[horas_respuesta])` filtrando `respondida = TRUE`, tasa de cierre =
ganadas / cerradas, `% automáticas`, `% con canal`. Resumen calculado: `/api/reportes/resumen`; ROAS: `/api/reportes/campanas`.
Tras crear una cotización, pulsa *Actualizar* en Power BI.

**Tablas del expediente desde la API** (mismo token, sin datos personales): `/api/reportes/tablas` lista las
disponibles y `/api/reportes/tablas/{nombre}` entrega una: `productos` (con alerta de stock), `clientes` (solo
`cliente_id`, segmento, ciudad y condición de pago), `cotizaciones_historicas`, `ventas`, `interacciones`, `pqr` (sin la
descripción libre), `campanas` y `publicaciones`. Consulta M en `docs/powerbi.md`.

**Mostrarlo a alguien fuera de este computador** (Docker publica el puerto solo en `127.0.0.1`): túnel HTTPS temporal
con `cloudflared tunnel --url http://localhost:8000`, con `REPORTES_TOKEN` definido. Cerrar el túnel y cambiar el token
al terminar.

## Cumplimiento de la guía

Ver [docs/cumplimiento.md](docs/cumplimiento.md): cada requisito con su estado y evidencia.

## Pruebas

```
python -m pytest -q
```

Cubren: 5 casos de precio con margen mínimo (+ todas las referencias × segmentos), 403 para asesor en precios/RFM/
respaldo/auditoría, 3 intentos de prompt injection, Ley 1581 obligatoria, SQL injection en filtros, flujo por las dos
ramas, cierre con descuento de existencias, máximo de recordatorios, reporte de KPI y respaldo/restauración.
También: CAPTCHA de un solo uso en ingreso y registro, pase "Soy humano" en cotizar y asistente, cabeceras de
seguridad, reportes por tabla sin datos personales y campañas rastreables. **116 pruebas en verde** (4 de diciembre).

## Estructura

```
src/main.py              API (rutas) + frontend estático
src/database.py          esquema SQLite, carga idempotente de CSV, auditoría
src/security.py          bcrypt, JWT, roles, bloqueo de intentos, respaldo/restauración
src/models.py            validación Pydantic
src/services/precios.py  reglas de precio con margen mínimo
src/services/ai_service.py   Gemini (urgencia + borrador, blindado)
src/services/make_service.py webhook de Make
src/static/              index.html, login.html, dashboard.html, app.js
data/                    CSV del expediente + compatibilidad + base de conocimiento
tools/evidencias.py      genera la evidencia de los 8 controles (docs/evidencias/)
tools/evaluar_ia.py      mide la IA sobre las 10 PQR, 8 mensajes nuevos y 4 ataques (docs/evaluacion_ia.md)
tools/pruebas_humo.py    211 verificaciones de punta a punta contra un servidor en marcha (correr sobre una copia)
docs/                    cumplimiento, despliegue, negocio, nota de IA, aportes, Power BI, Make, evidencias
```
