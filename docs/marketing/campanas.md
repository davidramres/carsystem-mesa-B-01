# Campañas digitales (frente de e-commerce y marketing)

Autora del contenido y las piezas (diseñadas en Canva): **Girletza Romero Córdoba**. Integración al MVP: David Ramírez (con Claude Code).
Original sin cambios: [`original_girletza/`](original_girletza/README.md). Página integrada: `/campanas.html`.
Las piezas `_v2` (4 de diciembre de 2026) son las de Girletza con la ortografía corregida (VARADO, REFRIGERACIÓN,
ENVÍO, ENVÍANOS, ASESORÍA, ITAGÜÍ); el detalle está en la fe de erratas de [`original_girletza/`](original_girletza/README.md).

## Las cuatro campañas y cómo se rastrean

| Código | Campaña | Público | Enlace para la pieza | Pieza |
|---|---|---|---|---|
| `LAN-01` | Lanzamiento de la plataforma ("Garaje digital VIP") | Todos | `/?c=WA-LAN01` | `campana_lanzamiento_garaje_vip_v2.jpg` |
| `TALL-01` | Tu taller no se detiene | Talleres (B2B) | `/?c=WA-TALL01` | — (texto de la página) |
| `PART-01` | El repuesto correcto a la primera | Particulares (B2C) | `/?c=IG-PART01` | `campana_b2c_repuesto_correcto_v2.jpg` |
| `EXPR-01` | Conversión Exprés: cotiza y recibe el mismo día | Quien necesita el repuesto ya | `/?c=WA-EXPR01` | `campana_conversion_expres_v2.jpg` |

El prefijo (`WA`, `IG`) dice el canal donde se publicó; la API lo guarda en `codigo_campana` y lo asocia a la
campaña (`campana_id`). Las campañas están en `data/campanas_equipo.csv` (se cargan solas al arrancar) con
inversión 0: **Girletza o gerencia deben registrar la inversión real** para que el ROAS sea válido.
Prueba: `tests/test_campanas.py`.

## Qué se adaptó de la propuesta original y por qué

| En la propuesta | En el MVP | Motivo |
|---|---|---|
| Meta de cierre 65 % | Meta oficial 50 % (`meta_tasa_cierre`); 65 % queda como aspiración de Conversión Exprés | Decisión del equipo (3 dic): un solo número oficial en tablero, panel y documento del jurado |
| Búsqueda por placa | Búsqueda por marca, línea y año; la placa se escribe en *Vehículo* y la valida el asesor | No hay base de placas en el expediente |
| Cotizador simulado con precios propios | Botones que llevan al catálogo real con el código de campaña | El precio solo lo calcula la API con las reglas y el margen mínimo |
| Bandeja guardada en el navegador y exportación CSV | Se quitó | Guardaba nombres y contactos fuera de la base, sin autorización Ley 1581 |
| Chart.js, Lucide y Google Fonts desde CDN | Barras hechas con HTML y estilos del portal | La política de seguridad (CSP) solo permite scripts propios, Tailwind y Cloudflare |
| Crédito, pedidos recurrentes y rutas en moto | Se mantienen como oferta comercial; la página dice qué parte hace el portal (segmento crédito, carrito, volumen) y qué confirma el asesor | Coherencia: no prometer en la web algo que el sistema no hace |

Cifras verificadas contra el expediente (`data/`): ventas $ 27.515.000 en 44 ventas (ticket $ 625.341), talleres
6 clientes y 59,5 % del valor, 53 de 204 interacciones sin cliente, 52 de 96 cotizaciones perdidas.

## Pendiente para Girletza

- ~~Unificar la promesa de tiempo~~ (resuelto el 4 de diciembre): el profesor aprobó dejar la pieza de Conversión
  Exprés con "15 minutos", y la página de campañas de Girletza (v2) promete **primera respuesta en menos de 1 minuto
  (mediana de 0,15 s)**; `/campanas.html` dice "menos de 1 minuto" (con existencias responde en menos de 1 s).
- Teléfono y sitio de las piezas (`310 1234 567`, `300-1234 567`, `www.carsystem.com`) son de ejemplo: confirmarlos.
- Detalles menores que quedan en las piezas: "ingresa" en minúscula (PART-01); doble espacio en "línea  y" y
  "EXPRESS" en vez de "exprés" (EXPR-01).
- Registrar la inversión de cada campaña en `data/campanas_equipo.csv` o en el panel.
