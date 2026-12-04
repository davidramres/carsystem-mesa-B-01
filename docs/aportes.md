# Aportes del equipo

Cada fila debe poder contrastarse con commits (`git log --author="Nombre"`) o con algo visible en el MVP.

**Cómo trabajamos**: el equipo trabajó en sesión compartida desde el computador de David. La base técnica (API,
base de datos, frontend, CRM, pruebas, Docker, Make y el primer tablero) se generó con Claude Code guiado por David
(declarado en `docs/nota_ia.md`). Cada integrante revisó, decidió y mejoró su frente, y lo sube con **su propio
nombre** en commits separados (`git commit --author=...`). Si dos personas trabajaron juntas en un cambio, el commit
lleva `Co-authored-by`.

| Integrante | Frente | Responsabilidad | Commits | Dónde se ve en el MVP |
|---|---|---|---|---|
| Raul David Ramírez Restrepo | API y base de datos | FastAPI y SQLite; catálogo, cotización, cálculo de precio y cierre de venta con descuento de inventario; integración del equipo | `d8282a0`, `97ae846`, `b40f495`, `31f6750`, `5cb10e4`, `d47ba66` | `/docs`, portal, panel, `tests/` |
| Sebastián Blanco López | Interfaz web | Catálogo, formulario y bandeja del asesor conectados a la API (precio o estado pendiente); estilo del equipo, encabezado fijo con carrito, íconos SVG y accesibilidad (PR #1) | `05247d3` | `src/static/` |
| Luz Adriana Criado | Gemini y Make | Urgencia y borrador de Gemini revisados por el asesor; correo de cotización, avisos y recordatorios en Make; medición de la IA | _pendiente_ | Bandeja, `docs/evaluacion_ia.md`, escenario de Make |
| Jenifer Carvajal de los Ríos | Datos y Power BI | CSV de inventario y cotizaciones; tablero de nueve indicadores que se actualiza tras una cotización | _pendiente_ | `docs/carsystem.pbix` |
| Girletza Romero Córdoba | E-commerce y marketing | Segmentos, oferta, vigencia, margen mínimo y campañas; reglas de precio y cinco casos de prueba | _pendiente_ | *Panel → Reglas*, `data/casos_precio.csv`, `tests/test_requisitos.py` |
| Laura Vélez | Ciberseguridad, arranque y pruebas | CAPTCHA en ingreso y registro; tiempo hasta la primera respuesta enviada y estado de Make visible; reportes por tabla sin datos personales; puerto Docker solo local; script de datos de demo; referencia de la API; arranque en Docker (macOS) y evidencia para el jurado | _pendiente_ (rama `laura/integracion-hito3`) | `/login`, *Crear cuenta*, *Respondidas*, *Mis cotizaciones*, `/api/reportes/tablas`, `docs/api.md`, `docs/evidencias/` |

Al subir su commit, cada integrante reemplaza _pendiente_ por su hash corto (`git log --oneline -1`).
