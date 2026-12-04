// Lógica de cuenta.html (fuera del HTML para que la CSP no necesite 'unsafe-inline' en scripts).
const TOKEN = "cs_cliente_token";
const volver = new URLSearchParams(location.search).get("volver");
const tok = () => localStorage.getItem(TOKEN);
document.getElementById("ico-carrito").replaceWith(icono("carrito"));

async function apiCliente(ruta, opciones = {}) {
  const headers = { "Content-Type": "application/json" };
  if (tok()) headers.Authorization = "Bearer " + tok();
  const r = await fetchHumano(ruta, { ...opciones, headers });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && tok()) { localStorage.removeItem(TOKEN); pintar(); throw new Error("Tu sesión venció"); }
  if (!r.ok) throw new Error(mensajeError(d) || "Error " + r.status);
  return d;
}

function entrar(token) {
  localStorage.setItem(TOKEN, token);
  if (volver === "carrito") location.href = "/?carrito=1";
  else pintar();
}

function campo(etiqueta, attrs) {
  return el("label", { class: "block text-sm" }, etiqueta, el("input", { class: "mt-1 w-full border rounded-lg px-3 py-2", ...attrs }));
}

function vistaAcceso() {
  const err = el("p", { class: "hidden text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg p-3", role: "alert" });
  const mostrarError = e => { err.textContent = e.message; err.classList.remove("hidden"); };
  const login = el("form", { class: "bg-white rounded-xl shadow-sm p-6 space-y-3" },
    el("h2", { class: "font-semibold text-lg" }, "Ya tengo cuenta"),
    campo("Correo", { name: "email", type: "email", required: true, autocomplete: "username" }),
    campo("Contraseña", { name: "password", type: "password", required: true, autocomplete: "current-password" }),
    el("div", { id: "captcha-cliente", class: "space-y-1" }),
    el("button", { class: "w-full bg-marca-900 text-white rounded-lg py-2 font-medium hover:bg-marca-700" }, "Ingresar"));
  const captchaListo = montarCaptcha(login.querySelector("#captcha-cliente"));
  login.onsubmit = async e => {
    e.preventDefault();
    const cap = await captchaListo;
    try {
      const r = await apiCliente("/api/clientes/login", { method: "POST", body: JSON.stringify({ email: login.email.value, password: login.password.value, ...cap.datos() }) });
      entrar(r.access_token);
    } catch (x) { mostrarError(x); cap.renovar(); }
  };
  const registro = el("form", { class: "bg-white rounded-xl shadow-sm p-6 space-y-3" },
    el("h2", { class: "font-semibold text-lg" }, "Crear cuenta"),
    campo("Nombre o razón social", { name: "nombre", required: true, minlength: 2, maxlength: 80 }),
    campo("Correo", { name: "correo", type: "email", required: true, maxlength: 120, autocomplete: "email" }),
    campo("Contraseña (mín. 10, letras y números)", { name: "password", type: "password", required: true, minlength: 10, autocomplete: "new-password" }),
    el("label", { class: "block text-sm" }, "Tipo de cliente",
      el("select", { name: "tipo_cliente", class: "mt-1 w-full border rounded-lg px-2 py-2" },
        el("option", { value: "particular" }, "Particular"), el("option", { value: "taller_recurrente" }, "Taller recurrente (contado)"),
        el("option", { value: "taller_credito" }, "Taller con crédito"))),
    el("label", { class: "flex gap-2 text-sm items-start" }, el("input", { type: "checkbox", name: "ley", required: true, class: "mt-1 h-4 w-4 accent-marca-900" }),
      el("span", {}, el("strong", {}, "Obligatorio. "), "Autorizo el tratamiento de mis datos personales para gestionar mis cotizaciones y compras (Ley 1581 de 2012), según la ",
        el("a", { href: "/privacidad.html", target: "_blank", rel: "noopener", class: "underline font-medium" }, "política de tratamiento de datos"), ".")),
    el("label", { class: "flex gap-2 text-sm items-start" }, el("input", { type: "checkbox", name: "seguimiento", class: "mt-1 h-4 w-4 accent-marca-900" }),
      el("span", {}, "Opcional. Acepto máximo 2 mensajes de seguimiento por cotización; puedo darme de baja cuando quiera.")),
    el("div", { id: "captcha-registro", class: "space-y-1" }),
    el("button", { class: "w-full bg-acento-600 text-marca-950 font-semibold rounded-lg py-2 hover:bg-acento-500" }, "Crear cuenta"));
  const captchaRegistro = montarCaptcha(registro.querySelector("#captcha-registro"));
  registro.onsubmit = async e => {
    e.preventDefault();
    const f = registro;
    const cap = await captchaRegistro;
    try {
      const r = await apiCliente("/api/clientes/registro", { method: "POST", body: JSON.stringify({
        nombre: f.nombre.value, correo: f.correo.value, password: f.password.value, tipo_cliente: f.tipo_cliente.value,
        acepta_ley_1581: f.ley.checked, autoriza_seguimiento: f.seguimiento.checked, ...cap.datos() }) });
      entrar(r.access_token);
    } catch (x) { mostrarError(x); cap.renovar(); }
  };
  document.getElementById("vista").replaceChildren(
    el("h1", { class: "text-2xl font-bold mb-1" }, "Mi cuenta"),
    el("p", { class: "text-slate-600 mb-6" }, volver === "carrito" ? "Ingresa o crea tu cuenta para cotizar tu carrito." : "Cotiza varios repuestos a la vez y consulta tus cotizaciones."),
    err, el("div", { class: "grid md:grid-cols-2 gap-6 mt-2" }, login, registro));
}

// Tiempos que registra el servidor: recepción, generación y primera respuesta enviada (o espera del asesor).
function duracion(s) {
  if (s === null || s === undefined) return "—";
  return s < 1 ? `${Math.max(1, Math.round(s * 1000))} ms` : s < 90 ? `${s.toFixed(1)} s` : s < 5400 ? `${(s / 60).toFixed(1)} min` : `${(s / 3600).toFixed(1)} h`;
}
function tiemposCliente(c) {
  const lineas = [`Recibida ${fechaHora(c.fecha_solicitud)}`];
  if (c.segundos_respuesta != null) lineas.push(`Generada en ${duracion(c.segundos_respuesta)}`);
  if (c.segundos_primer_envio != null) lineas.push(`Enviada en ${duracion(c.segundos_primer_envio)}${c.estado_envio_cliente === "simulado" ? " (envío simulado)" : ""}`);
  else if (c.estado === "pendiente_asesor") lineas.push(`Pendiente de asesor hace ${duracion((Date.now() - new Date(c.fecha_solicitud)) / 1000)}`);
  else if (c.estado_envio_cliente === "error") lineas.push("Envío con error; un vendedor lo revisará");
  return lineas.map(t => el("span", { class: "block" }, t));
}

const ETIQUETA_TIPO = { particular: "Particular", taller_recurrente: "Taller recurrente", taller_credito: "Taller con crédito" };

async function vistaCuenta() {
  const [yo, cotizaciones] = await Promise.all([apiCliente("/api/clientes/yo"), apiCliente("/api/clientes/mis-cotizaciones")]);
  const toggle = el("input", { type: "checkbox", checked: yo.autoriza_seguimiento, class: "mt-1 h-4 w-4 accent-marca-900" });
  toggle.onchange = async () => {
    try { await apiCliente("/api/clientes/seguimiento", { method: "PUT", body: JSON.stringify({ autoriza: toggle.checked }) });
          aviso(toggle.checked ? "Seguimiento activado" : "Te diste de baja del seguimiento"); }
    catch (e) { aviso(e.message, "error"); toggle.checked = !toggle.checked; }
  };
  const filas = cotizaciones.map(c => el("tr", {},
    el("td", { class: "px-3 py-2 border-t" }, c.codigo, c.carrito_id ? el("span", { class: "block text-xs text-slate-600" }, "Carrito " + c.carrito_id) : null),
    el("td", { class: "px-3 py-2 border-t" }, `${c.producto} × ${c.cantidad}`),
    el("td", { class: "px-3 py-2 border-t" }, c.total ? COP.format(c.total) : "—"),
    el("td", { class: "px-3 py-2 border-t" }, c.estado_cliente),
    el("td", { class: "px-3 py-2 border-t text-xs" }, tiemposCliente(c)),
    el("td", { class: "px-3 py-2 border-t" }, fechaHora(c.vigencia_hasta)),
    el("td", { class: "px-3 py-2 border-t text-xs text-slate-600 max-w-xs" }, c.respuesta_final || "")));
  document.getElementById("vista").replaceChildren(
    el("div", { class: "flex justify-between items-start gap-3 mb-6" },
      el("div", {}, el("h1", { class: "text-2xl font-bold" }, "Hola, " + yo.nombre),
        el("p", { class: "text-slate-600 text-sm break-all" }, `${yo.correo} · ${ETIQUETA_TIPO[yo.tipo_cliente]}`)),
      el("button", { type: "button", class: "shrink-0 border border-slate-300 rounded-lg px-3 py-1.5 text-sm hover:bg-slate-100", onclick: () => { localStorage.removeItem(TOKEN); pintar(); } }, "Cerrar sesión")),
    el("section", { class: "bg-white rounded-xl shadow-sm p-5 mb-6" },
      el("h2", { class: "font-semibold mb-2" }, "Privacidad y mensajes"),
      el("p", { class: "text-sm text-slate-600" }, "Aceptaste el tratamiento de datos (Ley 1581) el " + fechaHora(yo.fecha_consentimiento) + "."),
      el("label", { class: "flex gap-2 text-sm mt-2 items-start" }, toggle, el("span", {}, "Recibir máximo 2 mensajes de seguimiento por cotización."))),
    el("section", {},
      el("div", { class: "flex justify-between items-center mb-2" }, el("h2", { class: "font-semibold" }, "Mis cotizaciones"),
        el("a", { href: "/?carrito=1", class: "text-sm underline font-medium" }, "Ir al carrito")),
      el("div", { class: "overflow-x-auto bg-white rounded-xl shadow-sm" },
        el("table", { class: "min-w-full text-sm" },
          el("thead", { class: "bg-slate-50 text-left text-slate-600" }, el("tr", {}, ["Código", "Producto", "Total", "Estado", "Tiempos", "Vigencia", "Mensaje del vendedor"].map(h => el("th", { scope: "col", class: "px-3 py-2 font-medium" }, h)))),
          el("tbody", {}, filas.length ? filas : [el("tr", {}, el("td", { class: "px-3 py-6 text-slate-500", colspan: 7 }, "Aún no tienes cotizaciones."))])))));
}

function pintar() { (tok() ? vistaCuenta() : Promise.resolve(vistaAcceso())).catch(e => aviso(e.message, "error")); }
pintar();
