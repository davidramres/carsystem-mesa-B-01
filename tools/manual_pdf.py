"""Genera docs/manual_usuario.pdf desde docs/manual_usuario.md (portada con logo, capturas incrustadas).

    pip install markdown            # una vez (no hace falta para correr la API)
    python tools/manual_pdf.py      # deja docs/manual_usuario.html y lo imprime a PDF con Edge o Chrome

Correr después de cambiar el manual o sus capturas.
"""
import base64, re, shutil, subprocess, sys
from pathlib import Path

import markdown

repo = Path(__file__).resolve().parents[1]
out = repo / "docs" / "manual_usuario.html"
logo_p = repo / "src" / "static" / "img" / "logo_carsystem.png"
def b64(p):
    ext = p.suffix.lower().lstrip('.'); ext = 'jpeg' if ext == 'jpg' else ext
    return f"data:image/{ext};base64," + base64.b64encode(p.read_bytes()).decode()
logo = b64(logo_p)
md = (repo / 'docs/manual_usuario.md').read_text(encoding='utf-8')
md = md.split('\n', 1)[1]  # quita el título (va en la portada)
version = re.search(r'^Versión.*$', md, flags=re.M).group(0).split(' (')[0]  # "Versión 1.1 · diciembre de 2026"
md = re.sub(r'^Versión.*\n', '', md, count=1, flags=re.M)
md = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', lambda m: f'<figure><img src="{b64(repo/"docs"/m.group(2))}" alt="{m.group(1)}"><figcaption>{m.group(1)}</figcaption></figure>', md)
lines=md.split('\n'); fixed=[]
for l in lines:
    es_lista = bool(re.match(r'\s*(- |\d+\. )', l))
    if es_lista and fixed and fixed[-1].strip() and not re.match(r'\s*(- |\d+\. )', fixed[-1]) and not fixed[-1].startswith(' '): fixed.append('')
    if re.match(r'   - ', l): l = '    ' + l.lstrip()
    fixed.append(l)
md='\n'.join(fixed)
body = markdown.markdown(md, extensions=['tables', 'toc', 'sane_lists'])
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Manual de usuario · Carsystem 360</title>
<style>
@page {{ size: A4; margin: 18mm 16mm 18mm 16mm; }}
body {{ font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; color: #1e293b; line-height: 1.45; }}
.portada {{ height: 255mm; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; page-break-after: always; }}
.portada img {{ width: 95mm; }}
.portada h1 {{ font-size: 30pt; color: #0b2545; margin: 14mm 0 2mm; }}
.portada .sub {{ font-size: 14pt; color: #d4a017; font-weight: 600; }}
.portada .meta {{ margin-top: 30mm; color: #475569; font-size: 11pt; }}
.barra {{ height: 4mm; width: 120mm; background: linear-gradient(90deg,#0b2545,#d4a017); border-radius: 2mm; margin-top: 8mm; }}
.enc {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 2px solid #d4a017; padding-bottom: 2mm; margin-bottom: 4mm; }}
.enc img {{ height: 12mm; }} .enc span {{ color: #0b2545; font-weight: 600; }}
h2 {{ color: #0b2545; border-left: 5px solid #d4a017; padding-left: 3mm; margin-top: 8mm; page-break-after: avoid; }}
h3 {{ color: #13315c; page-break-after: avoid; }}
h2 + *, h3 + * {{ page-break-before: avoid; }}
hr {{ border: 0; page-break-after: always; }}
table {{ border-collapse: collapse; width: 100%; margin: 3mm 0; font-size: 9.5pt; page-break-inside: avoid; }}
th {{ background: #0b2545; color: #fff; text-align: left; }}
th, td {{ border: 1px solid #cbd5e1; padding: 1.5mm 2mm; vertical-align: top; }}
tr:nth-child(even) td {{ background: #f1f5f9; }}
code {{ background: #f1f5f9; padding: 0 1mm; border-radius: 1mm; font-size: 9pt; }}
blockquote {{ border-left: 4px solid #d4a017; background: #fffbeb; margin: 3mm 0; padding: 2mm 4mm; }}
figure {{ margin: 4mm 0; text-align: center; page-break-inside: avoid; }}
figure img {{ max-width: 100%; max-height: 120mm; border: 1px solid #cbd5e1; border-radius: 2mm; }}
figcaption {{ font-size: 9pt; color: #64748b; margin-top: 1mm; }}
a {{ color: #13315c; }}
</style></head><body>
<section class="portada"><img src="{logo}" alt="Carsystem">
<h1>Manual de usuario</h1><div class="sub">Carsystem 360 · Cotización, CRM y asistente con IA</div><div class="barra"></div>
<div class="meta">{version}<br>Bootcamp 2 · nivel alto · mesa B-01</div></section>
<div class="enc"><img src="{logo}" alt="Carsystem"><span>Manual de usuario · Carsystem 360</span></div>
{body}</body></html>"""
out.write_text(html, encoding="utf-8")
navegadores = [r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
               r"C:/Program Files/Google/Chrome/Application/chrome.exe",
               shutil.which("msedge") or "", shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
nav = next((n for n in navegadores if n and Path(n).exists()), None)
if not nav:
    sys.exit(f"Sin Edge ni Chrome: abre {out} en el navegador e imprime a PDF.")
pdf = repo / "docs" / "manual_usuario.pdf"
subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", out.as_uri()],
               check=True, capture_output=True)
out.unlink()
print(f"{pdf.relative_to(repo)}: {pdf.stat().st_size // 1024} KB")
