"""Genera docs/negocio_para_firmar.pdf desde docs/negocio.md (logo y espacio para la firma a mano de los seis).

    pip install markdown            # una vez (no hace falta para correr la API)
    python tools/negocio_pdf.py     # lo imprime a PDF con Edge o Chrome

Se imprime, cada integrante firma a mano y la copia escaneada se guarda como docs/negocio_firmado.pdf.
"""
import base64, re, shutil, subprocess, sys
from pathlib import Path

import markdown

repo = Path(__file__).resolve().parents[1]
out = repo / "docs" / "negocio_para_firmar.html"
pdf = repo / "docs" / "negocio_para_firmar.pdf"
logo = "data:image/png;base64," + base64.b64encode((repo / "src/static/img/logo_carsystem.png").read_bytes()).decode()

md = (repo / "docs/negocio.md").read_text(encoding="utf-8")
md = md.split("\n", 1)[1]                                 # el título va en el encabezado
md = re.sub(r"^>.*\n(>.*\n)*\n?", "", md, count=1, flags=re.M)  # la nota inicial es para el repositorio

# La tabla de firmas del .md se reemplaza por una con espacio para firmar a mano.
filas = re.findall(r"^\| ([^|]+) \| ([^|]+) \| Aprobado[^|]*\| [^|]+\|$", md, flags=re.M)
md = re.sub(r"^\| Frente \| Responsable \|.*(\n\|.*)*", "@@FIRMAS@@", md, flags=re.M)
firmas = "".join(f"<tr><td>{f.strip()}</td><td>{r.strip()}</td><td></td><td></td></tr>" for f, r in filas)
tabla = ('<h2>Firmas</h2><p class="nota">Aprobamos el informe y sus recomendaciones.</p>'
         '<table class="firmas"><tr><th>Frente</th><th>Integrante</th><th style="width:55mm">Firma</th>'
         f'<th style="width:24mm">Fecha</th></tr>{firmas}</table>')
body = markdown.markdown(md, extensions=["tables", "sane_lists"]).replace("<p>@@FIRMAS@@</p>", tabla)

html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Informe de negocio · Carsystem 360</title>
<style>
@page {{ size: A4; margin: 12mm 13mm; }}
body {{ font-family: 'Segoe UI', Arial, sans-serif; font-size: 8.6pt; color: #1e293b; line-height: 1.3; }}
.enc {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 2px solid #d4a017;
        padding-bottom: 1.5mm; margin-bottom: 2mm; }}
.enc img {{ height: 13mm; }} .enc div {{ text-align: right; color: #0b2545; }}
.enc b {{ font-size: 13pt; display: block; }}
h2 {{ color: #0b2545; border-left: 4px solid #d4a017; padding-left: 2mm; font-size: 10.5pt; margin: 3mm 0 1.5mm;
      page-break-after: avoid; }}
p, ul {{ margin: 1mm 0; }} ul {{ padding-left: 5mm; }}
table {{ border-collapse: collapse; width: 100%; margin: 1.5mm 0; page-break-inside: avoid; }}
th {{ background: #0b2545; color: #fff; text-align: left; }}
th, td {{ border: 1px solid #cbd5e1; padding: 0.8mm 1.5mm; vertical-align: top; }}
tr:nth-child(even) td {{ background: #f1f5f9; }}
code {{ background: #f1f5f9; font-size: 7.8pt; }}
.firmas td {{ height: 12mm; vertical-align: middle; background: #fff !important; font-size: 9pt; }}
.nota {{ color: #475569; }}
</style></head><body>
<div class="enc"><img src="{logo}" alt="Carsystem"><div><b>Informe de negocio</b>Carsystem 360 · Bootcamp 2 · mesa B-01 ·
3 de diciembre de 2026</div></div>
{body}</body></html>"""
out.write_text(html, encoding="utf-8")
navegadores = [r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
               r"C:/Program Files/Google/Chrome/Application/chrome.exe",
               shutil.which("msedge") or "", shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
nav = next((n for n in navegadores if n and Path(n).exists()), None)
if not nav:
    sys.exit(f"Sin Edge ni Chrome: abre {out} en el navegador e imprime a PDF.")
subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", out.as_uri()],
               check=True, capture_output=True)
out.unlink()
print(f"{pdf.relative_to(repo)}: {pdf.stat().st_size // 1024} KB, {len(filas)} firmas")
