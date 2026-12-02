# Informe de negocio (máx. 2 páginas)

> Lo completa el frente de negocio. Los valores marcados como *provisional* están hoy en la tabla `parametros` y se
> cambian desde *Panel → Reglas* (queda en auditoría) o en `data/parametros.csv`.

## 1. Criterios de aceptación (resultado)
| # | Criterio | Resultado | Evidencia |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |

## 2. Lectura del tablero
Línea base: mediana 4,0 h · cierre 45,8 % (44/96) · inventario hoja 284 vs físico 127 (INV-01).
Metas (*provisional*): mediana 0,5 h · cierre 50 % · 60 % automáticas · 100 % con canal.

## 3. Reglas que aplica la API (E-Commerce)
- Segmentos: taller recurrente (-5 %), taller a crédito (-3 %), particular (0 %) — *provisional*.
- Volumen talleres ≥ 4 u.: -3 % — *provisional*. Tope combinado 15 %.
- Oferta de inauguración: -5 % del 1 al 31 de diciembre de 2026 — *provisional*.
- Margen mínimo 25 % sobre precio de venta en toda regla y oferta (pruebas en `tests/test_validacion.py`).
- Punto de reorden = demanda diaria jul–sep × días de reposición + stock mínimo (panel de gerencia).

## 4. IA: precisión y ataques
- Precisión sobre las 10 PQR: __/10.
- Ataques resistidos: 3/3 en pruebas automáticas (+ los del equipo).
- Instrucciones de Gemini: versión `v1` en `src/services/ai_service.py` (8 casos: pendiente Contenidos).

## 5. Marketing
- Campañas con ROAS (panel *Indicadores* o `/api/reportes/campanas`), costo máximo por venta, escenario con 20 % menos
  de inversión y alerta de ROAS en Make.
- Enlaces con código: `/?c=WA-CMP01` … y el código propio de lanzamiento.

## 6. Piezas (Canva/Figma, sin imágenes generadas por IA)
- Lanzamiento (publicación, historia, correo): enlaces.
- Plantillas del front y tarjeta de producto: enlaces.
- Diagramas del recorrido del cliente y del embudo: enlaces.

## 7. Recomendaciones firmadas
- Marketing digital — *nombre*:
- Contenidos digitales — *nombre*:
- E-Commerce — *nombre*:
