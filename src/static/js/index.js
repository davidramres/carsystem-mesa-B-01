// Lógica de index.html (fuera del HTML para que la CSP no necesite 'unsafe-inline' en scripts).
const params = new URLSearchParams(location.search);
const campana = (params.get("c") || "").trim();
if (/^[A-Za-z0-9-]{1,20}$/.test(campana)) {
  sessionStorage.setItem("cs_campana", campana);
}
const campanaActiva = sessionStorage.getItem("cs_campana");
if (campanaActiva) {
  document.getElementById("txt-campana").textContent = campanaActiva;
  document.getElementById("banner-campana").classList.remove("hidden");
}

let filtrosData = null;
let productoActual = null;

async function cargarFiltros() {
  filtrosData = await api("/api/catalogo/filtros");
  const sMarca = document.getElementById("f-marca");
  filtrosData.marcas.forEach(m => sMarca.append(el("option", { value: m }, m)));
  const sCat = document.getElementById("f-categoria");
  filtrosData.categorias.forEach(c => sCat.append(el("option", { value: c }, c)));
}

function actualizarLineas() {
  const marca = document.getElementById("f-marca").value;
  const sLinea = document.getElementById("f-linea");
  sLinea.replaceChildren(el("option", { value: "" }, "Todas"));
  (filtrosData.lineas[marca] || []).forEach(l => sLinea.append(el("option", { value: l }, l)));
}

function textoCompat(c) {
  if (c.marca_vehiculo === "Varios") return c.linea;
  const anios = c.anio_desde ? ` (${c.anio_desde}–${c.anio_hasta ?? ""})` : "";
  return `${c.marca_vehiculo} ${c.linea}${anios}`;
}

function tarjeta(p) {
  const stock = p.disponible
    ? el("span", { class: "shrink-0 whitespace-nowrap text-xs font-medium bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full" }, `Disponible · ${p.stock} u.`)
    : el("span", { class: "shrink-0 whitespace-nowrap text-xs font-medium bg-slate-200 text-slate-700 px-2 py-0.5 rounded-full" }, `Bajo pedido · ${p.tiempo_reposicion_dias} días`);
  return el("article", { class: "bg-white rounded-xl shadow-sm p-4 flex flex-col" },
    el("div", { class: "flex justify-between items-start gap-2" },
      el("div", {},
        el("p", { class: "text-xs uppercase tracking-wide text-slate-600" }, `${p.categoria} · ${p.marca}`),
        el("h3", { class: "font-semibold text-lg leading-tight" }, p.producto)),
      stock),
    el("p", { class: "text-sm text-slate-600 mt-1" }, p.especificacion),
    el("p", { class: "text-xs text-slate-600 mt-2" }, "Compatible con: " + p.compatibilidades.map(textoCompat).join("; ")),
    el("p", { class: "text-xs text-slate-600" }, `Garantía ${p.garantia_meses} meses · Ref. ${p.sku}`),
    el("div", { class: "mt-auto pt-3 flex items-center justify-between" },
      el("p", {}, el("span", { class: "text-xs text-slate-600 block" }, "Precio de lista"),
                  el("span", { class: "text-xl font-bold" }, COP.format(p.precio_lista))),
      el("div", { class: "flex gap-2" },
        el("button", { type: "button", class: "border border-marca-900 text-marca-900 rounded-lg px-3 py-2 text-sm font-medium hover:bg-marca-50",
                       "aria-label": `Agregar ${p.producto} al carrito`, onclick: () => agregarAlCarrito(p) }, "+ Carrito"),
        el("button", { type: "button", class: "bg-marca-900 text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-marca-700",
                       "aria-label": `Cotizar ${p.producto}`, "aria-haspopup": "dialog", onclick: () => abrirModal(p) }, "Cotizar"))));
}

async function buscar(ev) {
  if (ev) ev.preventDefault();
  const q = new URLSearchParams();
  const v = id => document.getElementById(id).value.trim();
  if (v("f-marca")) q.set("marca", v("f-marca"));
  if (v("f-linea")) q.set("linea", v("f-linea"));
  if (v("f-anio")) q.set("anio", v("f-anio"));
  if (v("f-categoria")) q.set("categoria", v("f-categoria"));
  const cont = document.getElementById("catalogo");
  try {
    const productos = await api("/api/catalogo?" + q.toString());
    cont.replaceChildren(...productos.map(tarjeta));
    document.getElementById("conteo").textContent = `${productos.length} referencia(s)`;
  } catch (e) {
    cont.replaceChildren(el("p", { class: "text-red-700", role: "alert" }, e.message));
  }
}

function abrirModal(p) {
  productoActual = p;
  document.getElementById("m-producto").textContent = p.producto;
  document.getElementById("form-cot").classList.remove("hidden");
  document.getElementById("m-resultado").classList.add("hidden");
  document.getElementById("m-error").classList.add("hidden");
  abrirDialogo(document.getElementById("modal"));
}
function cerrarModal() { cerrarDialogo(document.getElementById("modal")); }

async function enviarCotizacion(ev) {
  ev.preventDefault();
  const f = ev.target;
  const datos = {
    nombre: f.nombre.value, correo: f.correo.value, tipo_cliente: f.tipo_cliente.value, canal: f.canal.value,
    sku: productoActual.sku, cantidad: Number(f.cantidad.value),
    vehiculo: f.vehiculo.value || null, observaciones: f.observaciones.value || null,
    codigo_campana: campanaActiva || null,
    acepta_ley_1581: f.acepta_ley_1581.checked, autoriza_seguimiento: f.autoriza_seguimiento.checked,
  };
  const btn = document.getElementById("m-enviar");
  btn.disabled = true; btn.textContent = "Calculando…";
  try {
    const r = await api("/api/cotizaciones", { metodo: "POST", cuerpo: datos });
    mostrarResultado(r);
    f.reset();
    buscar();
  } catch (e) {
    const err = document.getElementById("m-error");
    err.textContent = e.message; err.classList.remove("hidden");
  } finally {
    btn.disabled = false; btn.textContent = "Solicitar cotización";
  }
}

function mostrarResultado(r) {
  const cont = document.getElementById("m-resultado");
  if (r.rama === "A") {
    const seg = r.segundos_respuesta < 1 ? "menos de 1 segundo" : `${r.segundos_respuesta.toFixed(1)} segundos`;
    cont.replaceChildren(
      el("p", { class: "flex items-center gap-2 text-emerald-800 font-semibold" }, icono("check"), `Cotización ${r.codigo} lista en ${seg}`),
      el("dl", { class: "mt-3 grid grid-cols-2 gap-y-1 text-sm" },
        el("dt", { class: "text-slate-600" }, "Producto"), el("dd", {}, `${r.producto} × ${r.cantidad}`),
        el("dt", { class: "text-slate-600" }, "Precio de lista"), el("dd", {}, COP.format(r.precio_lista)),
        el("dt", { class: "text-slate-600" }, "Tu precio unitario"), el("dd", { class: "font-semibold" }, COP.format(r.precio_unitario)),
        el("dt", { class: "text-slate-600" }, "Total"), el("dd", { class: "text-xl font-bold" }, COP.format(r.total)),
        el("dt", { class: "text-slate-600" }, "Vigente hasta"), el("dd", {}, fechaHora(r.vigencia_hasta))),
      r.reglas.length ? el("p", { class: "text-xs text-slate-600 mt-2" }, "Condiciones aplicadas: " + r.reglas.join(" · ")) : null,
      el("p", { class: "text-sm mt-3" }, r.mensaje),
      el("button", { type: "button", class: "mt-4 w-full border border-slate-300 rounded-lg py-2 hover:bg-slate-100", onclick: cerrarModal }, "Cerrar"));
  } else {
    // Rama B: sin existencias suficientes. No hay precio todavía: lo confirma un asesor.
    cont.replaceChildren(
      el("p", { class: "font-semibold" }, `Solicitud ${r.codigo} recibida`),
      el("p", { class: "mt-2 inline-flex items-center gap-2 rounded-full bg-acento-50 border border-acento-100 text-acento-700 text-sm font-semibold px-3 py-1" },
        icono("reloj", "w-4 h-4"), "Estado: pendiente de revisión del asesor"),
      el("p", { class: "text-sm mt-3" }, r.mensaje),
      el("button", { type: "button", class: "mt-4 w-full border border-slate-300 rounded-lg py-2 hover:bg-slate-100", onclick: cerrarModal }, "Cerrar"));
  }
  document.getElementById("form-cot").classList.add("hidden");
  cont.classList.remove("hidden");
  cont.setAttribute("tabindex", "-1");
  cont.focus();
}

document.getElementById("f-marca").addEventListener("change", actualizarLineas);
document.getElementById("filtros").addEventListener("submit", buscar);
document.getElementById("limpiar").addEventListener("click", () => { document.getElementById("filtros").reset(); actualizarLineas(); buscar(); });
document.getElementById("cerrar-modal").replaceWith(botonCerrar(cerrarModal, "Cerrar cotización"));
document.getElementById("modal").addEventListener("click", e => { if (e.target.id === "modal") cerrarModal(); });
document.getElementById("form-cot").addEventListener("submit", enviarCotizacion);
// ---------------------------------------------------------------- carrito (localStorage, sin reservar inventario)
const CLIENTE_TOKEN = "cs_cliente_token";
const leerCarrito = () => JSON.parse(localStorage.getItem("cs_carrito") || "[]");
const guardarCarrito = c => { localStorage.setItem("cs_carrito", JSON.stringify(c)); pintarCarrito(); };

function agregarAlCarrito(p) {
  const c = leerCarrito();
  const item = c.find(i => i.sku === p.sku);
  if (item) item.cantidad = Math.min(50, item.cantidad + 1);
  else if (c.length >= 10) return aviso("Máximo 10 referencias por carrito", "error");
  else c.push({ sku: p.sku, producto: p.producto, precio_lista: p.precio_lista, cantidad: 1 });
  guardarCarrito(c);
  aviso(`${p.producto} agregado al carrito`);
}

function pintarCarrito() {
  const c = leerCarrito();
  const unidades = c.reduce((s, i) => s + i.cantidad, 0);
  document.getElementById("cnt-carrito").textContent = unidades;
  document.getElementById("cnt-carrito-lector").textContent = `, ${unidades} ${unidades === 1 ? "unidad" : "unidades"}`;
  document.getElementById("carrito-total").textContent = COP.format(c.reduce((s, i) => s + i.cantidad * i.precio_lista, 0));
  document.getElementById("carrito-cotizar").disabled = c.length === 0;
  const cont = document.getElementById("carrito-items");
  if (!c.length) return cont.replaceChildren(el("p", { class: "text-slate-600 text-sm" }, "Tu carrito está vacío."));
  cont.replaceChildren(...c.map(i => {
    const cant = el("input", { type: "number", min: 1, max: 50, value: i.cantidad, class: "w-16 border rounded px-2 py-1",
      "aria-label": `Cantidad de ${i.producto}`,
      onchange: e => { i.cantidad = Math.max(1, Math.min(50, Number(e.target.value) || 1)); guardarCarrito(c); } });
    return el("div", { class: "flex items-center gap-3 border rounded-lg p-3" },
      el("div", { class: "flex-1" }, el("p", { class: "font-medium text-sm" }, i.producto),
        el("p", { class: "text-xs text-slate-600" }, `${i.sku} · ${COP.format(i.precio_lista)} c/u`)),
      cant,
      el("button", { type: "button", class: "text-red-700 text-sm rounded px-1 hover:underline", "aria-label": `Quitar ${i.producto}`, onclick: () => guardarCarrito(c.filter(x => x.sku !== i.sku)) }, "Quitar"));
  }));
}

async function cotizarCarrito() {
  const tok = localStorage.getItem(CLIENTE_TOKEN);
  if (!tok) { location.href = "/cuenta.html?volver=carrito"; return; }
  const btn = document.getElementById("carrito-cotizar");
  btn.disabled = true; btn.textContent = "Cotizando…";
  try {
    const r = await fetch("/api/clientes/carrito/cotizar", { method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + tok },
      body: JSON.stringify({ items: leerCarrito().map(i => ({ sku: i.sku, cantidad: i.cantidad })), canal: "Web",
                             vehiculo: document.getElementById("carrito-vehiculo").value || null, codigo_campana: campanaActiva || null }) });
    if (r.status === 401) { localStorage.removeItem(CLIENTE_TOKEN); location.href = "/cuenta.html?volver=carrito"; return; }
    const d = await r.json();
    if (!r.ok) throw new Error(mensajeError(d) || "No se pudo cotizar");
    guardarCarrito([]);
    document.getElementById("carrito-resultado").replaceChildren(
      el("div", { class: "bg-emerald-50 border border-emerald-200 rounded-lg p-3 text-sm space-y-1" },
        el("p", { class: "font-semibold text-emerald-800" }, `Carrito ${d.carrito_id} cotizado`),
        ...d.lineas.map(l => el("p", {}, `${l.codigo} · ${l.producto} × ${l.cantidad}: `,
          l.rama === "A" ? el("strong", {}, COP.format(l.total)) : el("em", {}, "pendiente: lo revisa un vendedor"))),
        el("p", { class: "font-semibold" }, "Total cotizado: " + COP.format(d.total_cotizado)),
        el("p", { class: "text-xs" }, d.mensaje),
        el("a", { href: "/cuenta.html", class: "underline text-xs font-medium" }, "Ver en Mi cuenta")));
    buscar();
  } catch (e) { aviso(e.message, "error"); }
  finally { btn.textContent = "Cotizar carrito"; pintarCarrito(); }
}

const carrito = document.getElementById("carrito");
const abrirCarrito = () => { pintarCarrito(); abrirDialogo(carrito); };
const cerrarCarrito = () => cerrarDialogo(carrito);
document.getElementById("btn-carrito").addEventListener("click", abrirCarrito);
document.getElementById("cerrar-carrito").replaceWith(botonCerrar(cerrarCarrito, "Cerrar carrito"));
carrito.addEventListener("click", e => { if (e.target === carrito) cerrarCarrito(); });
document.getElementById("ico-carrito").replaceWith(icono("carrito"));
document.getElementById("lnk-cuenta-ico").replaceWith(icono("usuario"));
document.getElementById("carrito-cotizar").addEventListener("click", cotizarCarrito);
if (localStorage.getItem(CLIENTE_TOKEN)) document.getElementById("lnk-cuenta-txt").textContent = "Mi cuenta";
if (params.get("carrito") === "1") abrirCarrito();
pintarCarrito();
cargarFiltros().then(buscar);
