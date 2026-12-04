# Material original de marketing (Girletza Romero Córdoba)

Piezas diseñadas en Canva por Girletza y entregadas el 3 de diciembre de 2026 (la página de campañas, v2, el 4 de diciembre), guardadas **tal como llegaron** para que se pueda
contrastar con lo que quedó integrado en el MVP (`/campanas.html` y el logo de las páginas).

| Archivo | Qué es | Dónde se usa en el MVP |
|---|---|---|
| `plataforma_campanas_marketing.html` | Propuesta de tres campañas digitales (v2, 4 de diciembre: lanzamiento con Garaje Digital VIP, B2C particulares y Conversión Exprés con respuesta en menos de 1 minuto) con cifras del expediente | Contenido de `/campanas.html` |
| `campana_lanzamiento_garaje_vip.jpg` | Pieza de lanzamiento de la plataforma (historia, 9:16), original | — (reemplazada por `_v2`) |
| `campana_lanzamiento_garaje_vip_v2.jpg` | La misma pieza con la ortografía corregida (4 dic.) | Campaña `LAN-01` |
| `campana_b2c_repuesto_correcto.jpg` | "¿Miedo a comprar un repuesto equivocado?" (feed, 4:5), original | — (reemplazada por `_v2`) |
| `campana_b2c_repuesto_correcto_v2.jpg` | La misma pieza con la ortografía corregida (4 dic.) | Campaña B2C `PART-01` |
| `campana_conversion_expres.jpg` | "¿Otro carro barado esperando cotización?" (16:9), original | — (reemplazada por `_v2`) |
| `campana_conversion_expres_v2.jpg` | "¿Otro carro varado esperando cotización?", ortografía corregida (4 dic.) | Campaña Conversión Exprés `EXPR-01` |
| `banner_dashboard_kpis.jpg` | Encabezado para el tablero de Power BI | `docs/powerbi.md` |
| `logo_carsystem.png` | Logo de Carsystem en alta calidad (entregado el 3 de diciembre de 2026) | Encabezado de todas las páginas y favicon |

El logo de las páginas (`src/static/img/logo_carsystem.png`) es este archivo con el fondo gris pasado a blanco y
recortado al contenido; el favicon (`src/static/img/favicon.png`) es solo el ícono, sin el nombre. Antes se usaba un
recorte de baja calidad tomado de las piezas.

Esta página original es una **maqueta independiente** (calculadoras simuladas, datos guardados en el navegador,
librerías externas). No se sirve desde la API; su contenido se adaptó a `/campanas.html` con los datos y flujos
reales del MVP (ver `docs/marketing/campanas.md`).

## Fe de erratas de las piezas (4 de diciembre de 2026)

En la revisión final el equipo encontró errores de ortografía en las piezas. Girletza las corrigió en Canva el mismo
día (`*_v2.jpg`); los originales se conservan sin cambios. `/campanas.html` y el plan de marketing usan las `_v2`.

| Pieza | Decía | Dice ahora |
|---|---|---|
| `LAN-01` lanzamiento | REFIGERACIÓN · ENVIO · ITAGÜI | REFRIGERACIÓN · ENVÍO · ITAGÜÍ |
| `PART-01` particulares | ¡ASESORIA A UN CLIC! | ¡ASESORÍA A UN CLIC! |
| `EXPR-01` Conversión Exprés | ¿Otro carro BARADO…? · ENVIANOS · ITAGÚI | VARADO · ENVÍANOS · ITAGÜÍ |

Pendientes menores, anotados para la próxima versión de las piezas:

- `PART-01`: "ingresa tu placa…" empieza en minúscula (debe ser "Ingresa").
- `EXPR-01`: doble espacio en "nuestra línea  y"; "Ruta EXPRESS" (en español, "exprés", como el nombre de la campaña).
- `banner_dashboard_kpis.jpg` repite "DASHBOARD DE KPIS"; el tablero de Power BI ya usa una copia corregida.
