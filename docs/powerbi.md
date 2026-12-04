# Tablero Power BI (docs/carsystem.pbix)

## Versión de Jennifer integrada (2026-12-04)

Jennifer entregó una versión nueva del tablero (`DASHBOARD_CARSYSTEM.pbix`). Se integró con estas correcciones:

| Hallazgo en la versión recibida | Corrección |
|---|---|
| La página principal era un objeto visual de **Python** (pandas + matplotlib). Sin Python configurado en Power BI Desktop (el caso de este equipo y del jurado) solo muestra un error, y en el servicio de Power BI tampoco se dibuja. | El mismo script de Jennifer se dibujó como imagen (`docs/powerbi_linea_base_q3.py` → `linea_base_q3.png`) y la página la muestra como imagen fija. Se quitó un segundo objeto de Python vacío encima del primero. |
| Esa página tenía cifras fijas en el código, presentadas como "KPIS-ACTUALES". | Se llama **Línea base Q3 (expediente)**: son las cifras de jul–sep 2026, verificadas contra `data/*.csv` (ventas $ 27,5 M, cierre 45,8 %, mediana 2,5 h de primera respuesta y 4,0 h de cotización, $ 10,1 M perdidos por demora y falta de seguimiento, 33,8 % de contactos fuera de L–S 8–17). Tres textos corregidos: meta de cierre **50 %** (decía "≥ 45,8 %"), meta de mediana **0,5 h** (decía "< 4 h") y faltante de inventario **−157 u. (−$ 8,4 M al costo)** (decía −168 u. y −$ 9,2 M; el expediente da 284 u. en la hoja frente a 127 físicas). |
| `kpis` leía de un enlace temporal de trycloudflare que ya no existe, con un token escrito en el archivo; `campanas` y `metas` iban a `localhost` sin token (la API responde 401). | Las 10 consultas usan los parámetros **`BaseUrl`** (`http://localhost:8000`) y **`Token`** (en el repositorio, `PEGAR_AQUI_EL_REPORTES_TOKEN`), con el encabezado `X-Reporte-Token`. |
| 8 tablas venían de una hoja de Google privada (pide iniciar sesión en Google para actualizar) e incluían nombre, contacto y teléfono de clientes. | `productos`, `clientes`, `cotizaciones`, `ventas`, `interacciones`, `pqr` y `publicaciones` leen de `/api/reportes/tablas/...`, que no entrega datos personales. Se quitaron `inventario` (sus existencias están en `productos`: `stock`, `stock_registrado_hoja`, `stock_minimo`) y `campanas (2)`, que duplicaba `campanas`. |
| El encabezado de la página en vivo repetía "DASHBOARD DE KPISDASHBOARD DE KPIS". | Se usa el encabezado corregido (`docs/marketing/original_girletza/banner_dashboard_kpis.jpg` sin la repetición). |
| La página en vivo se llamaba "CONECCION_DATA". | **Indicadores en vivo (API)**. |

Se conservan el tema *Carsystem Ejecutivo Bootcamp* de Jennifer, la disposición de la página en vivo y la medida
*Mediana MVP* en segundos. Verificado el 2026-12-04 con *Actualizar* contra la API local: las 10 tablas cargan
(`clientes` 16 filas, `interacciones` 204) y la página en vivo muestra Mediana MVP 7,843 s, cierre 45,8 % y 9 campañas.
El original de Jennifer y la versión anterior del equipo quedaron respaldados fuera del repositorio.

## Reportes protegidos con token

`REPORTES_TOKEN` está encendido: sin el encabezado `X-Reporte-Token` la API responde 401. Todas las consultas del
`.pbix` lo envían desde el parámetro **`Token`** y toman la dirección de **`BaseUrl`**
(`Web.Contents(BaseUrl, [RelativePath = "api/reportes/kpis", Headers = [#"X-Reporte-Token" = Token]])`).

- En el repositorio, `docs/carsystem.pbix` trae `Token = "PEGAR_AQUI_EL_REPORTES_TOKEN"`: el token nunca va a
  GitHub. Para usarlo: *Inicio → Transformar datos → Editar parámetros* → pegar el valor de `REPORTES_TOKEN` del `.env`
  en `Token` → *Actualizar*. Si pregunta cómo conectarse, elija **Anónimo**.
- La copia de trabajo con el token puesto está fuera del repositorio (carpeta de entrega del equipo).
- La pestaña *Indicadores* del panel usa la sesión del equipo, así que no necesita el token.

## Estado (2026-12-02)

`docs/carsystem.pbix` está armado y conectado a la API local (`http://localhost:8000`, que debe estar corriendo):

- **Modelo**: creado con la vista **TMDL** de Power BI Desktop pegando `docs/powerbi_modelo.tmdl` (3 tablas importadas
  desde la API con `Web.Contents` + 15 medidas). Para recrearlo: vista TMDL → pegar el script → *Aplicar* → *Actualizar*.
  Si el archivo ya tiene tablas, cambie solo medidas con `createOrReplace` + `ref table kpis` (reemplazar la tabla
  completa choca con la tabla de fechas automática).
- **Tema**: `docs/powerbi_tema.json` (Diseño → Importar tema).
- **Página "Línea base Q3 (expediente)"** (Jennifer, 4 dic.): imagen fija con embudo, ROAS, ventas por mes, motivos
  de pérdida y fugas. Para regenerarla: `python docs/powerbi_linea_base_q3.py linea_base_q3.png` (necesita
  matplotlib y pandas) y reemplazar la imagen en Power BI.
- **Página "Indicadores en vivo (API)"**: encabezado de Girletza; tarjeta con línea base, MVP y metas (mediana, tasa
  de cierre, % automáticas, % con canal, recuperadas, ventas cruzadas); barras de motivos; tasa de cierre por segmento;
  tabla de campañas con ROAS, alerta y escenario −20 %.
- **Tablas del expediente** (Jennifer): `productos`, `clientes`, `cotizaciones`, `ventas`, `interacciones`, `pqr` y
  `publicaciones` desde `/api/reportes/tablas/...`, relacionadas con `kpis` por `cotizacion_id`, `cliente_id` y `sku`.
  `docs/powerbi_modelo.tmdl` solo recrea `kpis`, `campanas` y `metas`.

### Hito "el tiempo cambia al actualizar" (verificado)

El histórico tiene muchas respuestas de exactamente 4,0 h, así que la **mediana total** casi no se mueve con pocas
cotizaciones nuevas. Por eso el tablero muestra la línea base (4,00 h) junto a la **Mediana MVP en segundos**:
antes de actualizar 0,001 s (2 cotizaciones automáticas); después de dos solicitudes sin existencias confirmadas por el
vendedor y *Inicio → Actualizar*: **7,843 s** (`evidencias/06_powerbi_antes_de_actualizar.jpg` y
`evidencias/06_powerbi_despues_de_actualizar.jpg`).

## Guía manual (alternativa)

El `.pbix` se arma en Power BI Desktop (Windows) con esta guía, en unos 20 minutos. La API debe estar corriendo
(`iniciar.bat`). Si se definió `REPORTES_TOKEN`, use la variante con encabezado.

## 0. Tema visual

*Vista → Temas → Buscar temas* → `docs/powerbi_tema.json` ("Carsystem Centro de Inteligencia Q3 2026": azul
institucional, verde = cumple meta, ámbar = cerca, rojo = no cumple). Tema generado por el equipo con Gemini
(declarado en `docs/nota_ia.md`).

Encabezado de página (Girletza): *Insertar → Imagen* → `docs/marketing/original_girletza/banner_dashboard_kpis.jpg`,
ancho completo arriba de cada página. Nota para Jennifer: la pieza repite "DASHBOARD DE KPIS"; pedir a Girletza la
versión corregida antes de la entrega final.

## 1. Consultas (Inicio → Obtener datos → Consulta en blanco → Editor avanzado)

**kpis** (una fila por cotización: histórico + MVP, sin datos personales)

```m
let
    Url = "http://localhost:8000/api/reportes/kpis",
    Fuente = Json.Document(Web.Contents(Url)),
    // Con token: Json.Document(Web.Contents(Url, [Headers = [#"X-Reporte-Token" = "valor_del_env"]]))
    Tabla = Table.FromRecords(Fuente),
    Tipos = Table.TransformColumnTypes(Tabla, {
        {"fecha", type date}, {"horas_respuesta", type number}, {"segundos_respuesta", type number},
        {"cantidad", Int64.Type}, {"valor_cop", Int64.Type}, {"recordatorios", Int64.Type},
        {"respondida", type logical}, {"es_automatica", type logical}, {"cerrada", type logical},
        {"con_canal", type logical}, {"recuperada", type logical}, {"venta_cruzada", type logical}})
in
    Tipos
```

**campanas** (ROAS, costo por venta, escenario −20 %, alerta)

```m
let
    Fuente = Json.Document(Web.Contents("http://localhost:8000/api/reportes/campanas")),
    Tabla = Table.FromRecords(Fuente)
in
    Tabla
```

**metas** (las edita gerencia en *Panel → Reglas*)

```m
let
    Fuente = Json.Document(Web.Contents("http://localhost:8000/api/reportes/resumen")),
    Metas = Record.ToTable(Fuente[metas]),
    Tabla = Table.TransformColumnTypes(Table.RenameColumns(Metas, {{"Name", "meta"}, {"Value", "valor"}}), {{"valor", type number}})
in
    Tabla
```

**Tablas del expediente desde la API** (opcional, mismo token; sin datos personales). Con dos parámetros de texto
`BaseUrl` (sin `/` final) y `Token`, una consulta por tabla (`productos`, `clientes`, `cotizaciones_historicas`, `ventas`,
`interacciones`, `pqr`, `campanas`, `publicaciones`):

```m
let
    Fuente = Json.Document(Web.Contents(BaseUrl, [RelativePath = "api/reportes/tablas/productos", Headers = [#"X-Reporte-Token" = Token]])),
    Tabla = Table.FromRecords(Fuente)
in
    Tabla
```

Relaciones: `kpis[sku]` → `productos[sku]`; `kpis[campana_id]` → `campanas[campana_id]`; `ventas[sku]` → `productos[sku]`.
`/api/reportes/kpis` no cambió con estas tablas: las consultas ya hechas siguen funcionando.

## 2. Medidas DAX (tabla kpis → Nueva medida)

```dax
Mediana horas = CALCULATE ( MEDIAN ( kpis[horas_respuesta] ), kpis[respondida] = TRUE () )
Mediana línea base = CALCULATE ( [Mediana horas], kpis[origen] = "historico" )
Mediana MVP = CALCULATE ( [Mediana horas], kpis[origen] = "mvp" )
Meta mediana = LOOKUPVALUE ( metas[valor], metas[meta], "meta_mediana_horas" )

% automáticas = DIVIDE ( CALCULATE ( COUNTROWS ( kpis ), kpis[es_automatica] = TRUE (), kpis[respondida] = TRUE () ),
                         CALCULATE ( COUNTROWS ( kpis ), kpis[respondida] = TRUE () ) )
Tasa de cierre = DIVIDE ( CALCULATE ( COUNTROWS ( kpis ), kpis[estado] = "Ganada" ),
                          CALCULATE ( COUNTROWS ( kpis ), kpis[cerrada] = TRUE () ) )
% con canal = DIVIDE ( CALCULATE ( COUNTROWS ( kpis ), kpis[con_canal] = TRUE () ), COUNTROWS ( kpis ) )
Recuperadas = CALCULATE ( COUNTROWS ( kpis ), kpis[recuperada] = TRUE () )
Ventas cruzadas = CALCULATE ( COUNTROWS ( kpis ), kpis[venta_cruzada] = TRUE () )
Conversión con recordatorio = DIVIDE ( CALCULATE ( COUNTROWS ( kpis ), kpis[estado] = "Ganada", kpis[recordatorios] > 0 ),
                                       CALCULATE ( COUNTROWS ( kpis ), kpis[cerrada] = TRUE (), kpis[recordatorios] > 0 ) )
ROAS total = DIVIDE ( SUM ( campanas[valor_ventas_cop] ), SUM ( campanas[inversion_cop] ) )
```

## 3. Páginas

| Página | Visuales |
|---|---|
| 1. Línea base | Tarjetas: *Mediana línea base* (4,0 h), *Tasa de cierre* filtrada a `origen = historico` (45,8 %), *% con canal*. Barras: motivos de pérdida (`motivo`), cotizaciones por canal. Texto: INV-01 (284 hoja vs 127 físico). |
| 2. Operación | Visual **KPI** por indicador con la meta como *objetivo*: mediana (MVP vs meta), % automáticas, tasa de cierre, % con canal, recuperadas, ventas cruzadas. Línea: mediana por `fecha`. |
| 3. Segmentos y A/B | Matriz `segmento` × *Tasa de cierre* y `valor_cop`; columnas `version_ab` × *Conversión con recordatorio*. |
| 4. Campañas | Tabla de `campanas`: ROAS, costo por venta, `alerta_roas` (formato condicional rojo), escenario −20 %. |

## 4. Prueba del hito ("el tiempo cambia al actualizar")

1. Anote la *Mediana horas* total.
2. Cree una cotización con existencias en el portal (responde en < 1 s).
3. En Power BI: **Inicio → Actualizar**. La mediana baja (el histórico tiene 96 registros con mediana 4,0 h).

Guarde el archivo como `docs/carsystem.pbix` y súbalo con un commit propio de quien hizo el tablero.
