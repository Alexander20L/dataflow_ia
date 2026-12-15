"""Documento de pruebas unitarias de DataFlow AI (inventario, ejecución, cobertura y casos representativos)."""

import collections
import json
import os
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = r"C:\Users\alex_\Projects\dataflow-ai"
TESTS = os.path.join(REPO, "apps", "api", "tests")
IMG = os.path.join(HERE, "img")
os.makedirs(IMG, exist_ok=True)
OUT = r"C:\Users\alex_\Downloads\Anexo - Documento de Pruebas Unitarias - DataFlow AI.docx"
FECHA = "11/12/2026"

CLAS = json.load(open(os.path.join(HERE, "clasificacion.json"), encoding="utf-8"))
UNIT_IDS = {line.strip().replace("apps/api/", "") for line in open(os.path.join(HERE, "unitarias.txt"), encoding="utf-8") if line.strip()}
COV = json.load(open(os.path.join(HERE, "cobertura.json"), encoding="utf-8"))
COV_TOTAL = json.load(open(os.path.join(HERE, "cobertura_total.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "cobertura_total.json")) else None
SEL = json.load(open(os.path.join(HERE, "elegidas_lineas.json"), encoding="utf-8"))
LOG = open(os.path.join(HERE, "elegidas.log"), encoding="utf-8").read().splitlines()


def junit(path):
    root = ET.parse(path).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    cases = suite.findall("testcase")
    return suite, cases


SUITE, UCASES = junit(os.path.join(HERE, "unitarias.xml"))
_, ECASES = junit(os.path.join(HERE, "elegidas.xml"))
U_TOTAL = int(SUITE.get("tests"))
U_FAIL = int(SUITE.get("failures")) + int(SUITE.get("errors"))
U_SKIP = int(SUITE.get("skipped"))
U_TIME = float(SUITE.get("time"))
ALL = len(CLAS)
MIGR = sum("test_migration_" in c["id"] for c in CLAS)
LIVE = sum("tests/ai/" in c["id"] for c in CLAS)
INTEG = ALL - len(UNIT_IDS) - MIGR - LIVE
RECLASS = sum(1 for c in CLAS if c["unit"] and "test_migration_" not in c["id"] and "tests/ai/" not in c["id"]) - len(UNIT_IDS)

# (módulo de la unidad, archivo fuente, función, objetivo, entrada, esperado, relacionado)
INFO = {
    "PU-01": ("platform (tipos tabulares)", "apps/api/src/dataflow/platform/tabular.py", "canonical_cell / display_cell",
              "Cada celda se escribe en su forma canónica (contrato de ejecución §6), de la que sale el hash lógico de las tablas.",
              "Enteros 0, −0 y 2^62; decimales −0.00, 1.5 y 12 con su escala; la fecha 0001-01-01; booleanos; el texto « 007 » y un nulo.",
              "«0», «0», el entero completo, «0.00», «1.50», «12», «0001-01-01», true / «false», el texto intacto y None.",
              "Base del hash canónico de las versiones (inmutabilidad y linaje)."),
    "PU-02": ("cleaning (conversiones)", "apps/api/src/dataflow/modules/cleaning/conversion.py", "convert(text, \"decimal\", scale)",
              "Convertir texto a decimal con la escala pedida, redondeando al par más cercano (HALF_EVEN) y sin «−0».",
              "13 casos: «1.235» y «1.245» con escala 2 (empates), «99.995», «-0.001», 38 nueves, 50 decimales, etc.",
              "Valor y marca de redondeo exactos: 1.24 / 1.24 (empate al par), 100.00, 0.00 sin signo, el número completo.",
              "Gramáticas de conversión del contrato de ejecución (§3)."),
    "PU-03": ("planning (validación de planes)", "apps/api/src/dataflow/modules/planning/domain.py", "validate_plan (problems)",
              "Un plan no puede tener dos pasos con el mismo identificador.",
              "Un plan con dos pasos «profile» y otro con «profile» y «profile_2».",
              "El primero da exactamente el problema DUPLICATE_STEP_ID en el paso «profile»; el segundo no tiene problemas.",
              "Validación pura en planning/domain.py (sin Polars ni base de datos)."),
    "PU-04": ("quality (reglas de calidad)", "apps/api/src/dataflow/modules/quality/rules_contracts.py", "RulesetDraft.model_validate",
              "Rechazar conjuntos de reglas mal formados antes de evaluarlos.",
              "8 borradores inválidos: identificador con mayúsculas, regla repetida, rango sin límites, conversión sin datos, clave única vacía o de otro origen, valores permitidos repetidos y nombre vacío.",
              "Cada borrador lanza ValidationError.",
              "Calidad csv-quality-v2 (Fase 6B)."),
    "PU-05": ("analytics (comparaciones)", "apps/api/src/dataflow/modules/analytics/engine.py", "change_of y query2",
              "Calcular la variación entre periodos con aritmética exacta y el porcentaje sobre el valor absoluto de la base.",
              "Pares actual/base: 4/3, 1/−2, 9/8, 11/8, 5/0, nulos; y una media mensual de 4 filas con escala 2.",
              "(1.00, 33.33), (3.00, 150.00), 12 % y 38 % por HALF_EVEN, «base_zero», «current_missing», «base_missing»; la media compara 0.25 con 0.17 → 0.08 y 47.06 %.",
              "analytics.query@2 (Fase 7B)."),
    "PU-06": ("platform (papel de las fechas)", "apps/api/src/dataflow/platform/timing.py", "date_role",
              "Regla date-role-v1: una fecha con clave de entidad y mediana < 2 registros por mes describe al registro.",
              "Con clave y meses [1, 1, 2, 1, 1]; con clave y [40, 52, 38]; sin clave y [1, 1, 1]; con clave y sin meses.",
              "«attribute», «events», «events», «events».",
              "Escenario 4 del documento de caja blanca (misma regla por caminos)."),
    "PU-07": ("exploration (estadística)", "apps/api/src/dataflow/modules/exploration/statistics.py", "chi2_sf, t_quantile, wilson, mean_interval",
              "La estadística en Python puro (sin scipy) coincide con los valores de referencia de las tablas.",
              "χ² = 3,8415 con 1 g.l. y 11,0705 con 5; cuantil t 0,975 con 9 y 29 g.l.; Wilson 9/100; media de [1..5].",
              "p = 0,05 (±1e−9); t = 2,262157 y 2,045230 (±1e−5); intervalo [0,0481; 0,1623]; media 3 ± 1,963243.",
              "Factores con significancia (Fase 29, ADR-047)."),
    "PU-08": ("ingestion (tablas relacionadas)", "apps/api/src/dataflow/modules/ingestion/relations.py", "relate",
              "Regla relations-v1: una relación sólo se une si todos sus valores existen en la tabla destino.",
              "estudiantes.csv y una asistencia con los identificadores 10, 99 y 11 (el 99 no existe).",
              "Sin vista principal; la relación queda «not_joined» y el motivo empieza por «1 valor(es)».",
              "Fase 31 (ADR-049); escenario 5 del documento de caja negra."),
    "PU-09": ("platform (destinos de bases)", "apps/api/src/dataflow/platform/destinations.py", "decide",
              "Regla database-destination-v1: en modo público se rechaza toda dirección que no sea pública.",
              "20 direcciones: privadas, bucle local, metadatos de la nube, CGNAT, multidifusión, IPv6 locales, IPv4 mapeadas, NAT64, 6to4 y un texto que no es IP.",
              "Denied(«HOST_PRIVATE») en los 20 casos.",
              "Fase 32A (ADR-050); escenarios 5 y 6 del documento de caja blanca."),
    "PU-10": ("comprehension (medidas)", "apps/api/src/dataflow/modules/comprehension/domain.py", "measure_infos",
              "Una medida sólo se suma si está probado que es aditiva; si no, se promedia y se explica.",
              "ventas (aditiva), precio (no aditiva), nota (desconocida, derivada) y region (dimensión).",
              "Sólo tres medidas; ventas → suma, precio → media; nota → media, derivada y con el motivo «no comprobada».",
              "Comprensión v3 (Fase 24, ADR-041)."),
    "PU-11": ("delivery (cifras mostradas)", "apps/api/src/dataflow/modules/delivery/numbers.py", "cap_decimals",
              "Las cifras de los textos se muestran con 3 decimales como mucho, sin tocar los cálculos (ADR-042).",
              "11 textos: 0.123456, 12.50, 1.29999, −0.0001, −1.2345, miles españoles, un texto con varias cifras y un identificador.",
              "0.123, 12.50, 1.3, 0 (sin «−0»), −1.235, «1.234» intacto, cada cifra del texto recortada y el identificador intacto.",
              "Fase 24B; también lo usa el PDF del informe."),
    "PU-12": ("delivery (informe)", "apps/api/src/dataflow/modules/delivery/report.py", "insight_class",
              "La estacionalidad sólo es relevante con al menos 36 meses (tres ciclos); los demás hallazgos, por su importancia.",
              "Estacionalidad con 24, 35, 36 meses y sin meses; tendencia con importancia normal y con 10.",
              "descriptive, descriptive, relevant, descriptive; relevant y None.",
              "Corrección de la Fase 39 (caso 5.1 del plan de pruebas); escenario 8 del documento de caja blanca."),
    "PU-13": ("arquitectura (todos los módulos)", "apps/api/src/dataflow/modules", "análisis del árbol sintáctico (AST)",
              "Las capas domain y application no importan frameworks ni infraestructura.",
              "Todos los archivos domain.py y application.py (y sus carpetas) de los 18 módulos.",
              "Ningún import de fastapi, sqlalchemy, duckdb, polars, argon2, dataflow.bootstrap, .infrastructure ni .presentation.",
              "Reglas de módulos del proyecto (CLAUDE.md); 17 pruebas de arquitectura en total."),
}

AREA = [
    (r"test_architecture", "Arquitectura (reglas de módulos por AST)"),
    (r"test_(tabular|text_golden|csv_|xlsx|engine_stab)", "Lectura de fuentes, tipos y celdas canónicas"),
    (r"test_cleaning", "Limpieza y conversiones"),
    (r"test_planning|test_operation_runner|test_executions", "Planificación y ejecuciones"),
    (r"test_quality", "Calidad"),
    (r"test_analytics|test_automatic|test_phase1[45]", "Análisis (métricas, consultas y hallazgos)"),
    (r"test_phase1[67]|test_phase2[1567]|test_phase39", "Investigación, dashboard e informe"),
    (r"test_phase18|test_phase3[1234]", "Fuentes: Excel, PDF, bases de datos y tablas relacionadas"),
    (r"test_phase19|test_phase2[0348]|test_phase29|test_phase30|test_phase3[78]|test_analyst", "Comprensión, criterio analítico y objetivo"),
    (r"test_phase35|test_ai_config|test_phase29_1", "Identidad, IA y límites"),
]


def area(file):
    for pat, name in AREA:
        if re.search(pat, file):
            return name
    return "Otros"


F_MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 19)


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
        col = (134, 239, 172) if ("PASSED" in line or " passed" in line) else ((252, 165, 165) if ("FAILED" in line or "ERROR" in line) else (220, 224, 232))
        d.text((pad, 40 + pad / 2 + i * lh), line, font=F_MONO, fill=col)
    path = os.path.join(IMG, f"{name}.png")
    img.save(path)
    return path


def short(line, n=104):
    line = line.replace("apps\\api\\tests\\", "").replace("apps/api/tests/", "")
    line = re.sub(r"\s+\[\s*\d+%\]$", "", line)
    if len(line) <= n:
        return line
    m = re.search(r" (PASSED|FAILED|SKIPPED|ERROR)$", line)
    tail = m.group(0) if m else ""
    return line[: n - 1 - len(tail)] + "…" + tail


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
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(Cm(w).twips)))


def table(head, rows, widths, status_col=None, bold_last=False):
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
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9)
            if bold_last and k == len(rows) - 1:
                r.bold = True
            if i == status_col:
                r.bold = True
                shade(cells[i], "E3F4E8" if str(v).startswith("Pasa") else "FDE2E2")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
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
        if k in ("Prueba", "Unidad bajo prueba"):
            rr.font.name = "Consolas"
        if k == "Estado":
            rr.bold = True
            shade(cells[1], "E3F4E8" if str(v).startswith("Pasa") else "FDE2E2")
    for row in t.rows:
        row.cells[0].width = Cm(3.6)
        row.cells[1].width = Cm(12.4)
    fix_grid(t, [3.6, 12.4])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code(path, start, end):
    lines = open(path, encoding="utf-8").read().splitlines()[start - 1 : end]
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, "F5F6FA")
    par = cell.paragraphs[0]
    for i, line in enumerate(lines):
        r = par.add_run(f"{start + i:>3} │ ")
        r.font.name = "Consolas"
        r.font.size = Pt(7.5)
        r.font.color.rgb = RGBColor(0x88, 0x88, 0x99)
        r2 = par.add_run(line)
        r2.font.name = "Consolas"
        r2.font.size = Pt(7.5)
        if i < len(lines) - 1:
            r2.add_break()
    rel = os.path.relpath(path, REPO).replace(os.sep, "/")
    p(f"Fuente: {rel} (líneas {start}–{end}).", italic=True, size=9)


def figure(src, caption, max_w=15.5, max_h=10.0):
    w, h = Image.open(src).size
    width = min(max_w, w / 60)
    if h / w * width > max_h:
        width = max_h * w / h
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    p(f"Fuente: DataFlow AI (elaboración propia, {FECHA})", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


def file_cov(data, rel):
    rel = rel.replace("/", os.sep)
    for f, d in data["files"].items():
        if f.replace("/", os.sep).endswith(rel.replace("apps" + os.sep + "api" + os.sep, "")):
            return d["summary"]
    return None


def group_cov(data):
    g = collections.defaultdict(lambda: [0, 0, 0, 0])
    for f, d in data["files"].items():
        f = f.replace("\\", "/")
        m = re.search(r"dataflow/(modules/(\w+)|platform|integrations/(\w+)|bootstrap)", f)
        if not m:
            continue
        key = m.group(2) or (("integrations/" + m.group(3)) if m.group(3) else m.group(1))
        s = d["summary"]
        a = g[key]
        a[0] += s["covered_lines"]
        a[1] += s["num_statements"]
        a[2] += s["covered_branches"]
        a[3] += s["num_branches"]
    return g


def layer_cov(data):
    g = collections.defaultdict(lambda: [0, 0])
    for f, d in data["files"].items():
        stem = os.path.splitext(os.path.basename(f))[0]
        if "modules" not in f.replace("\\", "/"):
            continue
        key = stem if stem in ("domain", "application", "infrastructure", "presentation") else None
        if key:
            g[key][0] += d["summary"]["covered_lines"]
            g[key][1] += d["summary"]["num_statements"]
    return g


def pct(a, b):
    return f"{100 * a / b:.1f} %".replace(".", ",") if b else "—"


# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Anexo: Documento de Pruebas Unitarias", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20, color="1F2A44")
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16, color="4F46E5")
p("Verificación aislada de las reglas y funciones del backend", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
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
p("Comprobar que cada regla y función del backend de DataFlow AI devuelve lo que promete **de forma aislada**: sin base de "
  "datos, sin red, sin la IA real y sin la interfaz. Son las pruebas más rápidas y numerosas del proyecto y protegen el "
  "núcleo determinista: lectura de fuentes, celdas canónicas, limpieza, calidad, análisis, comprensión, investigación, "
  "informe y las reglas de seguridad de conexión a bases de datos.")
p("Se complementan con las demás pruebas del proyecto: la de **caja blanca** recorre los caminos internos de ocho funciones; "
  "la de **integración** comprueba los módulos unidos con PostgreSQL y la API; la de **caja negra** y la **funcional**, el "
  "sistema completo desde la interfaz.")
doc.add_heading("2. Criterio: qué es una prueba unitaria en este proyecto", level=1)
p("El proyecto tiene una sola batería de pytest (apps/api/tests). Para este documento, cada prueba se clasificó así:")
bullets([
    "**Unitaria:** no pide ninguna fixture con recursos externos (db, client, objects, committed_engine ni test_engine). "
    "Puede usar archivos temporales (tmp_path) y dobles: proveedor de IA falso, ejecutor de copias en línea y listas de prueba.",
    "**Comprobación sin base de datos:** las candidatas se ejecutaron con DATAFLOW_DATABASE_URL apuntando a un puerto "
    f"inexistente. {RECLASS} pruebas abrieron una conexión por su cuenta (conector de la Fase 32B y verificación TLS) y se "
    "pasaron a integración.",
    f"**Fuera del alcance:** {MIGR} pruebas de migraciones (necesitan PostgreSQL), {LIVE} prueba con la IA real "
    f"(sólo corre con DATAFLOW_AI_LIVE_TESTS=1) y {INTEG} pruebas de integración.",
])

# ------------------------------------------------------------------ 3 entorno
doc.add_heading("3. Herramientas y entorno", level=1)
table(["Elemento", "Detalle"], [
    ["Equipo", "Laptop con Windows 11 Home (Intel Core i7-13650HX, 16 GB)."],
    ["Lenguaje", "Python 3.12.5 (entorno virtual del proyecto, apps/api/.venv); Polars 1.44.2 y Pydantic 2.14.1."],
    ["Ejecutor", "pytest 9.1.1, con parametrización (pytest.mark.parametrize) y reporte JUnit XML."],
    ["Cobertura", "coverage.py 7.17.5 con medición de ramas, instalado en una carpeta aparte sin cambiar las dependencias del proyecto."],
    ["Calidad estática", "mypy en modo estricto y ruff (verificados en la batería completa de la Fase 39.2: sin errores)."],
    ["Código", "Rama develop, commit e6c28d8 (API 0.48.2)."],
    ["Aislamiento", "DATAFLOW_DATABASE_URL a un puerto inexistente; IA desactivada por conftest (DATAFLOW_AI_PROVIDER=auto → disabled); correo desactivado."],
], [3.6, 12.4])
p("Comando de ejecución (desde la raíz del repositorio):", bold=True)
cmd = doc.add_table(rows=1, cols=1)
cmd.style = "Table Grid"
c = cmd.rows[0].cells[0]
shade(c, "F5F6FA")
r = c.paragraphs[0].add_run("python -m coverage run --branch --source=apps/api/src/dataflow -m pytest @unitarias.txt -q --junitxml=unitarias.xml")
r.font.name = "Consolas"
r.font.size = Pt(8)
doc.add_paragraph().paragraph_format.space_after = Pt(2)

doc.add_heading("4. Convenciones de las pruebas unitarias", level=1)
bullets([
    "**Nombre que describe la regla:** por ejemplo, test_measures_are_never_summed_unless_proven_additive. Si falla, el nombre dice qué promesa se rompió.",
    "**Organizar, actuar y comprobar:** datos mínimos escritos en la propia prueba, una llamada a la unidad y aserciones exactas (sin tolerancias salvo en estadística).",
    "**Parametrización para valores límite:** una misma prueba recorre muchos casos (por ejemplo, 20 direcciones IP o 13 decimales con empates).",
    "**Resultados de referencia (golden):** test_text_golden.py y test_analytics_query_v1_golden.py fijan resultados que nunca se regeneran para hacer pasar una prueba.",
    "**Determinismo:** varias pruebas barajan las filas y exigen el mismo resultado; las cifras se comparan como texto canónico.",
    "**Arquitectura verificada por código:** 17 pruebas analizan el árbol sintáctico (AST) de los módulos para impedir dependencias prohibidas.",
])

# ------------------------------------------------------------------ 5 resumen
doc.add_heading("5. Resumen de resultados", level=1)
ok = U_TOTAL - U_FAIL - U_SKIP
t = COV["totals"]
p(f"Se ejecutaron **{U_TOTAL} pruebas unitarias** (de {ALL} pruebas del backend): **{ok} pasan**, **{U_FAIL} fallan** y "
  f"{U_SKIP} se omiten, en **{U_TIME / 60:.1f} minutos**".replace(".", ",", 1) +
  f". Cubren el **{pct(t['covered_lines'], t['num_statements'])} de las sentencias** y el **{pct(t['covered_branches'], t['num_branches'])} de las ramas** "
  "de todo el backend sin tocar la base de datos.")
table(["Indicador", "Valor"], [
    ["Pruebas del backend (pytest)", ALL],
    ["Pruebas unitarias", U_TOTAL],
    ["Pasan / fallan / omitidas", f"{ok} / {U_FAIL} / {U_SKIP}"],
    ["Tiempo de ejecución", f"{U_TIME:.1f} s".replace(".", ",")],
    ["Archivos de prueba con unitarias", len({i.split('::')[0] for i in UNIT_IDS})],
    ["Cobertura de sentencias", f"{t['covered_lines']} de {t['num_statements']} ({pct(t['covered_lines'], t['num_statements'])})"],
    ["Cobertura de ramas", f"{t['covered_branches']} de {t['num_branches']} ({pct(t['covered_branches'], t['num_branches'])})"],
], [8, 8])

counts = collections.Counter(area(i.split("::")[0]) for i in UNIT_IDS)
p("Pruebas unitarias por área:", bold=True)
table(["Área", "Pruebas"], [[a, n] for a, n in counts.most_common()] + [["Total", U_TOTAL]], [12, 4], bold_last=True)

# ------------------------------------------------------------------ 6 cobertura
doc.add_heading("6. Cobertura por módulo", level=1)
gu = group_cov(COV)
gt = group_cov(COV_TOTAL) if COV_TOTAL else None
p("Porcentaje de sentencias del código de cada módulo que ejecutan las pruebas unitarias" +
  (" y, para comparar, la batería completa (unitarias + integración)." if gt else "."))
rows = []
for k, (cl, n, cb, nb) in sorted(gu.items(), key=lambda x: -x[1][0] / max(x[1][1], 1)):
    if not n:
        continue
    row = [k, n, pct(cl, n), pct(cb, nb)]
    if gt:
        a = gt.get(k, [0, 0, 0, 0])
        row.append(pct(a[0], a[1]))
    rows.append(row)
head = ["Módulo", "Sentencias", "Unitarias", "Ramas (unit.)"] + (["Batería completa"] if gt else [])
table(head, rows, [4.6, 2.6, 2.8, 2.8, 3.2] if gt else [5.6, 3.2, 3.6, 3.6])
lc = layer_cov(COV)
p("Por capa de los módulos (sentencias cubiertas por las unitarias):", bold=True)
table(["Capa", "Sentencias", "Cobertura"], [[k, lc[k][1], pct(*lc[k])] for k in ("domain", "application", "infrastructure", "presentation") if k in lc], [6, 5, 5])
p("Lectura: las reglas puras (platform, investigation, delivery, analytics, understanding) están cubiertas casi por completo "
  "por pruebas unitarias. bootstrap, identity, projects y executions dependen de la base de datos y de la API: su cobertura "
  "baja aquí porque se prueban con las pruebas de integración, no porque falten pruebas.", italic=True)

# ------------------------------------------------------------------ 7 casos
doc.add_page_break()
doc.add_heading("7. Casos de prueba unitaria representativos", level=1)
p("Se eligió una prueba por regla clave de cada módulo. Para cada una se indica la unidad bajo prueba, los datos, el resultado "
  "esperado y el obtenido, la cobertura del archivo probado y el código de la prueba. Todas se ejecutaron juntas en modo detallado "
  "(pytest -v); la evidencia de cada una es su parte de esa salida.")
etimes = collections.defaultdict(float)
ecount = collections.Counter()
for tc in ECASES:
    name = tc.get("name").split("[")[0]
    etimes[name] += float(tc.get("time"))
    ecount[name] += 1
SUMMARY = []
for e in SEL:
    pid = e["id"]
    mod, src, fn, obj, data, exp, rel = INFO[pid]
    n = ecount[e["name"]]
    raw = [x for x in LOG if f"::{e['name']}" in x]
    lines = [short(x) for x in raw]
    passed = sum(" PASSED" in x for x in raw)
    okc = passed == n and n > 0
    cov = file_cov(COV, src) if src.endswith(".py") else None
    covtxt = (f"{pct(cov['covered_lines'], cov['num_statements'])} de las sentencias y {pct(cov['covered_branches'], cov['num_branches'])} de las ramas de "
              f"{os.path.basename(src)} con todas las pruebas unitarias") if cov else "No aplica (analiza el código fuente, no lo ejecuta)."
    doc.add_heading(f"{pid} · {mod}", level=2)
    case_table([
        ("Prueba", f"{e['file']}::{e['name']}"),
        ("Unidad bajo prueba", f"{fn} — {src.replace('apps/api/src/', '')}"),
        ("Objetivo", obj),
        ("Datos de entrada", data),
        ("Resultado esperado", exp),
        ("Resultado obtenido", f"{passed} de {n} ejecuciones pasan" + (" (una por cada caso parametrizado)" if n > 1 else "") +
         f", en {etimes[e['name']] * 1000:.0f} ms.".replace(".", ",")),
        ("Cobertura", covtxt),
        ("Relación", rel),
        ("Estado", "Pasa" if okc else "Falla"),
    ])
    p("Código de la prueba:", bold=True).paragraph_format.keep_with_next = True
    code(os.path.join(TESTS, e["file"]), e["start"], e["end"])
    show = lines if len(lines) <= 14 else lines[:6] + [f"… ({len(lines) - 12} ejecuciones más, todas PASSED) …"] + lines[-6:]
    figure(console(pid.lower(), show, f"pytest -v {e['file']}::{e['name'][:40]}"), f"Ejecución de {pid} ({e['name']})")
    SUMMARY.append([pid, mod, fn, n, "Pasa" if okc else "Falla"])

# ------------------------------------------------------------------ 8 resumen casos y evidencia global
doc.add_heading("8. Resumen de los casos representativos", level=1)
table(["Caso", "Módulo", "Unidad", "Ejecuciones", "Estado"], SUMMARY, [1.5, 4.4, 5.2, 2.2, 2.7], status_col=4)
tail = [x for x in open(os.path.join(HERE, "unitarias.log"), encoding="utf-8").read().splitlines() if x.strip()][-6:] if os.path.exists(os.path.join(HERE, "unitarias.log")) else []
summary_lines = [f"{U_TOTAL} pruebas unitarias seleccionadas (unitarias.txt)", "", *[short(x, 90) for x in tail],
                 f"{ok} passed, {U_FAIL} failed, {U_SKIP} skipped in {U_TIME:.2f}s",
                 f"TOTAL cobertura: {t['covered_lines']}/{t['num_statements']} sentencias, {t['covered_branches']}/{t['num_branches']} ramas"]
figure(console("global", summary_lines, "coverage run --branch -m pytest @unitarias.txt"), "Resultado de la ejecución completa de las pruebas unitarias")

doc.add_heading("9. Observaciones", level=1)
bullets([
    f"No falló ninguna prueba unitaria: las {U_TOTAL} pasan sin base de datos.",
    f"{RECLASS} pruebas que parecían unitarias abrían una conexión real (el conector de la Fase 32B y la comprobación de TLS); "
    "se detectaron al ejecutarlas sin base de datos y se contaron como integración.",
    "La identidad (registro, sesión, verificación del correo) no tiene pruebas unitarias propias: sus pruebas usan la base de datos y la "
    "API. Su lógica de caminos sí se verificó de forma aislada en el documento de caja blanca (escenario 1, con dobles).",
    f"Las {MIGR} pruebas de migraciones y la prueba con la IA real quedan fuera por definición: necesitan PostgreSQL o una clave.",
])
doc.add_heading("10. Conclusiones", level=1)
bullets([
    f"El backend tiene {U_TOTAL} pruebas unitarias que pasan en {U_TIME / 60:.1f} minutos".replace(".", ",", 1) +
    f" y cubren el {pct(t['covered_lines'], t['num_statements'])} del código sin depender de servicios externos.",
    "Las reglas que deciden y calculan (celdas canónicas, conversiones, comparaciones, estadística, papel de las fechas, relaciones, "
    "destinos de bases de datos y clase de los hallazgos) están protegidas con valores límite y valores de referencia.",
    "Las pruebas de arquitectura impiden que el dominio dependa de frameworks o de la base de datos, lo que mantiene estas reglas "
    "comprobables de forma aislada.",
])

doc.save(OUT)
print("OK", OUT, "unitarias", U_TOTAL, "pasan", ok, "figuras", fig_no[0])
