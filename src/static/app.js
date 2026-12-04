// Utilidades compartidas. Todo el texto que viene de la API se inserta con textContent (sin innerHTML).

// ---------------------------------------------------------------- Estilo del equipo
// Paleta tomada del tema del tablero (docs/powerbi_tema.json) para que portal, panel y Power BI se vean iguales.
// marca = azul Carsystem (#0F294A) · acento = ámbar (#D97706). Si Contenidos ajusta un color, se cambia solo aquí.
const TEMA_CS = {
  theme: {
    extend: {
      colors: {
        marca: { 50: "#EEF3F9", 100: "#D9E3F0", 200: "#B3C6DF", 600: "#1D4171", 700: "#183862", 800: "#132F55", 900: "#0F294A", 950: "#0A1C33" },
        acento: { 50: "#FFF7EB", 100: "#FDEBC8", 400: "#F59E0B", 500: "#E88A08", 600: "#D97706", 700: "#B45309" },
      },
      fontFamily: { sans: ['"Segoe UI"', "system-ui", "-apple-system", "Roboto", "Helvetica Neue", "Arial", "sans-serif"] },
    },
  },
};
if (window.tailwind) window.tailwind.config = TEMA_CS;

// Foco visible para quien navega con teclado (Tab) y respeto por "reducir movimiento".
document.head.append(Object.assign(document.createElement("style"), { textContent: `
  :focus-visible { outline: 3px solid #D97706; outline-offset: 2px; border-radius: 4px; }
  .solo-lector { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }
  .solo-lector:focus { position: fixed; top: .5rem; left: .5rem; width: auto; height: auto; clip: auto; z-index: 60;
    background: #fff; color: #0F294A; padding: .5rem 1rem; border-radius: .5rem; box-shadow: 0 4px 12px rgba(0,0,0,.2); }
  @media (prefers-reduced-motion: reduce) { * { transition: none !important; scroll-behavior: auto !important; } }
` }));

const COP = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });

function el(tag, attrs = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos.flat()) {
    if (h === null || h === undefined || h === false) continue;
    n.append(h instanceof Node ? h : document.createTextNode(String(h)));
  }
  return n;
}

// ---------------------------------------------------------------- Íconos SVG
// Trazos simples dibujados por el equipo (24×24, línea de 2 px). Se ven igual en cualquier equipo, a diferencia de los emoji.
// Son decorativos (aria-hidden): el texto visible o el aria-label del botón es lo que lee el lector de pantalla.
const TRAZOS = {
  correo: ["M3 6h18v12H3z", "M3 7l9 6 9-6"],
  reloj: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M12 7v5l3 2"],
  bandera: ["M5 21V4", "M5 4h11l-2 4 2 4H5"],
  recargar: ["M20 11a8 8 0 1 0-2.3 5.7", "M20 4v7h-7"],
  documento: ["M6 3h8l4 4v14H6z", "M14 3v4h4", "M9 12h6", "M9 16h6"],
  recibo: ["M6 3h12v18l-3-2-3 2-3-2-3 2z", "M9 8h6", "M9 12h6"],
  dinero: ["M3 7h18v10H3z", "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", "M6 10v4", "M18 10v4"],
  alerta: ["M12 3l10 18H2z", "M12 10v4", "M12 17.5v.5"],
  telefono: ["M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z"],
  carrito: ["M3 4h2l2.4 11h11L21 7H6.2", "M9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2z", "M18 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2z"],
  chat: ["M4 5h16v11H9l-5 4z"],
  check: ["M5 12l5 5 9-10"],
  equis: ["M6 6l12 12", "M18 6L6 18"],
  punto: ["M12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z"],
  usuario: ["M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "M4 21a8 8 0 0 1 16 0"],
  trofeo: ["M8 4h8v5a4 4 0 0 1-8 0z", "M8 6H5a3 3 0 0 0 3 4", "M16 6h3a3 3 0 0 1-3 4", "M12 13v4", "M8 21h8"],
};
const NS_SVG = "http://www.w3.org/2000/svg";
function icono(nombre, clase = "w-5 h-5") {
  const svg = document.createElementNS(NS_SVG, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 2,
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false", class: "shrink-0 " + clase })) svg.setAttribute(k, v);
  for (const d of TRAZOS[nombre] || TRAZOS.punto) {
    const p = document.createElementNS(NS_SVG, "path");
    p.setAttribute("d", d);
    svg.append(p);
  }
  return svg;
}

// ---------------------------------------------------------------- Diálogos accesibles
// abrirDialogo(contenedor): lo muestra, lleva el foco adentro, cierra con Escape y devuelve el foco al botón que lo abrió.
const _dialogos = [];
function abrirDialogo(cont, { alCerrar } = {}) {
  _dialogos.push({ cont, origen: document.activeElement, alCerrar });
  cont.classList.remove("hidden");
  // Primero el campo marcado con autofocus, luego el primer campo del formulario visible y, si no hay, el primer botón.
  const visible = sel => [...cont.querySelectorAll(sel)].find(n => n.offsetParent !== null);
  const enfocable = visible("[autofocus]") || visible("input:not([type=hidden]), select, textarea") || visible("button");
  (enfocable || cont).focus();  // inmediato: con un retraso, lo que el usuario ya escribe podría caer en otro campo
}
function cerrarDialogo(cont) {
  const i = _dialogos.findIndex(d => d.cont === cont);
  if (i === -1) { cont.classList.add("hidden"); return; }
  const [d] = _dialogos.splice(i, 1);
  if (d.alCerrar) d.alCerrar(); else cont.classList.add("hidden");
  if (d.origen && document.contains(d.origen)) d.origen.focus();
}
document.addEventListener("keydown", e => {
  if (e.key !== "Escape" || !_dialogos.length) return;
  e.preventDefault();
  cerrarDialogo(_dialogos[_dialogos.length - 1].cont);
});
// Mantiene el Tab dentro del diálogo abierto (no se "escapa" a la página de atrás).
document.addEventListener("keydown", e => {
  if (e.key !== "Tab" || !_dialogos.length) return;
  const cont = _dialogos[_dialogos.length - 1].cont;
  const foco = [...cont.querySelectorAll("a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled]), [tabindex='0']")]
    .filter(n => n.offsetParent !== null);
  if (!foco.length) return;
  const [primero, ultimo] = [foco[0], foco[foco.length - 1]];
  if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus(); }
  else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus(); }
  else if (!cont.contains(document.activeElement)) { e.preventDefault(); primero.focus(); }
});

function botonCerrar(onclick, etiqueta = "Cerrar") {
  return el("button", { type: "button", class: "p-2 -m-2 rounded-lg text-slate-500 hover:text-marca-900 hover:bg-slate-100", "aria-label": etiqueta, onclick },
    icono("equis"));
}

function fechaHora(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });
}

function token() { return sessionStorage.getItem("cs_token"); }

async function api(ruta, { metodo = "GET", cuerpo, crudo = false, headers = {} } = {}) {
  const opciones = { method: metodo, headers: { ...headers } };
  if (token()) opciones.headers["Authorization"] = "Bearer " + token();
  if (cuerpo !== undefined) {
    if (cuerpo instanceof Blob) {
      opciones.body = cuerpo;
      opciones.headers["Content-Type"] = "application/octet-stream";
    } else {
      opciones.body = JSON.stringify(cuerpo);
      opciones.headers["Content-Type"] = "application/json";
    }
  }
  const r = await fetchHumano(ruta, opciones);
  if (r.status === 401 && location.pathname.includes("dashboard")) {
    sessionStorage.clear();
    location.href = "/login.html";
    throw new Error("Sesión vencida");
  }
  if (crudo) return r;
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(mensajeError(datos) || "Error " + r.status);
  return datos;
}

function mensajeError(datos) {
  if (!datos || !datos.detail) return "";
  if (typeof datos.detail === "string") return datos.detail;
  if (!Array.isArray(datos.detail)) return datos.detail.mensaje || "";
  return datos.detail.map(d => (d.msg || "").replace(/^Value error, /, "")).join(" · ");
}

// ---------------------------------------------------------------- Control de bots ("Soy humano")
// La API exige un pase de humano para cotizar, registrarse, iniciar sesión y usar el asistente. Si responde
// 403 "humano_requerido", se abre la verificación, se obtiene el pase (30 min) y la petición se repite sola.
// Con claves de Cloudflare Turnstile en el servidor se muestra su widget; sin ellas, una casilla propia.
const PASE_HUMANO = "cs_pase_humano";

function paseVigente() {
  try {
    const p = JSON.parse(sessionStorage.getItem(PASE_HUMANO) || "null");
    return p && p.vence > Date.now() + 60000 ? p.pase : null;
  } catch { return null; }
}

async function fetchHumano(ruta, opciones = {}) {
  const conPase = () => {
    const pase = paseVigente();
    return { ...opciones, headers: { ...(opciones.headers || {}), ...(pase ? { "X-Humano": pase } : {}) } };
  };
  const r = await fetch(ruta, conPase());
  if (r.status !== 403) return r;
  const d = await r.clone().json().catch(() => ({}));
  if (!d.detail || d.detail.codigo !== "humano_requerido") return r;
  await asegurarHumano();
  return fetch(ruta, conPase());
}

let _verificacionEnCurso = null;
function asegurarHumano() {
  if (paseVigente()) return Promise.resolve(paseVigente());
  if (_verificacionEnCurso) return _verificacionEnCurso;
  _verificacionEnCurso = new Promise((resolver, rechazar) => mostrarVerificacion(resolver, rechazar))
    .finally(() => { _verificacionEnCurso = null; });
  return _verificacionEnCurso;
}

function cargarTurnstile() {
  if (window.turnstile) return Promise.resolve();
  return new Promise((ok, falla) => {
    const s = el("script", { src: "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit", async: true });
    s.onload = ok; s.onerror = () => falla(new Error("No se pudo cargar la verificación de Cloudflare"));
    document.head.append(s);
  });
}

async function mostrarVerificacion(resolver, rechazar) {
  let cfg;
  try { cfg = await (await fetch("/api/antibot/config", { cache: "no-store" })).json(); }
  catch { return rechazar(new Error("No se pudo iniciar la verificación")); }
  const abierta = Date.now();
  let tokenTurnstile = null;
  const errorTxt = el("p", { class: "hidden text-sm text-red-700", role: "alert" });
  // Trampa: campo fuera de la vista que una persona no ve ni llena (los bots suelen llenar todo).
  const trampa = el("input", { type: "text", name: "sitio_web", tabindex: "-1", autocomplete: "off", "aria-hidden": "true",
    style: "position:absolute;left:-10000px;width:1px;height:1px;opacity:0" });
  const casilla = el("input", { type: "checkbox", id: "soy-humano", class: "w-5 h-5 accent-marca-900" });
  const zonaTurnstile = el("div", { class: "min-h-[65px]" });
  const continuar = el("button", { type: "submit", class: "w-full bg-marca-900 text-white rounded-lg py-2.5 font-medium hover:bg-marca-700 disabled:opacity-50", disabled: true }, "Continuar");
  const cuerpo = cfg.modo === "turnstile"
    ? zonaTurnstile
    : el("label", { for: "soy-humano", class: "flex items-center gap-3 border border-slate-300 rounded-lg p-3 cursor-pointer" },
        casilla, el("span", { class: "font-medium" }, "Soy humano"));
  const form = el("form", { class: "bg-white rounded-xl shadow-xl w-full max-w-sm p-6 space-y-4 relative" },
    el("div", { class: "flex justify-between items-start" },
      el("h2", { class: "font-semibold text-lg text-marca-900", id: "titulo-humano" }, "Verificación rápida"),
      botonCerrar(() => cerrar(new Error("Verificación cancelada")))),
    el("p", { class: "text-sm text-slate-600" }, "Para proteger el sitio de programas automáticos, confirma que eres una persona."),
    cuerpo, trampa, errorTxt, continuar);
  const capa = el("div", { class: "fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4", role: "dialog",
    "aria-modal": "true", "aria-labelledby": "titulo-humano" }, form);
  document.body.append(capa);
  let terminado = false;
  function cerrar(error, pase) {
    if (terminado) return;
    terminado = true;
    cerrarDialogo(capa);
    capa.remove();
    error ? rechazar(error) : resolver(pase);
  }
  abrirDialogo(capa, { alCerrar: () => cerrar(new Error("Verificación cancelada")) });
  casilla.addEventListener("change", () => { continuar.disabled = !casilla.checked; });
  if (cfg.modo === "turnstile") {
    try {
      await cargarTurnstile();
      window.turnstile.render(zonaTurnstile, { sitekey: cfg.sitekey, language: "es",
        callback: t => { tokenTurnstile = t; continuar.disabled = false; },
        "expired-callback": () => { tokenTurnstile = null; continuar.disabled = true; } });
    } catch (e) { errorTxt.textContent = e.message; errorTxt.classList.remove("hidden"); }
  }
  form.addEventListener("submit", async ev => {
    ev.preventDefault();
    const espera = (cfg.min_ms || 0) - (Date.now() - abierta);
    continuar.disabled = true; continuar.textContent = "Verificando…";
    if (espera > 0) await new Promise(r => setTimeout(r, espera));
    try {
      const r = await fetch("/api/antibot/verificar", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ desafio: cfg.desafio, casilla: casilla.checked, turnstile: tokenTurnstile, trampa: trampa.value || null }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensajeError(d) || "No pudimos verificar que eres humano");
      sessionStorage.setItem(PASE_HUMANO, JSON.stringify({ pase: d.pase, vence: Date.now() + d.expira_en_s * 1000 }));
      cerrar(null, d.pase);
    } catch (e) {
      errorTxt.textContent = e.message; errorTxt.classList.remove("hidden");
      continuar.textContent = "Continuar"; continuar.disabled = cfg.modo === "turnstile" ? !tokenTurnstile : !casilla.checked;
      if (cfg.modo === "turnstile" && window.turnstile) { window.turnstile.reset(zonaTurnstile); tokenTurnstile = null; }
    }
  });
}

// Avisos apilados (no se tapan entre sí). En celular van arriba para no cubrir los botones del carrito.
function aviso(texto, tipo = "ok") {
  let pila = document.getElementById("avisos");
  if (!pila) {
    pila = el("div", { id: "avisos", class: "fixed z-50 inset-x-4 top-4 sm:inset-x-auto sm:top-auto sm:bottom-4 sm:right-4 flex flex-col gap-2 items-stretch sm:items-end pointer-events-none",
      "aria-live": "polite" });
    document.body.append(pila);
  }
  const error = tipo !== "ok";
  const n = el("div", { class: `${error ? "bg-red-700" : "bg-emerald-700"} text-white px-4 py-3 rounded-lg shadow-lg sm:max-w-sm text-sm flex gap-2 items-start pointer-events-auto`,
    role: error ? "alert" : "status" }, icono(error ? "alerta" : "check", "w-5 h-5"), el("span", {}, texto));
  pila.append(n);
  setTimeout(() => n.remove(), 4500);
}
