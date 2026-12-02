# CLAUDE.md - Reglas de Arquitectura y Evaluación (Carsystem 360)

Eres el arquitecto principal del MVP **Carsystem 360**. Cada línea de código que escribas debe cumplir estrictamente con la rúbrica de evaluación del jurado.

## 1. Arquitectura Obligatoria (Single-Process)
- **Stack:** Python 3.11+ (verificado en 3.14), FastAPI, SQLite (`carsystem.db`), HTML5 + Tailwind CDN + Vanilla JS servido estáticamente por FastAPI.
- **Regla de oro:** La API es la única puerta a la base de datos. Ningún archivo del frontend toca SQLite directamente ni contiene claves.
- **Idempotencia en arranque:** `init_db()` en `src/database.py` debe crear las tablas si no existen y cargar los CSV de `/data` **únicamente si las tablas están vacías**, para no sobrescribir datos en reinicios.

## 2. Los 8 Controles de Seguridad (Obligatorios)
1. **Autenticación con hash:** Usar `passlib` con `bcrypt`. Prohibido guardar contraseñas en texto plano o hardcodeadas.
2. **Control de roles en API:** Dos roles estrictos: `asesor` y `gerencia`. **Únicamente `gerencia` puede modificar precios del catálogo o consultar el endpoint/vista de Cartera RFM** (retornar HTTP 403 si un asesor lo intenta).
3. **Validación y SQL parametrizado:** Usar `Pydantic` en todos los endpoints y consultas SQLite 100% parametrizadas con `?`. Prohibido usar f-strings en queries SQL.
4. **Secretos en `.env`:** Leer `GEMINI_API_KEY`, `MAKE_WEBHOOK_URL`, `SECRET_KEY` y credenciales iniciales exclusivamente con `os.getenv()`.
5. **Privacidad en IA:** Enviar a Gemini únicamente los datos técnicos de la cotización y la base de conocimiento del caso (nunca datos personales sensibles innecesarios: ni nombre, correo, teléfono ni contacto).
6. **Auditoría:** Toda modificación de precio, cambio de estado de cotización o descuento de stock debe registrar `usuario_id`, `accion`, `detalle` y `timestamp` en la tabla `auditoria`.
7. **Respaldo y restauración:** Incluir endpoint/función protegida para `gerencia` que permita descargar una copia de `carsystem.db` y restaurarla.
8. **Human-in-the-loop en IA:** Gemini **NUNCA** fija ni calcula precios, ni envía respuestas directamente al cliente. Solo clasifica urgencia (`Alta`, `Media`, `Baja`) y redacta un borrador que el asesor debe confirmar en pantalla.

## 3. Reglas de Negocio y Flujos
- **Atribución y Consentimiento:** El formulario de cliente captura el parámetro URL `?c=` (código de campaña, ej. `WA-CMP01`), exige aceptación de **Ley 1581** (obligatorio) y ofrece un checkbox separado opcional para **autorización de seguimiento** (máximo 2 mensajes, con opción de baja).
- **Rama A (Con existencias `stock > 0`):**
  1. La API calcula el precio aplicando reglas por segmento (`taller_recurrente`, `taller_credito`, `particular`) y ofertas vigentes, **garantizando siempre que el precio final respete el margen mínimo establecido**.
  2. Registra `fecha_solicitud` y `fecha_respuesta` (tiempo de respuesta en segundos) y marca `es_automatica = 1`.
  3. Dispara el webhook de Make de forma asíncrona/rápida (< 2 minutos) y devuelve precio + vigencia al cliente.
- **Rama B (Sin existencias `stock == 0`):**
  1. La API consulta a Gemini (`gemini-2.5-flash` vía `google-genai`) con un `system_instruction` blindado contra *prompt injection* para clasificar urgencia y redactar el borrador.
  2. La cotización queda en estado `pendiente_asesor`. Cuando el asesor la revisa y confirma en el dashboard, se calcula `fecha_respuesta` y se dispara Make.
- **Cierre de Cotización:**
  - Exige siempre un `motivo_cierre` (obligatorio).
  - Si el estado pasa a `ganada`, descuenta las unidades del inventario en `referencias` dentro de una transacción atómica.
- **Analítica (Power BI):**
  - Exponer `GET /api/reportes/kpis` (sin autenticación compleja o con token simple documentado para Power Query Web) que retorne en JSON limpio los registros históricos + las cotizaciones nuevas con sus tiempos de respuesta en horas/segundos, canal, campaña, estado y versión A/B.

## 4. Datos reales del expediente (`/data`) — leer antes de modelar
Los CSV oficiales **no** coinciden 1 a 1 con los nombres de tabla del plan. Mapeo y trampas detectadas:

- **Codificación:** todos traen BOM UTF-8 → abrir con `encoding="utf-8-sig"`. Tienen tildes (`Teléfono`, `Suspensión`).
- **`productos.csv` + `inventario.csv` → tabla `referencias`** (12 SKU, join por `sku`).
  - Precio de lista: `productos.precio_cop`. Costo: `inventario.costo_promedio_cop`.
  - Stock a usar: `inventario.stock_fisico` (el `stock_registrado` de la hoja está desactualizado; la `diferencia` es la evidencia del problema). Hoy **ningún SKU tiene stock 0** → para demostrar la Rama B hay que llevar un SKU a 0 (por cierre de venta o ajuste de gerencia).
  - No hay columnas `línea` ni `año` en los CSV oficiales (vienen en el texto libre `compatibilidad`), pero la guía exige **catálogo por marca, línea y año**. Por eso existe `data/compatibilidad.csv` (preparado por el equipo a partir de ese texto): `sku, marca_vehiculo, linea, anio_desde, anio_hasta, nota`, varias filas por SKU. Cargarlo en una tabla `compatibilidad` y filtrar el catálogo por `marca_vehiculo`, `linea` y `anio` (un año coincide si está entre `anio_desde` y `anio_hasta`; si ambos están vacíos aplica a cualquier año). EL-401 (batería) es "Varios modelos": siempre aparece y su nota pide confirmar con asesor.
  - **Margen actual** = (precio − costo) / precio: entre 28,0 % (EL-401/EL-402) y 42,4 % (FI-601). No existe columna de margen mínimo: lo define el equipo de negocio (guardarlo como parámetro/columna `margen_minimo`, nunca hardcodeado en el cálculo) y el precio final nunca puede quedar por debajo de `costo / (1 − margen_minimo)`.
- **`clientes.csv` (12)**: `segmento` solo es `Taller` o `Particular`. Los segmentos del plan se derivan: `taller_credito` = Taller con `condicion_pago` que empieza por "Crédito"; `taller_recurrente` = Taller de contado con compras en `ventas.csv`; `particular` = Particular. Teléfonos vienen enmascarados. `autoriza_tratamiento_datos` ∈ {`Sí`, `No registrado`}.
- **`cotizaciones.csv` (96) → `historico_cotizaciones`**: `horas_respuesta`, `estado` ∈ {`Ganada`, `Perdida`}. `motivo_perdida` (solo en perdidas): Precio 13, Compró a competidor 10, Respuesta tardía 10, Sin seguimiento 7, Sin disponibilidad 7, No registrado 5. Línea base verificada: **mediana 4,0 h** y **tasa de cierre 44/96 = 45,8 %** (COT-01). Inventario registrado 284 vs físico 127 unidades (INV-01, verificado).
- **`ventas.csv` (43)**: une con cotizaciones por `cotizacion_id`; fuente para RFM (recencia = fecha, frecuencia = nº ventas, monto = `valor_cop`) por `cliente_id`.
- **`campanas.csv` (5)**: ids `CMP-01`…`CMP-05`. El parámetro `?c=` (ej. `WA-CMP01`) debe mapear a `campana_id`.
- **`interacciones.csv` (203)**, **`publicaciones.csv` (21)**, **`pqr.csv` (9)**: contexto para analítica y para redactar la base de conocimiento.
- **No hay CSV de base de conocimiento**: la tabla `base_conocimiento` (12 preguntas/respuestas) la redacta el equipo de negocio; dejar `data/base_conocimiento.csv` con columnas `pregunta,respuesta` y cargarlo si existe.

## 5. Guía oficial del nivel alto (resumen para decidir alcance)
Vertical única: **reducir el tiempo de respuesta en la venta**. Entrega dentro de las 6 horas; el MVP debe seguir usable por el jurado hasta el 12-dic-2026. Lo que no funcione se califica tal como está.

**8 componentes obligatorios**
1. Catálogo por marca, línea y año con las 12 referencias, precio y existencias.
2. Solicitud con nombre, tipo de cliente, canal y Ley 1581.
3. Respuesta automática (con existencias): la API calcula precio y vigencia, registra la hora y **envía el correo en segundos** (vía webhook de Make).
4. Bandeja del asesor (sin existencias): Gemini da urgencia + borrador; el asesor confirma.
5. Cierre con motivo, que descuenta existencias.
6. Tablero (Power BI, conector Web sobre endpoint de solo lectura) con línea base y metas.
7. Seguridad y ejecución: 8 controles, un solo comando, despliegue documentado.
8. Relacionamiento (frente de negocio, abajo).

**9 indicadores** (cada uno con línea base y meta): tiempo de respuesta (MEDIAN; 4 h → menor), % respuestas automáticas (0 % → meta de la mesa), tasa de cierre (45,8 % → ≥), % cotizaciones con canal (→ 100 %), recuperadas tras recordatorio, venta cruzada, conversión por segmento, ROAS por campaña, conversión por versión A/B del recordatorio. → `/api/reportes/kpis` debe traer los campos para calcularlos todos: canal, campaña, segmento, es_automatica, versión A/B, recordatorio enviado/recuperada, venta cruzada.

**Integraciones que el frente técnico le debe al de negocio**: (1) cargar sus CSV (base de conocimiento, reglas, campañas); (2) guardar el código de campaña `?c=` (incluido uno propio de lanzamiento); (3) pasar pregunta y regla a Gemini / al cálculo de precio; (4) convertir sus casos de precio en pruebas pytest (mínimo 5, todas en verde, margen mínimo en toda regla y oferta). Además: **oferta de inauguración con vigencia como regla de la API**, 3 segmentos, punto de reorden (INV-01), A/B del recordatorio, alerta de ROAS en Make, precisión de la IA sobre las 10 PQR y 3 ataques de prompt injection resistidos, instrucciones de Gemini versionadas con 8 casos.

**Fuera de alcance (no construir)**: contenedores, CI, balanceadores, dominio propio, microservicios, reserva de inventario, chatbots, e-commerce en plataformas, video.

**Despliegue**: decisión del equipo (local con 1 comando o URL pública HTTPS). La API, claves y la base nunca en el navegador ni en un sitio estático. Si se publica: solo HTTPS, base no expuesta, usuarios de prueba sin contraseñas por defecto. `docs/despliegue.md`: dónde, por qué, cómo se entra, qué controles se activaron.

**Rúbrica**: flujo funciona 25 % (incluye una prueba no anunciada) · tablero 15 % (el tiempo cambia al actualizar) · seguridad y nube 15 % · negocio 15 % · aportes/commits 15 % · IA responsable 10 % (3 ejemplos declarados y corregidos; la IA no fija precios y resiste manipulación) · ejecución reproducible desde copia limpia 5 %.

**Regla de trabajo**: cada integrante hace commits de su propio trabajo (la tabla de `docs/aportes.md` se contrasta con el historial). Commits pequeños y con mensaje descriptivo en español.
