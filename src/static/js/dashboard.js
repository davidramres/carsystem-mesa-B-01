// Lógica de dashboard.html (fuera del HTML para que la CSP no necesite 'unsafe-inline' en scripts).
if (!token()) location.href = "/login.html";
const ROL = sessionStorage.getItem("cs_rol");
const ROL_VISIBLE = { gerencia: "Gerente", asesor: "Vendedor" };
document.getElementById("quien").textContent = `${sessionStorage.getItem("cs_email")} (${ROL_VISIBLE[ROL] || ROL})`;
document.getElementById("salir").onclick = () => { sessionStorage.removeItem("cs_token"); location.href = "/login.html"; };

const TABS = [
  ["tareas", "Mis tareas"], ["bandeja", "Bandeja"], ["pipeline", "Pipeline"], ["clientes", "Clientes (CRM)"],
  ["respondidas", "Respondidas (cierre)"], ["cerradas", "Cerradas"], ["indicadores", "Indicadores"],
];
if (ROL === "gerencia") TABS.push(["precios", "Precios e inventario"], ["parametros", "Reglas"], ["rfm", "Cartera RFM"],
                                   ["auditoria", "Auditoría"], ["respaldo", "Respaldo"]);
let tabActual = "tareas";
let motivos = { ganada: [], perdida: [] };
let maxRecordatorios = 2;

function pintarTabs() {
  const nav = document.getElementById("tabs");
  nav.replaceChildren(...TABS.map(([id, nombre]) => el("button", {
    type: "button", "aria-current": id === tabActual ? "page" : null,
    class: "px-3 py-2 rounded-t-lg whitespace-nowrap " + (id === tabActual ? "bg-slate-100 text-marca-900 font-semibold" : "text-marca-100 hover:text-white hover:bg-marca-800"),
    onclick: () => { tabActual = id; pintarTabs(); cargar(); } }, nombre)));
}

const vista = () => document.getElementById("vista");
const SEG = { particular: "Particular", taller_credito: "Taller crédito", taller_recurrente: "Taller recurrente", taller_contado: "Taller contado" };
const badgeUrg = u => el("span", { class: "text-xs font-semibold px-2 py-0.5 rounded-full " +
  (u === "Alta" ? "bg-red-100 text-red-800" : u === "Media" ? "bg-acento-100 text-acento-700" : "bg-slate-200 text-slate-700") }, u ? "Urgencia " + u : "—");

function tabla(columnas, filas) {
  return el("div", { class: "overflow-x-auto bg-white rounded-xl shadow-sm" },
    el("table", { class: "min-w-full text-sm" },
      el("thead", { class: "bg-slate-50 text-left text-slate-600" }, el("tr", {}, columnas.map(c => el("th", { scope: "col", class: "px-3 py-2 font-medium" }, c)))),
      el("tbody", {}, filas.length ? filas : [el("tr", {}, el("td", { class: "px-3 py-6 text-slate-500", colspan: columnas.length }, "Sin registros"))])));
}
const td = (...c) => el("td", { class: "px-3 py-2 border-t align-top" }, ...c);

// ---------------------------------------------------------------- Bandeja (Rama B)
async function vistaBandeja() {
  const d = await api("/api/asesor/cotizaciones?grupo=pendientes");
  const tarjetas = d.cotizaciones.map(c => {
    const txt = el("textarea", { class: "w-full border rounded-lg p-2 text-sm mt-1", rows: 4, maxlength: 2000 }, c.borrador_ia || "");
    const urg = el("select", { id: `urg-${c.id}`, class: "border rounded px-2 py-1 text-sm" }, ["Alta", "Media", "Baja"].map(u => el("option", { selected: u === c.urgencia_ia }, u)));
    return el("article", { class: "bg-white rounded-xl shadow-sm p-4 space-y-2" },
      el("div", { class: "flex flex-wrap items-center gap-2" },
        el("strong", {}, c.codigo), badgeUrg(c.urgencia_ia),
        el("span", { class: "text-xs text-slate-600" }, `Fuente: ${c.fuente_ia === "gemini" ? "Gemini" : "reglas de respaldo"} ${c.version_instrucciones_ia || ""} · recibida ${fechaHora(c.fecha_solicitud)}`)),
      el("p", { class: "text-sm" }, el("strong", {}, c.cliente_nombre), ` · ${c.cliente_correo} · ${SEG[c.segmento] || c.segmento} · ${c.canal}`),
      el("p", { class: "text-sm" }, `${c.producto} (${c.sku}) × ${c.cantidad} · existencias: ${c.stock}`),
      c.vehiculo ? el("p", { class: "text-sm text-slate-600" }, "Vehículo: " + c.vehiculo) : null,
      c.observaciones ? el("p", { class: "text-sm text-slate-600 bg-slate-50 rounded p-2" }, "Cliente: “" + c.observaciones + "”") : null,
      el("p", { class: "text-sm" }, "Precio que calcula la API con las reglas: ",
        el("strong", {}, `${COP.format(c.precio_sugerido.precio_unitario)} c/u · total ${COP.format(c.precio_sugerido.total)}`),
        el("span", { class: "text-xs text-slate-600" }, c.precio_sugerido.reglas.length ? " (" + c.precio_sugerido.reglas.join(" · ") + ")" : "")),
      el("label", { class: "text-sm block" }, "Borrador de la IA — revísalo y edítalo antes de enviar (el precio se añade automáticamente):", txt),
      el("div", { class: "flex flex-wrap items-center gap-2" }, el("label", { class: "text-sm", for: `urg-${c.id}` }, "Urgencia:"), urg,
        el("button", { type: "button", "aria-label": `Confirmar y enviar ${c.codigo} al cliente`, class: "ml-auto bg-emerald-700 text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-emerald-600",
          onclick: async ev => {
            ev.target.disabled = true;
            try {
              const r = await api(`/api/asesor/cotizaciones/${c.id}/aprobar`, { metodo: "POST", cuerpo: { respuesta_final: txt.value, urgencia: urg.value } });
              aviso(`${c.codigo} enviada al cliente (total ${COP.format(r.total)})`); cargar();
            } catch (e) { aviso(e.message, "error"); ev.target.disabled = false; }
          } }, "Confirmar y enviar")));
  });
  vista().replaceChildren(
    el("h1", { class: "text-xl font-bold mb-1" }, "Bandeja: solicitudes sin existencias"),
    el("p", { class: "text-sm text-slate-600 mb-4" }, "La IA solo propone urgencia y borrador. Nada sale al cliente sin tu confirmación. Se actualiza cada 30 s."),
    tarjetas.length ? el("div", { class: "grid lg:grid-cols-2 gap-4" }, tarjetas) : el("p", { class: "text-slate-600" }, "No hay solicitudes pendientes."));
}

// ---------------------------------------------------------------- Respondidas (cierre y recordatorio)
function formCierre(c) {
  const estado = el("select", { class: "border rounded px-2 py-1", "aria-label": `Resultado de ${c.codigo}` }, el("option", { value: "ganada" }, "Ganada"), el("option", { value: "perdida" }, "Perdida"));
  const motivo = el("select", { class: "border rounded px-2 py-1", "aria-label": `Motivo de cierre de ${c.codigo} (obligatorio)`, required: true });
  const detalle = el("input", { class: "border rounded px-2 py-1 w-40", placeholder: "Detalle (si es Otro)", "aria-label": `Detalle del cierre de ${c.codigo}`, maxlength: 300 });
  const skuAd = el("input", { class: "border rounded px-2 py-1 w-24", placeholder: "SKU extra", "aria-label": `SKU de venta cruzada en ${c.codigo}`, pattern: "[A-Z]{2}-[0-9]{3}" });
  const cantAd = el("input", { class: "border rounded px-2 py-1 w-16", type: "number", min: 1, max: 50, placeholder: "Cant.", "aria-label": `Cantidad del SKU extra en ${c.codigo}` });
  const llenar = () => motivo.replaceChildren(el("option", { value: "" }, "Motivo…"), ...motivos[estado.value].map(m => el("option", {}, m)));
  estado.onchange = () => { llenar(); skuAd.disabled = cantAd.disabled = estado.value === "perdida"; };
  llenar();
  return el("div", { class: "flex flex-wrap gap-2 items-center" }, estado, motivo, detalle, skuAd, cantAd,
    el("button", { type: "button", "aria-label": `Cerrar cotización ${c.codigo}`, class: "bg-marca-900 text-white rounded px-3 py-1 hover:bg-marca-700", onclick: async ev => {
      if (!motivo.value) { motivo.focus(); return aviso("El motivo de cierre es obligatorio", "error"); }
      const cuerpo = { estado: estado.value, motivo_cierre: motivo.value, detalle: detalle.value || null, adicionales: [] };
      if (estado.value === "ganada" && skuAd.value) cuerpo.adicionales.push({ sku: skuAd.value.toUpperCase(), cantidad: Number(cantAd.value || 1) });
      ev.target.disabled = true;
      try { await api(`/api/asesor/cotizaciones/${c.id}/cerrar`, { metodo: "POST", cuerpo }); aviso(`${c.codigo} cerrada como ${estado.value}`); cargar(); }
      catch (e) { aviso(e.message, "error"); ev.target.disabled = false; }
    } }, "Cerrar"));
}

// Primera respuesta ENVIADA al cliente: tiempo desde la solicitud y si Make la envió de verdad o fue simulada.
function envioCliente(c) {
  const seg = s => s < 1 ? `${Math.max(1, Math.round(s * 1000))} ms` : s < 90 ? `${s.toFixed(1)} s` : `${(s / 60).toFixed(1)} min`;
  const estilo = { enviado: "text-emerald-700", simulado: "text-amber-700", error: "text-red-700" }[c.estado_envio_cliente] || "text-slate-500";
  const texto = c.segundos_primer_envio != null
    ? `enviada en ${seg(c.segundos_primer_envio)} · Make ${c.estado_envio_cliente}`
    : (c.estado_envio_cliente === "error" ? "envío con error" : "envío pendiente");
  return el("span", { class: `text-xs ${estilo}` }, texto);
}

async function vistaRespondidas() {
  const d = await api("/api/asesor/cotizaciones?grupo=respondidas");
  motivos = { ganada: d.motivos_ganada, perdida: d.motivos_perdida };
  maxRecordatorios = d.max_recordatorios;
  const filas = d.cotizaciones.map(c => el("tr", {},
    td(el("strong", {}, c.codigo), el("br"), el("span", { class: "text-xs text-slate-600" }, c.es_automatica ? "automática" : "asesor"),
      el("br"), envioCliente(c)),
    td(c.cliente_nombre, el("br"), el("span", { class: "text-xs text-slate-600" }, `${SEG[c.segmento] || c.segmento} · ${c.canal}`)),
    td(`${c.producto} × ${c.cantidad}`),
    td(COP.format(c.total)),
    td(fechaHora(c.vigencia_hasta)),
    td(c.autoriza_seguimiento
      ? el("button", { type: "button", "aria-label": `Enviar recordatorio de ${c.codigo}`, class: "border rounded px-2 py-1 text-xs disabled:opacity-40", disabled: c.recordatorios >= maxRecordatorios,
          onclick: async () => { try { const r = await api(`/api/asesor/cotizaciones/${c.id}/recordatorio`, { metodo: "POST" }); aviso(`Recordatorio ${r.enviados}/${r.maximo} (versión ${c.version_ab})`); cargar(); } catch (e) { aviso(e.message, "error"); } } },
          `Recordar (${c.recordatorios}/${maxRecordatorios}) · v${c.version_ab}`)
      : el("span", { class: "text-xs text-slate-500" }, "Sin autorización")),
    td(formCierre(c))));
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-4" }, "Cotizaciones respondidas, abiertas"),
    tabla(["Código", "Cliente", "Producto", "Total", "Vigencia", "Seguimiento", "Cierre (motivo obligatorio)"], filas));
}

async function vistaCerradas() {
  const d = await api("/api/asesor/cotizaciones?grupo=cerradas");
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-4" }, "Cotizaciones cerradas"),
    tabla(["Código", "Cliente", "Producto", "Total", "Estado", "Motivo", "Respuesta", "Cierre"], d.cotizaciones.map(c => el("tr", {},
      td(c.codigo), td(c.cliente_nombre), td(`${c.producto} × ${c.cantidad}`), td(COP.format(c.total)),
      td(el("span", { class: c.estado === "ganada" ? "text-emerald-800 font-semibold" : "text-red-700" }, c.estado === "ganada" ? "Ganada" : "Perdida")),
      td(c.motivo_cierre + (c.detalle_cierre ? ` (${c.detalle_cierre})` : "") + (c.recuperada ? " · recuperada" : "") + (c.venta_cruzada ? " · venta cruzada" : "")),
      td(c.segundos_respuesta < 60 ? `${c.segundos_respuesta.toFixed(2)} s` : `${(c.segundos_respuesta / 60).toFixed(1)} min`),
      td(fechaHora(c.fecha_cierre))))));
}

// ---------------------------------------------------------------- Indicadores
async function vistaIndicadores() {
  const r = await api("/api/reportes/resumen");
  const pct = v => v === null || v === undefined ? "—" : (v * 100).toFixed(1) + " %";
  const horas = v => v === null || v === undefined ? "—" : v >= 1 ? v.toFixed(2) + " h" : (v * 60).toFixed(1) + " min";
  const filas = [
    ["Mediana tiempo de respuesta", horas(r.linea_base.mediana_horas_respuesta), horas(r.mvp.mediana_horas_respuesta), horas(r.total.mediana_horas_respuesta), horas(r.metas.meta_mediana_horas)],
    ["Respuestas automáticas", pct(r.linea_base.pct_respuestas_automaticas), pct(r.mvp.pct_respuestas_automaticas), pct(r.total.pct_respuestas_automaticas), pct(r.metas.meta_pct_automaticas)],
    ["Tasa de cierre", pct(r.linea_base.tasa_cierre), pct(r.mvp.tasa_cierre), pct(r.total.tasa_cierre), pct(r.metas.meta_tasa_cierre)],
    ["Cotizaciones con canal de origen", pct(r.linea_base.pct_con_canal), pct(r.mvp.pct_con_canal), pct(r.total.pct_con_canal), pct(r.metas.meta_pct_con_canal)],
    ["Recuperadas tras recordatorio", r.linea_base.recuperadas_tras_recordatorio, r.mvp.recuperadas_tras_recordatorio, r.total.recuperadas_tras_recordatorio, r.metas.meta_recuperadas],
    ["Ventas cruzadas", r.linea_base.ventas_cruzadas, r.mvp.ventas_cruzadas, r.total.ventas_cruzadas, r.metas.meta_ventas_cruzadas],
  ].map(f => el("tr", {}, f.map((v, i) => td(i === 0 ? el("strong", {}, v) : v))));
  const ok = b => b ? el("span", { class: "inline-flex items-center gap-1 text-emerald-800 font-semibold" }, icono("check", "w-4 h-4"), "Cumple")
                    : el("span", { class: "inline-flex items-center gap-1 text-red-700 font-semibold" }, icono("equis", "w-4 h-4"), "No cumple");
  const segs = Object.entries(r.conversion_por_segmento).map(([s, v]) => el("tr", {}, td(s), td(v.cerradas), td(pct(v.conversion_linea_base)),
    td(pct(v.conversion)), td(COP.format(v.valor_ventas_cop)), td(pct(v.meta), " ", ok(v.cumple_meta))));
  const ab = Object.entries(r.conversion_por_version_ab).map(([s, v]) => el("tr", {}, td(el("span", { class: "inline-flex items-center gap-1" }, "Versión " + s,
      r.version_ab_ganadora === s ? el("span", { class: "inline-flex items-center gap-1 text-xs font-semibold text-acento-700 bg-acento-50 rounded-full px-2" }, icono("trofeo", "w-3.5 h-3.5"), "ganadora") : null)),
    td(v.con_recordatorio), td(v.cerradas), td(v.convertidas), td(pct(v.conversion))));
  const roas = r.roas_por_campana.map(c => el("tr", { class: c.alerta_roas ? "bg-red-50" : "" }, td(c.campana_id), td(c.nombre), td(COP.format(c.inversion_cop)),
    td(COP.format(c.valor_ventas_cop)), td(c.roas ?? "—", c.alerta_roas ? el("span", { class: "ml-1 text-xs text-red-700 font-semibold" }, "bajo umbral") : null),
    td(c.costo_por_venta ? COP.format(c.costo_por_venta) : "—", c.supera_costo_maximo ? el("span", { class: "ml-1 text-xs text-red-700" }, "> máximo") : null),
    td(c.inversion_cop ? `${COP.format(c.escenario_menos_20_inversion)} · ROAS ${c.escenario_roas_si_ventas_caen_20}–${c.escenario_roas_si_ventas_se_mantienen}` : "—"),
    td(c.cotizaciones_mvp)));
  vista().replaceChildren(
    el("h1", { class: "text-xl font-bold mb-1" }, "Indicadores"),
    el("p", { class: "text-sm text-slate-600 mb-4" }, "Los mismos datos que Power BI lee de /api/reportes/kpis."),
    tabla(["Indicador", "Línea base", "MVP", "Total", "Meta"], filas),
    el("div", { class: "grid md:grid-cols-2 gap-4 mt-4" },
      el("div", {}, el("h2", { class: "font-semibold mb-2" }, "Conversión y valor por segmento"), tabla(["Segmento", "Cerradas", "Línea base", "Conversión", "Valor ventas", "Meta"], segs)),
      el("div", {}, el("h2", { class: "font-semibold mb-2" }, `Conversión por versión A/B del recordatorio (meta ${pct(r.metas.meta_conversion_ab)})`), tabla(["Versión", "Con recordatorio", "Cerradas", "Ganadas", "Conversión"], ab))),
    el("div", { class: "flex flex-wrap justify-between items-end mt-4 mb-2 gap-2" },
      el("h2", { class: "font-semibold" }, `ROAS por campaña (umbral ${r.metas.roas_minimo} · costo máx. por venta ${COP.format(r.metas.costo_maximo_por_venta)})`),
      ROL === "gerencia" ? el("button", { type: "button", class: "border rounded-lg px-3 py-1 text-sm hover:bg-white", onclick: async () => {
        try { const a = await api("/api/admin/alertas/roas", { metodo: "POST" }); aviso(`${a.campanas_en_alerta.length} campaña(s) bajo el umbral · envío a Make: ${a.envio}`); }
        catch (e) { aviso(e.message, "error"); } } }, "Enviar alerta de ROAS a Make") : null),
    tabla(["Campaña", "Nombre", "Inversión", "Ventas (expediente + MVP)", "ROAS", "Costo por venta", "Escenario −20 % inversión", "Cotizaciones MVP"], roas));
}

// ---------------------------------------------------------------- Gerencia
async function vistaPrecios() {
  const refs = await api("/api/admin/referencias");
  const filas = refs.map(r => {
    const precio = el("input", { type: "number", class: "border rounded px-2 py-1 w-28", value: r.precio_lista, min: 1, "aria-label": `Precio de lista de ${r.sku}` });
    const stock = el("input", { type: "number", class: "border rounded px-2 py-1 w-20", value: r.stock, min: 0, "aria-label": `Existencias físicas de ${r.sku}` });
    return el("tr", { class: r.alerta_reorden ? "bg-red-50" : "" },
      td(el("strong", {}, r.sku), el("br"), el("span", { class: "text-xs" }, r.producto)),
      td(COP.format(r.costo)), td((r.margen_actual * 100).toFixed(1) + " %"), td(COP.format(r.precio_minimo_por_margen)),
      td(el("div", { class: "flex gap-1" }, precio, el("button", { type: "button", "aria-label": `Guardar precio de ${r.sku}`, class: "border rounded px-2 text-xs", onclick: async () => {
        try { await api(`/api/admin/referencias/${r.sku}/precio`, { metodo: "PUT", cuerpo: { precio_lista: Number(precio.value) } }); aviso(`Precio de ${r.sku} actualizado`); cargar(); }
        catch (e) { aviso(e.message, "error"); } } }, "Guardar"))),
      td(el("div", { class: "flex gap-1" }, stock, el("button", { type: "button", "aria-label": `Ajustar existencias de ${r.sku}`, class: "border rounded px-2 text-xs", onclick: async () => {
        const motivo = prompt("Motivo del ajuste de existencias (queda en auditoría):");
        if (!motivo) return;
        try { await api(`/api/admin/referencias/${r.sku}/stock`, { metodo: "PUT", cuerpo: { stock: Number(stock.value), motivo } }); aviso(`Existencias de ${r.sku} ajustadas`); cargar(); }
        catch (e) { aviso(e.message, "error"); } } }, "Ajustar"))),
      td(r.stock_registrado_hoja, el("span", { class: "text-xs text-slate-600" }, ` (dif. ${r.diferencia_hoja})`)),
      td(r.punto_reorden, r.alerta_reorden ? el("span", { class: "ml-1 text-xs font-semibold text-red-700" }, "¡Reordenar!") : null));
  });
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-1" }, "Precios e inventario"),
    el("p", { class: "text-sm text-slate-600 mb-4" }, "Solo gerencia. La API rechaza precios por debajo del margen mínimo. Punto de reorden = demanda diaria (jul–sep) × días de reposición + stock mínimo."),
    tabla(["Referencia", "Costo", "Margen lista", "Precio mínimo", "Precio de lista", "Existencias (físico)", "Hoja", "Punto de reorden"], filas));
}

async function vistaParametros() {
  const ps = await api("/api/admin/parametros");
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-4" }, "Reglas de precio, oferta, metas y recordatorios"),
    tabla(["Clave", "Valor", "Descripción", ""], ps.map(p => {
      const inp = el("input", { class: "border rounded px-2 py-1 w-full min-w-[12rem]", value: p.valor, maxlength: 300, "aria-label": `Valor de ${p.clave}` });
      return el("tr", {}, td(el("code", {}, p.clave)), td(inp), td(el("span", { class: "text-xs" }, p.descripcion || "")),
        td(el("button", { type: "button", "aria-label": `Guardar ${p.clave}`, class: "border rounded px-2 py-1 text-xs", onclick: async () => {
          try { await api(`/api/admin/parametros/${encodeURIComponent(p.clave)}`, { metodo: "PUT", cuerpo: { valor: inp.value } }); aviso(`${p.clave} actualizado`); cargar(); }
          catch (e) { aviso(e.message, "error"); } } }, "Guardar")));
    })));
}

async function vistaRfm() {
  const d = await api("/api/admin/rfm");
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-1" }, "Cartera RFM"),
    el("p", { class: "text-sm text-slate-600 mb-4" }, "Solo gerencia. R, F y M en terciles (3 = mejor)."),
    tabla(["Cliente", "Segmento", "Última compra", "Recencia (días)", "Frecuencia", "Monto", "R", "F", "M", "Grupo"], d.map(c => el("tr", {},
      td(c.nombre), td(`${c.segmento} · ${c.condicion_pago || ""}`), td(c.ultima_compra), td(c.recencia_dias), td(c.frecuencia),
      td(COP.format(c.monto)), td(c.R), td(c.F), td(c.M), td(el("strong", {}, c.grupo))))));
}

async function vistaAuditoria() {
  const d = await api("/api/auditoria?limite=300");
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-4" }, "Auditoría"),
    tabla(["Fecha", "Usuario", "Acción", "Detalle"], d.map(a => el("tr", {}, td(fechaHora(a.timestamp)), td(a.usuario), td(el("code", {}, a.accion)), td(a.detalle)))));
}

function vistaRespaldo() {
  const archivo = el("input", { type: "file", accept: ".db,.sqlite", class: "text-sm", "aria-label": "Archivo de respaldo (.db)" });
  vista().replaceChildren(el("h1", { class: "text-xl font-bold mb-4" }, "Respaldo y restauración de la base"),
    el("div", { class: "bg-white rounded-xl shadow-sm p-5 space-y-4 max-w-xl" },
      el("div", {}, el("p", { class: "text-sm mb-2" }, "Descarga una copia consistente de carsystem.db."),
        el("button", { type: "button", class: "bg-marca-900 text-white rounded-lg px-4 py-2 hover:bg-marca-700", onclick: async () => {
          const r = await api("/api/admin/backup", { crudo: true });
          if (!r.ok) return aviso("No se pudo generar el respaldo", "error");
          const blob = await r.blob();
          const nombre = (r.headers.get("content-disposition") || "").match(/filename="?([^"]+)"?/)?.[1] || "carsystem.db";
          const a = el("a", { href: URL.createObjectURL(blob), download: nombre }); a.click(); URL.revokeObjectURL(a.href);
          aviso("Respaldo descargado: " + nombre);
        } }, "Descargar respaldo")),
      el("hr"),
      el("div", {}, el("p", { class: "text-sm mb-2" }, "Restaurar: la API valida el archivo y guarda un respaldo de la base actual antes de reemplazarla."),
        archivo,
        el("button", { type: "button", class: "mt-2 block bg-red-700 text-white rounded-lg px-4 py-2", onclick: async () => {
          if (!archivo.files[0]) return aviso("Selecciona un archivo .db", "error");
          if (!confirm("¿Reemplazar la base actual por este respaldo?")) return;
          try { const r = await api("/api/admin/restore", { metodo: "POST", cuerpo: archivo.files[0] }); aviso("Base restaurada. Respaldo previo: " + r.respaldo_previo); }
          catch (e) { aviso(e.message, "error"); }
        } }, "Restaurar"))));
}


// ---------------------------------------------------------------- CRM
const ETAPA_REL = { prospecto: ["Prospecto", "bg-slate-200 text-slate-700"], nuevo: ["Nuevo", "bg-sky-100 text-sky-800"],
  activo: ["Activo", "bg-emerald-100 text-emerald-800"], en_riesgo: ["En riesgo", "bg-acento-100 text-acento-700"],
  inactivo: ["Inactivo", "bg-red-100 text-red-700"] };
const chipEtapa = e => el("span", { class: "text-xs font-semibold px-2 py-0.5 rounded-full " + ETAPA_REL[e][1] }, ETAPA_REL[e][0]);

async function vistaTareas() {
  const d = await api("/api/crm/tareas");
  // Antes eran emoji (✉ ⏰ ⚑ ↻) y se veían distinto en cada equipo: ahora SVG + texto visible.
  const iconos = { responder: ["correo", "Responder", "bg-red-50 text-red-800"], recordar: ["reloj", "Recordar", "bg-acento-50 text-acento-700"],
                   cerrar: ["bandera", "Cerrar", "bg-marca-50 text-marca-800"], reactivar: ["recargar", "Reactivar", "bg-emerald-50 text-emerald-800"] };
  const etiquetaTarea = tipo => { const [ic, txt, col] = iconos[tipo] || ["punto", "Tarea", "bg-slate-100 text-slate-700"];
    return el("span", { class: `shrink-0 inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold w-28 ${col}` }, icono(ic, "w-4 h-4"), txt); };
  vista().replaceChildren(
    el("h1", { class: "text-xl font-bold mb-1" }, "Mis tareas"),
    el("p", { class: "text-sm text-slate-600 mb-4" }, "Sugeridas por el sistema según el pipeline, la vigencia y el recorrido de cada segmento, más las tareas que agenda el equipo."),
    el("div", { class: "grid lg:grid-cols-2 gap-4" },
      el("section", { class: "bg-white rounded-xl shadow-sm p-4" }, el("h2", { class: "font-semibold mb-3" }, `Sugeridas (${d.sugeridas.length})`),
        d.sugeridas.length ? el("ul", { class: "space-y-2" }, d.sugeridas.map(t => el("li", { class: "flex gap-3 items-start text-sm border-b pb-2" },
          etiquetaTarea(t.tipo),
          el("div", { class: "flex-1 min-w-0" }, el("button", { type: "button", class: "font-medium underline text-left", "aria-haspopup": "dialog", onclick: () => abrirFicha(t.cliente_id) }, t.cliente), el("p", {}, t.accion)))))
          : el("p", { class: "text-slate-500 text-sm" }, "Nada pendiente.")),
      el("section", { class: "bg-white rounded-xl shadow-sm p-4" }, el("h2", { class: "font-semibold mb-3" }, `Agendadas (${d.manuales.length})`),
        d.manuales.length ? el("ul", { class: "space-y-2" }, d.manuales.map(t => el("li", { class: "flex gap-3 items-center text-sm border-b pb-2" },
          el("input", { type: "checkbox", class: "h-4 w-4 accent-marca-900", title: "Completar", "aria-label": `Marcar como completada: ${t.descripcion}`, onchange: async () => { try { await api(`/api/crm/actividades/${t.id}/completar`, { metodo: "POST" }); aviso("Tarea completada"); cargar(); } catch (e) { aviso(e.message, "error"); } } }),
          el("div", { class: "flex-1 min-w-0" }, el("button", { type: "button", class: "font-medium underline text-left", "aria-haspopup": "dialog", onclick: () => abrirFicha(t.cliente_id) }, t.cliente), el("p", {}, t.descripcion)),
          el("span", { class: "text-xs " + (t.vencida ? "text-red-700 font-semibold" : "text-slate-600") }, (t.vencida ? "Vencida " : "Vence ") + t.vence))))
          : el("p", { class: "text-slate-500 text-sm" }, "Sin tareas agendadas. Agéndalas desde la ficha del cliente."))));
}

async function vistaPipeline() {
  const p = await api("/api/crm/pipeline");
  const colores = { por_responder: "border-red-400", respondida: "border-sky-400", en_seguimiento: "border-acento-400", ganada: "border-emerald-500", perdida: "border-slate-400" };
  vista().replaceChildren(
    el("div", { class: "flex flex-wrap items-end justify-between gap-2 mb-4" },
      el("div", {}, el("h1", { class: "text-xl font-bold" }, "Pipeline de cotizaciones"),
        el("p", { class: "text-sm text-slate-600" }, "Cerradas de los últimos 30 días. Cada etapa tiene un criterio de salida verificable.")),
      el("div", { class: "text-sm text-right" }, el("p", {}, "Valor abierto: ", el("strong", {}, COP.format(p.valor_abierto))),
        el("p", { class: "text-slate-600" }, `Ponderado (cierre histórico ${(p.probabilidad_historica * 100).toFixed(1)} %): ${COP.format(p.valor_ponderado)}`))),
    el("div", { class: "grid md:grid-cols-5 gap-3 items-start" }, p.columnas.map(c => el("section", { class: "bg-slate-200/60 rounded-xl p-2" },
      el("div", { class: "px-1 mb-2" }, el("h2", { class: "font-semibold text-sm" }, `${c.nombre} (${c.tarjetas.length})`),
        el("p", { class: "text-xs text-slate-600" }, COP.format(c.valor)),
        c.criterio_salida ? el("p", { class: "text-[11px] text-slate-600 italic" }, "Sale cuando: " + c.criterio_salida) : null),
      el("div", { class: "space-y-2 max-h-[65vh] overflow-y-auto" }, c.tarjetas.map(t => el("article", { class: `bg-white rounded-lg p-2 text-xs border-l-4 ${colores[c.id]} shadow-sm` },
        el("div", { class: "flex justify-between" }, el("strong", {}, t.codigo), t.urgencia ? badgeUrg(t.urgencia) : null),
        el("button", { type: "button", class: "underline text-left", "aria-haspopup": "dialog", onclick: () => abrirFicha(t.cliente_id) }, t.cliente),
        el("p", {}, `${t.producto} × ${t.cantidad}`),
        el("p", { class: "font-semibold" }, t.total ? COP.format(t.total) : "Sin precio aún"),
        el("p", { class: "text-slate-600" }, t.vencida ? el("span", { class: "text-red-700" }, "Vigencia vencida") : `Abierta hace ${t.horas_abierta} h`,
          t.recordatorios ? ` · ${t.recordatorios} recordatorio(s)` : "", t.carrito_id ? " · carrito" : ""))))))));
}

async function vistaClientes(filtros = {}) {
  const q = new URLSearchParams(Object.entries(filtros).filter(([, v]) => v));
  const d = await api("/api/crm/clientes?" + q);
  const buscar = el("input", { type: "search", class: "border rounded-lg px-3 py-2 text-sm flex-1 min-w-0 sm:flex-none sm:w-64", placeholder: "Nombre, correo o código", "aria-label": "Buscar cliente por nombre, correo o código", value: filtros.q || "" });
  const seg = el("select", { class: "border rounded-lg px-2 py-2 text-sm", "aria-label": "Filtrar por segmento" }, el("option", { value: "" }, "Todos los segmentos"),
    ...Object.entries(SEG).map(([k, v]) => el("option", { value: k, selected: filtros.segmento === k }, v)));
  const aplicar = (extra = {}) => vistaClientes({ q: buscar.value.trim(), segmento: seg.value, etapa: filtros.etapa, ...extra }).catch(e => aviso(e.message, "error"));
  buscar.onkeydown = e => { if (e.key === "Enter") aplicar(); };
  seg.onchange = () => aplicar();
  vista().replaceChildren(
    el("h1", { class: "text-xl font-bold mb-3" }, "Clientes"),
    el("div", { class: "flex flex-wrap gap-2 mb-3" }, Object.entries(d.por_etapa).map(([e, n]) =>
      el("button", { type: "button", "aria-pressed": filtros.etapa === e ? "true" : "false", class: "rounded-lg px-3 py-2 text-sm border " + (filtros.etapa === e ? "bg-marca-900 text-white" : "bg-white hover:bg-slate-50"),
        onclick: () => aplicar({ etapa: filtros.etapa === e ? "" : e }) }, `${ETAPA_REL[e][0]}: ${n}`))),
    el("div", { class: "flex flex-wrap gap-2 mb-3", role: "search" }, buscar, seg, el("button", { type: "button", class: "border rounded-lg px-3 py-2 text-sm bg-white hover:bg-slate-50", onclick: () => aplicar() }, "Buscar")),
    tabla(["Cliente", "Segmento", "Etapa", "Compras", "Última compra", "Cotizaciones (abiertas)", "Seguimiento"], d.clientes.map(c => el("tr", { class: "hover:bg-slate-50 cursor-pointer", onclick: () => abrirFicha(c.cliente_id) },
      td(el("button", { type: "button", class: "font-semibold underline text-left", "aria-haspopup": "dialog", onclick: e => { e.stopPropagation(); abrirFicha(c.cliente_id); } }, c.nombre),
        el("br"), el("span", { class: "text-xs text-slate-600" }, `${c.cliente_id}${c.correo ? " · " + c.correo : ""}`)),
      td(SEG[c.segmento_crm]), td(chipEtapa(c.etapa)), td(`${c.compras} · ${COP.format(c.valor_compras)}`),
      td(c.ultima_compra || "—", c.dias_sin_comprar !== null ? el("span", { class: "block text-xs text-slate-600" }, `hace ${c.dias_sin_comprar} días`) : null),
      td(`${c.cotizaciones} (${c.abiertas})`),
      td(c.autoriza_seguimiento ? el("span", { class: "text-emerald-700 text-xs" }, "Autorizado") : el("span", { class: "text-slate-500 text-xs" }, "No"))))));
}

async function abrirFicha(clienteId) {
  let f;
  try { f = await api(`/api/crm/clientes/${encodeURIComponent(clienteId)}`); } catch (e) { return aviso(e.message, "error"); }
  const c = f.cliente;
  const tipo = el("select", { class: "border rounded px-2 py-1 text-sm", "aria-label": "Tipo de interacción" }, ["llamada", "whatsapp", "correo", "visita", "nota", "tarea"].map(t => el("option", { value: t }, t)));
  const desc = el("input", { class: "border rounded px-2 py-1 text-sm flex-1 min-w-0 basis-full sm:basis-auto sm:min-w-[12rem]", placeholder: "Qué pasó / qué hay que hacer", "aria-label": "Descripción", maxlength: 500 });
  const resultado = el("select", { class: "border rounded px-2 py-1 text-sm", "aria-label": "Resultado de la interacción" }, el("option", { value: "" }, "Resultado…"),
    ...["contactado", "no_contesta", "interesado", "no_interesado", "pidio_baja"].map(r => el("option", { value: r }, r.replace("_", " "))));
  const vence = el("input", { type: "date", class: "border rounded px-2 py-1 text-sm hidden", "aria-label": "Fecha de vencimiento de la tarea" });
  tipo.onchange = () => { const t = tipo.value === "tarea"; vence.classList.toggle("hidden", !t); resultado.classList.toggle("hidden", t); };
  // Antes eran emoji (📄 🧾 💰 ⚠ ✉ ☎): ahora SVG + el nombre del tipo de evento en texto.
  const iconos = { cotizacion_historica: ["documento", "Cotización (histórico)"], cotizacion: ["recibo", "Cotización"], venta: ["dinero", "Venta"],
                   pqr: ["alerta", "PQR"], mensaje: ["correo", "Mensaje"], actividad: ["telefono", "Actividad"] };
  const panel = el("div", { class: "fixed inset-0 bg-black/40 z-40 flex justify-end" });
  const cerrar = () => cerrarDialogo(panel);
  panel.addEventListener("click", e => { if (e.target === panel) cerrar(); });
  const reabrir = () => { _dialogos.splice(_dialogos.findIndex(d => d.cont === panel), 1); panel.remove(); abrirFicha(c.cliente_id); };
  panel.append(el("div", { role: "dialog", "aria-modal": "true", "aria-labelledby": "ficha-titulo", class: "bg-white w-full max-w-2xl h-full overflow-y-auto overflow-x-hidden p-5 space-y-4" },
    el("div", { class: "flex justify-between items-start gap-3" },
      el("div", { class: "min-w-0" }, el("h2", { id: "ficha-titulo", class: "text-xl font-bold" }, c.nombre),
        el("p", { class: "text-sm text-slate-600 break-words" }, `${c.cliente_id} · ${SEG[f.segmento_crm]} · ${c.condicion_pago || ""} · ${c.ciudad || ""} · prefiere ${c.canal_preferido || "—"}`),
        el("p", { class: "text-sm text-slate-600 break-words" }, c.correo || "Sin correo registrado", f.cuenta_web ? " · tiene cuenta web" : "")),
      botonCerrar(cerrar, "Cerrar ficha del cliente")),
    el("div", { class: "flex flex-wrap gap-2 items-center" }, chipEtapa(f.relacion.etapa),
      el("span", { class: "text-sm" }, f.relacion.ultima_compra ? `Última compra ${f.relacion.ultima_compra}` : "Sin compras"),
      f.relacion.intervalo_dias ? el("span", { class: "text-sm" }, `· compra cada ~${f.relacion.intervalo_dias} días`) : null,
      f.rfm ? el("span", { class: "text-sm font-semibold bg-violet-100 text-violet-800 rounded px-2" }, `RFM ${f.rfm.R}${f.rfm.F}${f.rfm.M} · ${f.rfm.grupo}`) : null),
    el("div", { class: "bg-acento-50 border border-acento-100 rounded-lg p-3 text-sm" }, el("strong", {}, "Próxima acción: "), f.proxima_accion),
    el("div", { class: "text-sm" }, "Datos: ", c.autoriza_tratamiento_datos === "Sí" ? "Ley 1581 aceptada" : "Ley 1581 sin registrar",
      " · Seguimiento: ", f.autoriza_seguimiento ? el("span", { class: "text-emerald-700" }, "autorizado") : el("span", { class: "text-slate-600" }, c.seguimiento_baja_fecha ? "dado de baja " + fechaHora(c.seguimiento_baja_fecha) : "no autorizado"),
      f.autoriza_seguimiento ? el("button", { type: "button", class: "ml-2 text-xs underline text-red-700", onclick: async () => {
        const motivo = prompt("Motivo de la baja (queda en auditoría):"); if (!motivo) return;
        try { await api(`/api/crm/clientes/${encodeURIComponent(c.cliente_id)}/baja`, { metodo: "POST", cuerpo: { motivo } }); reabrir(); } catch (e) { aviso(e.message, "error"); } } }, "Registrar baja") : null),
    el("div", { class: "border rounded-lg p-3 space-y-2" }, el("p", { class: "font-semibold text-sm" }, "Registrar interacción o agendar tarea"),
      el("div", { class: "flex flex-wrap gap-2" }, tipo, desc, resultado, vence,
        el("button", { type: "button", class: "bg-marca-900 text-white rounded px-3 py-1 text-sm hover:bg-marca-700", onclick: async () => {
          const cuerpo = { tipo: tipo.value, descripcion: desc.value };
          if (tipo.value === "tarea") cuerpo.vence = vence.value || null; else if (resultado.value) cuerpo.resultado = resultado.value;
          try { await api(`/api/crm/clientes/${encodeURIComponent(c.cliente_id)}/actividades`, { metodo: "POST", cuerpo }); aviso("Registrado"); reabrir(); }
          catch (e) { aviso(e.message, "error"); } } }, "Guardar"))),
    el("h3", { class: "font-semibold" }, "Línea de tiempo"),
    el("ol", { class: "border-l-2 border-slate-200 ml-2 space-y-3" }, f.linea_de_tiempo.map(e => {
      const [ic, nombreTipo] = iconos[e.tipo] || ["punto", "Evento"];
      return el("li", { class: "ml-4" },
        el("p", { class: "flex items-center gap-1 text-xs text-slate-600" }, icono(ic, "w-4 h-4 text-marca-700"),
          el("span", { class: "font-semibold" }, nombreTipo), " · " + (e.fecha.length > 10 ? fechaHora(e.fecha) : e.fecha)),
        el("p", { class: "text-sm font-medium" }, e.titulo), el("p", { class: "text-sm text-slate-600 break-words" }, e.detalle)); }))));
  document.body.append(panel);
  abrirDialogo(panel, { alCerrar: () => panel.remove() });
}

const VISTAS = { tareas: vistaTareas, pipeline: vistaPipeline, clientes: () => vistaClientes(), bandeja: vistaBandeja, respondidas: vistaRespondidas, cerradas: vistaCerradas, indicadores: vistaIndicadores,
                 precios: vistaPrecios, parametros: vistaParametros, rfm: vistaRfm, auditoria: vistaAuditoria, respaldo: vistaRespaldo };
async function cargar() {
  try { await VISTAS[tabActual](); }
  catch (e) { vista().replaceChildren(el("p", { class: "text-red-700", role: "alert" }, e.message)); }
}
pintarTabs();
cargar();
setInterval(() => { if (tabActual === "bandeja" && !document.activeElement?.matches("textarea, select, input")) cargar(); }, 30000);
