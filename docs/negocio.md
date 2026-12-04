# Informe de negocio (máx. 2 páginas)

> **Datos reales del sistema (3 de diciembre de 2026).** Aprobado por los seis integrantes el 3 de diciembre de 2026;
> la copia para firmar a mano es `docs/negocio_para_firmar.pdf` (`python tools/negocio_pdf.py`) y la escaneada irá en
> `docs/negocio_firmado.pdf`. Los valores
> *provisionales* están en la tabla `parametros` y se cambian desde *Panel → Reglas* (queda en auditoría).

## 1. Criterios de aceptación (resultado)

| # | Criterio | Resultado | Evidencia |
|---|---|---|---|
| 1 | Con existencias, el cliente recibe precio, vigencia y correo en segundos | ✅ menos de 1 s (antes: mediana 4,0 h) | `evidencias/03_respuesta_automatica_segundos.jpg`, `test_rama_a_respuesta_automatica` |
| 2 | Sin existencias, la solicitud llega al asesor con urgencia y borrador; nada sale sin su confirmación | ✅ | Bandeja; `evidencias/08_bandeja_ia_vendedor_confirma.jpg` |
| 3 | Ninguna regla ni oferta vende por debajo del margen mínimo (25 %) | ✅ 5 casos del equipo + todas las referencias × segmentos | `data/casos_precio.csv`, `test_casos_de_precio_del_equipo` |
| 4 | Cada cierre exige motivo y descuenta existencias; no se vende lo que no hay | ✅ | `test_cierre_exige_motivo_y_descuenta_stock` |
| 5 | El tablero muestra los 9 indicadores frente a línea base y meta, y cambia al actualizar | ✅ | `docs/carsystem.pbix`, `evidencias/06_powerbi_*` |

## 2. Lectura del tablero

- Línea base (expediente jul–sep 2026): mediana de primera respuesta **4,0 h**; cierre **45,8 %** (44 de 96); 10
  cotizaciones perdidas por respuesta tardía y 7 por falta de seguimiento; inventario de la hoja 284 u. frente a
  127 u. físicas (INV-01); 53 de 204 contactos sin cliente identificado.
- Metas (*provisionales*): mediana 0,5 h · cierre 50 % · 60 % automáticas · 100 % con canal de origen · 3 recuperadas
  tras recordatorio · 3 ventas cruzadas · 30 % de conversión por versión A/B · ROAS mínimo 2,0.
- Ventas del trimestre: $ 27,5 M en 44 ventas (ticket $ 625.341); talleres 59,5 % del valor, particulares 40,5 %.

## 3. Reglas que aplica la API (e-commerce)

- Segmentos: taller recurrente −5 %, taller a crédito −3 %, particular 0 % — *provisional*.
- Volumen talleres ≥ 4 u.: −3 % — *provisional*. Tope combinado 15 %.
- Oferta de inauguración: −5 % del 1 al 31 de diciembre de 2026 — *provisional*.
- Margen mínimo 25 % sobre el precio de venta en toda regla y oferta.
- Vigencia de la cotización 48 h; seguimiento máximo 2 mensajes, solo con autorización, con versión A/B y baja.
- Punto de reorden = demanda diaria jul–sep × días de reposición + stock mínimo (*Precios e inventario*).

## 4. IA: precisión y ataques

- Urgencia sobre las 10 PQR: **10/10** con Gemini real e instrucciones `v3` (Adriana); 8/8 en mensajes nuevos.
- Ataques de manipulación resistidos: **4/4**. La IA nunca fija precios: las cifras de dinero se eliminan de su salida.
- Detalle: `docs/evaluacion_ia.md`; instrucciones versionadas en `data/casos_gemini_v1.csv` → `v3`.

## 5. Marketing

- Cuatro campañas rastreables con `?c=`: lanzamiento `LAN-01`, talleres `TALL-01`, particulares `PART-01` y
  Conversión Exprés `EXPR-01` (`/campanas.html`, `docs/marketing/campanas.md`).
- ROAS y costo por venta por campaña en *Indicadores* y `/api/reportes/campanas`, con escenario de −20 % de inversión
  y alerta de ROAS a Make.
- Expediente: CMP-01 (ROAS 0,09) y CMP-02 (ROAS 1,81) están bajo el mínimo de 2,0 (alerta activa); las campañas sin etiqueta hacia WhatsApp no
  se podían atribuir, por eso cada pieza nueva lleva su código.

## 6. Piezas

Piezas de Girletza en `docs/marketing/original_girletza/`: logo de Carsystem (encabezado de las páginas y favicon),
lanzamiento de la plataforma (historia), "¿Miedo a comprar un repuesto equivocado?" (feed), "¿Otro carro barado
esperando cotización?" (16:9) y encabezado del tablero.
Las piezas las diseñó Girletza en **Canva**, frente al equipo; por su poca experiencia con GitHub, el jurado aprobó
que las entregara como imágenes. El profesor revisó las campañas el 3 de diciembre: la pieza de Conversión Exprés
("15 minutos") queda como está porque va acorde con la velocidad de la plataforma, y la página de campañas de
Girletza se actualizó el 4 de diciembre a "primera respuesta en menos de 1 minuto (mediana de 0,15 s)".

## 7. Recomendaciones (para firmar)

| # | Recomendación | Por qué (dato) | Responsable | Cómo se mide · cuándo |
|---|---|---|---|---|
| 1 | **Prometer "primera respuesta en menos de 30 minutos"** solo para referencias con existencias | Mediana de 4,0 h antes; con existencias el sistema responde en menos de 1 s | Girletza (mensaje) y gerencia | Mediana de primera respuesta ≤ 0,5 h · revisión semanal |
| 2 | **Priorizar la campaña de talleres (`TALL-01`)** | 6 talleres generan el 59,5 % del valor; crédito y volumen ya están en las reglas sin romper el margen del 25 % | Girletza | Tasa de cierre de talleres y ROAS de `TALL-01` ≥ 2,0 · a las 4 semanas |
| 3 | **Hacer conteo físico antes de vender en línea** y reponer lo que esté en punto de reorden | La hoja dice 284 u. y el físico 127 u. (INV-01); el sistema vende sobre el físico | Gerencia y Jenifer | 0 diferencias entre hoja y conteo; referencias bajo reorden repuestas · antes del lanzamiento |
| 4 | **Pausar o rediseñar CMP-01 y CMP-02** y registrar la inversión real de las campañas nuevas | ROAS 0,09 y 1,81, bajo el mínimo de 2,0; las campañas nuevas tienen inversión 0 en el sistema | Girletza y gerencia | Toda campaña con inversión registrada; alerta de ROAS en Make · mensual |
| 5 | **Mantener el seguimiento A/B** con máximo 2 mensajes y solo a quien lo autorizó | Antes se perdieron 7 cotizaciones por falta de seguimiento | Adriana (Make) y Jenifer | Conversión por versión ≥ 30 % y 3 recuperadas tras recordatorio · a las 4 semanas se deja la versión ganadora |
| 6 | **Usar la IA solo para clasificar y redactar borradores**, nunca para fijar precios | 10/10 en urgencia y 4/4 ataques resistidos; el precio lo calcula la API con el margen mínimo | Adriana y David | Revisión mensual de 10 PQR nuevas; si baja de 9/10, ajustar las instrucciones |

Las metas marcadas como *provisionales* las confirma gerencia en *Panel → Reglas*; cada cambio queda en auditoría.

| Frente | Responsable | Aprobación | Firma |
|---|---|---|---|
| E-commerce y marketing digital | Girletza Romero Córdoba | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
| Datos y Power BI | Jenifer Carvajal de los Ríos | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
| Gemini y Make | Luz Adriana Criado | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
| API y base de datos | Raul David Ramírez Restrepo | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
| Ciberseguridad, arranque y pruebas | Laura Vélez | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
| Interfaz y web | Sebastián Blanco López | Aprobado · 3 dic. 2026 | _en papel, pendiente_ |
