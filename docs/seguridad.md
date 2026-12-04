# Seguridad de Carsystem 360

Revisión del 2026-12-03 (Laura Vélez revisa y firma la sección final). Evidencia automática:
`python tools/evidencias.py` → `docs/evidencias/controles.md`. Pruebas: `python -m pytest -q` (todas en verde; conteo actual en `README.md`).

## 1. Los 8 controles de la guía

| # | Control | Implementación | Prueba / evidencia |
|---|---|---|---|
| 1 | Autenticación con hash | `passlib` + bcrypt para personal y clientes; bloqueo de 5 min tras 5 intentos fallidos; respuesta igual para correo inexistente y clave errada (sin enumeración) | `test_login_incorrecto_y_bloqueo`, `controles.md §1` |
| 2 | Rol verificado en la API | Dependencias `equipo` / `solo_gerencia`; el rol se lee de la base en cada petición; el token de cliente es de otro tipo y no abre rutas internas | `test_asesor_no_puede_*`, `test_cliente_no_entra_a_endpoints_internos` |
| 3 | Validación y SQL parametrizado | Pydantic con `extra="forbid"` en todas las entradas; todas las consultas con `?`; la única concatenación (nombre de tabla) usa lista blanca validada con `if` (no `assert`) | `test_entrada_invalida_y_sql_injection_en_filtros`, `test_lista_blanca_de_tablas_no_depende_de_assert` |
| 4 | Claves en variables de entorno | `os.getenv`; `.env` fuera de Git y de la imagen Docker; historial de Git revisado sin secretos | `git ls-files`, `controles.md §4` |
| 5 | Solo datos del caso a la IA | A Gemini van repuesto, cantidad, segmento, canal y mensaje; nunca nombre, correo ni precios | `test_a_gemini_no_van_datos_personales` |
| 6 | Usuario y hora de cada cambio | Tabla `auditoria` escrita en la misma transacción del cambio (precio, existencias, estado, reglas, respaldo, baja) | Panel → Auditoría |
| 7 | Respaldo y restauración | Solo gerencia; copia consistente (API de backup de SQLite); la restauración valida cabecera, `integrity_check`, tablas y un gerente activo, y respalda antes de reemplazar | `test_respaldo_y_restauracion` |
| 8 | La IA no fija precios y el asesor confirma | El precio lo calcula `precios.py`; la salida de la IA se valida contra un esquema y se le quitan cifras de dinero; nada sale al cliente sin "Confirmar y enviar" | `test_inyeccion_*`, `docs/evaluacion_ia.md` (4/4 ataques) |

## 2. OWASP Top 10 (2021)

| Riesgo | Estado | Cómo |
|---|---|---|
| A01 Control de acceso roto | ✅ | Roles en la API (no en la pantalla); RFM y precios solo gerencia; un cliente solo ve sus cotizaciones |
| A02 Fallas criptográficas | ✅ | bcrypt; JWT HS256 con `SECRET_KEY` de 32+ caracteres (si falta, clave aleatoria temporal); HSTS bajo HTTPS |
| A03 Inyección | ✅ | SQL parametrizado; prompt injection mitigado (delimitadores, esquema, filtro de cifras); el frontend nunca usa `innerHTML` |
| A04 Diseño inseguro | ✅ | Límites por IP (cotizar 20/min, registro 5/min, asistente 15/min, verificación 10/min, CAPTCHA 30/min); una verificación de bots por formulario (CAPTCHA de un solo uso en los de contraseña, "Soy humano" en cotizar y asistente); sin reserva de inventario |
| A05 Configuración insegura | ✅ | CSP sin scripts en línea (`script-src` sin `'unsafe-inline'`), `Cross-Origin-Resource-Policy`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP; sin cabecera `Server`; usuarios no se crean con contraseñas de ejemplo; contenedor sin root y con el puerto publicado solo en `127.0.0.1` |
| A06 Componentes vulnerables | ✅ | `pip-audit` sin vulnerabilidades conocidas (FastAPI 0.165.1, Starlette 1.10.0, PyJWT 2.15.1, python-dotenv 1.2.4) |
| A07 Fallas de autenticación | ✅ | Bloqueo por intentos, contraseñas de 10+ caracteres con letras y números para clientes, sesiones de 8 h |
| A08 Integridad de software y datos | ✅ | Versiones fijadas en `requirements.txt`; restauración validada; JavaScript versionado por huella; GitHub Actions corre pruebas, `pip-audit` y búsqueda de secretos en cada cambio; Dependabot propone actualizaciones |
| A09 Registro y monitoreo | ✅ | Auditoría de cambios; registro de envíos a Make (`mensajes`); los registros no incluyen contraseñas ni tokens |
| A10 SSRF | ✅ | La API solo llama a URL fijas de configuración (Make con HTTPS obligatorio, Gemini, Turnstile); nunca a URL que mande el usuario |

## 3. Datos personales (Ley 1581 de 2012)

- Autorización obligatoria y separada del seguimiento opcional; se guarda la fecha del consentimiento.
- Política de tratamiento publicada en `/privacidad.html` y enlazada desde los formularios.
- Seguimiento: máximo 2 mensajes por cotización, enlace de baja firmado en cada correo y baja desde "Mi cuenta".
- Minimización: los reportes de Power BI (`/api/reportes/*`, incluidas las tablas de `/api/reportes/tablas/{nombre}` en lista blanca) no llevan nombres ni correos; Gemini no recibe datos personales.
- La página de campañas no guarda datos en el navegador; los contactos solo entran por la cotización, con autorización.
- Al crear una cuenta sobre un correo ya usado, no se muestra el historial anterior (evita ver cotizaciones ajenas).

## 4. Antes de publicar en internet (lista obligatoria)

- [ ] HTTPS de la plataforma activo (Railway / Oracle con Caddy). HSTS se activa solo.
- [ ] Variables del servidor: `SECRET_KEY` aleatoria de 32+ caracteres, contraseñas de prueba propias, `PUBLIC_BASE_URL`.
- [ ] `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET_KEY` de Cloudflare (gratis) y `CAPTCHA_PROVEEDOR=turnstile`: una sola clave para el CAPTCHA del ingreso y el "Soy humano". El CAPTCHA local (suma en SVG) es solo para la demo.
- [x] `REPORTES_TOKEN` encendido (4 dic.): los reportes exigen el encabezado `X-Reporte-Token`; Power BI lo envía desde el parámetro `ReporteToken` y el panel usa la sesión del equipo.
- [ ] Verificación en dos pasos en GitHub, Make, Google y la plataforma; alerta o límite de gasto.
- [ ] Usuarios de prueba solo en el formulario docente.
- [ ] Después de la calificación: retirar la publicación, revocar la clave de Gemini, el webhook de Make y las claves de Turnstile.

## 5. Riesgos aceptados (MVP)

| Riesgo | Por qué se acepta | Mitigación |
|---|---|---|
| CSP con `'unsafe-inline'` **solo en estilos** (y en `/docs`) | Tailwind CDN inyecta estilos; Swagger trae su script en línea | Los scripts de las páginas son archivos propios: un script inyectado no se ejecuta (`test_csp_sin_scripts_en_linea`); todo texto va por `textContent` |
| CAPTCHA local legible por un bot (suma en SVG) | Funciona sin internet para la demo | Límite de intentos y bloqueo; al publicar se usa Turnstile (`CAPTCHA_PROVEEDOR=turnstile`) |
| `/docs` (Swagger) público | La guía pide entregar la URL de la API | No expone datos; los endpoints siguen protegidos por rol |
| El registro dice "ya existe una cuenta" | Usabilidad | Límite de 5 registros/min por IP y control de bots |
| El cliente declara su segmento (taller o particular) | Sin verificación de NIT en el MVP | El margen mínimo nunca se rompe; un vendedor revisa la venta antes del cierre |
| Tokens en el almacenamiento del navegador | Simplicidad del frontend sin cookies | CSP, sin `innerHTML`, sesiones con vencimiento |
| Límites de peticiones en memoria | Un solo proceso | Si se escala a varias instancias, moverlos a un almacén compartido |

## 6. Revisión

| Fecha | Quién | Resultado |
|---|---|---|
| 2026-12-03 | David (con Claude Code) | Auditoría inicial: dependencias actualizadas, cabeceras CSP/Permissions/COOP/HSTS, lista blanca sin `assert`, política de privacidad |
| 2026-12-03 | Laura Vélez | Hito 3 (8 commits integrados): CAPTCHA en ingreso y registro, puerto solo local, reportes por tabla sin datos personales |
| 2026-12-03 | David (con Claude Code) | Endurecimiento para `v1.0.0`: CSP sin scripts en línea, CORP, CI de seguridad, Dependabot, `SECURITY.md` |
| 2026-12-03 | David (con Claude Code) | Integración: una verificación por formulario, clave única de Turnstile, campañas sin datos en el navegador |
| _pendiente_ | Laura Vélez | Verificación manual de los 8 controles y de esta lista sobre la versión integrada |
