# Nota sobre el uso de IA

Se usó Claude Code (Anthropic) para generar la estructura del repositorio, el código de la API, el frontend, las
pruebas y la documentación técnica; y Gemini 2.5 Flash dentro del producto (urgencia y borrador de la bandeja).
El tema visual de Power BI (`docs/powerbi_tema.json`) se generó con Gemini. Todo el código fue revisado por el equipo y está cubierto por pruebas automáticas.

En el producto, la IA **no fija precios** (los calcula `src/services/precios.py` con reglas y margen mínimo), **no
envía nada al cliente** (el asesor confirma) y su salida se valida contra un esquema y se limpia de cifras de dinero.

## Tres errores de la IA detectados y corregidos

### 1. Versiones de dependencias incompatibles
- **Qué pasó**: el plan inicial generado con IA fijaba `pydantic==2.9.2` y `google-genai==0.3.0`. En el portátil de la
  mesa (Python 3.14) `pydantic-core` de esa versión no tiene instalador precompilado y exige compilar con Rust;
  `google-genai` 0.3.0 era una versión preliminar.
- **Cómo se detectó**: instalando `requirements.txt` en un entorno virtual limpio antes de empezar.
- **Corrección**: versiones actuales verificadas (`pydantic 2.12.4`, `fastapi 0.121.0`, `google-genai 1.47.0`) e
  instalación probada de nuevo con `iniciar.bat` desde cero.

### 2. Supuestos sobre los datos que no coincidían con el expediente
- **Qué pasó**: el plan asumía columnas de línea y año del vehículo y una tabla de base de conocimiento que los CSV
  no traen. Además, la IA afirmó que el motivo de pérdida era "casi siempre No registrado" y contó 9 PQR.
- **Cómo se detectó**: contando los datos reales con un script: los motivos están registrados en 47 de 52 pérdidas
  (Precio 13, Compró a competidor 10, Respuesta tardía 10, Sin seguimiento 7, Sin disponibilidad 7, No registrado 5) y
  hay 10 PQR (el conteo por líneas omitía la última fila sin salto de línea).
- **Corrección**: se creó `data/compatibilidad.csv` (marca, línea, años) a partir del texto de compatibilidad, se
  corrigieron los conteos en `CLAUDE.md` y los motivos de cierre del MVP reutilizan las categorías reales.

### 3. Regla de existencias que permitía inventario negativo
- **Qué pasó**: la regla del plan era "Rama A si `stock > 0`". Con 5 unidades y un pedido de 10, la cotización se
  respondía automáticamente y el cierre como ganada dejaba existencias negativas.
- **Cómo se detectó**: al revisar el flujo de cierre contra el inventario (INV-01) antes de escribir las pruebas.
- **Corrección**: Rama A solo si `stock >= cantidad`; `CHECK (stock >= 0)` en la tabla y descuento con
  `UPDATE … WHERE stock >= ?` comprobando la fila afectada dentro de la transacción. Prueba:
  `test_rama_b_bandeja_aprobacion_y_cierre` (cierre ganada sin existencias → 409).

### 4. Conexión SQLite usada desde otro hilo (solo aparecía con el servidor real)
- **Qué pasó**: la dependencia `get_db` abría la conexión en un hilo y FastAPI la cerraba en otro; SQLite lo bloquea por
  defecto y el catálogo respondía 500 de forma intermitente. Las pruebas pasaban porque `TestClient` usa un solo hilo.
- **Cómo se detectó**: probando el portal en el navegador con `iniciar.bat` (registro del servidor:
  `SQLite objects created in a thread can only be used in that same thread`).
- **Corrección**: `check_same_thread=False` manteniendo una conexión por petición (`src/database.py`).

### 5. Historial ajeno visible al crear una cuenta sobre un correo ya usado
- **Qué pasó**: al registrar una cuenta con un correo que ya tenía cotizaciones anónimas, "Mis cotizaciones" mostraba
  las de ese mismo segundo, porque la fecha de la cuenta se guardaba sin milisegundos.
- **Cómo se detectó**: prueba `test_cuenta_sobre_correo_anonimo_no_muestra_historial_previo`.
- **Corrección**: fecha de creación con milisegundos y comparación estricta.

### 6. Seguimiento que no cumplía el plazo de la guía
- **Qué pasó**: la primera versión solo tenía recordatorio manual; la guía pide que la API avise a Make y que, para la
  prueba del jurado, el plazo baje a 2 minutos.
- **Cómo se detectó**: al contrastar el proyecto requisito por requisito con la guía (`docs/cumplimiento.md`).
- **Corrección**: programador en la API cada 20 s con `plazo_recordatorio_minutos` (2 para el jurado), respetando
  autorización, máximo 2 y vigencia. Prueba: `test_recordatorio_automatico_respeta_plazo_maximo_y_autorizacion`.

### 7. Modelo de Gemini retirado
- **Qué pasó**: el plan (generado con IA) fijaba `gemini-2.5-flash`. Con la clave real del equipo, Google respondió
  404: "no longer available to new users". La app no se caía (usaba el respaldo por reglas), pero la IA real no corría.
- **Cómo se detectó**: al poner la clave en `.env` y probar una llamada aislada que mostraba el error sin la clave.
- **Corrección**: modelo por defecto `gemini-3.5-flash-lite` (recomendado por Google, ~1 s), configurable con
  `GEMINI_MODEL`; el parámetro de razonamiento solo se envía a la familia 2.5, que es la única que lo acepta.

### 8. Tema de Power BI inválido (generado con Gemini)
- **Qué pasó**: el tema `docs/powerbi_tema.json` usaba `""` como selector en `visualStyles`; Power BI lo rechazó al
  importarlo ("Additional properties are not allowed (found '')" en `page` y `cardVisual`).
- **Cómo se detectó**: al importar el tema en Power BI Desktop (*Diseño → Importar tema*).
- **Corrección**: el selector comodín correcto es `"*"`; se reemplazó en todas las secciones y el tema se importó bien.

### 9. Indicador "cotizaciones con canal" mal definido
- **Qué pasó**: la línea base se calculaba con el canal por el que se respondió cada cotización, que en el histórico
  siempre está, y daba 100 %. Así el indicador no mostraba el problema que describe la guía ("muchas ventas no tienen
  canal").
- **Cómo se detectó**: revisando `interacciones.csv`: 34 de 131 contactos con cotización tienen origen
  "No registrado" y solo el 28 % tiene campaña.
- **Corrección**: se cargan las interacciones en la base; la línea base mide el **origen de contacto registrado**
  (79/96 = 82,3 %) y el histórico queda atribuido a sus campañas. Prueba:
  `test_linea_base_de_origen_viene_de_interacciones`.

### 10. CAPTCHA exigido por la API pero ausente en las pantallas (2026-12-03)
- **Qué pasó**: el CAPTCHA se agregó en el servidor, pero `login.html` y `cuenta.html` no lo mostraban: nadie podía
  ingresar desde la interfaz. Las pruebas pasaban porque sembraban el desafío por debajo.
- **Cómo se detectó**: revisando la rama antes de subirla (Laura, con Claude) y probando en el navegador.
- **Corrección**: componente `src/static/captcha.js` en ambos formularios; verificado en navegador y en Docker.

### 11. "Tiempo de respuesta" medido antes de enviar (2026-12-03)
- **Qué pasó**: `segundos_respuesta` se calculaba al terminar el precio, antes de llamar a Make; la guía pide el
  tiempo hasta la primera respuesta **enviada** al cliente.
- **Cómo se detectó**: al comparar el código con el punto 2 del Hito 3.
- **Corrección**: se registra también `segundos_primer_envio` cuando Make confirma o simula el envío (un reintento no
  la cambia) y se muestra en la bandeja y en *Mis cotizaciones*. `kpis` se dejó igual para no romper Power BI.

### 12. Datos limpios exportados con formato de pantalla (2026-12-03)
- **Qué pasó**: la hoja limpia de Power BI se exportó con `$ 128.000`, `16.409` y `4,00`. Cargada en la API, `1.100`
  minutos se habría leído como 1,1 y los precios no serían números.
- **Cómo se detectó**: comparando fila por fila la hoja con los CSV del expediente: mismos registros, cambia el formato.
- **Corrección**: no se recargó la base; Power BI toma las tablas desde la API (`/api/reportes/tablas`) o desde el
  Excel con valores numéricos.

### 13. Dos verificaciones de bots en el mismo formulario (integración, 2026-12-03)
- **Qué pasó**: el CAPTCHA de Laura (ingreso y registro) y el "Soy humano" de David se hicieron en paralelo sobre
  la misma base. Al integrarlos, iniciar sesión pedía las dos verificaciones, y cada una leía una variable distinta
  para la clave secreta de Turnstile (`TURNSTILE_SECRET` y `TURNSTILE_SECRET_KEY`): al publicar, una de las dos
  habría quedado sin clave y el ingreso se habría bloqueado.
- **Cómo se detectó**: conflictos de `git am` al aplicar los parches de Laura y revisión de `.env.example`.
- **Corrección**: una verificación por formulario (CAPTCHA en los de contraseña, "Soy humano" en cotizar y
  asistente) y una sola clave `TURNSTILE_SECRET_KEY` (la antigua se acepta como alias). Prueba nueva en
  `tests/test_antibot.py`.

### 14. Maqueta de campañas con datos personales en el navegador y librerías externas (2026-12-03)
- **Qué pasó**: la página de campañas generada con IA guardaba nombres y contactos en el almacenamiento del navegador,
  los exportaba a CSV sin autorización de datos, cargaba Chart.js, Lucide y Google Fonts desde CDN (bloqueados por
  la CSP), usaba `innerHTML` y prometía una meta de cierre (65 %) distinta de la oficial (50 %).
- **Cómo se detectó**: revisión de la integración (búsqueda de `localStorage`, `innerHTML` y orígenes externos) y
  comparación de cifras con `data/`.
- **Corrección**: `/campanas.html` reescrita con los flujos reales; prueba `tests/test_campanas.py` que falla si
  vuelve a aparecer un script externo, `innerHTML` o `localStorage`.

### 15. Lista de endpoints que no veía las rutas de los routers (2026-12-03)
- **Qué pasó**: con FastAPI 0.165, `app.routes` ya no contiene las rutas de `include_router` (quedan envueltas), así
  que el asistente aparecía como "Libre" en `docs/api.md` aunque exige el pase de humano.
- **Corrección**: `tools/listar_endpoints.py` recorre los routers incluidos; `docs/api.md` regenerado (46 endpoints).

> El equipo debe añadir aquí cualquier otro error que detecte durante la jornada (con fecha y commit).
