"""Documento de pruebas de integración de DataFlow AI (resultados reales de integ.py y pytest)."""

import json
import os
import re

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
os.makedirs(IMG, exist_ok=True)
OUT = r"C:\Users\alex_\Downloads\Pruebas de integración - DataFlow AI.docx"
DATA = json.load(open(os.path.join(HERE, "integ.json"), encoding="utf-8"))
RES, LOGS = DATA["results"], DATA["logs"]
PYTEST = open(os.path.join(HERE, "..", "pytest_full.txt"), encoding="utf-8", errors="replace").read()
PYTEST_LINE = [l for l in PYTEST.splitlines() if re.search(r"\d+ passed", l)]
PYTEST_LINE = PYTEST_LINE[-1].strip(" =") if PYTEST_LINE else "sin resultado"

F_B = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 24)
F_R = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 19)
F_S = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 17)
F_MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 18)


def module_map() -> str:
    W, H = 1500, 900
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    INK, LINE = (31, 42, 68), (90, 98, 120)

    def box(x, y, w, h, title, lines, fill):
        d.rounded_rectangle([x, y, x + w, y + h], 16, fill=fill, outline=INK, width=3)
        d.text((x + 16, y + 12), title, font=F_B, fill=INK)
        for i, t in enumerate(lines):
            d.text((x + 16, y + 50 + i * 26), t, font=F_R, fill=INK)
        return (x, y, w, h)

    def arrow(p1, p2, label, both=False, off=(0, -26)):
        d.line([p1, p2], fill=LINE, width=4)
        import math
        for (a, b) in ([(p1, p2), (p2, p1)] if both else [(p1, p2)]):
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            for s in (0.45, -0.45):
                d.line([b, (b[0] - 18 * math.cos(ang + s), b[1] - 18 * math.sin(ang + s))], fill=LINE, width=4)
        mx, my = (p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1]
        tw = d.textlength(label, font=F_S)
        d.rounded_rectangle([mx - tw / 2 - 8, my - 4, mx + tw / 2 + 8, my + 22], 8, fill=(238, 240, 255), outline=(79, 70, 229))
        d.text((mx - tw / 2, my - 2), label, font=F_S, fill=(79, 70, 229))

    box(40, 60, 330, 170, "Navegador", ["Interfaz Next.js", "(localhost:3002)", "proxy /api/v1 → API"], (240, 246, 255))
    box(560, 40, 420, 330, "API (FastAPI)", ["identity · projects · audit", "ingestion (lectura aislada)", "datasets · executions",
                                             "inspection · comprehension", "exploration · curation", "delivery (dashboard, informe, PDF)"], (243, 240, 255))
    box(560, 560, 420, 230, "PostgreSQL 17", ["execution_runs / attempts (cola)", "audit_events · column_annotations", "finding_feedback · artefactos"], (240, 250, 244))
    box(1120, 40, 340, 330, "Worker", ["mismo código que la API", "inspección → comprensión", "→ investigación → dashboard", "→ informe", "(un trabajo a la vez)"], (255, 247, 237))
    box(1120, 560, 340, 230, "IA (Anthropic)", ["claude-opus-5-5", "sólo explica y propone;", "las cifras salen del motor"], (254, 242, 242))
    arrow((370, 150), (560, 150), "I1 · I10", both=True)
    arrow((770, 370), (770, 560), "I1 · I2 · I5 · I6 · I9", both=True, off=(0, -12))
    arrow((1290, 370), (1290, 560), "I4", both=True, off=(0, -12))
    arrow((980, 680), (1120, 300), "I2 · I5 · I6", both=True, off=(-40, -20))
    tag = "I3 · I7 · I8: entre módulos dentro de la API"
    d.rounded_rectangle([576, 316, 584 + d.textlength(tag, font=F_S) + 8, 344], 8, fill=(238, 240, 255), outline=(79, 70, 229))
    d.text((584, 320), tag, font=F_S, fill=(79, 70, 229))
    for k, t in enumerate(["API y worker no se", "llaman entre sí: se", "comunican por la cola", "en PostgreSQL"]):
        d.text((60, 420 + k * 26), t, font=F_R, fill=INK)
    d.text((40, 840), "Las etiquetas indican qué escenario prueba cada interfaz. Flechas dobles: lectura y escritura.", font=F_R, fill=INK)
    path = os.path.join(IMG, "mapa.png")
    img.save(path)
    return path


def console(name, lines, title) -> str:
    lines = [l if len(l) <= 120 else l[:117] + "…" for l in lines]
    pad, lh = 22, 26
    w = max(int(F_MONO.getlength(x)) for x in lines + [title]) + 2 * pad
    h = len(lines) * lh + 2 * pad + 40
    img = Image.new("RGB", (w, h), (24, 28, 38))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 36], fill=(45, 52, 68))
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        d.ellipse([14 + i * 22, 11, 28 + i * 22, 25], fill=c)
    d.text((90, 8), title, font=F_MONO, fill=(200, 205, 215))
    for i, line in enumerate(lines):
        col = (134, 239, 172) if line.startswith("PASA") else ((252, 165, 165) if line.startswith("FALLA") else (
            (147, 197, 253) if line.startswith(("SQL", "GET", "POST")) else (220, 224, 232)))
        d.text((pad, 40 + pad / 2 + i * lh), line, font=F_MONO, fill=col)
    path = os.path.join(IMG, f"{name}.png")
    img.save(path)
    return path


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


def numbered(items):
    for i, it in enumerate(items, 1):
        par = p(f"{i}. {it}")
        par.paragraph_format.left_indent = Cm(0.6)
        par.paragraph_format.first_line_indent = Cm(-0.6)


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    tcPr.append(sh)


def table(head, rows, widths):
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
            if v in ("Pasa", "Falla"):
                r.bold = True
                shade(cells[i], "E3F4E8" if v == "Pasa" else "FDE2E2")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(src, caption, max_w=15.5, max_h=10.5):
    from PIL import Image as I
    w, h = I.open(src).size
    width = max_w if h / w * max_w <= max_h else max_h * w / h
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    p("Fuente: DataFlow AI (ejecución del 27/11/2026)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


ENV = ("Laptop con Windows 11 Home y Docker Desktop. Entorno local completo levantado con Docker Compose (perfil "
       "«full»): interfaz web Next.js en http://localhost:3002, API FastAPI 0.42.0 en el puerto 8000, worker de "
       "análisis y PostgreSQL 17; proveedor de IA Anthropic real (claude-opus-5-5, DATAFLOW_AI_REQUIRED=true). "
       "Cliente de pruebas: Python 3.12.5 con httpx; consultas de sólo lectura a la base con psql dentro del "
       "contenedor. Código: rama develop, commit cd6b84e.")
SUMMARY = []


def escenario(code, titulo, flujo, modulos, parametros, otros, pasos, salida, metodo, procedimiento, dependencias):
    doc.add_page_break()
    doc.add_heading(f"Escenario {code[1:]}: {titulo}", level=1)
    label("Datos de Entrada:")
    p(flujo)
    label("Entorno:")
    p("Entorno local completo descrito en «Hardware y Software», sobre la versión «ventas_integracion.csv» "
      "(600 ventas, 7 columnas, 12 meses de 2026) cargada y analizada al inicio de la prueba.")
    label("Módulos integrados (interfaces probadas):")
    bullets(modulos)
    label("Parámetros:")
    bullets(parametros)
    label("Respuesta de otros módulos:")
    p(otros)
    label("Condiciones iniciales:")
    numbered(pasos)
    doc.add_heading("Datos de Salida:", level=2)
    label("Resultados entregados:")
    for s in salida:
        p(s)
    rows = [[r["caso"], r["accion"], r["esperado"], r["obtenido"], "Pasa" if r["ok"] else "Falla"] for r in RES if r["esc"] == code]
    table(["N.º", "Acción", "Resultado esperado", "Resultado obtenido", "Estado"], rows, [0.9, 4.6, 3.6, 5.0, 1.4])
    label("Estado final de las variables:")
    p("Se adjunta la salida de la ejecución (peticiones HTTP, consultas a la base y comprobaciones):")
    figure(console(f"ev_{code}", LOGS.get(code, []), f"python integ.py · escenario {code}"), f"Ejecución del escenario {code}")
    doc.add_heading("Requisitos de configuración para hacer la prueba:", level=2)
    label("Método de Prueba:")
    p(metodo)
    label("Módulos:")
    p("; ".join(m.split(":")[0] for m in modulos) + ".")
    label("Hardware y Software:")
    p(ENV)
    label("Procedimientos o herramientas necesarios:")
    p(procedimiento)
    label("Dependencias o relación con otros casos de prueba:")
    bullets(dependencias)
    SUMMARY.append([code, titulo, len(rows), sum(r[4] == "Pasa" for r in rows)])


# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Anexo 11: Documento de Pruebas de Integración", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20)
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
p("Pruebas de Integración")
label("Descripción:")
p("Se comprueba que los módulos de DataFlow AI funcionan juntos: que lo que uno produce es exactamente lo que el "
  "siguiente recibe, guarda o publica. A diferencia de la caja negra (sólo la interfaz) y la caja blanca (una "
  "función por dentro), aquí cada comprobación cruza al menos dos componentes: la respuesta HTTP de la API se "
  "contrasta con lo que quedó en PostgreSQL, con el artefacto de otro módulo o con un cálculo directo sobre el "
  "archivo cargado. Se evalúa:")
bullets([
    "**Interfaces entre módulos:** identidad, proyectos y auditoría; ingesta y cola de ejecuciones; worker y artefactos; módulos y proveedor de IA; servidor web y API.",
    "**Flujo de datos de punta a punta:** desde la carga del CSV hasta el informe PDF, pasando por inspección, comprensión, investigación y dashboard.",
    "**Consistencia entre módulos:** las mismas cifras (registros, sumas, evidencias) en todos los artefactos.",
    "**Reacciones en cadena:** una corrección o una revisión del usuario encola los recálculos correctos y en orden.",
    "**Integridad y seguridad transversal:** idempotencia, CSRF, origen, aislamiento entre cuentas e inmutabilidad del original.",
])
label("Estrategia de integración:")
p("Integración **incremental ascendente** siguiendo el recorrido del dato: primero la base (identidad, proyectos y "
  "auditoría), después la ingesta con la cola y el worker, luego la cadena de análisis y sus artefactos, la IA, las "
  "acciones del usuario que recalculan y, al final, el servidor web delante de todo. Cada escenario usa lo que el "
  "anterior dejó probado. Se descartó la integración «big bang» porque un fallo no indicaría qué interfaz lo causa.")
figure(module_map(), "Mapa de módulos e interfaces probadas", max_w=15.5, max_h=10)
label("Datos de prueba:")
p("Un CSV sintético generado con semilla fija (ventas_integracion.csv): 600 ventas de enero a diciembre de 2026 "
  "(50 por mes), con región, producto, canal, unidades e importe. Al ser sintético se conocen de antemano los "
  "conteos y sumas, y se pueden comparar con lo que publica cada módulo. Para los archivos relacionados se usaron "
  "los 5 CSV de ejemplo de una universidad (examples/relacionadas). Se usaron dos cuentas de prueba creadas para la ocasión.")
summary_anchor = doc.add_paragraph()

# ------------------------------------------------------------------ escenarios
escenario("I1", "Identidad, proyectos y auditoría",
    "Crear un proyecto con una sesión iniciada y verificar que la seguridad de la API, la tabla de proyectos y el registro de auditoría actúan juntos.",
    ["identity ↔ API: cookie de sesión, token CSRF y comprobación del origen", "projects ↔ PostgreSQL: proyecto con propietario", "projects ↔ audit: evento project.created"],
    ["Cookie de sesión (HttpOnly)", "Cabecera X-CSRF-Token", "Cabecera Origin", "Nombre del proyecto"],
    "El módulo de auditoría registra la acción con el actor y el identificador de correlación; la tabla de proyectos guarda el propietario.",
    ["Enviar la creación con cookie pero sin Origin.", "Enviarla sin el token CSRF.", "Enviarla completa y buscar el proyecto en el listado.", "Consultar audit_events y projects en la base."],
    ["La API rechaza las peticiones sin origen permitido o sin CSRF antes de llegar al módulo de proyectos. La petición válida crea el proyecto, que aparece en el listado, en la tabla con el propietario correcto y con exactamente un evento de auditoría del mismo usuario."],
    "Integración incremental (identidad + proyectos + auditoría) con verificación cruzada API ↔ base de datos.",
    "Ejecutar integ.py (cliente httpx con sesión) contra la API local; consultas SQL de sólo lectura con psql en el contenedor.",
    ["Es la base de todos los demás escenarios (sesión y proyecto).", "Relacionado con los escenarios 1, 2 y 12 de caja negra y con el escenario 1 de caja blanca."])

escenario("I2", "Ingesta, cola de ejecuciones y worker",
    "Subir el CSV y comprobar que la API lo registra, que la cola encadena las seis etapas en orden y que el worker las procesa.",
    ["ingestion ↔ datasets: versión inmutable del archivo", "API ↔ PostgreSQL ↔ worker: cola execution_runs / execution_attempts", "finalizadores ↔ cola: cada etapa encola la siguiente", "API /progress ↔ execution_runs"],
    ["Archivo ventas_integracion.csv (text/csv)", "Idempotency-Key de la carga", "Etapas: csv_import, inspection, comprehension, exploration, dashboard, automatic_report"],
    "Cada etapa, al terminar, encola la siguiente en la misma base; el worker reclama un trabajo cada vez.",
    ["Cargar el CSV (respuesta 202 y versión nueva).", "Leer las ejecuciones de la versión en la base.", "Comparar el inicio real de cada etapa con el fin de la anterior.", "Comparar con lo que informa /progress.", "Reenviar la misma carga con la misma clave."],
    ["Las seis etapas terminaron «succeeded» y en orden. Cada etapa se encola unos milisegundos antes de que la anterior anote su fin (lo hace en su finalizador), pero el worker no la empieza hasta después: el inicio real siempre es posterior. El reenvío con la misma clave devuelve la misma versión sin encolar nada."],
    "Integración incremental de la ingesta con la cola y el worker; prueba de orden y de idempotencia.",
    "Ejecutar integ.py; consultas a execution_runs y execution_attempts.",
    ["Depende de I1 (sesión y proyecto).", "Sus resultados alimentan I3 a I10."])

escenario("I3", "Coherencia de datos entre los módulos de análisis",
    "Comparar las cifras que publica cada módulo entre sí y con un cálculo directo sobre el CSV.",
    ["inspection → comprehension: medidas y objetivo", "exploration (motor) → dashboard: indicadores con evidencia", "dashboard + exploration → delivery: informe con anexo de evidencias"],
    ["Número de registros", "Suma de «importe»", "Identificadores de evidencia", "Origen del informe (versión y archivo)"],
    "El informe no recalcula: lee lo publicado por inspección, comprensión, investigación y dashboard.",
    ["Leer los artefactos de inspección, comprensión, investigación, dashboard e informe.", "Contar los registros del CSV y sumar «importe» directamente.", "Cruzar las evidencias del dashboard con el anexo del informe."],
    ["Los 600 registros coinciden en el archivo, la inspección, el dashboard y su indicador; la suma de «importe» del dashboard es idéntica a la calculada sobre el CSV; el objetivo elegido es una medida de la inspección; todas las evidencias del dashboard están en el anexo del informe y el informe cita su versión y archivo de origen."],
    "Prueba de consistencia entre módulos (oráculo: el propio archivo de entrada).",
    "Ejecutar integ.py; la suma se calcula con Decimal para no introducir errores de redondeo.",
    ["Depende de I2 (análisis completo).", "Relacionado con los escenarios 7 a 9 de caja negra."])

escenario("I4", "Módulos de análisis y proveedor de IA",
    "Comprobar que cada módulo que usa la IA registra la llamada y que la IA sólo explica y propone.",
    ["comprehension ↔ IA (objetivo, significados)", "exploration ↔ IA (propuestas y juicio)", "delivery.dashboard ↔ IA (diseño)", "delivery.report ↔ IA (narrativa con {{evidence:id}})"],
    ["Proveedor y modelo", "Tokens de entrada y salida", "Costo por llamada (presupuesto 0,20 USD)", "Origen del objetivo y del diseño"],
    "Adaptador integrations/ai (puerto AIProvider) con Anthropic; las cifras siempre vienen del motor.",
    ["Leer las llamadas registradas en los artefactos de comprensión, investigación, dashboard e informe.", "Sumar costos y comprobar el presupuesto por llamada.", "Revisar quién redactó la narrativa y con cuántas evidencias."],
    ["Los cuatro módulos registran sus llamadas reales a Anthropic con modelo, tokens y costo, todas dentro del presupuesto. El objetivo y el diseño los propuso la IA y los aceptaron las reglas; la narrativa del informe está respaldada por evidencias calculadas."],
    "Prueba de integración con un servicio externo real (no simulado), verificando el registro y los límites.",
    "Ejecutar integ.py con DATAFLOW_AI_PROVIDER=auto y clave configurada en el entorno local.",
    ["Depende de I2 y I3.", "Las pruebas automáticas usan un proveedor falso; ésta es la única que usa la IA real."])

escenario("I5", "Corrección del diccionario y recálculo en cadena",
    "Corregir el rol de una columna y verificar que la corrección se guarda como metadato, que se recalculan los módulos que dependen de ella y que el archivo no cambia.",
    ["API inspection → column_annotations (metadato por columna)", "column_annotations → comprehension (recálculo)", "comprehension → exploration → dashboard → informe (cadena)", "datasets: original inmutable"],
    ["Columna «canal»", "Rol nuevo", "Nota de la corrección", "SHA-256 del original"],
    "La comprensión se recalcula con la corrección encima y, tras ella, la investigación, el dashboard y el informe.",
    ["Calcular el SHA-256 del original.", "Enviar la corrección por la API y leer column_annotations.", "Esperar y leer las ejecuciones nuevas.", "Leer la comprensión nueva.", "Volver a calcular el SHA-256 del original."],
    ["La corrección quedó guardada y encoló comprensión, investigación, dashboard e informe (todas «succeeded»). El archivo original es idéntico byte a byte.", "El escenario se ejecutó dos veces. En la primera se cambió «canal» de dimension a category y la comprensión nueva la declaró columna corregida (corrected_columns = ['canal']). En la segunda, que es la que se documenta, se devolvió a su rol automático (dimension) para dejar el proyecto como estaba: la comprensión ya no la cuenta como corregida, porque sólo el rol, la naturaleza y los datos personales afectan al análisis (la nota no). Ver la observación O-02."],
    "Prueba de integración de una reacción en cadena entre módulos (evento → recálculo).",
    "Ejecutar integ.py; espera activa sobre /progress.",
    ["Depende de I2.", "Relacionado con el escenario 11 de caja negra."])

escenario("I6", "Revisión de hallazgos y versión nueva del informe",
    "Aprobar un hallazgo y pedir una versión nueva del informe, comprobando la marca en la base y su efecto en el documento.",
    ["delivery (revisión) → curation: finding_feedback", "curation → delivery.report: versión nueva", "delivery.report → historial"],
    ["Hallazgo de la investigación", "Estado «approved»", "Número de versión del informe"],
    "La marca se guarda en finding_feedback; el informe nuevo toma los aprobados como principales.",
    ["Aprobar un hallazgo pendiente y leer finding_feedback.", "Pedir la versión nueva y esperar.", "Leer la revisión del informe nuevo y su historial."],
    ["La marca se guardó (verdict = keep), se encoló una ejecución automatic_report, el número del informe subió, el hallazgo aparece aprobado y principal y el historial conserva las versiones anteriores."],
    "Prueba de integración de una acción del usuario a través de tres módulos.",
    "Ejecutar integ.py; espera activa hasta que el informe nuevo esté listo.",
    ["Depende de I2 y de I5 (que ya generó otra versión del informe).", "Relacionado con el escenario 9 de caja negra."])

escenario("I7", "Filtros del dashboard y motor de exploración",
    "Filtrar el dashboard y comparar el resultado con conteos directos del CSV, comprobando que no se guarda nada.",
    ["API dashboard → motor de exploración (subset)", "dashboard → cola: sin ejecuciones nuevas"],
    ["Periodo 2026-10 a 2026-12", "Dimensión region = Norte"],
    "El motor recalcula los indicadores al momento sobre el subconjunto; el filtro no se guarda.",
    ["Filtrar por periodo y leer filas e indicador «Registros».", "Contar en el CSV las filas del mismo periodo.", "Filtrar por región y contar en el CSV.", "Contar las ejecuciones antes y después."],
    ["El periodo devuelve 150 de 600 registros (igual que el CSV) y la región Norte el mismo número que el conteo directo. No se creó ninguna ejecución."],
    "Prueba de interfaz API ↔ motor con oráculo calculado sobre el archivo.",
    "Ejecutar integ.py.",
    ["Depende de I2.", "Relacionado con el escenario 8 de caja negra."])

escenario("I8", "Archivos relacionados y modelo de datos",
    "Enviar 5 CSV relacionados a «Ver esquema» y comprobar el modelo detectado sin que se guarde nada.",
    ["API ingestion → relations-v1 (subproceso de lectura)", "ingestion → datasets / cola: sin escrituras"],
    ["5 CSV en base64 (estudiantes, carreras, cursos, notas, asistencia)"],
    "La regla relations-v1 detecta claves, relaciones N:1 y papeles; la foto del esquema no crea versiones ni trabajos.",
    ["Crear un proyecto vacío.", "Enviar los 5 archivos a related/inspect.", "Contar versiones y ejecuciones del proyecto."],
    ["Se detectaron las 5 tablas y sus relaciones; el proyecto sigue sin versiones ni ejecuciones."],
    "Prueba de integración del lector aislado con la API, verificando la ausencia de efectos secundarios.",
    "Ejecutar integ.py.",
    ["Independiente de I2.", "Relacionado con el escenario 5 de caja negra."])

escenario("I9", "Aislamiento entre cuentas en todos los módulos",
    "Con una segunda cuenta, intentar leer y modificar recursos del proyecto de la primera a través de varios módulos.",
    ["identity ↔ projects ↔ datasets ↔ inspection ↔ delivery ↔ curation: control de propietario en cada ruta"],
    ["8 rutas de lectura", "Filtro del dashboard", "Marca de revisión"],
    "Cada módulo comprueba el propietario antes de responder; un recurso ajeno se trata como inexistente.",
    ["Registrar una segunda cuenta.", "Pedir 8 recursos de la primera.", "Intentar filtrar y marcar un hallazgo ajeno.", "Leer finding_feedback."],
    ["Las 10 peticiones ajenas reciben 404 (sin revelar que existen) y la marca del dueño no cambia."],
    "Prueba de integración de seguridad transversal (todas las rutas comparten la misma regla).",
    "Ejecutar integ.py con dos clientes y dos sesiones.",
    ["Depende de I2 e I6.", "Amplía el escenario 12 de caja negra a más módulos."])

escenario("I10", "Servidor web y API",
    "Comprobar que la interfaz web reenvía las peticiones a la API con la sesión de la persona y sirve las páginas.",
    ["Next.js (proxy /api/v1) ↔ API: cookie de sesión", "Next.js ↔ API ↔ delivery: descarga del PDF"],
    ["Cookie de sesión", "Ruta /api/v1/auth/me", "Ruta del PDF del informe", "Página /workspace/{id}"],
    "El servidor web no guarda sesiones: reenvía la cookie a la API (API_INTERNAL_URL).",
    ["Pedir /auth/me por la web con cookie.", "Descargar el PDF por la web.", "Pedir /auth/me sin cookie.", "Abrir la página del proyecto."],
    ["Con la cookie, la web devuelve el mismo usuario que la API y descarga un PDF válido; sin cookie responde 401; la página del proyecto se sirve."],
    "Prueba de integración de la capa de presentación con la API.",
    "Ejecutar integ.py contra http://localhost:3002.",
    ["Depende de I1 e I6.", "Complementa la prueba E2E access.spec.ts."])

# ------------------------------------------------------------------ pruebas automáticas, observaciones
doc.add_page_break()
doc.add_heading("Pruebas automáticas de integración del proyecto", level=1)
p("Además de los escenarios anteriores, el proyecto tiene una batería automática que integra la API con una base "
  "PostgreSQL real (un esquema temporal por ejecución) y con el worker, con un proveedor de IA falso y determinista. "
  "Se ejecutó completa el mismo día:")
table(["Batería", "Qué integra", "Resultado"],
      [["pytest (apps/api/tests)", "Rutas HTTP + servicios + PostgreSQL + cola, migraciones y reglas de arquitectura", PYTEST_LINE],
       ["Playwright E2E (access, projects)", "Navegador + web compilada + API + worker + base dataflow_e2e", "2 passed (ejecutadas con la corrección de D-01)"]],
      [4.5, 7.5, 3.5])
p("La única prueba que falla, test_retired_policy_pipeline_does_not_come_back (test_architecture.py), no se debe al código: "
  "comprueba que no exista la carpeta del módulo retirado «templates», y en este equipo quedó una carpeta con sólo archivos "
  "compilados (__pycache__) de antes de la Fase 13, que no está en el repositorio. En una copia limpia (la integración continua "
  "del PR #47 del mismo día) la batería pasa. Con la aprobación del equipo se borraron esa carpeta y la de «analysis_sessions» (también sólo __pycache__) y se repitió test_architecture.py: 17 pruebas pasan.")
p("La duración (casi 7 horas) es muy superior a lo esperable. La batería corrió en el mismo equipo a la vez que el entorno Docker "
  "y estas pruebas de integración; la causa exacta no se investigó.", italic=True, size=9)
doc.add_heading("Observaciones", level=1)
obs = [
    "Cada etapa encola la siguiente desde su finalizador, unos 30 ms antes de anotar su propio fin. No es un error: el worker no empieza la siguiente hasta que la anterior termina (escenario I2, caso 2).",
]
if DATA.get("obs_double"):
    obs.append("**O-01:** la creación de proyectos (POST /projects) no admite Idempotency-Key: dos envíos iguales crean dos proyectos. "
               "El contrato de esa ruta no la declara (sí lo hacen las cargas, que son idempotentes, escenario I2) y la interfaz evita el doble clic, "
               "pero conviene añadirla para clientes que reintentan.")
obs.append("**O-02:** una columna con sólo una nota (sin cambiar su rol) figura como «corregida» en la pestaña Dataset, pero la comprensión no la cuenta como corregida, porque a ella sólo le llegan el rol, la naturaleza y los datos personales (snapshot() en bootstrap/comprehension_job.py). Es coherente con el análisis, pero la misma palabra significa cosas distintas en dos pestañas; convendría llamar «anotada» a la columna que sólo tiene nota.")
obs.append("La ruta de la investigación de la Fase 16 (/investigation) responde «INVESTIGATION_NOT_AVAILABLE» en las cargas nuevas: es lo previsto desde la Fase 27 (ADR-045), que la retiró de las cargas nuevas; la investigación actual se lee en /exploration.")
bullets(obs)
doc.add_heading("Conclusiones", level=1)
bullets([
    "El recorrido completo carga → inspección → comprensión → investigación → dashboard → informe funciona integrado y en orden, en unos 2 minutos y medio para 600 filas con la IA real.",
    "Los módulos son coherentes entre sí: las cifras publicadas coinciden entre artefactos y con el cálculo directo sobre el archivo.",
    "Las acciones del usuario (corregir el diccionario, aprobar hallazgos) disparan exactamente los recálculos esperados sin tocar el original.",
    "La seguridad es transversal: origen, CSRF y propietario se comprueban en todas las rutas probadas.",
])

# ------------------------------------------------------------------ resumen (tras la descripción)
total = len(RES)
passed = sum(r["ok"] for r in RES)
doc.add_page_break()
doc.add_heading("Resultados globales", level=1)
p(f"Se ejecutaron **{total} comprobaciones** en 10 escenarios de integración: **{passed} pasan** y {total - passed} fallan. "
  f"La batería automática del proyecto (pytest) terminó con: {PYTEST_LINE}.")
table(["Esc.", "Integración", "Comprobaciones", "Pasan"], [[a, b, c, f"{d}/{c}"] for a, b, c, d in SUMMARY], [1.5, 9.5, 2.5, 2])
body = doc.element.body
els = list(body)
start = next(i for i, el in enumerate(els) if el.tag.endswith("}p") and "Resultados globales" in "".join(el.itertext())) - 1
for el in els[start:-1]:
    summary_anchor._p.addprevious(el)
summary_anchor._p.getparent().remove(summary_anchor._p)

doc.save(OUT)
print("OK", OUT, "figuras", fig_no[0], "comprobaciones", total, passed, "|", PYTEST_LINE)
