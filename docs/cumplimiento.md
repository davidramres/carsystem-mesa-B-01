# Matriz de cumplimiento — guía "Bootcamp 2 Carsystem 360, nivel alto"

Estado al 2026-12-03 (versión `v1.0.0`). ✅ hecho y verificado · 🟡 hecho, falta una acción del equipo · ⬜ solo lo puede hacer el equipo.

## Ocho componentes obligatorios

| # | Requisito | Estado | Dónde / evidencia |
|---|---|---|---|
| 1 | Catálogo por marca, línea y año, 12 referencias, precio y existencias (INV-01) | ✅ | Portal; `GET /api/catalogo?marca=&linea=&anio=`; `data/compatibilidad.csv`; prueba `test_catalogo_por_marca_linea_anio` |
| 2 | Solicitud con nombre, tipo de cliente, canal y Ley 1581 | ✅ | Formulario del portal y registro de cuenta; `test_ley_1581_obligatoria` |
| 3 | Respuesta automática: precio, vigencia, hora registrada y correo en segundos | ✅ | Rama A en < 1 s; correo por Make + Gmail en 1 s (`evidencias/03_make_envio_exitoso.jpg`, `docs/make.md`) |
| 4 | Bandeja del asesor: sin existencias, Gemini da urgencia y borrador y el asesor confirma | ✅ | Pestaña *Bandeja*; Gemini real (`gemini-3.5-flash-lite`) y aviso al vendedor por correo |
| 5 | Cierre con motivo que descuenta existencias | ✅ | *Respondidas*; transacción atómica; `test_cierre_exige_motivo_y_descuenta_stock` |
| 6 | Tablero con línea base y metas | ✅ | `docs/carsystem.pbix` (modelo TMDL, tema del equipo); la mediana del MVP cambió de 0,001 s a 7,843 s al actualizar (`evidencias/06_powerbi_*.jpg`) |
| 7 | Ocho controles, un solo comando y despliegue documentado | 🟡 | `docs/evidencias/controles.md`, `iniciar.bat` probado desde copia limpia. **Falta**: decidir local o nube en `docs/despliegue.md` |
| 8 | Relacionamiento (frente de negocio) | ✅ | CRM (ficha 360, recorrido por segmento, tareas, pipeline), seguimiento A/B automático, RFM |

## Nueve indicadores (línea base → meta)

| Indicador | Línea base | Meta (parámetro editable) | Dónde |
|---|---|---|---|
| Tiempo de respuesta (mediana) | 4,0 h | `meta_mediana_horas` 0,5 h | Indicadores / Power BI |
| Respuestas automáticas | 0 % | `meta_pct_automaticas` 60 % | Idem |
| Tasa de cierre | 45,8 % | `meta_tasa_cierre` 50 % | Idem |
| Cotizaciones con canal de origen | 82,3 % (79/96 con origen registrado en `interacciones.csv`) | `meta_pct_con_canal` 100 % (canal obligatorio en el formulario) | Idem |
| Recuperadas tras recordatorio | sin registro | `meta_recuperadas` 3 | Idem |
| Venta cruzada | sin registro | `meta_ventas_cruzadas` 3 | Cierre con producto adicional |
| Conversión por segmento | histórico por segmento | `meta_conversion_segmento` 50 % | Tabla de segmentos (con valor) |
| ROAS por campaña | expediente | `roas_minimo` 2,0 + `costo_maximo_por_venta` | Tabla de campañas, escenario −20 %, alerta |
| Conversión por versión A/B | — | `meta_conversion_ab` 30 %, se marca la ganadora | Tabla A/B |

Prueba: `tests/test_requisitos.py::test_nueve_indicadores_con_linea_base_y_meta`. Las metas son **provisionales**: las fija el equipo.

## Seguridad y gobierno de datos

Detalle completo (OWASP Top 10, Ley 1581, riesgos aceptados y lista antes de publicar): [seguridad.md](seguridad.md).
Manual de usuario por rol: [manual_usuario.md](manual_usuario.md).

| Requisito | Estado | Evidencia |
|---|---|---|
| Ocho controles con evidencia | ✅ | `docs/evidencias/controles.md` (regenerable con `python tools/evidencias.py`) + capturas |
| Portal de ingreso con CAPTCHA (equipo y clientes, también en el registro), validado en la API, que caduca y es de un solo uso; Turnstile al publicar | ✅ | `/login` y `cuenta.html`; `src/captcha.py`; `tests/test_captcha.py` (13 pruebas) |
| Control de bots en los formularios abiertos (cotizar y asistente): "Soy humano" con desafío firmado, tiempo mínimo y trampa invisible | ✅ | `src/antibot.py`; `tests/test_antibot.py`. Una sola verificación por formulario: los de contraseña usan el CAPTCHA (`test_formularios_con_contrasena_piden_captcha_no_pase`) |
| Cabeceras de seguridad (CSP, HSTS bajo HTTPS, Permissions-Policy, COOP), dependencias sin vulnerabilidades y política de privacidad publicada | ✅ | `test_cabeceras_de_seguridad`, `pip-audit`, `/privacidad.html`; detalle en `seguridad.md` |
| Tiempo hasta la **primera respuesta enviada** al cliente, separado de la generación, y modo real/simulado de Make visible | ✅ | `cotizaciones.segundos_primer_envio` y `estado_envio_cliente`; bandeja (*Respondidas*) y *Mis cotizaciones*; 3 pruebas en `tests/test_requisitos.py` |
| Reportes por tabla para Power BI sin datos personales | ✅ | `/api/reportes/tablas/{nombre}`; `tests/test_reportes_tablas.py` |
| Puerto del contenedor solo en el propio equipo | ✅ | `docker-compose.yml` → `127.0.0.1:8000` |
| Usuarios de prueba sin contraseñas por defecto | ✅ | La app no crea usuarios con las claves de `.env.example` |
| Seguimiento con autorización separada, baja y máximo dos mensajes | ✅ | `test_recordatorio_automatico_respeta_plazo_maximo_y_autorizacion`, enlace de baja firmado |
| A Gemini solo datos del expediente | ✅ | `test_a_gemini_no_van_datos_personales`, asistente sin precios ni costos |
| Cartera RFM solo gerencia | ✅ | 403 al vendedor; la ficha CRM oculta RFM |
| Al publicar: HTTPS, base no expuesta, 2FA, alerta de presupuesto, retiro y revocación | ⬜ | Lista en `docs/despliegue.md` (aplica solo si se publica) |

## Frente de negocio: integraciones técnicas

| Requisito | Estado | Archivo que edita negocio |
|---|---|---|
| Cargar sus CSV | ✅ | `data/base_conocimiento.csv`, `data/parametros.csv` (opcional), `data/campanas_equipo.csv` |
| Guardar el código de campaña (`?c=WA-CMP01` y uno propio) | ✅ | Lanzamiento `LAN-01` → `/?c=WA-LAN01`; campañas de Girletza `TALL-01`, `PART-01`, `EXPR-01` (`tests/test_campanas.py`) |
| Campañas digitales con sus piezas y página propia | ✅ | `/campanas.html`; `docs/marketing/campanas.md`; originales en `docs/marketing/original_girletza/` |
| Pasar pregunta y regla | ✅ | Base de conocimiento → Gemini y asistente; reglas → `parametros` |
| Convertir los casos de precio en pruebas | ✅ | `data/casos_precio.csv` → `test_casos_de_precio_del_equipo` (5 casos en verde) |
| Oferta de inauguración con vigencia como regla de la API | ✅ | `oferta_pct`, `oferta_inicio`, `oferta_fin` |
| Punto de reorden (INV-01) | ✅ | *Precios e inventario* |
| Instrucciones de Gemini versionadas con 8 casos | ✅ | `data/casos_gemini_v1.csv` → `v2` → `v3` (Adriana, `6187785`, `44d014e`) |
| Precisión de la IA sobre 10 PQR y 3 ataques | ✅ | Con Gemini real e instrucciones v3 (Adriana): 10/10 PQR, 8/8 mensajes nuevos y 4/4 ataques (`docs/evaluacion_ia.md`) |
| A/B del recordatorio | ✅ | Textos `recordatorio_texto_A/B`; envío automático a los 2 min (jurado) |
| Escenario −20 % inversión, costo máximo por venta, alerta de ROAS en Make | ✅ | Reporte de campañas + botón de alerta → correo a `CORREO_EQUIPO` por Make |
| Piezas, plantillas, diagramas en Canva/Figma (sin imágenes de IA) | ✅ | Piezas creadas en Canva por Girletza y entregadas como imágenes (aprobado por el jurado): `docs/marketing/original_girletza/` |
| Informe de negocio de 2 páginas con recomendaciones firmadas | 🟡 | `docs/negocio.md` con datos reales y 6 recomendaciones, aprobado por los seis el 3 de dic.; **falta la firma a mano** en `docs/negocio_para_firmar.pdf` (copia firmada: `docs/negocio_firmado.pdf`) |

## Entrega

| Requisito | Estado |
|---|---|
| Repositorio con el nombre de la mesa | ✅ `carsystem-mesa-B-01` |
| README con instrucciones de prueba, scripts, carpeta docs | ✅ |
| `integrantes.txt` con integrantes y URL del MVP, la API y el repositorio | ✅ (actualizar si se publica) |
| `docs/`: .pbix, evidencias, aportes, nota de IA, despliegue, negocio | ✅ `.pbix`, evidencias, aportes, nota de IA, despliegue y negocio (aprobado; firma a mano pendiente) |
| Un solo comando desde copia limpia | ✅ `iniciar.bat` y ✅ `docker compose up --build`, ambos probados el 2026-12-01 |
| Tabla de aportes contrastable con commits de cada integrante | ✅ `docs/aportes.md`; el jurado aprobó el trabajo presencial en un solo equipo (commits individuales donde existen) |
| Usuario de prueba por rol en el formulario docente, nunca en el repo | ✅ formulario preparado fuera del repositorio |

## Decisiones del equipo más allá de la guía (adoptadas)

La guía lista "escribir contenedores" y "chatbots" como fuera de alcance (no son obligatorios). El equipo decidió
**usarlos** porque no reemplazan nada obligatorio y suman valor:

| Decisión | Cómo cumple igual la rúbrica |
|---|---|
| **Docker** (`docker compose up --build`) | Es un solo comando; `iniciar.bat` se mantiene para quien no tenga Docker; claves fuera de la imagen; base en volumen |
| **Asistente con IA** en el portal | No fija precios ni cierra ventas (control 8): existencias y compatibilidad salen de la base y el precio lo calcula la API al cotizar; resiste manipulación (`tests/test_asistente.py`); deriva al vendedor |
