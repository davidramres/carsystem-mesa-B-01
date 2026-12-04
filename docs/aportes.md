# Aportes del equipo

Cada fila se contrasta con algo visible en el MVP y, cuando existen, con los commits (`git log --author="Nombre"`).

> **Acuerdo con el jurado (3 de diciembre de 2026).** El jurado vio al equipo trabajar de forma presencial y aprobó
> que el proyecto se terminara en el computador de David, sin exigir que cada integrante suba commits propios. Los
> commits individuales que ya existen (Sebastián, Adriana, Laura y Girletza) se conservan con su autoría; los aportes
> sin commit propio se registran aquí y quedan a nombre de David con la persona como coautora cuando aplica.

**Cómo trabajamos**: el equipo trabajó en sesión compartida desde el computador de David. La base técnica (API,
base de datos, frontend, CRM, pruebas, Docker, Make y el primer tablero) se generó con Claude Code guiado por David
(declarado en `docs/nota_ia.md`). Cada integrante revisó, decidió y mejoró su frente, y lo sube con **su propio
nombre** cuando pudo hacerlo (`git commit --author=...`). Si dos personas trabajaron juntas en un cambio, el commit
lleva `Co-authored-by`.

| Integrante | Frente | Responsabilidad | Commits | Dónde se ve en el MVP |
|---|---|---|---|---|
| Raul David Ramírez Restrepo | API y base de datos | FastAPI y SQLite; catálogo, cotización, cálculo de precio y cierre de venta con descuento de inventario; integración del equipo | `d8282a0`, `97ae846`, `b40f495`, `31f6750`, `5cb10e4`, `d47ba66`; control de bots `0f48849`; seguridad y manual `fff4672`; integración del 3 de dic. (ver abajo) | `/docs`, portal, panel, `tests/` |
| Sebastián Blanco López | Interfaz web | Catálogo, formulario y bandeja del asesor conectados a la API (precio o estado pendiente); estilo del equipo, encabezado fijo con carrito, íconos SVG y accesibilidad (PR #1) | `05247d3`, `56ba75a` | `src/static/` |
| Luz Adriana Criado | Gemini y Make | Urgencia y borrador de Gemini revisados por el asesor; correo de cotización, avisos y recordatorios en Make; medición de la IA; casos e instrucciones v2 y v3 (10/10 PQR, 4/4 ataques) | `6187785`, `44d014e` | Bandeja, `docs/evaluacion_ia.md`, escenario de Make |
| Jenifer Carvajal de los Ríos | Datos y Power BI | CSV de inventario y cotizaciones; limpieza de datos del expediente; tablero de nueve indicadores que se actualiza tras una cotización | Trabajo presencial en el equipo de David (acuerdo con el jurado) | `docs/carsystem.pbix` |
| Girletza Romero Córdoba | E-commerce y marketing | Segmentos, oferta, vigencia, margen mínimo y campañas; reglas de precio y cinco casos de prueba; **propuesta de tres campañas digitales (B2B, B2C, Conversión Exprés) y piezas gráficas con el logo** | `cb11600` (piezas y propuesta originales); coautora de la integración de campañas | `/campanas.html`, logo de las páginas, `docs/marketing/`, *Panel → Reglas*, `data/casos_precio.csv` |
| Laura Vélez | Ciberseguridad, arranque y pruebas | CAPTCHA en ingreso y registro; tiempo hasta la primera respuesta enviada y estado de Make visible; reportes por tabla sin datos personales; puerto Docker solo local; script de datos de demo; referencia de la API; arranque en Docker (macOS) y documento de soporte para el jurado | `2976f1b`, `3a4a145`, `103e256`, `4b04217`, `0d0d32c`, `ed309da`, `6464d6e`, `b05d116` (Hito 3) | `/login`, *Crear cuenta*, *Respondidas*, *Mis cotizaciones*, `/api/reportes/tablas`, `docs/api.md`, `docs/evidencias/` |



## Integración del 3 de diciembre (proyecto de Laura + proyecto de David + campañas de Girletza)

Respaldo previo: etiqueta `backup/pre-integracion-laura-2026-12-03` en GitHub y copia local con la base del
contenedor. Rama `integracion/laura-hito3`, fusionada a `main` por pull request.

| Orden | Commit | Autor | Qué |
|---|---|---|---|
| 1–8 | `2976f1b` … `b05d116` | Laura Vélez | Sus 8 parches del Hito 3 aplicados con `git am` (autoría suya); los choques con el "Soy humano" se resolvieron conservando los dos lados |
| 9 | `1f56fff` | David (coautora Laura) | Una sola verificación por formulario y una sola clave de Turnstile |
| 10 | `cb11600` | Girletza Romero Córdoba | Piezas y propuesta originales, sin cambios |
| 11 | `a1b7a47` | David (coautora Girletza) | `/campanas.html`, logo, campañas `TALL-01`, `PART-01`, `EXPR-01` |
| 12 | ver `git log` | David | Trazabilidad: este documento, cumplimiento, seguridad, manual y lista de endpoints |

Comprobar: `git log --author="Laura"`, `git log --author="Girletza"` y `git log --grep="Co-authored-by: Girletza"`.
