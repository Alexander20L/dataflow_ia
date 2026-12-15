"""Documento de pruebas de caja blanca de DataFlow AI (grafos, V(G), caminos, casos y cobertura)."""

import json
import math
import os

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = r"C:\Users\alex_\Projects\dataflow-ai"
GRAPHS = os.path.join(HERE, "graphs")
OUT = r"C:\Users\alex_\Downloads\Pruebas de caja blanca - DataFlow AI.docx"
os.makedirs(GRAPHS, exist_ok=True)

CASES = json.load(open(os.path.join(HERE, "casos.json"), encoding="utf-8"))
CASES += json.load(open(os.path.join(HERE, "ts", "casos_ts.json"), encoding="utf-8"))
COV = json.load(open(os.path.join(HERE, "cov_funcs.json"), encoding="utf-8"))
SAL_PY = open(os.path.join(HERE, "salida_py.txt"), encoding="utf-8").read().splitlines()
SAL_TS = open(os.path.join(HERE, "salida_ts.txt"), encoding="utf-8").read().splitlines()

# Recorridos corregidos con la numeración definitiva de los grafos.
ROUTE = {
    ("date_role", "C1"): "1-5", ("date_role", "C2"): "1-2-5", ("date_role", "C3"): "1-2-3-5",
    ("date_role", "C4"): "1-2-3-4", ("date_role", "M1"): "median: 1-2-3",
    ("date_role", "M2"): "median: 1-2-4-5", ("date_role", "M3"): "median: 1-2-4-6",
    ("as_date", "C6"): "1-6-7-9-10-11 (calendar: excepción)", ("as_date", "C7"): "1-6-7-9-10-11 (calendar: año < 1)",
    ("decide", "C8"): "1-3-7-9-11-12 (condición «denegada»)",
}

# ------------------------------------------------------------------ grafos de flujo
F_REG = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 26)
F_SM = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
F_MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 19)
INK, PRED, END, EDGE = (31, 42, 68), (79, 70, 229), (22, 163, 74), (90, 98, 120)


def draw_graph(name, nodes, edges, preds, ends, regions=None):
    """nodes: {id: (x, y)} en unidades de cuadrícula; edges: [(a, b, etiqueta)]."""
    U, R, M = 130, 30, 70
    xs = [p[0] for p in nodes.values()]
    ys = [p[1] for p in nodes.values()]
    ox, oy = -min(xs) * U + M, -min(ys) * U + M
    W = int((max(xs) - min(xs)) * U + 2 * M + 160)
    H = int((max(ys) - min(ys)) * U + 2 * M)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    pos = {k: (x * U + ox, y * U + oy) for k, (x, y) in nodes.items()}
    for a, b, lab in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        ang = math.atan2(y2 - y1, x2 - x1)
        sx, sy = x1 + R * math.cos(ang), y1 + R * math.sin(ang)
        ex, ey = x2 - R * math.cos(ang), y2 - R * math.sin(ang)
        d.line([(sx, sy), (ex, ey)], fill=EDGE, width=3)
        for s in (0.45, -0.45):
            d.line([(ex, ey), (ex - 16 * math.cos(ang + s), ey - 16 * math.sin(ang + s))], fill=EDGE, width=3)
        if lab:
            mx, my = (sx + ex) / 2, (sy + ey) / 2
            col = (22, 130, 60) if lab == "V" else (200, 60, 60)
            d.text((mx + 8, my - 22), lab, font=F_SM, fill=col)
    for k, (x, y) in pos.items():
        color = PRED if k in preds else (END if k in ends else INK)
        d.ellipse([x - R, y - R, x + R, y + R], fill="white", outline=color, width=4)
        if k in ends:
            d.ellipse([x - R + 6, y - R + 6, x + R - 6, y + R - 6], outline=color, width=2)
        t = str(k)
        w = d.textlength(t, font=F_REG)
        d.text((x - w / 2, y - 15), t, font=F_REG, fill=color)
    # Leyenda
    ly = H - 34
    d.ellipse([20, ly, 40, ly + 20], outline=PRED, width=3)
    d.text((48, ly - 2), "nodo predicado", font=F_SM, fill=INK)
    d.ellipse([230, ly, 250, ly + 20], outline=END, width=3)
    d.text((258, ly - 2), "salida", font=F_SM, fill=INK)
    d.text((350, ly - 2), "V = verdadero · F = falso", font=F_SM, fill=INK)
    path = os.path.join(GRAPHS, f"{name}.png")
    img.save(path)
    return path


def console(name, lines, title):
    pad, lh = 24, 27
    w = max(int(F_MONO.getlength(line)) for line in lines + [title]) + 2 * pad
    h = len(lines) * lh + 2 * pad + 40
    img = Image.new("RGB", (w, h), (24, 28, 38))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 36], fill=(45, 52, 68))
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        d.ellipse([14 + i * 22, 11, 28 + i * 22, 25], fill=c)
    d.text((90, 8), title, font=F_MONO, fill=(200, 205, 215))
    for i, line in enumerate(lines):
        col = (134, 239, 172) if ("PASA" in line or "✔" in line or "100" in line) else (
            (252, 165, 165) if "FALLA" in line else (220, 224, 232))
        d.text((pad, 40 + pad / 2 + i * lh), line, font=F_MONO, fill=col)
    path = os.path.join(GRAPHS, f"{name}.png")
    img.save(path)
    return path


def py_evidence(name, fn_key, cov_keys):
    lines = [l for l in SAL_PY if f" {fn_key} " in l]
    lines.append("")
    lines.append("Cobertura (coverage.py --branch), por función:")
    for k in cov_keys:
        c = COV[k]
        lines.append(f"  {k:<30} sentencias {c['stmts'] - c['miss']}/{c['stmts']}  ramas {c['br'] - c['brmiss']}/{c['br']}  {c['pct']:.1f} %")
    return console(name, lines, "python -m coverage run --branch casos.py")


# ------------------------------------------------------------------ documento
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.5)
sec.top_margin = sec.bottom_margin = Cm(2.5)
st = doc.styles["Normal"]
st.font.name = "Arial"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
st.font.size = Pt(11)
st.paragraph_format.space_after = Pt(4)
st.paragraph_format.line_spacing = 1.15
for name, size in (("Heading 1", 15), ("Heading 2", 13)):
    h = doc.styles[name]
    h.font.name = "Arial"
    h.element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    h.element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor(0x1F, 0x2A, 0x44)
    h.paragraph_format.space_before = Pt(12)
    h.paragraph_format.space_after = Pt(6)

fig_no = [0]


def p(text="", bold=False, italic=False, align=None, size=None):
    par = doc.add_paragraph()
    for k, part in enumerate(text.split("**")):
        if part:
            r = par.add_run(part)
            r.bold = bold or k % 2 == 1
            r.italic = italic
            if size:
                r.font.size = Pt(size)
    if align is not None:
        par.alignment = align
    return par


def label(text):
    par = p(text, bold=True)
    par.paragraph_format.space_before = Pt(8)
    par.paragraph_format.keep_with_next = True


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


def table(head, rows, widths, mono_cols=()):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, "1F2A44")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9)
            if i in mono_cols:
                r.font.name = "Consolas"
            if v in ("Pasa", "100 %", "100,0 %"):
                r.bold = True
                shade(cells[i], "E3F4E8")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code(path, start, end, marks):
    """Código fuente literal con el número de nodo al margen."""
    lines = open(os.path.join(REPO, path), encoding="utf-8").read().splitlines()[start - 1 : end]
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, "F5F6FA")
    par = cell.paragraphs[0]
    for i, line in enumerate(lines):
        n = start + i
        tag = marks.get(n, "")
        r = par.add_run(f"{n:>3} {tag:>6} │ ")
        r.font.name = "Consolas"
        r.font.size = Pt(8)
        r.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5) if tag else RGBColor(0x88, 0x88, 0x99)
        r2 = par.add_run(line)
        r2.font.name = "Consolas"
        r2.font.size = Pt(8)
        if i < len(lines) - 1:
            r2.add_break()
    p(f"Fuente: {path.replace(os.sep, '/')} (líneas {start}–{end}).", italic=True, size=9)


def figure(src, caption, max_w=15.5, max_h=11.0):
    w, h = Image.open(src).size
    width = max_w
    if h / w * width > max_h:
        width = max_h * w / h
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    p("Fuente: DataFlow AI (elaboración propia, 27/11/2026)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


def cases_rows(fn):
    names = fn if isinstance(fn, tuple) else (fn,)
    rows = []
    for c in CASES:
        if c["esc"] in names:
            tag = f"{c['esc']} {c['camino']}" if len(names) > 1 else c["camino"]
            rows.append([tag, ROUTE.get((fn, c["camino"]), c["recorrido"]), c["entrada"],
                         c["esperado"], c["obtenido"], "Pasa" if c["ok"] else "Falla"])
    return rows


ENV = (
    "Laptop con Windows 11 Home. Backend: Python 3.12.5 (entorno virtual del proyecto, apps/api/.venv) "
    "y coverage.py 7.17.5 con medición de ramas, instalado en una carpeta aparte sin cambiar las "
    "dependencias del proyecto. Frontend: Node.js 24.13.0 con su ejecutor de pruebas (node:test) y su "
    "cobertura integrada. Código evaluado: rama develop de DataFlow AI (commit cd6b84e)."
)
SUMMARY = []


def escenario(n, titulo, fn, entorno, parametros, otros, src, graph, nodes_table, vg, caminos_txt,
              salida, evidence, metodo, modulos, procedimiento, dependencias, cov_row):
    doc.add_page_break()
    doc.add_heading(f"Escenario {n}:", level=1)
    label("Datos de Entrada:")
    p(titulo)
    label("Entorno:")
    p(entorno)
    label("Parámetros:")
    bullets(parametros)
    label("Respuesta de otros módulos:")
    p(otros)
    label("Código evaluado:")
    for s in src:
        code(*s)
    label("Grafo de flujo:")
    for g, cap in graph:
        figure(g, cap, max_w=11, max_h=10)
    table(["Nodo", "Instrucción o decisión"], nodes_table, [2, 13.5])
    label("Complejidad ciclomática:")
    for line in vg:
        p(line)
    label("Condiciones iniciales (caminos independientes):")
    for line in caminos_txt:
        p(line)
    doc.add_heading("Datos de Salida:", level=2)
    label("Resultados entregados:")
    for s in salida:
        p(s)
    rows = cases_rows(fn)
    table(["Caso", "Camino", "Entrada", "Esperado", "Obtenido", "Estado"], rows, [1.2, 2.6, 4.3, 3, 3, 1.4])
    label("Estado final de las variables:")
    p("Se adjunta la salida de la ejecución y la cobertura medida:")
    for e, cap in evidence:
        figure(e, cap, max_w=15.5, max_h=9)
    doc.add_heading("Requisitos de configuración para hacer la prueba:", level=2)
    label("Método de Prueba:")
    p(metodo)
    label("Módulos:")
    p(modulos)
    label("Hardware y Software:")
    p(ENV)
    label("Procedimientos o herramientas necesarios:")
    p(procedimiento)
    label("Dependencias o relación con otros casos de prueba:")
    bullets(dependencias)
    SUMMARY.append([str(n), *cov_row, str(len(rows)), f"{sum(r[5] == 'Pasa' for r in rows)}/{len(rows)}"])


# ------------------------------------------------------------------ portada y descripción
for _ in range(5):
    p()
p("Anexo 10: Documento de Pruebas de Caja Blanca", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20)
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16)
p("Plataforma de análisis de datos completamente automático", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
for _ in range(4):
    p()
p("Integrantes:", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p("Sarmiento Montoya, Alexander", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Donayre Alvarez, Jose", align=WD_ALIGN_PARAGRAPH.CENTER)
p()
p("Fecha de ejecución de las pruebas: 27 de noviembre de 2026", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Código evaluado: rama develop (commit cd6b84e) · API 0.42.0", align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

doc.add_heading("Descripción del Caso de Prueba", level=1)
label("Tipo de prueba a realizar:")
p("Pruebas de Caja Blanca")
label("Descripción:")
p(
    "A diferencia de las pruebas de caja negra, aquí se mira el código por dentro. Para cada función "
    "se dibuja su grafo de flujo, se calcula la complejidad ciclomática V(G), se listan los caminos "
    "independientes y se diseña una entrada que obligue a recorrer cada uno. Después se ejecutan los "
    "casos y se mide la cobertura con una herramienta. Se evalúa:"
)
bullets([
    "**Cobertura de sentencias:** cada instrucción se ejecuta al menos una vez.",
    "**Cobertura de ramas (decisiones):** cada decisión toma su salida verdadera y su salida falsa.",
    "**Cobertura de condiciones:** en las decisiones compuestas (con «and» u «or»), cada condición se evalúa como verdadera y como falsa.",
    "**Cobertura de caminos básicos:** un caso por cada camino independiente; su número lo da V(G).",
    "**Valores límite dentro del código:** por ejemplo, un archivo de 5 MB exactos o una mediana justo bajo el umbral.",
])
label("Fórmulas utilizadas:")
bullets([
    "V(G) = P + 1, donde P es el número de nodos predicado (decisiones).",
    "V(G) = A − N + 2, donde A son las aristas y N los nodos del grafo (se usó para comprobar el valor).",
    "Cobertura = elementos ejecutados ÷ elementos totales × 100.",
])
label("Funciones elegidas:")
p(
    "Se eligieron seis funciones del sistema con decisiones claras y que influyen en lo que ve la persona: "
    "el acceso a la cuenta, la validación del archivo al subirlo, la lectura de fechas regionales, el papel "
    "de las fechas en el análisis y la regla que decide a qué servidor de base de datos se puede conectar "
    "(con su comprobación de direcciones IP). Cuatro de ellas se relacionan con escenarios del documento de "
    "caja negra, de modo que ambas pruebas se complementan."
)

summary_anchor = doc.add_paragraph()  # el resumen se inserta al final, cuando se conocen los datos

# ------------------------------------------------------------------ Escenario 1
escenario(
    1, "Autenticación de un usuario: registro e inicio de sesión (IdentityService.authenticate).", "authenticate",
    "La función recibe el correo, la contraseña, la IP y, sólo al registrarse, el nombre. Primero cuenta el intento (límite por correo e IP), luego crea la cuenta o comprueba la contraseña y, si todo va bien, emite una sesión. Para probarla de forma aislada se usaron un repositorio y un verificador de contraseñas en memoria, con el mismo contrato que los reales.",
    ["email (se normaliza: sin espacios y en minúsculas)", "password", "ip", "name (None = inicio de sesión; texto = registro)"],
    "Depende de dos puertos: IdentityRepository (intentos, credenciales, usuarios y sesiones en PostgreSQL) y Passwords (hash Argon2). En la prueba se sustituyeron por dobles en memoria.",
    [("apps/api/src/dataflow/modules/identity/application.py", 42, 71,
      {45: "1", 46: "2", 47: "3", 48: "4", 49: "4", 50: "5", 51: "6", 52: "7", 53: "7", 56: "8·9·10", 57: "11", 58: "11", 59: "12", 62: "13", 63: "13"})],
    [(draw_graph("g1_authenticate",
                 {1: (1, 0), 2: (1, 1), 3: (2.2, 1.6), 4: (1, 2.2), 5: (0, 3.2), 6: (-0.6, 4.2), 7: (0.5, 4.2),
                  8: (2, 3.2), 9: (1.5, 4.2), 10: (2.5, 4.2), 11: (2, 5.2), 12: (3, 6.1), 13: (1, 6.4)},
                 [(1, 2, ""), (2, 3, "V"), (2, 4, "F"), (4, 5, "V"), (4, 8, "F"), (5, 6, "V"), (5, 7, "F"),
                  (7, 13, ""), (8, 9, "V"), (8, 10, "F"), (9, 11, ""), (10, 11, ""), (11, 12, "V"), (11, 13, "F")],
                 {2, 4, 5, 8, 11}, {3, 6, 12, 13}), "Grafo de flujo de authenticate")],
    [["1", "Normaliza el correo"], ["2", "¿No se admite el intento? (record_attempt = False)"],
     ["3", "Error RATE_LIMITED (429)"], ["4", "Busca las credenciales. ¿Hay nombre? (registro)"],
     ["5", "¿Ya existe una cuenta con ese correo?"], ["6", "Error ACCOUNT_UNAVAILABLE (409)"],
     ["7", "Crea el usuario con la contraseña cifrada"], ["8", "¿Hay credenciales? (elige el hash real o uno ficticio)"],
     ["9", "Usa el hash de la cuenta"], ["10", "Usa un hash ficticio (mismo coste: no revela si el correo existe)"],
     ["11", "Verifica la contraseña. ¿Sin credenciales o contraseña inválida?"], ["12", "Error INVALID_CREDENTIALS (401)"],
     ["13", "Emite el token y guarda la sesión"]],
    ["Nodos predicado: 2, 4, 5, 8 y 11 → P = 5, así que **V(G) = 5 + 1 = 6**.",
     "Comprobación: el grafo tiene 14 aristas y 13 nodos; al unir sus 4 salidas (3, 6, 12 y 13) a un único nodo final quedan 18 aristas y 14 nodos → V(G) = 18 − 14 + 2 = 6.",
     "El nodo 11 es una decisión compuesta («not credentials or not valid»): para la cobertura de condiciones se prueba cada parte por separado."],
    ["C1: 1-2-3 · C2: 1-2-4-5-6 · C3: 1-2-4-5-7-13 · C4: 1-2-4-8-10-11-12 · C5: 1-2-4-8-9-11-12 · C6: 1-2-4-8-9-11-13.",
     "Los caminos que combinan «hay credenciales» en el nodo 8 con «no hay credenciales» en el 11 (o al revés) no son posibles: ambos nodos preguntan por la misma variable. Por eso los 6 caminos factibles coinciden con V(G)."],
    ["Los seis caminos se recorrieron y cada uno dio el resultado esperado: el límite de intentos bloquea antes de mirar la cuenta, el registro rechaza un correo existente, el correo inexistente y la contraseña errónea dan el mismo error 401 (no se revela qué falló) y las credenciales correctas emiten una sesión válida.",
     "Cobertura de condiciones del nodo 11: «not credentials» verdadera (C4) y falsa (C5, C6); «not valid» verdadera (C5) y falsa (C6)."],
    [(py_evidence("ev1", "authenticate", ["IdentityService.authenticate"]), "Ejecución de los casos de authenticate y su cobertura")],
    "Se usó la prueba del camino básico (McCabe): grafo de flujo, V(G) y un caso por camino independiente, más cobertura de condiciones en la decisión compuesta. Las dependencias externas se sustituyeron por dobles de prueba en memoria para ejecutar sólo la lógica de la función.",
    "Módulo identity (capa application: IdentityService) y su contrato (User, SessionIdentity). No intervienen la base de datos ni HTTP.",
    "Ejecutar casos.py con «python -m coverage run --branch» desde apps/api y obtener el resumen por función con «coverage json». Herramientas: coverage.py y los dobles Repo y Passwords definidos en casos.py.",
    ["Relacionado con los escenarios 1 y 2 de caja negra (registro e inicio de sesión), que prueban la misma lógica desde la interfaz.", "Lo cubren también las pruebas automáticas del proyecto (tests de identidad en apps/api/tests)."],
    ["IdentityService.authenticate", "6", f"{COV['IdentityService.authenticate']['pct']:.0f} %"],
)

# ------------------------------------------------------------------ Escenario 2
ts_lines = [l.replace("ℹ ", "").replace("✔", "PASA").replace("✖", "FALLA") for l in SAL_TS if l.startswith(("✔", "✖")) or ("|" in l and "---" not in l)]
escenario(
    2, "Validación del archivo al elegirlo en «Nuevo análisis» (fileProblem, interfaz web).", "fileProblem",
    "La función se ejecuta en el navegador en cuanto la persona elige un archivo. Devuelve el motivo del rechazo o null si el archivo es aceptable. Se probó una copia literal de la función, extraída automáticamente del archivo fuente, con el ejecutor de pruebas de Node.js.",
    ["file.name (extensión, sin distinguir mayúsculas)", "file.size (bytes; máximo 5 MB = 5 242 880)"],
    "Ninguna: es una función pura. Su resultado decide si la pantalla de importación acepta el archivo o muestra el mensaje.",
    [("apps/web/src/features/ingestion/csv-workspace.tsx", 668, 678,
      {669: "1", 670: "2", 671: "3", 672: "4", 673: "5", 674: "6 / 7", 675: "8", 676: "9", 677: "10"})],
    [(draw_graph("g2_fileproblem",
                 {1: (0, 0), 2: (0, 1), 3: (1.3, 1), 4: (0, 2), 5: (1.3, 2), 6: (0, 3), 7: (1.3, 3), 8: (0, 4), 9: (1.3, 4), 10: (0, 5)},
                 [(1, 2, ""), (2, 3, "V"), (2, 4, "F"), (4, 5, "V"), (4, 6, "F"), (6, 7, "V"), (6, 8, "F"), (8, 9, "V"), (8, 10, "F")],
                 {2, 4, 6, 8}, {3, 5, 7, 9, 10}), "Grafo de flujo de fileProblem")],
    [["1", "Pasa el nombre a minúsculas"], ["2", "¿Es .xls, .xlsm o .xlsb?"], ["3", "«Sólo se admiten libros .xlsx…»"],
     ["4", "¿No es .csv, .xlsx ni .pdf?"], ["5", "«Selecciona un archivo CSV, un libro de Excel (.xlsx) o un PDF con tablas.»"],
     ["6", "¿Tamaño 0?"], ["7", "«El archivo está vacío.»"], ["8", "¿Más de 5 MB?"], ["9", "«El archivo debe tener como máximo 5 MB.»"],
     ["10", "Devuelve null (archivo aceptado)"]],
    ["Nodos predicado: 2, 4, 6 y 8 → **V(G) = 4 + 1 = 5**.", "Comprobación: 9 aristas y 10 nodos; al unir sus 5 salidas a un nodo final quedan 14 aristas y 11 nodos → V(G) = 14 − 11 + 2 = 5."],
    ["C1: 1-2-3 · C2: 1-2-4-5 · C3: 1-2-4-6-7 · C4: 1-2-4-6-8-9 · C5: 1-2-4-6-8-10.",
     "Se añadió C6, que repite el camino C5 con el valor límite exacto (5 MB) y una extensión en mayúsculas («.CSV»)."],
    ["Los cinco caminos y el caso límite dieron el resultado esperado. Un archivo de exactamente 5 MB se acepta (la condición es «mayor que»), y la extensión se reconoce sin importar las mayúsculas."],
    [(console("ev2", ts_lines, "node --test --experimental-test-coverage casos.test.ts"), "Ejecución de los casos de fileProblem y cobertura de Node.js")],
    "Prueba del camino básico con análisis de valores límite en la decisión del tamaño (nodo 8).",
    "Funcionalidad ingestion de la interfaz web (apps/web/src/features/ingestion).",
    "Extraer la función del archivo fuente a fileProblem.ts y ejecutar «node --test --experimental-test-coverage casos.test.ts». Herramientas: Node.js 24 (node:test, assert y cobertura V8).",
    ["Relacionado con el escenario 4 de caja negra (casos 1 a 3), donde los mismos mensajes se vieron en la interfaz."],
    ["fileProblem", "5", "100 %"],
)

# ------------------------------------------------------------------ Escenario 3
escenario(
    3, "Lectura de una fecha regional (as_date y su ayudante calendar).", "as_date",
    "Al leer un CSV regional, el sistema decide el orden de las fechas de cada columna (año-mes-día, día-mes-año o mes-día-año) y convierte cada valor a la forma canónica AAAA-MM-DD. Si un valor no se puede leer, devuelve None y la columna se deja como texto.",
    ["value (texto de la celda)", "order: year_month_day, day_month_year o month_day_year"],
    "La usa la regla regional-values-v1 al leer el archivo (subproceso de ingesta). Depende de calendar, que valida la fecha con el calendario real.",
    [("apps/api/src/dataflow/platform/regional.py", 90, 109,
      {91: "c", 92: "c", 93: "c", 94: "c", 98: "1", 99: "2", 100: "3", 101: "4", 102: "5", 103: "6", 104: "7", 105: "8", 106: "9", 107: "10", 108: "11", 109: "12"})],
    [(draw_graph("g3_as_date",
                 {1: (1, 0), 2: (0, 1), 3: (0, 2), 4: (-0.6, 3), 5: (0.6, 3), 6: (2.2, 1), 7: (2.2, 2), 8: (1.6, 3), 9: (2.8, 3), 10: (2.8, 4), 11: (2.2, 5), 12: (3.4, 5)},
                 [(1, 2, "V"), (1, 6, "F"), (2, 3, ""), (3, 4, "V"), (3, 5, "F"), (6, 7, ""), (7, 8, "V"), (7, 9, "F"), (9, 10, ""), (10, 11, "V"), (10, 12, "F")],
                 {1, 3, 7, 10}, {4, 5, 8, 11, 12}), "Grafo de flujo de as_date")],
    [["1", "¿El orden es año-mes-día?"], ["2", "Aplica el patrón AAAA/MM/DD"], ["3", "¿No coincide?"], ["4", "Devuelve None"],
     ["5", "Devuelve calendar(año, mes, día)"], ["6", "Aplica el patrón DD/MM/AAAA"], ["7", "¿No coincide?"], ["8", "Devuelve None"],
     ["9", "Toma los tres números"], ["10", "¿El orden es día-mes-año?"], ["11", "calendar(año, segundo, primero)"], ["12", "calendar(año, primero, segundo)"],
     ["c", "calendar: ¿año ≥ 1? y captura de ValueError si la fecha no existe"]],
    ["as_date: nodos predicado 1, 3, 7 y 10 → **V(G) = 5**.", "calendar: una decisión (año ≥ 1) y un manejador de excepción → V(G) = 3."],
    ["as_date — C1: 1-2-3-4 · C2: 1-2-3-5 · C3: 1-6-7-8 · C4: 1-6-7-9-10-11 · C5: 1-6-7-9-10-12.",
     "calendar — los caminos «fecha válida» (C4), «fecha imposible» (C6, excepción) y «año cero» (C7) completan sus 3 caminos."],
    ["Los siete casos dieron el resultado esperado: el mismo texto se lee distinto según el orden, una fecha imposible (31 de febrero) y el año cero se rechazan, y una fecha día-mes y otra mes-día terminan en el mismo valor canónico."],
    [(py_evidence("ev3", "as_date", ["as_date", "calendar"]), "Ejecución de los casos de as_date y su cobertura")],
    "Prueba del camino básico en as_date y en calendar, con valores límite del calendario (31/02 y año 0).",
    "Plataforma compartida (platform/regional.py, regla regional-values-v1), usada por el módulo ingestion.",
    "Ejecutar casos.py con coverage.py desde apps/api (mismo procedimiento del escenario 1).",
    ["Relacionado con el escenario 4 de caja negra (caso 5: CSV regional con fechas día/mes/año).", "Protegido también por tests/test_phase18_sources.py."],
    ["as_date + calendar", "5 + 3", f"{COV['as_date']['pct']:.0f} %"],
)

# ------------------------------------------------------------------ Escenario 4
escenario(
    4, "Papel de una columna de fecha en el análisis (date_role y su ayudante median, regla date-role-v1).", "date_role",
    "Decide si una fecha registra eventos (ventas por día: tiene sentido su evolución mensual) o describe al registro (fecha de ingreso de cada empleado: no es una línea de tiempo). Es un atributo sólo si hay una clave única por fila y la mediana de registros por mes es menor que 2.",
    ["unique_key (hay una clave única por fila)", "per_month (registros de cada mes con al menos uno)", "MIN_EVENTS_PER_MONTH = 2"],
    "La comparten la inspección del dataset y la comprensión del negocio, para que nunca digan cosas distintas. Su resultado decide si la investigación analiza la evolución mensual.",
    [("apps/api/src/dataflow/platform/timing.py", 24, 39,
      {25: "m1", 26: "m2", 27: "m3", 29: "m4", 30: "m5", 31: "m6", 37: "1·2·3", 38: "4", 39: "5"})],
    [(draw_graph("g4_date_role", {1: (0, 0), 2: (0, 1), 3: (0, 2), 4: (0, 3), 5: (1.4, 2.4)},
                 [(1, 2, "V"), (1, 5, "F"), (2, 3, "V"), (2, 5, "F"), (3, 4, "V"), (3, 5, "F")], {1, 2, 3}, {4, 5}),
      "Grafo de flujo de date_role (la condición compuesta se separa en sus tres partes)"),
     (draw_graph("g4_median", {1: (0, 0), 2: (0, 1), 3: (1.3, 1), 4: (0, 2), 5: (1.3, 2), 6: (0, 3)},
                 [(1, 2, ""), (2, 3, "V"), (2, 4, "F"), (4, 5, "V"), (4, 6, "F")], {2, 4}, {3, 5, 6}),
      "Grafo de flujo de median")],
    [["1", "¿Hay clave única por fila?"], ["2", "¿Hay al menos un mes con registros?"], ["3", "¿La mediana por mes es menor que 2?"],
     ["4", "Devuelve «attribute»"], ["5", "Devuelve «events»"],
     ["m1–m6", "median: ordena (1); ¿lista vacía? (2) → 0,0 (3); ¿cantidad impar? (4) → valor central (5); si no, promedio de los dos centrales (6)"]],
    ["date_role: la línea 37 tiene una sola decisión con tres condiciones unidas por «and». Separadas, dan 3 nodos predicado → **V(G) = 4**.",
     "median: nodos predicado 2 y 4 → **V(G) = 3**."],
    ["date_role — C1: 1-5 · C2: 1-2-5 · C3: 1-2-3-5 · C4: 1-2-3-4.", "median — M1: 1-2-3 · M2: 1-2-4-5 · M3: 1-2-4-6."],
    ["Los siete casos dieron el resultado esperado. Sólo C4 (clave única y mediana 1) clasifica la fecha como atributo; basta con que falte cualquiera de las tres condiciones para que sea de eventos. La mediana se calcula bien con listas vacías, impares y pares.",
     "Cobertura de condiciones: cada una de las tres condiciones toma el valor falso en un caso distinto (C1, C2, C3) y las tres son verdaderas en C4."],
    [(py_evidence("ev4", "date_role", ["date_role", "median"]), "Ejecución de los casos de date_role y median con su cobertura")],
    "Prueba del camino básico con cobertura de condiciones múltiples (la herramienta mide la línea compuesta como una sola rama; por eso se diseñó un caso por condición).",
    "Plataforma compartida (platform/timing.py), usada por los módulos inspection y comprehension.",
    "Ejecutar casos.py con coverage.py desde apps/api.",
    ["Relacionado con la pestaña Investigación (escenario 7 de caja negra): decide si se plantean preguntas de evolución mensual.", "Protegido también por tests/test_phase28_criteria.py."],
    ["date_role + median", "4 + 3", f"{COV['date_role']['pct']:.0f} %"],
)

# ------------------------------------------------------------------ Escenario 5
escenario(
    5, "Destino permitido para una conexión a base de datos (decide, regla database-destination-v1).", "decide",
    "Quien conecta a la base de datos es el servidor de DataFlow, así que un destino cualquiera podría usarse para llegar a su red interna (ataque SSRF). La función recibe el servidor, sus direcciones ya resueltas y la política, y devuelve la dirección a la que conectar o el motivo del rechazo.",
    ["server (nombre escrito por la persona)", "addresses (direcciones resueltas por DNS)", "policy: allowed_hosts (lista), public (modo público) y denied (redes prohibidas)"],
    "La llaman la API (para responder rápido) y el subproceso de ingesta justo antes de conectar. Usa is_public, is_denied y networks.",
    [("apps/api/src/dataflow/platform/destinations.py", 120, 141,
      {130: "1", 131: "2", 132: "3", 133: "4·5·6", 134: "7", 135: "8", 136: "9", 137: "10", 138: "11", 139: "11", 140: "12", 141: "13"})],
    [(draw_graph("g5_decide",
                 {1: (1, 0), 2: (2.3, 0.6), 3: (1, 1.2), 4: (0, 2.2), 5: (-0.6, 3.2), 6: (0.6, 3.2), 7: (2, 2.2), 8: (3.2, 2.8),
                  9: (2, 3.4), 10: (3.2, 4), 11: (2, 4.6), 12: (3.2, 5.4), 13: (1.4, 5.6)},
                 [(1, 2, "F"), (1, 3, "V"), (3, 4, "V"), (3, 7, "F"), (4, 5, "V"), (4, 6, "F"), (7, 8, "F"), (7, 9, "V"),
                  (9, 10, "F"), (9, 11, "V"), (11, 12, "V"), (11, 13, "F")],
                 {1, 3, 4, 7, 9, 11}, {2, 5, 6, 8, 10, 12, 13}), "Grafo de flujo de decide")],
    [["1", "¿Está activada? (hay lista o modo público)"], ["2", "Rechaza: DISABLED"], ["3", "¿El servidor está en la lista?"],
     ["4", "¿Tiene direcciones?"], ["5", "Permite, fijado a la primera dirección (allowlist)"], ["6", "Rechaza: HOST_UNKNOWN"],
     ["7", "¿Modo público activo?"], ["8", "Rechaza: HOST_NOT_ALLOWED"], ["9", "¿Tiene direcciones?"], ["10", "Rechaza: HOST_UNKNOWN"],
     ["11", "¿Alguna dirección no es pública o está en una red denegada?"], ["12", "Rechaza: HOST_PRIVATE (se rechaza el nombre entero)"],
     ["13", "Permite, fijado a la primera dirección (public)"]],
    ["Nodos predicado: 1, 3, 4, 7, 9 y 11 → **V(G) = 6 + 1 = 7**.", "Comprobación: 12 aristas y 13 nodos; al unir sus 7 salidas a un nodo final quedan 19 aristas y 14 nodos → V(G) = 19 − 14 + 2 = 7."],
    ["C1: 1-2 · C2: 1-3-4-5 · C3: 1-3-4-6 · C4: 1-3-7-8 · C5: 1-3-7-9-10 · C6: 1-3-7-9-11-12 · C7: 1-3-7-9-11-13.",
     "Se añadió C8 para la cobertura de condiciones del nodo 11: una dirección pública (8.8.8.8) que se rechaza sólo porque su red está en la lista de denegadas."],
    ["Los ocho casos dieron el resultado esperado. Un servidor de la lista se permite aunque sea privado (es de confianza) y se compara sin importar las mayúsculas; en modo público, una dirección privada o una de una red denegada hacen que se rechace el nombre entero.",
     "Las ayudantes is_denied y networks se ejecutan dentro de estos casos pero no son objetivo del escenario (su cobertura parcial no afecta a decide). is_public se prueba en el escenario 6."],
    [(py_evidence("ev5", "decide", ["decide"]), "Ejecución de los casos de decide y su cobertura")],
    "Prueba del camino básico y cobertura de condiciones en la decisión compuesta del nodo 11; se eligió por su peso en la seguridad (prevención de SSRF).",
    "Plataforma compartida (platform/destinations.py), usada por el módulo ingestion y por el subproceso de lectura de bases de datos.",
    "Ejecutar casos.py con coverage.py desde apps/api.",
    ["Relacionado con el escenario 6 de caja negra (conexión a base de datos), que sólo pudo probar los rechazos.", "Protegido también por tests/test_phase32_public_databases.py y tests/test_phase32b_connector.py."],
    ["decide", "7", f"{COV['decide']['pct']:.0f} %"],
)

# ------------------------------------------------------------------ Escenario 6
escenario(
    6, "Clasificación de una dirección IP como pública (is_public y su ayudante embedded_ipv4).", ("is_public", "embedded_ipv4"),
    "Antes de permitir un destino en modo público, cada dirección debe ser pública. Una IPv6 puede llevar una IPv4 dentro (mapeada, NAT64 o 6to4); si esa IPv4 es privada, la dirección no es pública aunque la IPv6 lo parezca. Así se evita esquivar la regla escribiendo una IP interna en formato IPv6.",
    ["value (dirección en texto, con o sin zona «%»)"],
    "La usa decide (escenario 5). embedded_ipv4 extrae la IPv4 incluida en una IPv6.",
    [("apps/api/src/dataflow/platform/destinations.py", 73, 95,
      {74: "e1", 75: "e2", 76: "e3", 77: "e4", 78: "e5", 79: "e6", 80: "e7", 81: "e8", 82: "e9", 88: "1", 89: "1", 90: "1", 91: "2", 92: "3", 93: "4", 94: "5", 95: "6"})],
    [(draw_graph("g6_is_public", {1: (0, 0), 2: (1.3, 0.6), 3: (0, 1.2), 4: (0, 2.2), 5: (1.3, 2.8), 6: (0, 3.4)},
                 [(1, 2, "V"), (1, 3, "F"), (3, 4, ""), (4, 5, "V"), (4, 6, "F")], {1, 4}, {2, 5, 6}),
      "Grafo de flujo de is_public (nodo 1: ¿error al leer la dirección?)"),
     (draw_graph("g6_embedded", {1: (0, 0), 2: (1.3, 0), 3: (0, 1), 4: (1.3, 1), 5: (0, 2), 6: (1.3, 2), 7: (0, 3), 8: (1.3, 3), 9: (0, 4)},
                 [(1, 2, "V"), (1, 3, "F"), (3, 4, "V"), (3, 5, "F"), (5, 6, "V"), (5, 7, "F"), (7, 8, "V"), (7, 9, "F")],
                 {1, 3, 5, 7}, {2, 4, 6, 8, 9}), "Grafo de flujo de embedded_ipv4")],
    [["1", "is_public: lee la dirección. ¿Error de formato?"], ["2", "Devuelve False (lo que no es una dirección no es público)"],
     ["3", "Obtiene la IPv4 incluida (embedded_ipv4)"], ["4", "¿Hay IPv4 incluida y no es global?"], ["5", "Devuelve False"],
     ["6", "Devuelve «es global y no es multidifusión»"],
     ["e1–e9", "embedded_ipv4: ¿IPv4? (1) → None (2); ¿mapeada? (3) → su IPv4 (4); ¿NAT64? (5) → últimos 32 bits (6); ¿6to4? (7) → su IPv4 (8); si no, None (9)"]],
    ["is_public: un manejador de excepción (nodo 1) y una decisión compuesta (nodo 4) → **V(G) = 3**; separando las dos condiciones del nodo 4, 4.",
     "embedded_ipv4: nodos predicado 1, 3, 5 y 7 → **V(G) = 5**."],
    ["is_public — C1: 1-2 · C2: 1-3-4-5 · C3: 1-3-4-6; C4 a C6 repiten el camino C3 para cubrir las condiciones de la expresión final (privada, multidifusión y NAT64 con IPv4 pública).",
     "embedded_ipv4 — C1: 1-2 · C2: 1-3-4 · C3: 1-3-5-6 · C4: 1-3-5-7-8 · C5: 1-3-5-7-9."],
    ["Los once casos dieron el resultado esperado. Una IPv4 privada escondida en una IPv6 mapeada se rechaza; la multidifusión global (ff0e::1), que Python considera «global», se rechaza por la segunda condición; y una NAT64 que contiene una IPv4 pública se acepta."],
    [(py_evidence("ev6a", "is_public", ["is_public"]), "Ejecución de los casos de is_public y su cobertura"),
     (py_evidence("ev6b", "embedded_ipv4", ["embedded_ipv4"]), "Ejecución de los casos de embedded_ipv4 y su cobertura")],
    "Prueba del camino básico, con cobertura de condiciones en el nodo 4 y en la expresión de retorno.",
    "Plataforma compartida (platform/destinations.py).",
    "Ejecutar casos.py con coverage.py desde apps/api.",
    ["Depende del escenario 5: decide llama a is_public por cada dirección.", "Protegido también por tests/test_phase32_public_databases.py."],
    ["is_public + embedded_ipv4", "3 + 5", f"{COV['is_public']['pct']:.0f} %"],
)


# ------------------------------------------------------------------ Resumen (insertado tras la descripción)
total = len(CASES)
passed = sum(c["ok"] for c in CASES)
doc.add_page_break()
doc.add_heading("Resultados globales", level=1)
p(f"Se ejecutaron **{total} casos** sobre 6 escenarios (8 funciones con sus ayudantes): **{passed} pasan** y "
  f"{total - passed} fallan. Todas las funciones objetivo alcanzan el **100 % de cobertura de sentencias y de "
  "ramas**, y en las decisiones compuestas se cubrió además cada condición por separado.")
table(["Esc.", "Función", "V(G)", "Cobertura", "Casos", "Pasan"], SUMMARY, [1.2, 5.6, 1.8, 2.4, 1.6, 2])
label("Cobertura medida por función (coverage.py con ramas y cobertura de Node.js):")
cov_rows = []
for k in ["IdentityService.authenticate", "as_date", "calendar", "date_role", "median", "decide", "is_public", "embedded_ipv4"]:
    c = COV[k]
    cov_rows.append([k, f"{c['stmts'] - c['miss']}/{c['stmts']}", f"{c['br'] - c['brmiss']}/{c['br']}", f"{c['pct']:.1f} %".replace(".", ",")])
cov_rows.append(["fileProblem (TypeScript)", "100 % de líneas", "100 % de ramas", "100,0 %"])
table(["Función", "Sentencias", "Ramas", "Total"], cov_rows, [6, 3, 3, 3.5])
doc.add_heading("Observaciones", level=1)
bullets([
    "No se encontraron defectos en las funciones evaluadas: todos los caminos devuelven lo que dice su documentación.",
    "En authenticate hay combinaciones de caminos que no son posibles (los nodos 8 y 11 dependen de la misma variable). Es correcto y se señala para justificar que los caminos factibles coinciden con V(G).",
    "coverage.py mide una condición compuesta como una sola rama (por ejemplo, la línea 37 de timing.py). Por eso, además del 100 % de ramas, se diseñaron casos para cada condición.",
    "Las ayudantes is_denied y networks (destinations.py) quedaron con cobertura parcial porque no eran objetivo; sus ramas de error (dirección ilegible, red mal escrita) se pueden añadir en una ampliación.",
])
doc.add_heading("Conclusiones", level=1)
bullets([
    "Las reglas que más influyen en la seguridad (acceso a la cuenta, destinos de bases de datos y clasificación de direcciones IP) recorren todos sus caminos con el resultado esperado, incluidos los intentos de esquivarlas (IPv4 privada dentro de una IPv6, red denegada, correo inexistente con el mismo coste de verificación).",
    "Las reglas de lectura y análisis (fechas regionales y papel de las fechas) separan bien cada caso límite: fechas imposibles, año cero, mediana justo bajo el umbral.",
    "Las pruebas de caja blanca complementan las de caja negra: aquellas confirmaron el comportamiento desde la interfaz y éstas demuestran que no queda ningún camino del código sin ejecutar en las funciones evaluadas.",
])

# Mover el bloque de resultados globales justo después de la descripción.
body = doc.element.body
start = None
for i, el in enumerate(list(body)):
    if el.tag.endswith("}p") and "Resultados globales" in "".join(el.itertext()):
        start = i - 1  # el salto de página previo
        break
elements = list(body)[start:-1]  # sin sectPr
anchor = summary_anchor._p
for el in elements:
    anchor.addprevious(el)
anchor.getparent().remove(anchor)

doc.save(OUT)
print("OK", OUT, "figuras:", fig_no[0], "casos:", total, passed)
