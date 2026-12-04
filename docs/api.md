# Endpoints de la API (generado)

46 endpoints, generados de `src/` con `python tools/listar_endpoints.py`. Detalle, ejemplos y esquemas: [api_referencia.pdf](api_referencia.pdf) (Hito 3, Laura; los endpoints `/api/antibot/*` se agregaron después y están aquí y en `/docs`). En la app: `/docs`.

| Grupo | Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- | --- |
| público | GET | `/api/salud` | Libre | Salud |
| público | GET | `/api/catalogo` | Libre | Catalogo |
| público | GET | `/api/catalogo/filtros` | Libre | Filtros |
| público | POST | `/api/cotizaciones` | Pase "Soy humano" + límite por IP | Crear Cotizacion |
| público | GET | `/api/seguimiento/baja` | Libre | Baja Seguimiento |
| auth | GET | `/api/auth/captcha/config` | CAPTCHA / sesión | Captcha Config |
| auth | GET | `/api/auth/captcha` | CAPTCHA / sesión | Nuevo Captcha |
| auth | POST | `/api/auth/login` | CAPTCHA de un solo uso + límite | Login |
| auth | GET | `/api/auth/yo` | CAPTCHA / sesión | Yo |
| asesor | GET | `/api/asesor/cotizaciones` | Equipo (JWT) | Listar Cotizaciones |
| asesor | POST | `/api/asesor/cotizaciones/{cot_id}/aprobar` | Equipo (JWT) | Aprobar Borrador |
| asesor | POST | `/api/asesor/cotizaciones/{cot_id}/cerrar` | Equipo (JWT) | Cerrar Cotizacion |
| asesor | POST | `/api/asesor/cotizaciones/{cot_id}/recordatorio` | Equipo (JWT) | Enviar Recordatorio |
| asesor | GET | `/api/asesor/base-conocimiento` | Equipo (JWT) | Ver Base |
| gerencia | GET | `/api/admin/referencias` | Solo gerencia | Admin Referencias |
| gerencia | PUT | `/api/admin/referencias/{sku}/precio` | Solo gerencia | Cambiar Precio |
| gerencia | PUT | `/api/admin/referencias/{sku}/stock` | Solo gerencia | Ajustar Stock |
| gerencia | GET | `/api/admin/parametros` | Solo gerencia | Ver Parametros |
| gerencia | PUT | `/api/admin/parametros/{clave}` | Solo gerencia | Cambiar Parametro |
| gerencia | POST | `/api/admin/base-conocimiento` | Solo gerencia | Agregar Conocimiento |
| gerencia | GET | `/api/admin/rfm` | Solo gerencia | Cartera Rfm |
| gerencia | GET | `/api/auditoria` | Solo gerencia | Ver Auditoria |
| gerencia | GET | `/api/admin/backup` | Solo gerencia | Descargar Respaldo |
| gerencia | POST | `/api/admin/restore` | Solo gerencia | Cuerpo: el archivo .db en bruto (Content-Type: application/octet-stream). |
| reportes | GET | `/api/reportes/kpis` | Token de reporte | Solo lectura para Power BI (Obtener datos > Web). Una fila por cotización: histórico + MVP. Sin datos personales. |
| reportes | GET | `/api/reportes/resumen` | Token de reporte | Los 9 indicadores frente a su línea base y su meta. |
| reportes | GET | `/api/reportes/campanas` | Token de reporte | ROAS y costo por venta por campaña (expediente + ventas del MVP), escenario con 20 % menos de inversión. |
| gerencia | POST | `/api/admin/alertas/roas` | Solo gerencia | Envía a Make las campañas con ROAS bajo el umbral (Make decide a quién avisar). |
| crm | GET | `/api/crm/clientes` | Equipo (JWT) | Listar Clientes |
| crm | GET | `/api/crm/clientes/{cliente_id}` | Equipo (JWT) | Ficha Cliente |
| crm | POST | `/api/crm/clientes/{cliente_id}/actividades` | Equipo (JWT) | Registrar Actividad |
| crm | POST | `/api/crm/actividades/{act_id}/completar` | Equipo (JWT) | Completar Tarea |
| crm | POST | `/api/crm/clientes/{cliente_id}/baja` | Equipo (JWT) | Baja Manual |
| crm | GET | `/api/crm/pipeline` | Equipo (JWT) | Pipeline |
| crm | GET | `/api/crm/tareas` | Equipo (JWT) | Tareas |
| cliente | POST | `/api/clientes/registro` | CAPTCHA de un solo uso + límite | Registro |
| cliente | POST | `/api/clientes/login` | CAPTCHA de un solo uso + límite | Login Cliente |
| cliente | GET | `/api/clientes/yo` | Cliente / CAPTCHA | Mi Perfil |
| cliente | GET | `/api/clientes/mis-cotizaciones` | Cliente / CAPTCHA | Mis Cotizaciones |
| cliente | PUT | `/api/clientes/seguimiento` | Cliente / CAPTCHA | Cambiar Seguimiento |
| cliente | POST | `/api/clientes/carrito/cotizar` | Cliente / CAPTCHA | Cotizar Carrito |
| asistente | POST | `/api/asistente/chat` | Pase "Soy humano" + límite por IP | Chat |
| público | GET | `/api/antibot/config` | Libre (entrega el pase) | El navegador pide esto al abrir la verificación: modo, clave pública de Turnstile (si hay) y un desafío firmado. |
| público | POST | `/api/antibot/verificar` | Libre (entrega el pase) | Verificar |
| reportes | GET | `/api/reportes/tablas` | Token de reporte | Tablas disponibles para Power BI (cada una en /api/reportes/tablas/{nombre}). |
| reportes | GET | `/api/reportes/tablas/{nombre}` | Token de reporte | Una tabla en JSON (una fila por registro), sin datos personales. Datos del expediente + los del MVP. |
