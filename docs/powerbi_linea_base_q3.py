"""Página "Línea base Q3 (expediente)" del tablero Power BI (docs/carsystem.pbix).

Script de Jennifer Carvajal (objeto visual de Python, 4 dic. 2026), convertido en imagen fija porque los objetos de
Python no se dibujan en equipos sin Python configurado en Power BI Desktop. Cifras de jul-sep 2026 verificadas contra
data/*.csv; corregidos: meta de cierre 50 %, meta de mediana 0,5 h, faltante de inventario -157 u. (-$ 8,4 M al costo).

Uso:  python docs/powerbi_linea_base_q3.py linea_base_q3.png     (necesita matplotlib y pandas)
"""
import sys

import matplotlib

matplotlib.use("Agg")
import pandas

SALIDA = sys.argv[1] if len(sys.argv) > 1 else "linea_base_q3.png"
# En Power BI, "dataset" traía clientes[segmento]; sin filtro de segmento se dibuja el total.
dataset = pandas.DataFrame({"segmento": ["Taller", "Particular"]})

import matplotlib.pyplot as plt
import matplotlib.patches as patches

# Detección flexible del filtro clientes[segmento] (singular, plural o mayúsculas)
raw_segs = {str(x).strip().lower() for x in dataset['segmento'].dropna().unique()} if 'segmento' in dataset.columns else set()

if len(raw_segs) == 1 and any('taller' in s for s in raw_segs):
    lbl_seg = " · Filtro: Talleres"
    v_tot, v_sub = "$ 16,4 M", "26 ventas · 59,5% del total"
    c_val, c_sub = "48,1 %", "26 ganadas de 54 cotizaciones"
    embudo_vals = ("112", "54", "26", "48,2% conv.", "48,1% cierre")
    mes_vals = [3.85, 4.65, 7.90]
elif len(raw_segs) == 1 and any('particular' in s for s in raw_segs):
    lbl_seg = " · Filtro: Particulares"
    v_tot, v_sub = "$ 11,2 M", "18 ventas · 40,5% del total"
    c_val, c_sub = "42,9 %", "18 ganadas de 42 cotizaciones"
    embudo_vals = ("92", "42", "18", "45,7% conv.", "42,9% cierre")
    mes_vals = [2.67, 3.19, 5.26]
else:
    lbl_seg = ""
    v_tot, v_sub = "$ 27,5 M", "44 ventas · Ticket $625 mil"
    c_val, c_sub = "45,8 %", "44 ganadas de 96 (Meta: 50 %)"
    embudo_vals = ("204", "96", "44", "47,1% conv.", "45,8% cierre")
    mes_vals = [6.52, 7.84, 13.16]

fig = plt.figure(figsize=(16, 9), facecolor='#F1F5F9')
fig.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.02)
ax_bg = fig.add_axes([0, 0, 1, 1])
ax_bg.set_xlim(0, 100)
ax_bg.set_ylim(0, 100)
ax_bg.axis('off')

# 1. Encabezado corporativo
header = patches.FancyBboxPatch((1, 91), 98, 7.5, boxstyle="round,pad=0.3,rounding_size=1", facecolor='#0F294A', edgecolor='none')
ax_bg.add_patch(header)
ax_bg.text(3, 94.8, f"CARSYSTEM · Línea base Q3 (Jul–Sep 2026, expediente){lbl_seg}", color='white', fontsize=15, fontweight='bold', va='center')
ax_bg.text(97, 94.8, "Repuestos S.A.S. | Valle de Aburrá", color='#93C5FD', fontsize=11, ha='right', va='center')

# 2. Fila superior: 5 Tarjetas KPI
kpis = [
    ("VENTAS TOTALES", v_tot, v_sub, "#0F294A"),
    ("TIEMPO RESPUESTA (MEDIANA)", "2,5 horas", "Cotización: 4,0 h (Meta: 0,5 h)", "#D97706"),
    ("TASA DE CIERRE", c_val, c_sub, "#0D9488"),
    ("COTIZACIONES CON CANAL", "100,0 %", "96 de 96 con canal (Meta: 100%)", "#0D9488"),
    ("RESPUESTAS AUTOMÁTICAS", "0,0 %", "Línea base Q3 (Propuesta: Bot 24/7)", "#DC2626"),
]

for i, (title, val, sub, accent) in enumerate(kpis):
    x0 = 1.5 + i * 19.6
    card = patches.FancyBboxPatch((x0, 74), 18.4, 15, boxstyle="round,pad=0.2,rounding_size=1", facecolor='white', edgecolor='#CBD5E1', linewidth=1)
    bar = patches.FancyBboxPatch((x0, 74), 0.6, 15, boxstyle="round,pad=0.0,rounding_size=0.3", facecolor=accent, edgecolor='none')
    ax_bg.add_patch(card)
    ax_bg.add_patch(bar)
    ax_bg.text(x0 + 9.4, 86.2, title, fontsize=8.2, fontweight='bold', color='#475569', ha='center', va='center')
    ax_bg.text(x0 + 9.4, 80.8, val, fontsize=19, fontweight='bold', color='#0F294A', ha='center', va='center')
    ax_bg.text(x0 + 9.4, 76.2, sub, fontsize=7.6, color=accent, fontweight='bold', ha='center', va='center')

# 3. Contenedores blancos inferiores
containers = [
    (1.5, 36, 44, 35.5),   # Embudo
    (47, 36, 24, 35.5),    # ROAS
    (72.5, 36, 26, 35.5),  # Ventas mes
    (1.5, 2, 44, 32),      # Motivos perdida
    (47, 2, 51.5, 32),     # Fugas y operacion
]
for x, y, w, h in containers:
    ax_bg.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1", facecolor='white', edgecolor='#CBD5E1', linewidth=1))

# 4. Embudo de conversión comercial Q3 (dinámico por segmento)
c_num, q_num, v_num, q_rate, v_rate = embudo_vals
ax_bg.text(3, 69, "EMBUDO DE CONVERSIÓN COMERCIAL Q3", fontsize=10, fontweight='bold', color='#0F294A')
stages = [
    (f"Contactos ({c_num})", c_num, 24, 59, "#0F294A", "100%"),
    (f"Cotizaciones ({q_num})", q_num, 15, 49.5, "#0D9488", q_rate),
    (f"Ventas ({v_num})", v_num, 8, 40, "#1E3A5F", v_rate),
]
for lbl, num, w, y, col, rate in stages:
    rect = patches.FancyBboxPatch((25 - w/2, y), w, 7.2, boxstyle="round,pad=0.1,rounding_size=0.5", facecolor=col, edgecolor='none')
    ax_bg.add_patch(rect)
    ax_bg.text(25, y + 3.6, num, color='white', fontsize=11, fontweight='bold', ha='center', va='center')
    ax_bg.text(3.5, y + 3.6, lbl, color='#334155', fontsize=8.8, fontweight='bold', va='center')
    ax_bg.text(44, y + 3.6, rate, color='#475569', fontsize=8.2, ha='right', va='center')

# 5. ROAS por campaña
ax_roas = fig.add_axes([0.50, 0.41, 0.19, 0.24])
bars_r = ax_roas.bar(["CMP-02\n(Baterías)", "CMP-01\n(Frenos)"], [1.81, 0.09], color=['#0D9488', '#DC2626'], width=0.5)
ax_roas.set_title("ROAS POR CAMPAÑA", fontsize=9.5, fontweight='bold', color='#0F294A', loc='left', pad=10)
ax_roas.set_ylim(0, 2.2)
ax_roas.spines[['top', 'right']].set_visible(False)
ax_roas.tick_params(labelsize=8)
for b in bars_r:
    ax_roas.text(b.get_x() + b.get_width()/2, b.get_height() + 0.07, f"{b.get_height():.2f}x", ha='center', fontsize=8.5, fontweight='bold', color='#0F172A')

# 6. Ventas por mes (dinámico por segmento)
ax_mes = fig.add_axes([0.755, 0.41, 0.21, 0.24])
bars_m = ax_mes.bar(["Julio", "Agosto", "Septiembre"], mes_vals, color=['#0F294A', '#2563EB', '#0D9488'], width=0.52)
ax_mes.set_title("VENTAS POR MES (COP M)", fontsize=9.5, fontweight='bold', color='#0F294A', loc='left', pad=10)
ax_mes.set_ylim(0, max(mes_vals) * 1.22)
ax_mes.spines[['top', 'right']].set_visible(False)
ax_mes.tick_params(labelsize=8)
for b in bars_m:
    ax_mes.text(b.get_x() + b.get_width()/2, b.get_height() + (max(mes_vals) * 0.03), f"${b.get_height():.1f}M", ha='center', fontsize=8.5, fontweight='bold', color='#0F172A')

# 7. Motivos de pérdida de ventas
ax_loss = fig.add_axes([0.14, 0.06, 0.29, 0.22])
motivos = ["Sin disp. ($4,7M)", "Respuesta tardía ($7,0M)", "Competidor ($7,3M)", "Precio ($11,8M)"]
vals_l = [4.69, 7.01, 7.32, 11.82]
bars_l = ax_loss.barh(motivos, vals_l, color=['#64748B', '#D97706', '#0D9488', '#0F294A'], height=0.58)
ax_loss.set_title("MOTIVOS DE PÉRDIDA DE VENTAS (COP M)", fontsize=9.5, fontweight='bold', color='#0F294A', loc='left', pad=8)
ax_loss.set_xlim(0, 14.5)
ax_loss.spines[['top', 'right']].set_visible(False)
ax_loss.tick_params(labelsize=8)
for b in bars_l:
    ax_loss.text(b.get_width() + 0.3, b.get_y() + b.get_height()/2, f"${b.get_width():.1f}M", va='center', fontsize=8, fontweight='bold')

# 8. Tarjetas de Fugas, Segmentos y Operación
ax_bg.text(48.5, 31.3, "FUGAS FINANCIERAS, SEGMENTOS Y OPERACIÓN", fontsize=10, fontweight='bold', color='#0F294A')

f1 = patches.FancyBboxPatch((48.5, 5), 23.5, 23, boxstyle="round,pad=0.2,rounding_size=0.8", facecolor='#FEF2F2', edgecolor='#DC2626', linewidth=1.5)
ax_bg.add_patch(f1)
ax_bg.text(60.25, 24.5, "DINERO PERDIDO POR DEMORA\nY FALTA DE SEGUIMIENTO", fontsize=8.3, fontweight='bold', color='#7F1D1D', ha='center', va='center')
ax_bg.text(60.25, 15.5, "$ 10,1 M COP", fontsize=17, fontweight='bold', color='#DC2626', ha='center', va='center')
ax_bg.text(60.25, 8.5, "33,8% contactos fuera de horario (L-S 8-17)\n(Mediana 6,5 h vs 1,2 h en turno)", fontsize=7.5, color='#991B1B', ha='center', va='center')

f2 = patches.FancyBboxPatch((73.5, 5), 23.5, 23, boxstyle="round,pad=0.2,rounding_size=0.8", facecolor='#FFFBEB', edgecolor='#D97706', linewidth=1.5)
ax_bg.add_patch(f2)
ax_bg.text(85.25, 24.5, "FALTANTE DE INVENTARIO Y\nVENTA CRUZADA / SEGMENTO", fontsize=8.3, fontweight='bold', color='#78350F', ha='center', va='center')
ax_bg.text(85.25, 16.5, "-157 Uds (-$8,4M al costo)", fontsize=15, fontweight='bold', color='#B45309', ha='center', va='center')
ax_bg.text(85.25, 9, "Talleres: 59,5% (Cierre 48,1%)\nVenta cruzada: 83,3% (10/12 cli.)", fontsize=7.6, color='#92400E', ha='center', va='center')

plt.savefig(SALIDA, dpi=120, facecolor=fig.get_facecolor())