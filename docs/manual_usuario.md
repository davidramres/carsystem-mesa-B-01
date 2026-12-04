# Manual de usuario · Carsystem 360

Versión 1.1 · diciembre de 2026 (integración con el Hito 3 de Laura y las campañas de Girletza) · Bootcamp 2, nivel alto, mesa B-01

Carsystem 360 permite a talleres y particulares **consultar repuestos y recibir su cotización en segundos**, y al
equipo de Carsystem **atender, cerrar y analizar** cada venta desde un solo panel.

## Contenido

1. [Roles y accesos](#1-roles-y-accesos)
2. [Arranque del sistema](#2-arranque-del-sistema)
3. [Clientes: portal, cotización, carrito, cuenta y campañas](#3-clientes)
4. [Vendedor: panel del equipo](#4-vendedor-asesor)
5. [Gerente: precios, reglas, cartera, auditoría y respaldo](#5-gerente)
6. [Correos y avisos automáticos](#6-correos-y-avisos-automáticos)
7. [Tablero de Power BI](#7-tablero-de-power-bi)
8. [Seguridad y privacidad para quien usa el sistema](#8-seguridad-y-privacidad)
9. [Solución de problemas](#9-solución-de-problemas)
10. [Glosario](#10-glosario)

---

## 1. Roles y accesos

| Rol | Entra por | Puede |
|---|---|---|
| **Cliente** (taller o particular) | `http://<servidor>/` y `…/cuenta.html` | Ver el catálogo, cotizar, usar el carrito y el asistente, ver sus cotizaciones y darse de baja del seguimiento |
| **Vendedor** (asesor) | `…/login` | Atender la bandeja, cerrar ventas, enviar recordatorios, gestionar clientes (CRM) y ver indicadores |
| **Gerente** (gerencia) | `…/login` | Todo lo del vendedor, más precios, existencias, reglas de negocio, cartera RFM, auditoría y respaldo |

- Cotizar **no exige cuenta**. La cuenta sirve para el carrito y para consultar el historial.
- Los usuarios del equipo de prueba se entregan **solo por el formulario docente**; nunca están en el repositorio.
- Para frenar programas automáticos hay **una verificación por formulario** (ver [§3.3](#33-verificaciones-contra-bots)):
  "Soy humano" al cotizar o usar el asistente, y una **suma de verificación (CAPTCHA)** al crear cuenta o iniciar sesión.

## 2. Arranque del sistema

> Esta sección es para quien instala el sistema (equipo o jurado). Clientes y vendedores solo necesitan la dirección web.

### 2.1 Requisitos

- Windows 10/11, Linux o macOS.
- **Opción A**: Docker Desktop. **Opción B**: Python 3.11 o superior.
- Conexión a internet para los estilos (Tailwind), Gemini, Make y Cloudflare. Sin internet el sistema funciona con
  respaldos: reglas en lugar de Gemini, correos "simulados" y casilla propia en lugar de Cloudflare.

### 2.2 Configuración (una vez)

1. Copia `.env.example` como `.env` en la carpeta del proyecto.
2. Define como mínimo:
   - `SECRET_KEY`: 32 o más caracteres al azar.
   - `ADMIN_USER` / `ADMIN_PASS` (gerente) y `ASESOR_USER` / `ASESOR_PASS` (vendedor): contraseñas de 10 o más
     caracteres. **Con las contraseñas de ejemplo el sistema no crea los usuarios**, a propósito.
3. Opcionales: `GEMINI_API_KEY` (IA real), `MAKE_WEBHOOK_URL` y `CORREO_EQUIPO` (correos),
   `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` (verificación de Cloudflare), `REPORTES_TOKEN` (reportes protegidos),
   `PUBLIC_BASE_URL` (dirección pública, para los enlaces de baja de los correos).

> Nunca compartas el archivo `.env` ni lo subas a GitHub: tiene las claves del sistema.

### 2.3 Arrancar

| Opción | Comando (en la carpeta del proyecto) |
|---|---|
| Docker | `docker compose up --build` (o `docker compose up -d` para dejarlo en segundo plano) |
| Windows sin Docker | `.\iniciar.bat` |
| Linux / macOS sin Docker | `./iniciar.sh` |

La primera vez instala lo necesario y carga los datos del expediente (12 referencias, 96 cotizaciones históricas,
clientes, ventas, campañas, PQR e interacciones). Luego abre:

| Pantalla | Dirección |
|---|---|
| Portal de clientes | http://localhost:8000 |
| Mi cuenta (clientes) | http://localhost:8000/cuenta.html |
| Ingreso del equipo | http://localhost:8000/login |
| Campañas | http://localhost:8000/campanas.html |
| Documentación de la API | http://localhost:8000/docs |

Para detener: `Ctrl + C` en la ventana del comando, o `docker compose down` (los datos se conservan).
Para empezar de cero con Docker: `docker compose down -v` (**borra la base**).

---

## 3. Clientes

### 3.1 Buscar un repuesto

![Catálogo](manual/img/01_catalogo.jpg)

1. Elige **Marca**, **Línea** y **Año** de tu vehículo, y si quieres una **Categoría** (frenos, motor, etc.).
2. Pulsa **Buscar**. **Limpiar** vuelve a mostrar todo.
3. Cada tarjeta muestra el repuesto, su compatibilidad, la garantía, el **precio de lista** y las existencias:
   - **Disponible · N u.**: hay unidades; la cotización llega al instante.
   - **Bajo pedido**: no hay existencias; un vendedor te responde (ver [§3.2](#32-cotizar)).

> La batería (EL-401) aparece en todas las búsquedas porque sirve para varios modelos: el vendedor confirma
> polaridad y borne.

### 3.2 Cotizar

![Formulario de cotización](manual/img/02_formulario_cotizacion.jpg)

1. Pulsa **Cotizar** en el repuesto.
2. Completa nombre o razón social, **correo** (allí llega la cotización), tipo de cliente, canal por el que nos
   contactas, cantidad y, si quieres, vehículo y observaciones.
3. Marca la casilla **obligatoria** de tratamiento de datos (Ley 1581). El enlace *política de tratamiento de datos*
   abre `/privacidad.html` (ver [§8](#8-seguridad-y-privacidad)).
4. La casilla de **seguimiento** es opcional: autoriza **máximo 2 mensajes** de recordatorio por cotización.
5. Pulsa **Solicitar cotización**.

**Qué recibes:**

| Si hay existencias suficientes | Si no hay (o pides más de las que hay) |
|---|---|
| En pantalla y por correo, en segundos: precio unitario, total, condiciones aplicadas (segmento, volumen, oferta) y **vigencia** (48 h) | Mensaje "un vendedor revisará tu solicitud"; te responde por correo con precio y disponibilidad |

El precio lo calcula siempre el sistema con las reglas de la empresa; ninguna inteligencia artificial fija precios.

### 3.3 Verificaciones contra bots

Cada formulario pide **una sola** verificación:

| Formulario | Verificación | Cómo se resuelve |
|---|---|---|
| Cotizar y asistente | **"Soy humano"** | Aparece "Verificación rápida": marca **Soy humano** y pulsa **Continuar**. Tu acción sigue sola. Vale 30 minutos |
| Crear cuenta, ingresar a Mi cuenta e ingreso del equipo | **CAPTCHA** (suma) | Escribe el resultado de la suma de la imagen. Vence en 2 minutos y sirve **una sola vez**: si te equivocas, sale otra. **↻** pide una nueva |

![Verificación Soy humano](manual/img/03_soy_humano.jpg)

Si el sitio está publicado, las dos verificaciones se reemplazan por el recuadro de Cloudflare.

### 3.4 Carrito de cotización

1. Pulsa **+ Carrito** en varios repuestos. El botón **Carrito** muestra cuántas unidades llevas.
2. Abre el carrito, ajusta cantidades o quita productos, y si quieres escribe tu vehículo.
3. Pulsa **Cotizar carrito**. Si no has iniciado sesión, te lleva a **Mi cuenta** y luego vuelve al carrito.
4. Cada referencia se cotiza por separado: las que tienen existencias salen con precio; las demás quedan
   "pendientes: lo revisa un vendedor".

> El carrito **no aparta inventario**: el precio es una cotización, no una reserva.

### 3.5 Mi cuenta

![Mi cuenta](manual/img/04_mi_cuenta.jpg)

- **Crear cuenta**: nombre, correo, contraseña (10 o más caracteres, con letras y números), tipo de cliente,
  aceptación de la Ley 1581 y la suma de verificación.
- **Ingresar**: correo, contraseña y la suma de verificación. Tras 5 intentos fallidos el ingreso se bloquea 5 minutos.
- Dentro de la cuenta verás **Mis cotizaciones** (estado, total, **tiempos**: recibida, generada y enviada, y si el
  correo salió de verdad o en modo simulado; vigencia y mensaje del vendedor) y la opción de
  **activar o desactivar el seguimiento** en cualquier momento.

### 3.6 Asistente "¿Te ayudo?"

Botón naranja abajo a la derecha. Escribe tu duda, por ejemplo *"pastillas para Mazda 3 2018"*:

- Te dice si el repuesto existe, si es compatible y si hay existencias **según la base de datos real**.
- Te muestra el repuesto con botones **+ Carrito** y **Cotizar**.
- Responde dudas frecuentes (garantías, domicilio, facturas).
- **No da precios ni cierra ventas**: el precio lo ves al cotizar. Si no sabe algo, te sugiere hablar con un vendedor.

### 3.7 Darse de baja del seguimiento

- Con el enlace **"Darme de baja"** al final de cualquier correo de seguimiento, o
- desde **Mi cuenta**, desmarcando el seguimiento.

### 3.8 Campañas

![Campañas](manual/img/15_campanas.jpg)

En `/campanas.html` (enlace **Campañas** del encabezado) están las tres campañas de Carsystem: **Tu taller no se
detiene** (talleres), **El repuesto correcto a la primera** (particulares) y **Conversión Exprés**. Cada botón te lleva
al catálogo con el código de la campaña: aparece el aviso "Llegaste por la campaña…" y tu cotización queda asociada
a ella. Lo mismo pasa con los enlaces de las piezas publicadas en WhatsApp e Instagram.

---

## 4. Vendedor (asesor)

Ingresa por `/login` con tu correo, tu contraseña y la suma de verificación (CAPTCHA). La sesión dura 8 horas;
**Salir** la cierra. Arriba a la derecha ves tu correo y tu rol.

### 4.1 Mis tareas

Lista de lo que hay que hacer hoy:

- **Sugeridas** por el sistema: solicitudes por responder (ordenadas por urgencia), cotizaciones con la vigencia a
  punto de vencer, cotizaciones vencidas sin cerrar y clientes en riesgo de perderse.
- **Agendadas** por el equipo desde la ficha del cliente. Marca la casilla para completarlas; las vencidas salen en rojo.

### 4.2 Bandeja (solicitudes sin existencias)

![Bandeja del vendedor](evidencias/08_bandeja_ia_vendedor_confirma.jpg)

Cada tarjeta muestra el cliente, el repuesto, las observaciones, el **precio que calcula el sistema** y lo que propone
la IA (Gemini): **urgencia** (Alta, Media o Baja) y un **borrador** de respuesta.

1. Revisa y **edita el borrador**: la IA nunca escribe precios; el precio se agrega automáticamente al correo.
2. Ajusta la urgencia si no estás de acuerdo.
3. Pulsa **Confirmar y enviar**. El cliente recibe el correo y se registra el tiempo de respuesta.

> Nada sale al cliente sin tu confirmación. La bandeja se actualiza sola cada 30 segundos.

### 4.3 Pipeline

![Pipeline](manual/img/06_pipeline.jpg)

Tablero con las cotizaciones del MVP en 5 etapas: **Por responder → Respondida → En seguimiento → Ganada / Perdida**.
Cada columna indica qué tiene que pasar para avanzar ("Sale cuando…"). Arriba a la derecha: valor abierto y
**valor ponderado** con la tasa de cierre histórica. Haz clic en el nombre del cliente para abrir su ficha.

### 4.4 Clientes (CRM) y ficha 360

![Ficha 360 del cliente](manual/img/07_ficha_cliente.png)

- La lista se filtra por **etapa** (prospecto, nuevo, activo, en riesgo, inactivo), por segmento o buscando nombre,
  correo o código.
- La **ficha 360** reúne en una línea de tiempo las cotizaciones (históricas y nuevas), ventas, PQR, mensajes y
  llamadas, y propone una **Próxima acción** según el segmento del cliente y si autorizó el seguimiento.
- **Registrar interacción**: llamada, WhatsApp, correo, visita o nota, con su resultado. Si el resultado es
  *pidió baja*, el sistema le quita el seguimiento.
- **Agendar tarea**: elige *tarea* y una fecha; aparecerá en *Mis tareas*.
- **Registrar baja**: si el cliente pide por teléfono que no le escriban más.
- La puntuación **RFM** solo la ve el gerente.

### 4.5 Respondidas (cierre) y recordatorios

![Respondidas y cierre](manual/img/08_respondidas_cierre.jpg)

Cotizaciones ya respondidas y abiertas. Bajo cada código se ve cuánto tardó en **enviarse** la primera respuesta al
cliente y si Make la envió de verdad o en modo simulado.

- **Recordar (N/2)**: envía el recordatorio (versión A o B) si el cliente lo autorizó. Máximo 2. El sistema también
  los envía **solo**, al cumplirse el plazo configurado por el gerente.
- **Cerrar** (el motivo es obligatorio):
  - **Ganada**: precio aceptado, disponibilidad inmediata, rapidez de respuesta, relación con el cliente u otro.
    Puedes agregar un **SKU extra** (venta cruzada). Al cerrar como ganada se **descuentan las existencias**; si no
    alcanzan, el sistema lo impide.
  - **Perdida**: precio, compró a competidor, respuesta tardía, sin seguimiento, sin disponibilidad u otro.
  - Con *Otro*, describe el motivo en *Detalle*.

### 4.6 Cerradas

Historial de cotizaciones ganadas y perdidas con su motivo, tiempo de respuesta y fecha de cierre.

### 4.7 Indicadores

![Indicadores](manual/img/09_indicadores.jpg)

Los nueve indicadores de la guía frente a su **línea base** (histórico) y su **meta**: mediana del tiempo de
respuesta, respuestas automáticas, tasa de cierre, cotizaciones con canal de origen, recuperadas tras recordatorio,
ventas cruzadas, conversión y valor por segmento, conversión por versión A/B del recordatorio y ROAS por campaña
(con alerta, costo por venta y escenario con 20 % menos de inversión).

---

## 5. Gerente

El gerente ve todas las pestañas del vendedor y además las siguientes. Cada cambio queda en **Auditoría** con su
usuario y hora.

### 5.1 Precios e inventario

![Precios e inventario](manual/img/10_precios_inventario.jpg)

- **Precio de lista**: escribe el nuevo valor y pulsa **Guardar**. El sistema **rechaza** precios por debajo del
  *Precio mínimo* (el que respeta el margen mínimo).
- **Existencias (físico)**: escribe la cantidad y pulsa **Ajustar**; el sistema pide el motivo.
- **Hoja**: lo que decía la hoja de inventario anterior y la diferencia con el conteo físico.
- **Punto de reorden** (demanda diaria × días de reposición + stock mínimo): las filas en rojo con **¡Reordenar!**
  necesitan pedido al proveedor.

### 5.2 Reglas

![Reglas](manual/img/11_reglas.jpg)

Parámetros del negocio. Cada uno tiene su descripción y se guarda con **Guardar**:

| Grupo | Parámetros |
|---|---|
| Precio | `margen_minimo`, `desc_taller_recurrente`, `desc_taller_credito`, `desc_particular`, `desc_volumen`, `volumen_min_unidades`, `descuento_max_total` |
| Oferta | `oferta_nombre`, `oferta_pct`, `oferta_inicio`, `oferta_fin` |
| Cotización | `vigencia_horas` |
| Seguimiento | `recordatorio_texto_A`, `recordatorio_texto_B`, `max_mensajes_seguimiento` (máx. 2), `recordatorio_automatico` (1/0), `plazo_recordatorio_minutos` |
| Metas y marketing | `meta_*`, `roas_minimo`, `costo_maximo_por_venta` |

Los textos de recordatorio pueden usar `{codigo}`, `{producto}` y `{vigencia}`. Los porcentajes se escriben como
decimales (0.05 = 5 %). Valores fuera de rango se rechazan.

> Para la prueba del jurado, `plazo_recordatorio_minutos` = 2. En operación real, 1440 (24 horas).

### 5.3 Cartera RFM

![Cartera RFM](manual/img/12_rfm.jpg)

Clasifica a los clientes por **R**ecencia, **F**recuencia y **M**onto (1 a 3, 3 = mejor) en *Campeón*, *Leal*,
*En riesgo* u *Ocasional*. Solo la ve el gerente.

### 5.4 Auditoría

![Auditoría](manual/img/13_auditoria.jpg)

Registro de quién hizo qué y cuándo: cambios de precio, existencias, reglas, cierres, descuentos de inventario,
recordatorios, bajas, respaldos y restauraciones. No se puede editar.

### 5.5 Respaldo y restauración

![Respaldo](manual/img/14_respaldo.jpg)

- **Descargar respaldo**: copia completa y consistente de la base de datos (`.db`). Guárdala en un lugar seguro:
  contiene datos personales de clientes.
- **Restaurar**: elige un archivo `.db` y confirma. El sistema verifica que sea una base válida e íntegra, guarda
  antes un respaldo de la actual y luego la reemplaza.

### 5.6 Alerta de ROAS

En **Indicadores**, el botón **Enviar alerta de ROAS a Make** avisa por correo al equipo qué campañas están por debajo
del umbral `roas_minimo`.

---

## 6. Correos y avisos automáticos

Los envía Make (por Gmail) en segundos; si Make no está configurado quedan registrados como "simulados".

| Correo | A quién | Cuándo |
|---|---|---|
| Tu cotización | Cliente | Cotización con existencias (al instante) o cuando el vendedor confirma |
| Recordatorio (A o B) | Cliente que autorizó seguimiento | Al cumplirse el plazo; máximo 2, con enlace de baja |
| Solicitud en la bandeja | Equipo (`CORREO_EQUIPO`) | Llega una solicitud sin existencias |
| Alerta de ROAS | Equipo | El gerente la envía desde Indicadores |

## 7. Tablero de Power BI

1. Con el sistema corriendo, abre `docs/carsystem.pbix` en Power BI Desktop.
2. Los reportes están protegidos con `REPORTES_TOKEN`. La primera vez: **Inicio → Transformar datos → Editar
   parámetros** → pega el valor de `REPORTES_TOKEN` del archivo `.env` en `Token` (deja `BaseUrl` en
   `http://localhost:8000`).
3. Pulsa **Inicio → Actualizar**. Si pregunta cómo conectarse a `localhost`, elige **Anónimo** (el token va en el
   encabezado `X-Reporte-Token`, no en la conexión).

El tablero tiene dos páginas: **Línea base Q3 (expediente)**, una imagen fija con las cifras de julio a septiembre, y
**Indicadores en vivo (API)**, que cambia al actualizar.

Detalle de consultas, medidas y páginas: `docs/powerbi.md`.

---

## 8. Seguridad y privacidad

**Para todos:**
- No compartas tu contraseña ni tu sesión. Cierra con **Salir** en equipos compartidos.
- Carsystem **nunca** te pedirá la contraseña por correo, WhatsApp o teléfono.
- Si un correo dice ser de Carsystem y te pide datos o pagos por un enlace extraño, no lo abras.

**Datos personales (Ley 1581 de 2012):** la política completa está en `/privacidad.html`.

![Política de tratamiento de datos](manual/img/05_privacidad.jpg)

- Se recoge solo lo necesario para cotizar y vender. La IA nunca recibe tu nombre ni tu correo.
- Puedes conocer, actualizar, rectificar o suprimir tus datos, y revocar la autorización.

**Para el equipo:**
- Solo el gerente cambia precios, reglas y existencias, ve la cartera RFM y hace respaldos.
- Los respaldos (`.db`) y el archivo `.env` contienen información sensible: no los envíes por chat ni correo.
- Detalle técnico de controles y lista para publicar: `docs/seguridad.md`.

---

## 9. Solución de problemas

| Problema | Qué hacer |
|---|---|
| La página sale sin colores o vacía después de una actualización | Recarga forzada: **Ctrl + Shift + R** (Mac: Cmd + Shift + R) |
| "Confirma que eres humano para continuar" | Completa la verificación "Soy humano" que aparece en pantalla |
| "CAPTCHA incorrecto / vencido / ya utilizado" | Escribe el resultado de la suma nueva que aparece (o pulsa ↻); cada suma sirve una vez y vence en 2 minutos |
| Desde otro computador de la red no abre `IP:8000` | Es a propósito: Docker solo atiende en el propio equipo. Para mostrarlo fuera se usa un túnel HTTPS temporal (`docs/despliegue.md`) |
| "No pudimos verificar que eres humano" | Espera un par de segundos y vuelve a pulsar Continuar; si persiste, recarga la página |
| "Demasiadas solicitudes / Demasiados intentos" | Espera un minuto (5 minutos si fue el ingreso) y vuelve a intentar |
| No puedo ingresar al panel con el usuario de prueba | Revisa que el `.env` tenga `ADMIN_PASS` / `ASESOR_PASS` propias (10+ caracteres); con las de ejemplo no se crean usuarios |
| "Sesión vencida" | Vuelve a ingresar (la sesión dura 8 horas) |
| No llegan correos | Revisa `MAKE_WEBHOOK_URL` y que el escenario de Make esté **activo**; en `mensajes` el estado dice *enviado*, *simulado* o *error* |
| El borrador dice "reglas de respaldo" | Gemini no respondió (sin clave, sin cuota o sin internet); el sistema siguió con reglas. Revisa `GEMINI_API_KEY` |
| `docker` dice que no encuentra el motor | Abre Docker Desktop y espera "Engine running" (o `docker desktop start`) |
| El puerto 8000 está ocupado | Detén la otra instancia (`docker compose down` o `Ctrl + C` en la ventana de `iniciar.bat`) |
| Power BI no actualiza | El sistema debe estar corriendo en `localhost:8000` antes de pulsar Actualizar |
| No se puede cerrar como *Ganada* | No hay existencias suficientes: el gerente debe registrar la reposición en *Precios e inventario* |

## 10. Glosario

| Término | Significado |
|---|---|
| Rama A | Cotización con existencias: respuesta automática con precio |
| Rama B | Sin existencias: pasa a la bandeja y responde un vendedor |
| Vigencia | Tiempo durante el que se respeta el precio cotizado (48 h por defecto) |
| Margen mínimo | Ganancia mínima sobre el precio de venta; ninguna regla u oferta baja de ella |
| Segmento | Taller recurrente, taller a crédito o particular; define los descuentos |
| Versión A/B | Dos textos de recordatorio que se comparan para saber cuál vende más |
| RFM | Recencia, frecuencia y monto de compra de cada cliente |
| ROAS | Ventas generadas por cada peso invertido en una campaña |
| Punto de reorden | Nivel de existencias en el que hay que pedir al proveedor |
| Pase de humano | Permiso de 30 minutos que se obtiene con la verificación "Soy humano" |
| CAPTCHA | Suma de verificación del ingreso y el registro; vence en 2 minutos y sirve una vez |
| Código de campaña | Parte `?c=…` de un enlace (por ejemplo `?c=WA-EXPR01`) que asocia la cotización a una campaña |
