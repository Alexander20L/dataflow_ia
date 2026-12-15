"""Documento de pruebas funcionales de DataFlow AI: casos ligados a las historias de usuario."""

import json
import os

from PIL import Image
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "shots")
CROPS = os.path.join(HERE, "crops")
os.makedirs(CROPS, exist_ok=True)
OUT = r"C:\Users\alex_\Downloads\Pruebas funcionales - DataFlow AI.docx"
RES = {r["id"]: r for r in json.load(open(os.path.join(HERE, "resultados.json"), encoding="utf-8"))}

# (id, módulo, historia, título, precondición, pasos, datos, esperado)
CASES = [
    ("CP-01", "Usuarios y proyectos", "HU-001 Registro de usuario", "Crear una cuenta",
     "Ninguna sesión iniciada.", ["Abrir la aplicación.", "Pulsar «Crear cuenta».", "Escribir nombre, correo (en mayúsculas) y contraseña.", "Pulsar «Crear cuenta»."],
     "Nombre «Prueba Funcional», correo de prueba en mayúsculas, contraseña de 19 caracteres.",
     "La cuenta se crea, la sesión queda iniciada y el correo se guarda normalizado (minúsculas)."),
    ("CP-02", "Usuarios y proyectos", "HU-002 Inicio y cierre de sesión", "Cerrar e iniciar sesión",
     "Cuenta de CP-01 con la sesión iniciada.", ["En Configuración, pulsar «Cerrar sesión».", "Intentar entrar con una contraseña errónea.", "Entrar con la contraseña correcta."],
     "Contraseña errónea «Clave-incorrecta-000».",
     "Al cerrar, la sesión se revoca en el servidor; la contraseña errónea muestra un mensaje claro; la correcta inicia sesión. La cookie es HttpOnly."),
    ("CP-03", "Usuarios y proyectos", "HU-003 Crear y editar proyectos", "Crear, renombrar y listar un proyecto",
     "Sesión iniciada.", ["Crear un proyecto vacío «Proyecto funcional».", "Pulsar «Editar proyecto» y cambiar el nombre.", "Recargar la página.", "Abrir la lista de proyectos."],
     "Nombre nuevo «Proyecto funcional editado».", "El nombre nuevo persiste tras recargar y el proyecto aparece en la lista."),
    ("CP-04", "Usuarios y proyectos", "HU-004 Archivar proyectos", "Archivar un proyecto",
     "Proyecto de CP-03.", ["Pulsar «Archivar».", "Confirmar."], "—", "El proyecto queda «Archivado» y sus datos no se borran."),
    ("CP-05", "Usuarios y proyectos", "HU-005 Aislamiento entre cuentas", "Abrir un proyecto de otra cuenta",
     "Proyecto «Ventas mensuales» de la cuenta funcional; otra cuenta con sesión.", ["Con la otra cuenta, abrir la dirección del proyecto ajeno.", "Pedir el mismo proyecto a la API."],
     "Dirección /workspace/{id} del proyecto ajeno.", "La interfaz dice «Proyecto no encontrado» y la API responde 404."),
    ("CP-06", "Carga de datos", "HU-006 Subir un archivo CSV", "Cargar un CSV y analizarlo",
     "Sesión iniciada.", ["Pulsar «Nuevo análisis».", "Elegir el CSV.", "Pulsar «Continuar al análisis».", "Esperar a que termine el análisis."],
     "ventas_mensuales.csv (276 filas, 9 columnas, 17 KB).", "Se analiza sin configurar nada y la inspección cuenta exactamente las filas y columnas del archivo."),
    ("CP-07", "Carga de datos", "HU-008 Valores regionales", "Cargar un CSV regional",
     "Sesión iniciada.", ["Cargar el CSV regional.", "Abrir la pestaña «Análisis» → «Lectura del archivo»."],
     "CSV en Windows-1252, separador «;», coma decimal y fechas día/mes/año (4 filas).", "Se detectan la codificación y el separador y se explica cómo se leyó cada columna."),
    ("CP-08", "Carga de datos", "HU-007 Excel sin elegir hoja", "Cargar un libro con varias hojas",
     "Sesión iniciada.", ["Cargar el libro.", "Abrir la pestaña «Análisis»."], "libro_ventas.xlsx (hojas «Ventas» y «Notas», cabecera en la fila 3).",
     "El sistema elige la hoja principal sin preguntar y explica la decisión."),
    ("CP-09", "Carga de datos", "HU-009 Leer tablas de un PDF", "Cargar un PDF con dos tablas",
     "Sesión iniciada.", ["Cargar el PDF.", "Abrir la pestaña «Análisis»."], "ventas_tablas.pdf (dos tablas en la página 1).", "Cada tabla se analiza como una versión propia, indicando su origen."),
    ("CP-10", "Carga de datos", "HU-010 Cola de cargas · HU-012 Progreso por etapas", "Varias cargas seguidas y su progreso",
     "Sesión iniciada.", ["Enviar las cuatro cargas de CP-06 a CP-09 seguidas.", "Esperar.", "Abrir la pestaña «Análisis»."], "Las cuatro cargas anteriores.",
     "Las cargas esperan en cola sin rechazarse y la pestaña muestra las etapas terminadas."),
    ("CP-11", "Carga de datos", "HU-011 Versiones inmutables", "Descargar el original",
     "Proyecto «Ventas mensuales» analizado.", ["Pulsar «Descargar original».", "Comparar el archivo con el subido."], "ventas_mensuales.csv.", "El archivo descargado es idéntico byte a byte (mismo SHA-256)."),
    ("CP-12", "Dataset", "HU-013 Resumen del dataset", "Ver el resumen",
     "Proyecto «Ventas 2026» (600 ventas) analizado.", ["Abrir «Dataset» → «Resumen»."], "ventas_2026.csv (600 filas, 7 columnas).", "Tarjetas con registros, columnas y completitud correctos, y la lectura del archivo."),
    ("CP-13", "Dataset", "HU-014 Explorar registros", "Buscar un registro",
     "Proyecto «Ventas 2026».", ["Abrir «Dataset» → «Registros».", "Buscar «V0042»."], "Texto «V0042».", "Aparece sólo el registro buscado (búsqueda literal)."),
    ("CP-14", "Dataset", "HU-016 Calidad por dimensiones", "Detectar valores atípicos",
     "Proyecto «Ventas 2026».", ["Abrir «Dataset» → «Calidad»."], "Columna «importe».", "Se informan los atípicos con el criterio de Tukey, sin eliminarlos."),
    ("CP-15", "Dataset", "HU-017 Corregir el diccionario", "Corregir una columna",
     "Proyecto «Ventas 2026».", ["Abrir «Dataset» → «Diccionario».", "Editar «id_venta», escribir una observación y guardar.", "Recargar.", "Comparar el original antes y después."],
     "Observación «Código de la venta (prueba funcional)».", "La corrección persiste marcada como manual y el archivo original no cambia."),
    ("CP-16", "Comprensión", "HU-019 Qué representa cada fila · HU-020 De qué trata", "Ver la comprensión del negocio",
     "Proyecto «Ventas 2026».", ["Abrir «Comprensión» → «Resumen»."], "—", "Muestra qué representa cada fila y el tema, marcado como hipótesis de la IA."),
    ("CP-17", "Comprensión", "HU-024 Objetivo del análisis", "Cambiar el objetivo y volver al sugerido",
     "Proyecto «Ventas 2026».", ["Pulsar otra tarjeta en «Cambiar a».", "Esperar el recálculo.", "Pulsar «Volver al sugerido»."], "Primer objetivo no seleccionado.",
     "El análisis se recalcula y el objetivo queda «Elegido por ti»; «Volver al sugerido» lo restablece."),
    ("CP-18", "Comprensión", "HU-022 Relaciones entre columnas", "Ver las relaciones",
     "Proyecto «Ventas 2026».", ["Abrir «Comprensión» → «Relaciones»."], "—", "Relaciones agrupadas por familia, con la medida que las respalda y botones para validar o rechazar."),
    ("CP-19", "Investigación", "HU-027 Plan de investigación", "Ver el plan y el detalle de una pregunta",
     "Proyecto «Ventas 2026».", ["Abrir «Investigación» → «Plan».", "Desplegar «Ver detalle» de una pregunta."], "—",
     "Tarjetas con pregunta, estado, origen y prioridad; el detalle muestra hipótesis, motivo, columnas, método y resultado esperado."),
    ("CP-20", "Investigación", "HU-028 Cálculo exacto de cada pregunta", "Ver las evidencias",
     "Proyecto «Ventas 2026».", ["Abrir «Investigación» → «Evidencias»."], "—", "Cada cálculo indica los registros considerados."),
    ("CP-21", "Investigación", "HU-035 Controlar la investigación", "Ver el árbol y el historial",
     "Proyecto «Ventas 2026».", ["Abrir «Árbol».", "Abrir «Historial»."], "—", "Árbol de preguntas, historial de ejecuciones y botón «Volver a investigar»."),
    ("CP-22", "Dashboard", "HU-036 Indicadores principales", "Ver el origen de un indicador",
     "Proyecto «Ventas 2026».", ["Abrir «Dashboard».", "Desplegar «Origen» del primer indicador."], "Indicador «Importe total».", "El indicador muestra valor, periodo, comparación con base y su origen."),
    ("CP-23", "Dashboard", "HU-038 Filtros", "Filtrar por periodo",
     "Proyecto «Ventas 2026».", ["Elegir «Desde: 2026-10».", "Pulsar «Aplicar filtros».", "Pulsar «Quitar filtros».", "Contar las ejecuciones guardadas."], "Periodo 2026-10 a último mes.",
     "150 de 600 registros (50 por mes); al quitar, dataset completo; el filtro no se guarda."),
    ("CP-24", "Dashboard", "HU-039 Versión personalizada", "Guardar una versión propia",
     "Proyecto «Ventas 2026».", ["Pulsar «Personalizar».", "Renombrar la sección 1.", "Pulsar «Guardar mi versión».", "Volver a «Automático»."], "Título «Resumen para dirección».",
     "Se guarda la versión personalizada y la automática no cambia."),
    ("CP-25", "Dashboard", "HU-040 Marcar «sí va / no va»", "Marcar un hallazgo como útil",
     "Proyecto «Ventas 2026».", ["En la pestaña «Automático», pulsar «Sí va» en un elemento.", "Consultar la revisión del informe."], "Primer elemento con botones.",
     "La marca pasa a la revisión del informe como hallazgo aprobado."),
    ("CP-26", "Informe", "HU-041 Vista previa del informe", "Ver el informe",
     "Proyecto «Ventas 2026».", ["Abrir «Informe»."], "—", "Están las siete secciones y el detalle técnico aparece plegado."),
    ("CP-27", "Informe", "HU-042 Descargar en PDF", "Descargar el PDF",
     "Proyecto «Ventas 2026».", ["Pulsar «Descargar PDF»."], "—", "Se descarga un PDF válido."),
    ("CP-28", "Informe", "HU-043 Revisión de hallazgos", "Rechazar un hallazgo",
     "Proyecto «Ventas 2026».", ["Abrir «Revisión de hallazgos».", "Pulsar «Rechazar» en un hallazgo pendiente."], "Primer hallazgo pendiente.", "Queda rechazado y deja de ser principal."),
    ("CP-29", "Informe", "HU-044 Versiones e historial", "Generar una versión nueva",
     "Revisión de CP-28.", ["Pulsar «Generar versión con mi selección».", "Esperar.", "Abrir «Historial»."], "—", "El historial suma una versión con su PDF."),
    ("CP-30", "Tablas relacionadas y bases de datos", "HU-051 Varias tablas · HU-052 Ver el esquema", "Ver el esquema de 5 archivos",
     "Sesión iniciada.", ["En «Nuevo análisis», elegir «Cargar varios archivos relacionados».", "Elegir los 5 CSV.", "Pulsar «Ver esquema».", "Contar los proyectos antes y después."],
     "examples/relacionadas: estudiantes, carreras, cursos, notas y asistencia.", "Muestra las tablas, sus claves y relaciones, y no guarda nada."),
    ("CP-31", "Tablas relacionadas y bases de datos", "HU-054 Conectar SQL Server y PostgreSQL", "Formulario de conexión",
     "Sesión iniciada; sin servidores autorizados en este entorno.", ["Elegir «Conectar base de datos».", "Elegir «PostgreSQL»."], "—",
     "Pide los datos de conexión, avisa que la contraseña no se guarda y explica si el motor no está activado."),
    ("CP-32", "Interfaz", "HU-059 Cifras legibles", "Formato de las cifras",
     "Proyecto «Ventas 2026».", ["Abrir «Dashboard»."], "Indicador «Importe total».", "Punto de miles, coma decimal y como mucho 3 decimales."),
    ("CP-33", "Interfaz", "HU-058 Pestañas del análisis", "Navegar con el teclado",
     "Proyecto «Ventas 2026».", ["Poner el foco en la pestaña «Dataset».", "Pulsar la flecha derecha."], "—", "El foco y la selección pasan a «Comprensión»."),
    ("CP-34", "Interfaz", "HU-060 Asistente de carga", "Del archivo al análisis",
     "Sesión iniciada.", ["Elegir un archivo en «Nuevo análisis».", "Pulsar «Continuar al análisis»."], "Cargas de CP-06 a CP-09.", "El nombre se completa desde el archivo y se llega directamente al espacio de trabajo."),
    ("CP-35", "Interfaz", "HU-057 Interfaz que se entiende sin leer", "Tarjetas y detalle plegado",
     "Proyecto «Ventas 2026».", ["Abrir «Comprensión» e «Investigación»."], "—", "Resumen en tarjetas y lo técnico plegado en «Ver detalle»."),
]

CROP = {"cp24_personalizado": (0, 0, 1156, 900), "cp30_esquema": (0, 0, 724, 1000)}
WS = {"cp06_csv", "cp10_progreso", "cp12_resumen", "cp14_calidad", "cp16_comprension", "cp18_relaciones", "cp19_plan",
      "cp20_evidencias", "cp21_arbol", "cp26_informe", "cp28_revision", "cp29_historial"}
CAPTION = {
    "cp01_registro": "Inicio tras crear la cuenta", "cp02_sesion": "Mensaje ante una contraseña errónea", "cp03_proyecto": "Lista de proyectos con el proyecto renombrado",
    "cp04_archivado": "Proyecto archivado", "cp05_aislamiento": "Proyecto de otra cuenta: «Proyecto no encontrado»", "cp06_csv": "Proyecto del CSV analizado",
    "cp07_regional": "Lectura del CSV regional", "cp08_excel": "Hoja de Excel elegida automáticamente", "cp09_pdf": "Origen de las tablas del PDF",
    "cp10_progreso": "Pestaña Análisis con las etapas terminadas", "cp11_original": "Datos del proyecto con «Descargar original»", "cp12_resumen": "Dataset → Resumen",
    "cp13_registros": "Búsqueda de «V0042»", "cp14_calidad": "Dataset → Calidad: valores atípicos", "cp15_diccionario": "Fila de «id_venta» con la corrección manual",
    "cp16_comprension": "Comprensión → Resumen", "cp17_objetivo": "Objetivo «Elegido por ti»", "cp18_relaciones": "Comprensión → Relaciones",
    "cp19_plan": "Plan de investigación con un detalle desplegado", "cp20_evidencias": "Investigación → Evidencias", "cp21_arbol": "Investigación → Árbol",
    "cp22_indicador": "Indicador con su origen", "cp23_filtro": "Indicadores con el filtro de periodo", "cp24_personalizado": "Versión personalizada guardada",
    "cp25_siva": "Elemento marcado «Sí va»", "cp26_informe": "Vista previa del informe", "cp28_revision": "Revisión de hallazgos",
    "cp29_historial": "Historial del informe", "cp30_esquema": "Esquema de los 5 archivos relacionados", "cp31_bd": "Formulario de conexión a PostgreSQL",
}

# ------------------------------------------------------------------ documento
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.3)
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


def table(head, rows, widths, status_col=None):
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
            if i == status_col:
                r.bold = True
                shade(cells[i], "E3F4E8" if str(v).startswith("Pasa") else ("FDE2E2" if str(v).startswith("Falla") else "F1F2F6"))
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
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
        if isinstance(v, list):
            for i, step in enumerate(v, 1):
                par = cells[1].paragraphs[0] if i == 1 else cells[1].add_paragraph()
                rr = par.add_run(f"{i}. {step}")
                rr.font.size = Pt(9)
        else:
            rr = cells[1].paragraphs[0].add_run(str(v))
            rr.font.size = Pt(9)
            if k == "Estado":
                rr.bold = True
                shade(cells[1], "E3F4E8" if str(v).startswith("Pasa") else "FDE2E2")
    for row in t.rows:
        row.cells[0].width = Cm(3.6)
        row.cells[1].width = Cm(12.8)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(name):
    src = os.path.join(SHOTS, f"{name}.png")
    box = CROP.get(name) or ((232, 0, 1440, 900) if name in WS else None)
    if box:
        dst = os.path.join(CROPS, f"{name}.png")
        img = Image.open(src)
        img.crop((box[0], box[1], min(box[2], img.width), min(box[3], img.height))).save(dst)
        src = dst
    w, h = Image.open(src).size
    width = min(15.5, w / 75)
    if h / w * width > 9.5:
        width = 9.5 * w / h
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    fig_no[0] += 1
    p(f"Ilustración {fig_no[0]}: {CAPTION.get(name, name)}. Fuente: DataFlow AI (ejecución del 28/11/2026)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=8.5, color="555B6E")


def status(cid):
    r = RES[cid]
    if r["ok"]:
        return "Pasa"
    return "Falla — D-02 (corregido, PR #50)" if cid == "CP-30" else "Falla"


# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Documento de Pruebas Funcionales", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=22, color="1F2A44")
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=18, color="4F46E5")
p("Verificación de las historias de usuario del Product Backlog", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
for _ in range(5):
    p()
p("Integrantes:", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p("Sarmiento Montoya, Alexander", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Donayre Alvarez, Jose", align=WD_ALIGN_PARAGRAPH.CENTER)
p()
p("Fecha de ejecución: 28 de noviembre de 2026", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Versión evaluada: rama main (commit c8b796b) · API 0.42.0", align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

# ------------------------------------------------------------------ 1
doc.add_heading("1. Objetivo y alcance", level=1)
p("Comprobar que DataFlow AI hace lo que prometen sus requisitos funcionales. Cada caso de prueba verifica los "
  "**criterios de aceptación de una historia de usuario (HU) del Product Backlog** y se ejecuta en la aplicación real, "
  "tal como la usaría una persona, desde la interfaz web. Para cada caso se registran la precondición, los pasos, los "
  "datos, el resultado esperado, el resultado obtenido, el estado y una captura como evidencia.")
p("A diferencia de las otras pruebas del proyecto: la de **caja negra** se centra en las técnicas de diseño de "
  "entradas (particiones y valores límite); la de **caja blanca**, en los caminos del código; y la de **integración**, "
  "en las interfaces entre módulos. Ésta responde a otra pregunta: **¿cumple cada funcionalidad lo que se pidió?**")
doc.add_heading("2. Entorno de prueba", level=1)
table(["Elemento", "Detalle"], [
    ["Aplicación", "DataFlow AI en local con Docker Compose (perfil «full»): web en http://localhost:3002, API 0.42.0, worker y PostgreSQL 17."],
    ["Código", "Rama main, commit c8b796b (incluye las correcciones de los PR #47 y #48)."],
    ["IA", "Anthropic real (claude-opus-5-5), obligatoria (DATAFLOW_AI_REQUIRED=true)."],
    ["Navegador y herramienta", "Chromium controlado por Playwright (Node.js 24) a 1440 × 900, con capturas automáticas."],
    ["Equipo", "Laptop con Windows 11 Home y Docker Desktop."],
    ["Cuentas", "Una cuenta nueva creada en CP-01 (cargas) y la cuenta de demostración con el proyecto «Ventas 2026» (600 ventas, 7 columnas) para las pestañas de resultados."],
    ["Datos", "Archivos de prueba del repositorio (apps/web/tests/e2e/fixtures y examples) y un CSV regional generado para la prueba."],
], [3.8, 12.6])

# ------------------------------------------------------------------ 3 resumen
total = len(CASES)
ok = sum(RES[c[0]]["ok"] for c in CASES)
doc.add_heading("3. Resumen de resultados", level=1)
p(f"Se ejecutaron **{total} casos** que cubren **{len({h for c in CASES for h in c[2].replace('·', '|').split('|')})} historias de usuario**: "
  f"**{ok} pasan** y **{total - ok} falla**. La falla corresponde a un defecto real (D-02, sección 6).")
mods = {}
for c in CASES:
    m = mods.setdefault(c[1], [0, 0])
    m[0] += 1
    m[1] += RES[c[0]]["ok"]
table(["Módulo", "Casos", "Pasan", "Fallan"], [[m, a, b, a - b] for m, (a, b) in mods.items()] + [["Total", total, ok, total - ok]], [8.4, 2.6, 2.6, 2.8])

# ------------------------------------------------------------------ 4 matriz
doc.add_heading("4. Matriz de trazabilidad (historias de usuario → casos)", level=1)
table(["Historia de usuario", "Caso", "Estado"], [[c[2], c[0], status(c[0])] for c in CASES], [10.4, 2.2, 3.8], status_col=2)
p("Historias del Product Backlog que no se prueban aquí desde la interfaz, y dónde se verificaron:", bold=True)
table(["Historias", "Motivo", "Dónde se verificaron"], [
    ["HU-015, HU-018, HU-021, HU-023, HU-025, HU-026, HU-029 a HU-034", "Reglas de cálculo internas (perfil, limpieza, columnas calculadas, estadística).", "Pruebas automáticas del proyecto (pytest, 790 pruebas) y caja blanca (fechas)."],
    ["HU-037", "Elección de gráficos por la IA validada por reglas.", "Prueba E2E dashboard.spec.ts e integración (escenario I3); los gráficos se ven en las capturas de CP-22 a CP-24."],
    ["HU-045 a HU-048", "Comportamiento de la IA (qué ve, cómo propone y redacta).", "Pruebas de integración, escenario I4 (llamadas reales registradas)."],
    ["HU-049, HU-050", "Funcionamiento sin IA o con el presupuesto agotado.", "Pruebas automáticas (proveedor falso); no se reprodujo en este entorno."],
    ["HU-053, HU-055, HU-056", "Vista general por entidad y bases públicas.", "Pruebas automáticas; sin servidor de base de datos autorizado en local."],
    ["HU-061", "Publicación con túnel.", "Manual de instalación y despliegue (sección 6)."],
], [5, 5.4, 6])

# ------------------------------------------------------------------ 5 casos
doc.add_heading("5. Casos de prueba", level=1)
current = None
for cid, mod, hu, title, pre, steps, data, exp in CASES:
    if mod != current:
        doc.add_heading(f"5.{list(mods).index(mod) + 1} {mod}", level=2)
        current = mod
    r = RES[cid]
    p(f"{cid} · {title}", bold=True, size=11, color="1F2A44").paragraph_format.keep_with_next = True
    obtained = r["obtenido"]
    if r.get("repetido"):
        obtained += " (Repetido: la primera ejecución falló por un error del guion de prueba, no de la aplicación.)"
    case_table([
        ("Historia", hu), ("Precondición", pre), ("Pasos", steps), ("Datos de prueba", data),
        ("Resultado esperado", exp), ("Resultado obtenido", obtained), ("Estado", status(cid)),
    ])
    if r.get("shot") and os.path.exists(os.path.join(SHOTS, f"{r['shot']}.png")):
        figure(r["shot"])

# ------------------------------------------------------------------ 6 defectos
doc.add_page_break()
doc.add_heading("6. Defectos y observaciones", level=1)
table(["Código", "Descripción", "Severidad", "Caso", "Estado"], [
    ["D-02", "«Ver esquema» en «Cargar varios archivos relacionados» crea el proyecto para poder pedir el esquema. Si después no se pulsa «Continuar al análisis», en la cuenta queda un proyecto vacío (sin versiones) con el nombre del primer archivo, aunque la pantalla dice «No guarda nada». En la cuenta de demostración quedaron dos proyectos «asistencia» vacíos por este motivo.", "Menor", "CP-30", "Corregido (PR #50, API 0.42.1)"],
    ["O-03", "Con una versión personalizada del dashboard, la pestaña se abre en «Personalizado», donde no están los botones «Sí va / No va»; hay que volver a «Automático» para marcar. Es coherente (la personalizada es del usuario), pero no se avisa.", "Observación", "CP-25", "Abierto"],
    ["—", "Defecto D-01 (pruebas de caja negra): tras entrar desde /login se mostraba «Página no encontrada». Corregido en el PR #47; en CP-02 la aplicación vuelve correctamente a la página donde estaba.", "—", "CP-02", "Corregido"],
], [1.4, 9, 1.8, 1.4, 2.8])
p("Corrección de D-02 (PR #50, fusionado en develop): para archivos relacionados, «Ver esquema» usa una ruta nueva de la API "
  "sin proyecto (POST /imports/related/inspect) y el proyecto se crea al continuar; una prueba E2E comprueba que el número de "
  "proyectos no cambia. En bases de datos el esquema se registra en el proyecto, así que la pantalla ahora lo dice.", italic=True)
doc.add_heading("7. Conclusiones", level=1)
bullets([
    f"De las {total} funcionalidades probadas, {ok} cumplen sus criterios de aceptación en la aplicación real, con la IA activa.",
    "El recorrido completo funciona sin configurar nada: cuatro formatos de entrada (CSV, CSV regional, Excel y PDF) se analizaron solos y esperando en cola.",
    "Las acciones del usuario (corregir el diccionario, cambiar el objetivo, filtrar, personalizar, marcar y revisar hallazgos, generar versiones) hacen lo que prometen sin modificar el archivo original.",
    "Se encontró un defecto menor (D-02) en «Ver esquema», que dejaba proyectos vacíos en la cuenta; ya está corregido (PR #50).",
])

doc.save(OUT)
print("OK", OUT, "casos", total, "pasan", ok, "figuras", fig_no[0])
