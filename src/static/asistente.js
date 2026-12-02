// Widget del asistente con IA (portal de clientes). Usa el(), COP y las funciones del carrito de index.html.
(function () {
  const HIST = "cs_chat";
  const historial = () => JSON.parse(sessionStorage.getItem(HIST) || "[]");
  const guardar = h => sessionStorage.setItem(HIST, JSON.stringify(h.slice(-12)));

  const lista = el("div", { class: "flex-1 overflow-y-auto p-3 space-y-3 text-sm", "aria-live": "polite" });
  const entrada = el("input", { class: "flex-1 border rounded-lg px-3 py-2 text-sm", maxlength: 500,
    placeholder: "Ej.: pastillas para Mazda 3 2018", "aria-label": "Escribe tu pregunta" });
  const enviar = el("button", { class: "bg-slate-900 text-white rounded-lg px-3 text-sm" }, "Enviar");
  const panel = el("section", { class: "hidden fixed bottom-20 right-4 z-30 w-[min(24rem,calc(100vw-2rem))] h-[min(32rem,calc(100vh-6rem))] bg-white rounded-xl shadow-2xl flex flex-col border",
    role: "dialog", "aria-label": "Asistente Carsystem" },
    el("header", { class: "bg-slate-900 text-white rounded-t-xl px-4 py-3 flex justify-between items-center" },
      el("div", {}, el("p", { class: "font-semibold" }, "Asistente Carsystem"),
        el("p", { class: "text-[11px] text-slate-300" }, "Con IA · consulta existencias reales · no da precios")),
      el("button", { class: "text-xl", "aria-label": "Cerrar", onclick: () => panel.classList.add("hidden") }, "×")),
    lista,
    el("form", { class: "border-t p-2 flex gap-2", onsubmit: e => { e.preventDefault(); preguntar(); } }, entrada, enviar));
  const boton = el("button", { class: "fixed bottom-4 right-4 z-30 bg-amber-500 hover:bg-amber-400 text-slate-900 font-semibold rounded-full shadow-lg px-5 py-3",
    onclick: () => { panel.classList.toggle("hidden"); entrada.focus(); } }, "💬 ¿Te ayudo?");
  document.body.append(panel, boton);

  function burbuja(rol, texto, extra = []) {
    const propia = rol === "cliente";
    return el("div", { class: "flex " + (propia ? "justify-end" : "justify-start") },
      el("div", { class: "max-w-[85%] rounded-xl px-3 py-2 " + (propia ? "bg-slate-900 text-white" : "bg-slate-100") }, texto, ...extra));
  }

  function tarjetaProducto(p) {
    return el("div", { class: "mt-2 bg-white border rounded-lg p-2 text-xs" },
      el("p", { class: "font-semibold" }, `${p.producto} · ${p.marca}`),
      el("p", { class: "text-slate-500" }, `${p.sku} · lista ${COP.format(p.precio_lista)} · `,
        p.disponible ? el("span", { class: "text-emerald-700" }, `${p.existencias} disponibles`)
                     : el("span", {}, `bajo pedido (~${p.tiempo_reposicion_dias} días)`)),
      el("div", { class: "flex gap-2 mt-1" },
        el("button", { class: "border rounded px-2 py-0.5", onclick: () => agregarAlCarrito(p) }, "+ Carrito"),
        el("button", { class: "bg-slate-900 text-white rounded px-2 py-0.5", onclick: () => abrirModal(p) }, "Cotizar")));
  }

  function pintar(ultima) {
    const h = historial();
    if (!h.length) {
      lista.replaceChildren(burbuja("asistente", "¡Hola! Te ayudo a encontrar el repuesto para tu vehículo, ver si hay existencias y resolver dudas de garantía o entregas. ¿Qué necesitas?"));
      return;
    }
    lista.replaceChildren(...h.map((m, i) => burbuja(m.rol, m.texto,
      i === h.length - 1 && ultima ? [
        ...(ultima.productos || []).map(tarjetaProducto),
        ultima.derivar_a_vendedor ? el("p", { class: "mt-2 text-xs text-amber-800" }, "Un vendedor puede ayudarte: usa «Cotizar» y te responde por correo.") : null,
      ] : [])));
    lista.scrollTop = lista.scrollHeight;
  }

  async function preguntar() {
    const texto = entrada.value.trim();
    if (!texto) return;
    const h = historial();
    h.push({ rol: "cliente", texto });
    guardar(h); entrada.value = ""; enviar.disabled = true;
    pintar();
    lista.append(burbuja("asistente", "Escribiendo…"));
    try {
      const d = await api("/api/asistente/chat", { metodo: "POST", cuerpo: { mensajes: historial() } });
      const h2 = historial(); h2.push({ rol: "asistente", texto: d.respuesta }); guardar(h2);
      pintar(d);
    } catch (e) {
      pintar();
      lista.append(burbuja("asistente", "No pude responder: " + e.message));
    } finally { enviar.disabled = false; entrada.focus(); }
  }

  pintar();
})();
