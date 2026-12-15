"""Documento de pruebas de carga de DataFlow AI."""

import collections
import json
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

import graficos as G

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
os.makedirs(IMG, exist_ok=True)
OUT = r"C:\Users\alex_\Downloads\Anexo - Documento de Pruebas de Carga - DataFlow AI.docx"
FECHA = "11/12/2026"
M = json.load(open(os.path.join(HERE, "metricas.json"), encoding="utf-8"))
DATOS = json.load(open(os.path.join(HERE, "datos.json"), encoding="utf-8"))
EXTRA = json.load(open(os.path.join(HERE, "extra.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "extra.json")) else {}


def n(v, d=0):
    if v is None:
        return "—"
    s = f"{v:,.{d}f}".replace(",", " ").replace(".", ",")
    return s


def ms(v):
    return "—" if v is None else f"{n(v)} ms"


# ------------------------------------------------------------------ documento
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.5)
sec.top_margin = sec.bottom_margin = Cm(2.3)
st = doc.styles["Normal"]
st.font.name = "Arial"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
st.font.size = Pt(10.5)
st.paragraph_format.space_after = Pt(4)
st.paragraph_format.line_spacing = 1.15
for name, size, color in (("Heading 1", 15, "1F2A44"), ("Heading 2", 12.5, "4F46E5")):
    h = doc.styles[name]
    h.font.name = "Arial"
    h.element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    h.element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor.from_string(color)
    h.paragraph_format.space_before = Pt(12)
    h.paragraph_format.space_after = Pt(6)
    h.paragraph_format.keep_with_next = True
fig_no = [0]


def p(text="", bold=False, italic=False, align=None, size=None, color=None):
    par = doc.add_paragraph()
    for k, part in enumerate(text.split("**")):
        if part:
            r = par.add_run(part)
            r.bold = bold or k % 2 == 1
            r.italic = italic
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = RGBColor.from_string(color)
    if align is not None:
        par.alignment = align
    return par


def bullets(items):
    for it in items:
        par = doc.add_paragraph(style="List Bullet")
        for k, part in enumerate(it.split("**")):
            if part:
                par.add_run(part).bold = k % 2 == 1


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    tcPr.append(sh)


def fix_grid(t, widths):
    t.autofit = False
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(Cm(w).twips)))
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)


def status_fill(v):
    s = str(v)
    if s.startswith("Pasa con"):
        return "FFF4D6"
    return "E3F4E8" if s.startswith("Pasa") else "FDE2E2"


def verdict(ok):
    return ok if isinstance(ok, str) else ("Pasa" if ok else "No pasa")


def table(head, rows, widths, status_col=None, bold_last=False, size=9):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, "1F2A44")
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
            if bold_last and k == len(rows) - 1:
                r.bold = True
            if i == status_col:
                r.bold = True
                shade(cells[i], status_fill(v))
    fix_grid(t, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def case_table(rows):
    t = doc.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, v in rows:
        cells = t.add_row().cells
        r = cells[0].paragraphs[0].add_run(k)
        r.bold = True
        r.font.size = Pt(9)
        shade(cells[0], "EEF0FF")
        rr = cells[1].paragraphs[0].add_run(str(v))
        rr.font.size = Pt(9)
        if k == "Estado":
            rr.bold = True
            shade(cells[1], status_fill(v))
    fix_grid(t, [3.6, 12.4])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(src, caption, width=15.0):
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    w, h = Image.open(src).size
    pic.add_run().add_picture(src, width=Cm(min(width, 22.0 * w / h)))
    p(f"Fuente: DataFlow AI (elaboración propia, {FECHA})", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


def img(name):
    return os.path.join(IMG, name)


# ------------------------------------------------------------------ evaluación
def total(k):
    return M[k]["total"]


def non_ok(t, allowed=()):
    return {s: c for s, c in t["status"].items() if s != "200" and s not in allowed}


EVAL = {}
t = total("PC-01")
EVAL["PC-01"] = (not non_ok(t) and t["p95"] < 500,
                 f"{n(t['n'])} peticiones en 60 s ({n(t['rps'], 1)} por segundo), todas con 200. Mediana {ms(t['p50'])}, p95 {ms(t['p95'])}, p99 {ms(t['p99'])}.")
t = total("PC-02")
EVAL["PC-02"] = (not non_ok(t) and t["p95"] < 1000,
                 f"{n(t['n'])} peticiones ({n(t['rps'], 1)}/s), {n(t['ok'])} con 200 ({n(t['err_pct'], 2)} % de errores). Mediana {ms(t['p50'])}, p95 {ms(t['p95'])}, p99 {ms(t['p99'])}.")
t = total("PC-03")
EVAL["PC-03"] = (t["err_pct"] < 1 and t["p95"] < 2000,
                 f"{n(t['n'])} peticiones ({n(t['rps'], 1)}/s), {n(t['err_pct'], 2)} % de errores. Mediana {ms(t['p50'])}, p95 {ms(t['p95'])}, p99 {ms(t['p99'])}.")
def stress_text(k):
    t = total(k)
    bad = non_ok(t, allowed=("503",))
    txt = "; ".join(f"{x['usuarios']} usuarios: {n(x['ok'] / 45, 1)} con 200 por s, p95 {ms(x['p95'])}, "
                    f"{n(x['status'].get('503', 0))} × 503" for x in M[k]["steps"])
    return bad, txt


bad4, txt4 = stress_text("PC-04")
bad4b, txt4b = stress_text("PC-04b")
EVAL["PC-04"] = ("Pasa con observación" if bad4 and not bad4b else (not bad4),
                 f"1.ª ejecución: {txt4}. Hubo 1 conexión cortada sin respuesta (RemoteProtocolError en una petición del informe "
                 f"que llevaba 10,6 s en el escalón de 80 usuarios); el resto fueron 200 o 503. 2.ª ejecución: {txt4b}; sólo 200 y 503. "
                 f"Tras ambas, /health/ready responde {EXTRA.get('health_after_stress', '—')}, sin reinicios ni falta de memoria del contenedor.")
t = total("PC-05")
bad5 = non_ok(t, allowed=("503",))
st5 = M["PC-05"]["steps"]
one = total("PC-05a")
EVAL["PC-05"] = (not bad5 and st5[1]["p95"] < 2000 and st5[1]["err_pct"] == 0,
                 f"Un solo usuario: mediana {ms(one['p50'])}, p95 {ms(one['p95'])} ({n(one['rps'], 1)} filtros/s). " + "; ".join(f"{s['usuarios']} usuarios: {n(s['rps'], 1)} filtros/s, mediana {ms(s['p50'])}, p95 {ms(s['p95'])}, "
                           f"{n(s['err_pct'], 2)} % de rechazos" for s in st5) + ".")
up = M["PC-06"]["uploads"]
done = [u for u in up if u.get("states") and all(s in ("done", "skipped") for s in u["states"])]
acc = [u for u in up if u["status"] in (200, 201, 202)]
EVAL["PC-06"] = (len(done) == len(up),
                 f"{len(acc)} de {len(up)} archivos aceptados (mediana de respuesta de la subida "
                 f"{n(sorted(u['accept_s'] for u in up)[len(up) // 2], 2)} s); {len(done)} de {len(up)} análisis completos. "
                 f"La última termina a los {n(max(u.get('end_s', 0) for u in up), 1)} s.")
lg = M["PC-07"]["logins"]
cnt = collections.Counter(r["s"] for r in lg)
EVAL["PC-07"] = (cnt.get(200, 0) == 14 and cnt.get(429, 0) == 6 and set(cnt) <= {200, 429},
                 f"{cnt.get(200, 0)} inicios con 200 y {cnt.get(429, 0)} rechazos 429 RATE_LIMITED; "
                 f"tiempo de los aceptados entre {ms(min(r['ms'] for r in lg if r['s'] == 200))} y {ms(max(r['ms'] for r in lg if r['s'] == 200))}.")
t = total("PC-08")
w8 = M["PC-08"]["windows"]
api8 = M["PC-08"]["resources"]["api"]
growth = 100 * (api8["mem_last"] - api8["mem_first"]) / api8["mem_first"]
first_p95 = sorted(x["p95"] for x in w8[:4])[len(w8[:4]) // 2]
last_p95 = sorted(x["p95"] for x in w8[-4:])[len(w8[-4:]) // 2]
EVAL["PC-08"] = (not non_ok(t) and last_p95 <= 1.5 * first_p95 and growth < 20,
                 f"{n(t['n'])} peticiones en 10 min, {n(t['err_pct'], 2)} % de errores; p95 de los primeros dos minutos {ms(first_p95)} y de "
                 f"los últimos {ms(last_p95)}; memoria de la API de {n(api8['mem_first'])} a {n(api8['mem_last'])} MB ({n(growth, 1)} %).")
t = total("PC-09")
EVAL["PC-09"] = (not non_ok(t) and t["p95"] < 1000,
                 f"{n(t['n'])} páginas servidas ({n(t['rps'], 1)}/s), {n(t['err_pct'], 2)} % de errores. Mediana {ms(t['p50'])}, p95 {ms(t['p95'])}.")

CASES = [
    ("PC-01", "Línea base", "Rendimiento de referencia de las lecturas con un solo usuario sin pausas.",
     "1 usuario virtual, 60 s, sin pausa entre peticiones; mezcla de 9 lecturas sobre los dos conjuntos.",
     "0 errores; p95 < 500 ms."),
    ("PC-02", "Carga nominal", "Uso esperado de un equipo pequeño trabajando a la vez.",
     "10 usuarios, 120 s, pausa de 0,5 a 1,5 s entre peticiones (como una persona navegando).",
     "0 errores; p95 < 1 000 ms."),
    ("PC-03", "Carga alta", "Triple de la carga nominal sostenida.",
     "30 usuarios, 120 s, pausa de 0,5 a 1,5 s.", "Errores < 1 %; p95 < 2 000 ms."),
    ("PC-04", "Estrés por escalones", "Encontrar el punto de saturación y comprobar que la API se degrada de forma controlada.",
     "10 → 20 → 40 → 80 usuarios sin pausa, 45 s por escalón (3 min).",
     "Sin errores 500 ni caídas; por encima del límite de 32 peticiones simultáneas, rechazo controlado (503) y recuperación al bajar la carga."),
    ("PC-05", "Filtros del dashboard", "Coste de los cálculos al momento: cada filtro recalcula indicadores y gráficos sobre 100 000 filas.",
     "5 → 10 → 20 usuarios sin pausa, 45 s por escalón; región al azar (70 %) y periodo al azar (50 %).",
     "Sin errores 500; con 10 usuarios, 0 % de rechazos y p95 < 2 000 ms."),
    ("PC-06", "Cargas simultáneas", "Comportamiento de la cola cuando un usuario sube muchos archivos a la vez.",
     f"10 subidas simultáneas del CSV de 100 000 filas ({n(DATOS['pedidos_100k.csv']['bytes'] / 1e6, 1)} MB) al mismo proyecto; se sigue cada una hasta el final del análisis.",
     "Las 10 se aceptan sin PROJECT_BUSY, ninguna se pierde ni falla y todas terminan el análisis completo."),
    ("PC-07", "Inicio de sesión concurrente", "El límite de intentos (15 por correo en 15 min) resiste peticiones simultáneas.",
     "Cuenta nueva (el registro cuenta como 1 intento); 20 inicios de sesión simultáneos con la contraseña correcta.",
     "Exactamente 14 aceptados y 6 rechazados con 429 (bloqueo por advisory lock en PostgreSQL); ningún 500."),
    ("PC-08", "Resistencia", "Estabilidad durante un uso prolongado: sin degradación ni fugas de memoria.",
     "15 usuarios, 10 min, pausa de 0,5 a 1,5 s.",
     "0 errores; p95 final ≤ 1,5 × p95 inicial; memoria de la API con crecimiento < 20 %."),
    ("PC-09", "Interfaz web", "El servidor de Next.js sirve las páginas públicas bajo carga.",
     "20 usuarios, 90 s, pausa de 0,5 a 1,5 s; páginas /, /login y /register.", "0 errores; p95 < 1 000 ms."),
]

# ------------------------------------------------------------------ gráficos
s4 = M["PC-04"]["steps"]
G.lines(img("pc04_lat.png"), "PC-04 · Tiempo de respuesta por escalón (peticiones con 200)", "milisegundos",
        [s["usuarios"] for s in s4], [("Mediana", [s["p50"] for s in s4]), ("p95", [s["p95"] for s in s4])], xlabel="usuarios simultáneos")
G.bars(img("pc04_rps.png"), "PC-04 · Peticiones atendidas por segundo y rechazos 503", "peticiones con 200 por segundo",
       [f"{s['usuarios']} usuarios" for s in s4], [s["ok"] / 45 for s in s4],
       annot=[f"{n(s['ok'] / 45, 1)}/s · {n(s['status'].get('503', 0))} × 503" for s in s4])
s5 = M["PC-05"]["steps"]
G.lines(img("pc05_lat.png"), "PC-05 · Filtros del dashboard sobre 100 000 filas", "milisegundos",
        [s["usuarios"] for s in s5], [("Mediana", [s["p50"] for s in s5]), ("p95", [s["p95"] for s in s5])], xlabel="usuarios simultáneos")
rows6 = sorted(((f"Archivo {u['i'] + 1:02d}", 0, u.get("start_s", 0), u.get("end_s", 0)) for u in up), key=lambda r: r[2])
G.gantt(img("pc06_gantt.png"), "PC-06 · 10 cargas simultáneas: espera en cola y análisis", rows6, max(r[3] for r in rows6))
G.lines(img("pc08_lat.png"), "PC-08 · Resistencia: tiempo de respuesta cada 30 s", "milisegundos",
        [x["t"] / 60 for x in w8], [("Mediana", [x["p50"] for x in w8]), ("p95", [x["p95"] for x in w8])], xlabel="minutos")
mem = [x for x in M["PC-08"]["series"] if x["c"] == "api"]
G.lines(img("pc08_mem.png"), "PC-08 · Memoria del contenedor de la API", "MB",
        [x["t"] / 60 for x in mem], [("API", [x["mem_mb"] for x in mem])], xlabel="minutos", ymax=G.nice_max(max(x["mem_mb"] for x in mem) * 1.3))

# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Anexo: Documento de Pruebas de Carga", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20, color="1F2A44")
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16, color="4F46E5")
p("Rendimiento, concurrencia y estabilidad de la API y la interfaz", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
for _ in range(5):
    p()
p("Integrantes:", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p("Sarmiento Montoya, Alexander", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Donayre Alvarez, Jose", align=WD_ALIGN_PARAGRAPH.CENTER)
p()
p("Fecha de ejecución de las pruebas: 11 de diciembre de 2026", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Código evaluado: rama develop (commit e6c28d8) · API 0.48.2", align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

# ------------------------------------------------------------------ 1
doc.add_heading("1. Objetivo y alcance", level=1)
p("Medir cómo responde DataFlow AI cuando varias personas lo usan a la vez: tiempos de respuesta, peticiones atendidas por "
  "segundo, errores, uso de CPU y memoria, y el comportamiento de sus protecciones (límite de peticiones simultáneas, cola de "
  "cargas y límite de intentos de inicio de sesión). Se busca también el punto de saturación y si el sistema se recupera.")
p("Alcance: la API (lecturas de todas las pestañas, filtros del dashboard, subida de archivos, inicio de sesión), el worker que "
  "analiza los archivos y el servidor web. Queda fuera la IA real: durante la prueba se usa el proveedor falso del proyecto "
  "(DATAFLOW_AI_PROVIDER=fake) para medir sólo la plataforma, sin depender de la latencia ni del límite diario del proveedor "
  "externo y sin gastar saldo.")

# ------------------------------------------------------------------ 2
doc.add_heading("2. Entorno y herramientas", level=1)
table(["Elemento", "Detalle"], [
    ["Equipo", "Laptop con Windows 11 Home, Intel Core i7-13650HX (20 hilos), 16 GB de RAM. Generador de carga y sistema en el mismo equipo."],
    ["Despliegue", "Docker Compose del proyecto (infrastructure/compose/compose.yaml) con las imágenes construidas de develop: "
                   "postgres 17, api, worker y web."],
    ["API", "Un proceso uvicorn con --limit-concurrency 32 (por encima, responde 503) y límite de 1,5 GB de memoria."],
    ["Worker", "Un proceso, 2 CPU y 3 GB de memoria; hasta 3 cargas en marcha por propietario y las demás en cola (Fase 13C)."],
    ["IA", "Proveedor falso (DATAFLOW_AI_PROVIDER=fake) en api y worker; al terminar se restauró la configuración habitual."],
    ["Generador de carga", "Script propio en Python 3.12 con asyncio y httpx 0.28.1 (carga/cargar.py): usuarios virtuales en bucle "
                           "cerrado, cada uno con su conexión, sesión y token CSRF."],
    ["Medición", "Tiempo de cada petición en el cliente; CPU y memoria de cada contenedor con docker stats cada 3 s."],
], [3.6, 12.4])

doc.add_heading("3. Datos y metodología", level=1)
b = DATOS["pedidos_100k.csv"]
a = DATOS["ventas_referencia.csv"]
bullets([
    f"**Cuenta y datos propios de la prueba:** una cuenta creada para la carga con dos proyectos ya analizados: el conjunto de "
    f"referencia del proyecto ({n(a['rows'])} filas) y un CSV sintético de pedidos ({n(b['rows'])} filas, {n(b['bytes'] / 1e6, 1)} MB). "
    f"El análisis completo de este último tardó {n(b['pipeline_s'], 1)} s sin carga.",
    "**Mezcla de lecturas** (el recorrido de una persona por la aplicación): sesión (auth/me), proyectos, versiones, progreso, "
    "dashboard (doble peso), dataset, comprensión, informe y registros (50 filas). Cada usuario elige al azar la ruta y el conjunto.",
    "**Usuarios virtuales en bucle cerrado:** cada usuario espera la respuesta antes de enviar la siguiente petición; con pausa "
    "(0,5–1,5 s) imita a una persona, sin pausa mide el máximo que aguanta el servidor.",
    "**Métricas:** peticiones por segundo; mediana, p95 y p99 del tiempo de respuesta de las peticiones correctas (200); "
    "porcentaje de respuestas distintas de 200 y su código.",
])

# ------------------------------------------------------------------ 4 resumen
doc.add_heading("4. Resumen de resultados", level=1)
rows = []
for cid, name, *_ in CASES:
    ok, _ = EVAL[cid]
    m = M[cid]
    if "total" in m:
        t = m["total"]
        rows.append([cid, name, n(t["n"]), n(t["rps"], 1), ms(t["p95"]), f"{n(t['err_pct'], 2)} %", verdict(ok)])
    elif cid == "PC-06":
        rows.append([cid, name, "10 subidas", "—", f"fin {n(max(u.get('end_s', 0) for u in up), 0)} s", "0 %" if len(done) == 10 else "—", verdict(ok)])
    else:
        rows.append([cid, name, "20 inicios", "—", ms(max(r["ms"] for r in lg)), "6 × 429 esperados", verdict(ok)])
VER = {c[0]: verdict(EVAL[c[0]][0]) for c in CASES}
passed = sum(v == "Pasa" for v in VER.values())
obs = sum(v.startswith("Pasa con") for v in VER.values())
failed = sum(v == "No pasa" for v in VER.values())
p(f"Se ejecutaron **{len(CASES)} escenarios** de carga: **{passed} pasan**, **{obs} pasa con una observación** y "
  f"**{failed} no pasa** su criterio de aceptación.")
table(["ID", "Escenario", "Peticiones", "Por s", "p95", "No 200", "Estado"], rows, [1.4, 3.7, 1.9, 1.3, 2.0, 2.4, 3.3], status_col=6, size=8.5)

# ------------------------------------------------------------------ 5 escenarios
doc.add_heading("5. Escenarios", level=1)
for cid, name, obj, conf, crit in CASES:
    ok, res = EVAL[cid]
    doc.add_heading(f"{cid} · {name}", level=2)
    case_table([("Objetivo", obj), ("Configuración", conf), ("Criterio de aceptación", crit), ("Resultado obtenido", res),
                ("Estado", verdict(ok))])
    m = M[cid]
    if cid in ("PC-01", "PC-02", "PC-03", "PC-08"):
        p("Tiempo por ruta (peticiones con 200):", bold=True, size=9.5)
        table(["Ruta", "Peticiones", "Mediana", "p95", "p99", "Máximo"],
              [[k, n(v["n"]), ms(v["p50"]), ms(v["p95"]), ms(v["p99"]), ms(v["max"])] for k, v in
               sorted(m["by_label"].items(), key=lambda kv: -(kv[1]["p95"] or 0))],
              [4.2, 2.2, 2.3, 2.3, 2.3, 2.7], size=8.5)
    if cid in ("PC-04", "PC-05"):
        if cid == "PC-04":
            p("Primera ejecución:", bold=True, size=9.5)
        table(["Usuarios", "Peticiones", "Con 200 por s", "Mediana", "p95", "p99", "503"],
              [[s["usuarios"], n(s["n"]), n(s["ok"] / 45, 1), ms(s["p50"]), ms(s["p95"]), ms(s["p99"]), n(s["status"].get("503", 0))] for s in m["steps"]],
              [1.8, 2.2, 2.4, 2.3, 2.3, 2.6, 2.4], size=8.5)
    if cid == "PC-04":
        p("Segunda ejecución:", bold=True, size=9.5)
        table(["Usuarios", "Peticiones", "Con 200 por s", "Mediana", "p95", "p99", "503"],
              [[x["usuarios"], n(x["n"]), n(x["ok"] / 45, 1), ms(x["p50"]), ms(x["p95"]), ms(x["p99"]), n(x["status"].get("503", 0))] for x in M["PC-04b"]["steps"]],
              [1.8, 2.2, 2.4, 2.3, 2.3, 2.6, 2.4], size=8.5)
        figure(img("pc04_lat.png"), "Tiempo de respuesta por escalón de usuarios (1.ª ejecución)")
        figure(img("pc04_rps.png"), "Peticiones atendidas por segundo y rechazos por escalón (1.ª ejecución)")
    if cid == "PC-05":
        figure(img("pc05_lat.png"), "Tiempo de respuesta de los filtros del dashboard")
    if cid == "PC-06":
        table(["Archivo", "Respuesta de la subida", "Empieza", "Termina", "Etapas"],
              [[f"{u['i'] + 1:02d}", f"{u['status']} en {n(u['accept_s'], 2)} s", f"{n(u.get('start_s'), 1)} s", f"{n(u.get('end_s'), 1)} s",
                f"{sum(s == 'done' for s in u.get('states', []))} de {len(u.get('states', []))} terminadas"] for u in sorted(up, key=lambda u: u.get('start_s', 0))],
              [1.8, 3.8, 2.4, 2.4, 5.6], size=8.5)
        figure(img("pc06_gantt.png"), "Espera en cola y análisis de cada archivo")
    if cid == "PC-07":
        table(["Respuesta", "Cantidad", "Tiempo mínimo", "Tiempo máximo"],
              [[f"{s}" + (" RATE_LIMITED" if s == 429 else ""), c, ms(min(r["ms"] for r in lg if r["s"] == s)), ms(max(r["ms"] for r in lg if r["s"] == s))]
               for s, c in sorted(cnt.items())], [5, 3, 4, 4], size=8.5)
    if cid == "PC-08":
        figure(img("pc08_lat.png"), "Tiempo de respuesta a lo largo de los 10 minutos")
        figure(img("pc08_mem.png"), "Memoria de la API durante la prueba de resistencia")

# ------------------------------------------------------------------ 6 recursos
doc.add_heading("6. Uso de recursos", level=1)
p("Máximo de CPU (100 % = un núcleo) y memoria de cada contenedor durante cada escenario, según docker stats:")
rr = []
for cid, name, *_ in CASES:
    r = M[cid].get("resources", {})
    if r:
        rr.append([cid + (" (1.ª)" if cid == "PC-04" else "")] + [f"{n(r[c]['cpu_max'])} % · {n(r[c]['mem_max'])} MB" if c in r else "—" for c in ("api", "worker", "postgres", "web")])
r = M["PC-04b"]["resources"]
rr.insert(4, ["PC-04 (2.ª)"] + [f"{n(r[c]['cpu_max'])} % · {n(r[c]['mem_max'])} MB" for c in ("api", "worker", "postgres", "web")])
table(["Escenario", "API", "Worker", "PostgreSQL", "Web"], rr, [2.2, 3.5, 3.5, 3.5, 3.3], size=8.5)

# ------------------------------------------------------------------ 7 y 8 (texto en textos.py)
exec(open(os.path.join(HERE, "textos.py"), encoding="utf-8").read())

doc.save(OUT)
print("OK", OUT, VER)
