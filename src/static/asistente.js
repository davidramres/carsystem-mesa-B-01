// Widget del asistente con IA (portal de clientes). Usa el(), COP y las funciones del carrito de index.html.
(function () {
  const HIST = "cs_chat";
  const historial = () => JSON.parse(sessionStorage.getItem(HIST) || "[]");
  const guardar = h => sessionStorage.setItem(HIST, JSON.stringify(h.slice(-12)));

  const lista = el("div", { class: "flex-1 overflow-y-auto p-3 space-y-3 text-sm", "aria-live": "polite" });
  const entrada = el("input", { class: "flex-1 border rounded-lg px-3 py-2 text-sm", maxlength: 500,
    placeholder: "Ej.: pastillas para Mazda 3 2018", "aria-label": "Escribe tu pregunta" });
  const enviar = el("button", { class: "bg-marca-900 text-white rounded-lg px-3 text-sm hover:bg-marca-700 disabled:opacity-50" }, "Enviar");
  const cerrarPanel = () => cerrarDialogo(panel);
  const panel = el("section", { id: "asistente", class: "hidden fixed bottom-20 right-4 z-30 w-[min(24rem,calc(100vw-2rem))] h-[min(32rem,calc(100vh-6rem))] bg-white rounded-xl shadow-2xl flex flex-col border",
    role: "dialog", "aria-label": "Asistente Carsystem" },
    el("header", { class: "bg-marca-900 text-white rounded-t-xl px-4 py-3 flex justify-between items-center" },
      el("div", {}, el("p", { class: "font-semibold" }, "Asistente Carsystem"),
        el("p", { class: "text-[11px] text-marca-100" }, "Con IA · consulta existencias reales · no da precios")),
      el("button", { type: "button", class: "p-2 -m-2 rounded-lg text-marca-100 hover:text-white hover:bg-marca-800", "aria-label": "Cerrar asistente", onclick: cerrarPanel }, icono("equis"))),
    lista,
    el("form", { class: "border-t p-2 flex gap-2", onsubmit: e => { e.preventDefault(); preguntar(); } }, entrada, enviar));
  // Antes "💬 ¿Te ayudo?" (emoji): ahora ícono SVG + texto.
  const boton = el("button", { type: "button", "aria-controls": "asistente", "aria-haspopup": "dialog",
    class: "fixed bottom-4 right-4 z-30 flex items-center gap-2 bg-acento-600 hover:bg-acento-500 text-marca-950 font-semibold rounded-full shadow-lg px-5 py-3",
    onclick: () => panel.classList.contains("hidden") ? abrirDialogo(panel) : cerrarPanel() }, icono("chat"), "¿Te ayudo?");
  document.body.append(panel, boton);

  function burbuja(rol, texto, extra = []) {
    const propia = rol === "cliente";
    return el("div", { class: "flex " + (propia ? "justify-end" : "justify-start") },
      el("div", { class: "max-w-[85%] rounded-xl px-3 py-2 " + (propia ? "bg-marca-900 text-white" : "bg-slate-100") }, texto, ...extra));
  }

  function tarjetaProducto(p) {
    return el("div", { class: "mt-2 bg-white border rounded-lg p-2 text-xs" },
      el("p", { class: "font-semibold" }, `${p.producto} · ${p.marca}`),
      el("p", { class: "text-slate-600" }, `${p.sku} · lista ${COP.format(p.precio_lista)} · `,
        p.disponible ? el("span", { class: "text-emerald-800" }, `${p.existencias} disponibles`)
                     : el("span", {}, `bajo pedido (~${p.tiempo_reposicion_dias} días)`)),
      el("div", { class: "flex gap-2 mt-1" },
        el("button", { type: "button", class: "border border-marca-900 text-marca-900 rounded px-2 py-0.5", "aria-label": `Agregar ${p.producto} al carrito`, onclick: () => agregarAlCarrito(p) }, "+ Carrito"),
        el("button", { type: "button", class: "bg-marca-900 text-white rounded px-2 py-0.5", "aria-label": `Cotizar ${p.producto}`,
          onclick: () => { cerrarPanel(); abrirModal(p); } }, "Cotizar")));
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
        ultima.derivar_a_vendedor ? el("p", { class: "mt-2 text-xs text-acento-700" }, "Un vendedor puede ayudarte: usa «Cotizar» y te responde por correo.") : null,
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
