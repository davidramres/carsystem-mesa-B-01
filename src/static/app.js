// Utilidades compartidas. Todo el texto que viene de la API se inserta con textContent (sin innerHTML).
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
  const r = await fetch(ruta, opciones);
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
  return datos.detail.map(d => (d.msg || "").replace(/^Value error, /, "")).join(" · ");
}

function aviso(texto, tipo = "ok") {
  const colores = tipo === "ok" ? "bg-emerald-600" : "bg-red-600";
  const n = el("div", { class: `fixed bottom-4 right-4 z-50 ${colores} text-white px-4 py-3 rounded-lg shadow-lg max-w-sm text-sm`, role: "status" }, texto);
  document.body.append(n);
  setTimeout(() => n.remove(), 4500);
}
