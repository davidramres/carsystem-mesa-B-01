// Lógica de login.html (fuera del HTML para que la CSP no necesite 'unsafe-inline' en scripts).
const captchaListo = montarCaptcha(document.getElementById("captcha"));
document.getElementById("login").addEventListener("submit", async ev => {
  ev.preventDefault();
  const f = ev.target;
  const btn = document.getElementById("btn-ingresar");
  btn.disabled = true; btn.textContent = "Ingresando…";
  const cap = await captchaListo;
  try {
    const r = await api("/api/auth/login", { metodo: "POST", cuerpo: { email: f.email.value, password: f.password.value, ...cap.datos() } });
    sessionStorage.setItem("cs_token", r.access_token);
    sessionStorage.setItem("cs_rol", r.rol);
    sessionStorage.setItem("cs_email", r.email);
    location.href = "/dashboard.html";
  } catch (e) {
    const err = document.getElementById("error");
    err.textContent = e.message; err.classList.remove("hidden");
    btn.disabled = false; btn.textContent = "Ingresar";
    cap.renovar();  // el desafío ya se consumió en el servidor
  }
});
