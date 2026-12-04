# Material original de marketing (Girletza Romero Córdoba)

Piezas diseñadas en Canva por Girletza y entregadas el 3 de diciembre de 2026 (la página de campañas, v2, el 4 de diciembre), guardadas **tal como llegaron** para que se pueda
contrastar con lo que quedó integrado en el MVP (`/campanas.html` y el logo de las páginas).

| Archivo | Qué es | Dónde se usa en el MVP |
|---|---|---|
| `plataforma_campanas_marketing.html` | Propuesta de tres campañas digitales (v2, 4 de diciembre: lanzamiento con Garaje Digital VIP, B2C particulares y Conversión Exprés con respuesta en menos de 1 minuto) con cifras del expediente | Contenido de `/campanas.html` |
| `campana_lanzamiento_garaje_vip.jpg` | Pieza de lanzamiento de la plataforma (historia, 9:16) | Campaña `LAN-01` |
| `campana_b2c_repuesto_correcto.jpg` | "¿Miedo a comprar un repuesto equivocado?" (feed, 4:5) | Campaña B2C `PART-01` |
| `campana_conversion_expres.jpg` | "¿Otro carro barado esperando cotización?" (16:9) | Campaña Conversión Exprés `EXPR-01` |
| `banner_dashboard_kpis.jpg` | Encabezado para el tablero de Power BI | `docs/powerbi.md` |
| `logo_carsystem.png` | Logo de Carsystem en alta calidad (entregado el 3 de diciembre de 2026) | Encabezado de todas las páginas y favicon |

El logo de las páginas (`src/static/img/logo_carsystem.png`) es este archivo con el fondo gris pasado a blanco y
recortado al contenido; el favicon (`src/static/img/favicon.png`) es solo el ícono, sin el nombre. Antes se usaba un
recorte de baja calidad tomado de las piezas.

Esta página original es una **maqueta independiente** (calculadoras simuladas, datos guardados en el navegador,
librerías externas). No se sirve desde la API; su contenido se adaptó a `/campanas.html` con los datos y flujos
reales del MVP (ver `docs/marketing/campanas.md`).
