# Escenario de Make (correos y avisos)

La API envía **un solo webhook** con un campo `tipo`. En Make: *Webhooks → Custom webhook* (disparo inmediato) →
*Router* con una ruta por `tipo` → módulo de correo (Gmail / Email). Copie la URL del webhook en `.env` como
`MAKE_WEBHOOK_URL` (solo HTTPS) y reinicie la API. Sin URL, los envíos quedan registrados como `simulado` en la tabla
`mensajes` y el flujo sigue funcionando.

| `tipo` | Cuándo lo envía la API | Acción sugerida en Make |
|---|---|---|
| `cotizacion_automatica` | Cotización con existencias (Rama A), en el mismo segundo | Correo al cliente con precio, total y vigencia |
| `aviso_asesor` | Cotización sin existencias (Rama B) | Correo / mensaje al vendedor con urgencia |
| `respuesta_asesor` | El vendedor confirma el borrador | Correo al cliente con el texto confirmado, precio y vigencia |
| `recordatorio` | Automático al cumplirse `plazo_recordatorio_minutos` (2 min para el jurado) o manual; máx. 2 | Correo al cliente con el texto A/B y el enlace de baja |
| `alerta_roas` | Gerencia pulsa *Enviar alerta de ROAS* | Correo a gerencia/marketing con las campañas bajo el umbral |

## Ejemplos de payload

```json
{"tipo": "cotizacion_automatica", "enviado_en": "2026-12-12T09:15:02-05:00", "codigo": "W00012",
 "cliente_nombre": "Taller Ejemplo", "cliente_correo": "cliente@ejemplo.com", "producto": "Filtro de aire",
 "sku": "FI-601", "cantidad": 4, "precio_unitario": 51600, "total": 206400, "vigencia_hasta": "14/12/2026 09:15 AM",
 "reglas": ["Segmento taller_recurrente: -5%", "Volumen (4 u.): -3%", "Oferta de inauguración: -5%"],
 "enlace_baja": "https://…/api/seguimiento/baja?t=…"}
```

```json
{"tipo": "recordatorio", "codigo": "W00012", "cliente_nombre": "Taller Ejemplo", "cliente_correo": "cliente@ejemplo.com",
 "producto": "Filtro de aire", "total": 206400, "vigencia_hasta": "14/12/2026 09:15 AM",
 "mensaje": "Hola, tu cotización W00012 de Filtro de aire sigue vigente…", "version_ab": "A",
 "numero": 1, "maximo": 2, "automatico": true, "enlace_baja": "https://…/api/seguimiento/baja?t=…"}
```

## Reglas

- **Plazo del seguimiento**: parámetro `plazo_recordatorio_minutos` (*Panel → Reglas*). Para la prueba del jurado: `2`.
  En operación real: `1440` (24 h). La API revisa cada 20 s.
- Solo se envía seguimiento si el cliente lo autorizó, como máximo 2 por cotización, y cada mensaje lleva enlace de baja.
- **Enlace de baja**: para que funcione fuera del portátil defina `PUBLIC_BASE_URL` (URL pública con HTTPS).
- El webhook recibe datos personales mínimos (nombre y correo) solo para poder enviar el correo; Gemini nunca los recibe.
