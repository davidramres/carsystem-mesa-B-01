// CAPTCHA del ingreso (equipo y clientes). La validación real ocurre en la API (src/captcha.py):
// el desafío caduca y es de un solo uso, por eso se pide uno nuevo después de cada intento.
// Requiere app.js (función el). Uso:
//   const cap = await montarCaptcha(contenedor);   // dibuja el desafío local o el widget de Turnstile
//   cuerpo = { email, password, ...cap.datos() };  // agrega captcha_id + captcha_respuesta (o captcha_token)
//   cap.renovar();                                 // tras un error
async function montarCaptcha(contenedor) {
  const cfg = await fetch("/api/auth/captcha/config").then(r => r.json());

  if (cfg.proveedor === "turnstile") {
    const widget = el("div", { class: "cf-turnstile", "data-sitekey": cfg.site_key || "" });
    contenedor.replaceChildren(widget);
    if (!document.querySelector("script[data-turnstile]")) {
      document.head.append(el("script", {
        src: "https://challenges.cloudflare.com/turnstile/v0/api.js", async: true, defer: true, "data-turnstile": "1",
      }));
    }
    return {
      datos: () => ({ captcha_token: (contenedor.querySelector("[name='cf-turnstile-response']") || {}).value || "" }),
      renovar: () => { if (window.turnstile) window.turnstile.reset(widget); },
    };
  }

  let id = null;
  const img = el("img", { alt: "Desafío: resuelva la suma", width: "180", height: "56", class: "rounded-lg border" });
  const respuesta = el("input", {
    name: "captcha_respuesta", inputmode: "numeric", maxlength: "4", required: true, autocomplete: "off",
    class: "mt-1 w-full border rounded-lg px-3 py-2",
  });
  const vence = el("p", { class: "text-xs text-slate-500" });
  async function renovar() {
    const c = await fetch("/api/auth/captcha").then(r => r.json());
    id = c.captcha_id;
    img.src = c.imagen;
    respuesta.value = "";
    vence.textContent = "Vence a las " + new Date(c.expira_en).toLocaleTimeString("es-CO") + " · un solo uso";
  }
  contenedor.replaceChildren(
    el("p", { class: "text-sm" }, "Verificación"),
    el("div", { class: "flex items-center gap-2" }, img,
      el("button", { type: "button", class: "border rounded-lg px-3 py-2 text-sm", title: "Otro desafío", onclick: renovar }, "↻")),
    el("label", { class: "block text-sm" }, "Resultado de la suma", respuesta),
    vence);
  await renovar();
  return { datos: () => ({ captcha_id: id, captcha_respuesta: respuesta.value.trim() }), renovar };
}
