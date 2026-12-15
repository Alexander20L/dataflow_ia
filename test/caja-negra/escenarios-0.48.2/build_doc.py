"""Documento de pruebas de caja negra (Anexo 9) de DataFlow AI con resultados reales."""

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
OUT = r"C:\Users\alex_\Downloads\Pruebas de caja negra - DataFlow AI.docx"
os.makedirs(CROPS, exist_ok=True)

# Recortes de las capturas muy altas (sólo la parte que prueba el caso).
CROP = {
    "e4_4_valido": (0, 0, 1445, 1450),
    "e5_2_seis": (0, 1000, 980, 1700),
    "e5_4_esquema": (0, 0, 905, 1250),
    "e8_3_personalizado": (0, 0, 1445, 1250),
    "e4_2_grande": (0, 650, 980, 1080),
    "e4_1_txt": (0, 650, 980, 1080),
}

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
for name, size in (("Heading 1", 15), ("Heading 2", 13), ("Heading 3", 11)):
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


def p(text="", bold=False, italic=False, align=None, size=None, indent=None):
    par = doc.add_paragraph()
    for k, part in enumerate(text.split("**")):
        if part:
            r = par.add_run(part)
            r.bold = bold or k % 2 == 1
            r.italic = italic
            if size:
                r.font.size = Pt(size)
    if align:
        par.alignment = align
    if indent:
        par.paragraph_format.left_indent = Cm(indent)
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
        par = p(f"{i}. {it}", indent=0.6)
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
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, "1F2A44")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9)
            if v in ("Pasa", "Pasa con observación", "Pasa (re-prueba)", "Corregido"):
                r.bold = True
                shade(cells[i], "FFF4D6" if v == "Pasa con observación" else "E3F4E8")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(name, caption):
    src = os.path.join(SHOTS, f"{name}.png")
    if name in CROP:
        dst = os.path.join(CROPS, f"{name}.png")
        Image.open(src).crop(CROP[name]).save(dst)
        src = dst
    w, h = Image.open(src).size
    width = 15.5
    if h / w * width > 11:
        width = 11 * w / h
    fig_no[0] += 1
    cap = p(f"Ilustración {fig_no[0]}: {caption}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    cap.paragraph_format.keep_with_next = True
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.keep_with_next = True
    pic.add_run().add_picture(src, width=Cm(width))
    p("Fuente: DataFlow AI (captura de la ejecución del 27/11/2026)", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)


HW = (
    "Laptop con Windows 11 Home, navegador Chromium (Playwright) a 1440 × 950 píxeles. DataFlow AI en "
    "local con Docker Compose: interfaz web en http://localhost:3002, API 0.42.0, PostgreSQL 16 y "
    "trabajador de análisis; proveedor de IA Anthropic activo (DATAFLOW_AI_REQUIRED=true)."
)

# ------------------------------------------------------------------ Portada
for _ in range(5):
    p()
p("Anexo 9: Documento de Pruebas de Caja Negra", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20)
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16)
p("Plataforma de análisis de datos completamente automático", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
for _ in range(4):
    p()
p("Integrantes:", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p("Sarmiento Montoya, Alexander", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Donayre Alvarez, Jose", align=WD_ALIGN_PARAGRAPH.CENTER)
p()
p("Fecha de ejecución de las pruebas: 27 de noviembre de 2026", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Versión evaluada: API 0.42.0 · rama main", align=WD_ALIGN_PARAGRAPH.CENTER)
p("Re-prueba de D-01: rama develop con la corrección (PR #47)", align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

# ------------------------------------------------------------------ Descripción
doc.add_heading("Descripción del Caso de Prueba", level=1)
label("Tipo de prueba a realizar:")
p("Pruebas de Caja Negra")
label("Descripción:")
p(
    "Se prueba la funcionalidad de DataFlow AI desde fuera de sus módulos, sólo con lo que ve y usa "
    "una persona en la interfaz web (y, para la seguridad, la respuesta HTTP de la API). No se mira el "
    "código: para cada entrada se compara la respuesta esperada según los requisitos con la respuesta "
    "obtenida. Se evalúa:"
)
bullets([
    "**Todo lo que está fuera de los módulos:** registro, inicio de sesión, proyectos, carga de datos y pestañas de resultados.",
    "**Interfaces:** formularios de cuenta, pantalla «Nuevo análisis» con sus tres opciones y las pestañas Dataset, Comprensión, Investigación, Dashboard e Informe.",
    "**Respuesta a las entradas:** datos válidos, vacíos, fuera de rango y de formato incorrecto.",
    "**Integridad de archivos:** CSV en UTF-8 y Windows-1252, libros de Excel, archivos vacíos o demasiado grandes y el PDF del informe descargado.",
    "**Evaluar diferentes escenarios:** doce escenarios y 40 casos, desde la cuenta hasta el informe.",
    "**Respuestas de la aplicación:** mensajes de validación, avisos y resultados publicados.",
    "**Secuencia de mensajes:** registro → inicio de sesión → proyecto → carga → análisis automático → revisión → cierre de sesión.",
])
p(
    "Las pruebas se ejecutaron de forma automatizada con Playwright, que maneja el navegador como lo "
    "haría una persona (escribe, elige archivos y pulsa botones) y guarda una captura de cada resultado. "
    "Se usó una cuenta de prueba creada para la ocasión y archivos de ejemplo sin datos personales."
)

doc.add_heading("Resumen de la ejecución", level=1)
p(
    "Se ejecutaron 40 casos en 12 escenarios. En la primera ejecución **38 pasaron** y **2 pasaron con "
    "observación**; ningún caso falló en su función principal. Las dos observaciones correspondían al "
    "mismo defecto menor (D-01), que se corrigió (PR #47) y se volvió a probar: tras la re-prueba "
    "**los 40 casos pasan**. El detalle está al final del documento."
)
table(
    ["Escenario", "Funcionalidad", "Casos", "Pasan (1.ª ejecución)", "Con observación", "Pasan tras re-prueba"],
    [
        ["1", "Registro de una cuenta nueva", 6, 5, 1, 6],
        ["2", "Inicio de sesión", 6, 5, 1, 6],
        ["3", "Creación de un proyecto", 2, 2, 0, 2],
        ["4", "Carga de un archivo (CSV, Excel)", 6, 6, 0, 6],
        ["5", "Carga de varios archivos relacionados", 4, 4, 0, 4],
        ["6", "Conexión a una base de datos", 2, 2, 0, 2],
        ["7", "Pestaña Investigación", 2, 2, 0, 2],
        ["8", "Pestaña Dashboard (filtros y versión propia)", 3, 3, 0, 3],
        ["9", "Pestaña Informe (PDF y revisión)", 3, 3, 0, 3],
        ["10", "Cambio del objetivo del análisis", 2, 2, 0, 2],
        ["11", "Corrección del diccionario de datos", 1, 1, 0, 1],
        ["12", "Seguridad de acceso y cierre de sesión", 3, 3, 0, 3],
        ["", "Total", 40, 38, 2, 40],
    ],
    [1.6, 6.4, 1.4, 2.2, 2.2, 2.2],
)

# ------------------------------------------------------------------ Escenarios
ESC = []


def escenario(n, entrada, entorno, parametros, otros, condiciones, salida, casos, figs, metodo, modulos, procedimiento, dependencias):
    doc.add_page_break()
    doc.add_heading(f"Escenario {n}:", level=1)
    label("Datos de Entrada:")
    p(entrada)
    label("Entorno:")
    p(entorno)
    label("Parámetros:")
    bullets(parametros)
    label("Respuesta de otros módulos:")
    p(otros)
    label("Condiciones iniciales:")
    numbered(condiciones)
    doc.add_heading("Datos de Salida:", level=2)
    label("Resultados entregados:")
    for s in salida:
        p(s)
    table(["N.º", "Entrada", "Resultado esperado", "Resultado obtenido", "Estado"], casos, [1, 3.6, 3.6, 5.4, 2.4])
    label("Estado final de las variables:")
    p("Se adjuntan capturas de las pruebas:")
    for f, c in figs:
        figure(f, c)
    doc.add_heading("Requisitos de configuración para hacer la prueba:", level=2)
    label("Método de Prueba:")
    p(metodo)
    label("Módulos:")
    p(modulos)
    label("Hardware y Software:")
    p(HW)
    label("Procedimientos o herramientas necesarios:")
    p(procedimiento)
    label("Dependencias o relación con otros casos de prueba:")
    bullets(dependencias)
    ESC.append(n)


OK, OBS, RE = "Pasa", "Pasa con observación", "Pasa (re-prueba)"

escenario(
    1,
    "Registro de un nuevo usuario en DataFlow AI.",
    "Para registrarse se usa el formulario «Crear cuenta» de la pantalla de acceso, con los campos nombre, correo electrónico y contraseña. La validación se hace en la interfaz y se repite en la API.",
    ["Campo Nombre (2 a 80 caracteres)", "Campo Correo electrónico (formato válido, único)", "Campo Contraseña (al menos 12 caracteres)"],
    "Se llama al módulo de identidad (identity) de la API, que crea la cuenta, guarda la contraseña cifrada y abre la sesión con una cookie segura.",
    [
        "Se dejaron vacíos los tres campos.",
        "Se puso un nombre de 1 carácter («A»).",
        "Se puso un correo sin «@» («usuario.sin.arroba»).",
        "Se puso una contraseña de 8 caracteres.",
        "Se pusieron datos válidos: nombre «Prueba Caja Negra», correo nuevo y contraseña de 23 caracteres.",
        "Se intentó registrar de nuevo el mismo correo.",
    ],
    [
        "Con las entradas 1 a 4 la aplicación no crea la cuenta y muestra bajo cada campo el motivo exacto. Con la entrada 6 rechaza el correo repetido con un mensaje genérico que no revela si la cuenta existe.",
        "Con la entrada 5 la cuenta se crea y la sesión queda abierta (nombre visible en el perfil), pero en la primera ejecución la pantalla mostró «Página no encontrada» porque la dirección del navegador seguía siendo /login (defecto D-01). Tras la corrección, la re-prueba lleva al inicio con los proyectos.",
    ],
    [
        [1, "Campos vacíos", "No registra e indica qué falta", "«Escribe al menos 2 caracteres.», «Escribe un correo válido.», «Utiliza al menos 12 caracteres.»", OK],
        [2, "Nombre «A»", "Rechaza: mínimo 2 caracteres", "«Escribe al menos 2 caracteres.»", OK],
        [3, "Correo sin «@»", "Rechaza: correo no válido", "«Escribe un correo válido.»", OK],
        [4, "Contraseña de 8 caracteres", "Rechaza: mínimo 12", "«Utiliza al menos 12 caracteres.»", OK],
        [5, "Datos válidos", "Crea la cuenta y muestra los proyectos", "1.ª ejecución: cuenta creada, pero «Página no encontrada» (D-01). Re-prueba: inicio con los proyectos", RE],
        [6, "Correo ya registrado", "Rechaza sin revelar la cuenta", "«No se puede crear esta cuenta.»", OK],
    ],
    [("e1_1_vacios", "Registro con los campos vacíos (mensajes de validación)"), ("e1_4_contrasena", "Contraseña con menos de 12 caracteres"), ("e1_5_valido", "Cuenta creada con la sesión abierta y «Página no encontrada» (defecto D-01, primera ejecución)")],
    "Se usó la partición de equivalencia (clases válidas e inválidas de cada campo) y el análisis de valores límite en las longitudes: nombre de 1 carácter (bajo el mínimo de 2) y contraseña de 8 (bajo el mínimo de 12) frente a valores dentro del rango.",
    "Módulo identity (registro, sesiones y cookies), puerta de acceso de la interfaz (features/identity/auth-gate.tsx) y armazón de la aplicación (features/shell).",
    "Abrir http://localhost:3002, pulsar «Crear cuenta», escribir cada combinación de datos, pulsar el botón de registro y leer los mensajes que muestra la pantalla. Herramienta: Playwright con capturas automáticas.",
    ["Es el primer caso: la cuenta creada en la entrada 5 se usa en todos los escenarios siguientes.", "La entrada 6 depende de la 5 (el correo ya existe)."],
)

escenario(
    2,
    "Inicio de sesión de un usuario en DataFlow AI.",
    "Para iniciar sesión se usa el formulario «Bienvenido de nuevo» con correo y contraseña. La API limita los intentos para frenar ataques de fuerza bruta: 15 por correo (o 100 por dirección IP) cada 15 minutos.",
    ["Campo Correo electrónico", "Campo Contraseña"],
    "Se llama al módulo de identidad, que comprueba la contraseña, cuenta los intentos fallidos y abre la sesión.",
    [
        "Se dejaron vacíos el correo y la contraseña.",
        "Se puso un correo no registrado.",
        "Se puso el correo correcto con una contraseña incorrecta.",
        "Se repitieron intentos fallidos con el mismo correo hasta el número 16 en 15 minutos.",
        "Se pusieron las credenciales correctas desde la dirección /login.",
        "Con la sesión ya abierta, se abrió la raíz del sitio (/).",
    ],
    [
        "Con las entradas 1 a 3 la aplicación no deja entrar; para 2 y 3 el mensaje es el mismo, de modo que no se puede averiguar qué correos están registrados. Con la entrada 4 bloquea temporalmente el acceso.",
        "Con la entrada 5 la sesión se abre (la API responde HTTP 200 en /auth/me), pero en la primera ejecución se mostró «Página no encontrada» (D-01); tras la corrección, la re-prueba lleva al inicio. Con la entrada 6 aparece el inicio con los proyectos, lo que confirma que la sesión es válida.",
    ],
    [
        [1, "Campos vacíos", "No inicia sesión y pide los datos", "«Escribe un correo válido.», «Escribe tu contraseña.»", OK],
        [2, "Correo no registrado", "Rechaza con mensaje genérico", "«Correo o contraseña incorrectos.»", OK],
        [3, "Contraseña incorrecta", "Rechaza con mensaje genérico", "«Correo o contraseña incorrectos.»", OK],
        [4, "Intento 16 en 15 minutos", "Bloqueo temporal", "«Demasiados intentos. Inténtalo más tarde.»", OK],
        [5, "Credenciales correctas en /login", "Entra y muestra los proyectos", "1.ª ejecución: sesión abierta (HTTP 200), pero «Página no encontrada» (D-01). Re-prueba: inicio con los proyectos", RE],
        [6, "Abrir / con la sesión abierta", "Inicio con los proyectos", "Inicio con los proyectos del usuario", OK],
    ],
    [("e2_3_incorrecta", "Mensaje genérico ante una contraseña incorrecta"), ("e2_4_bloqueo", "Bloqueo temporal tras demasiados intentos"), ("e2_6_inicio", "Inicio con los proyectos tras abrir la raíz del sitio")],
    "Se usó la partición de equivalencia (credenciales válidas, correo inexistente, contraseña errónea, campos vacíos) y el análisis de valores límite en el límite de intentos (intento 16, uno por encima del máximo de 15).",
    "Módulo identity (autenticación y límite de intentos), puerta de acceso de la interfaz y armazón de la aplicación.",
    "Abrir http://localhost:3002/login, escribir cada combinación, pulsar «Iniciar sesión» y leer el mensaje. Para la entrada 4, repetir el envío fallido 16 veces seguidas. Para la 5, consultar además /api/v1/auth/me.",
    ["Depende del escenario 1 (cuenta creada).", "La entrada 4 bloquea ese correo 15 minutos; la entrada 5 se ejecutó pasado el bloqueo."],
)

escenario(
    3,
    "Creación de un proyecto de análisis.",
    "Desde «Nuevo análisis» se escribe el nombre del proyecto (obligatorio) y una descripción opcional. Si se elige un archivo, el nombre se completa solo.",
    ["Campo Nombre del proyecto (3 a 80 caracteres)", "Campo Descripción (opcional)"],
    "Se llama al módulo de proyectos (projects), que crea el proyecto en la cuenta del usuario y registra el evento en la auditoría.",
    ["Se puso un nombre de 2 caracteres («AB»).", "Se puso un nombre válido («Caja negra · ventas») junto con un archivo CSV."],
    ["Con la entrada 1 la aplicación no crea el proyecto y pide al menos 3 caracteres. Con la entrada 2 crea el proyecto y abre su espacio de trabajo (ver escenario 4, entrada 4)."],
    [
        [1, "Nombre «AB»", "Rechaza: mínimo 3 caracteres", "«Escribe al menos 3 caracteres.»", OK],
        [2, "Nombre válido + CSV", "Crea el proyecto", "Proyecto «Caja negra · ventas» creado y analizado", OK],
    ],
    [("e3_1_nombre", "Nombre de proyecto demasiado corto")],
    "Se usó el análisis de valores límite: 2 caracteres (uno menos que el mínimo) frente a un nombre dentro del rango.",
    "Módulo projects y pantalla de importación (features/ingestion/import-project.tsx).",
    "Con la sesión abierta, pulsar «Nuevo análisis», escribir el nombre y pulsar «Continuar al análisis».",
    ["Depende de los escenarios 1 y 2 (sesión abierta).", "Es previo a los escenarios 4 a 11."],
)

escenario(
    4,
    "Carga de un archivo para su análisis automático (CSV o Excel).",
    "En «Cargar archivo» se elige un CSV, un libro de Excel (.xlsx) o un PDF con tablas de hasta 5 MB. Tras cargarlo, el sistema lee, perfila, limpia, investiga y publica el dashboard y el informe sin preguntar nada.",
    ["Archivo (formato admitido y tamaño ≤ 5 MB)", "Codificación y separador (detectados por el sistema)", "Hoja de Excel (elegida por el sistema)"],
    "Se llaman los módulos de ingesta (lectura aislada), inspección, comprensión, investigación, dashboard e informe, encadenados por la cola de trabajos.",
    [
        "Se eligió un archivo .txt.",
        "Se eligió un CSV de 6 MB (por encima del límite de 5 MB).",
        "Se eligió un CSV vacío (0 bytes).",
        "Se cargó un CSV válido en UTF-8 (ventas_calidad.csv).",
        "Se cargó un CSV regional: Windows-1252, separador «;», coma decimal y fechas día/mes/año.",
        "Se cargó un libro de Excel con varias hojas (libro_ventas.xlsx).",
    ],
    [
        "Con las entradas 1 a 3 la aplicación rechaza el archivo en cuanto se elige y explica el motivo; no se puede continuar con él.",
        "Con la entrada 4 el análisis completo terminó solo y el informe quedó listo en 91 segundos. Con la 5 la lectura se detectó sin configuración (Windows-1252 y punto y coma). Con la 6 el sistema eligió la hoja «Ventas» sin preguntar.",
    ],
    [
        [1, "Archivo .txt", "Rechaza el formato", "«Selecciona un archivo CSV, un libro de Excel (.xlsx) o un PDF con tablas.»", OK],
        [2, "CSV de 6 MB", "Rechaza el tamaño", "«El archivo debe tener como máximo 5 MB.»", OK],
        [3, "CSV vacío", "Rechaza el archivo", "«El archivo está vacío.»", OK],
        [4, "CSV válido UTF-8", "Analiza y publica dashboard e informe", "Informe listo en 91 s", OK],
        [5, "CSV regional", "Lo lee sin configuración y lo explica", "«Lectura detectada: Windows-1252 y separador punto y coma»", OK],
        [6, "Excel con varias hojas", "Elige la hoja principal solo", "«v1 · libro_ventas.xlsx · hoja Ventas»", OK],
    ],
    [
        ("e4_2_grande", "Archivo de 6 MB rechazado al elegirlo"),
        ("e4_4_valido", "Informe automático publicado tras cargar un CSV válido"),
        ("e4_5_regional", "Lectura regional detectada automáticamente"),
        ("e4_6_excel", "Hoja de Excel elegida automáticamente"),
    ],
    "Se usó la partición de equivalencia sobre el archivo (formato admitido o no, vacío o con datos, codificación UTF-8 o regional, una o varias hojas) y el análisis de valores límite en el tamaño (6 MB frente al máximo de 5 MB).",
    "Módulos ingestion (lectores en un subproceso aislado), inspection, comprehension, exploration (investigación), delivery (dashboard e informe) y la cola de trabajos; reglas regional-values-v1 y xlsx-selection-v2.",
    "Crear un proyecto, pulsar «Seleccionar archivo», elegir cada archivo y observar el mensaje o seguir el progreso por etapas hasta «Informe listo». Archivos de prueba preparados para la ocasión.",
    ["Depende del escenario 3.", "Los proyectos de las entradas 4 y 6 se reutilizan en los escenarios 7 a 11."],
)

escenario(
    5,
    "Carga de varios archivos relacionados (modelo de datos).",
    "La opción «Cargar varios archivos relacionados» acepta de 2 a 5 CSV o Excel que comparten claves. «Ver esquema» muestra las tablas, sus claves y relaciones sin guardar nada.",
    ["Archivos (2 a 5, sólo CSV o .xlsx, ≤ 5 MB cada uno)", "Botón «Ver esquema»"],
    "Se llama a la regla relations-v1 del módulo de ingesta, que detecta claves, relaciones N:1 y el papel de cada tabla.",
    [
        "Se eligió un solo archivo.",
        "Se eligieron seis archivos.",
        "Se eligió un .txt junto a un CSV.",
        "Se eligieron los 5 CSV de ejemplo de una universidad (estudiantes, carreras, cursos, notas y asistencia) y se pulsó «Ver esquema».",
    ],
    [
        "Con las entradas 1 a 3 la aplicación indica el problema y no deja continuar. Con la entrada 4 muestra el esquema con las tablas, sus claves y las relaciones entre ellas, sin crear nada en la cuenta.",
    ],
    [
        [1, "Un solo archivo", "Rechaza: mínimo 2", "«Elige al menos 2 archivos relacionados.»", OK],
        [2, "Seis archivos", "Rechaza: máximo 5", "«Como mucho 5 archivos.»", OK],
        [3, ".txt entre los archivos", "Rechaza el formato", "«notas.txt»: en esta opción sólo se admiten CSV o Excel (.xlsx).", OK],
        [4, "5 CSV + «Ver esquema»", "Muestra tablas, claves y relaciones", "Esquema con tablas, claves y relaciones N:1", OK],
    ],
    [("e5_2_seis", "Seis archivos: se admite como mucho 5"), ("e5_4_esquema", "Esquema de las tablas relacionadas")],
    "Se usó el análisis de valores límite en la cantidad de archivos (1 y 6, justo fuera del rango 2–5, frente a 5, dentro) y la partición de equivalencia en el formato.",
    "Módulo ingestion (relations-v1 y modelo de datos) y pantalla de importación.",
    "En «Nuevo análisis» elegir «Cargar varios archivos relacionados», seleccionar los archivos y leer el mensaje o pulsar «Ver esquema». Archivos de examples/relacionadas.",
    ["Depende del escenario 3 (pantalla de nuevo proyecto)."],
)

escenario(
    6,
    "Conexión a una base de datos (SQL Server o PostgreSQL).",
    "La opción «Conectar base de datos» pide motor, servidor, puerto, base, esquema, usuario y contraseña. La contraseña no se guarda y sólo se permiten los servidores autorizados en la configuración.",
    ["Motor (SQL Server o PostgreSQL)", "Servidor y puerto", "Base de datos y esquema", "Usuario y contraseña"],
    "Se llama al módulo de ingesta, que valida el destino con la regla database-destination-v1 antes de conectar.",
    ["Se dejaron vacíos los campos de conexión.", "Se indicó un servidor PostgreSQL con la función desactivada en este entorno."],
    ["Con la entrada 1 la aplicación pide completar todos los datos. Con la entrada 2 no intenta conectar y explica que PostgreSQL no está activado en este entorno, como manda la configuración local."],
    [
        [1, "Campos vacíos", "Pide los datos de conexión", "«Completa servidor, puerto, base, esquema, usuario y contraseña.»", OK],
        [2, "Servidor no autorizado", "No conecta y lo explica", "«La conexión a PostgreSQL no está activada en este entorno.»", OK],
    ],
    [("e6_1_vacios", "Datos de conexión incompletos"), ("e6_2_no_permitido", "Conexión no permitida en este entorno")],
    "Se usó una tabla de decisiones: campos completos o no × servidor permitido o no. Las combinaciones probadas cubren las dos salidas de error; la conexión real no se probó porque el entorno local no tiene servidores autorizados.",
    "Módulo ingestion (selección de tablas, regla database-destination-v1) y pantalla de importación.",
    "En «Nuevo análisis» elegir «Conectar base de datos», completar (o no) los campos y pulsar el botón de conexión.",
    ["Depende del escenario 3.", "Una prueba con un servidor autorizado queda para un entorno que lo tenga configurado."],
)

escenario(
    7,
    "Consulta de la pestaña Investigación de un análisis terminado.",
    "La pestaña muestra el plan de preguntas en tarjetas (estado, prioridad y origen) y, para cada resultado, su evidencia: registros considerados, operación y criterios de clasificación.",
    ["Proyecto con el análisis terminado", "Tarjetas del plan", "Enlace a la evidencia"],
    "Se lee el artefacto de la investigación (módulo exploration) ya publicado; no se recalcula nada.",
    ["Se abrió la pestaña Investigación del proyecto «Caja negra · ventas».", "Se abrió la evidencia de una pregunta."],
    ["Con la entrada 1 se muestra el plan: una pregunta («¿Hay valores inusuales de unidades?») planteada por reglas, prioridad baja, con la hipótesis descartada. Con la entrada 2 se muestran los registros considerados (6 de 6) y los criterios aplicados."],
    [
        [1, "Abrir Investigación", "Plan en tarjetas con estado y prioridad", "1 pregunta en el plan, «Hipótesis descartada», prioridad baja", OK],
        [2, "Abrir una evidencia", "Registros, operación y criterios", "Evidencia con registros considerados y criterios", OK],
    ],
    [("e7_1_plan", "Plan de investigación en tarjetas"), ("e7_2_evidencia", "Evidencia de una pregunta")],
    "Se usó la partición de equivalencia sobre el estado del análisis (terminado) y el tipo de elemento consultado (plan y evidencia).",
    "Módulo exploration (investigation-v4) e interfaz features/investigation.",
    "Abrir el proyecto analizado, pulsar la pestaña «Investigación», revisar las tarjetas y abrir una evidencia.",
    ["Depende del escenario 4 (entrada 4: análisis terminado).", "Con un archivo de sólo 6 registros el plan tiene una sola pregunta (observación O-02)."],
)

escenario(
    8,
    "Uso de los filtros y la versión personalizada del dashboard.",
    "El dashboard muestra indicadores y gráficos calculados por el motor. Los filtros (periodo y dimensiones) recalculan al momento sin guardarse; «Personalizar» crea una versión propia sin tocar la automática.",
    ["Filtro «Desde» (periodo)", "Botones «Aplicar filtros» y «Quitar filtros»", "Editor «Personalizar el dashboard»"],
    "Se llama a la API del dashboard, que recalcula sobre el subconjunto con el motor de la exploración, y al registro de personalizaciones con control de revisión.",
    ["Se eligió un periodo con el filtro «Desde» y se aplicó.", "Se quitaron los filtros.", "Se cambió el título de la sección 1 y se guardó la versión propia."],
    ["Con la entrada 1 el dashboard avisa que muestra un subconjunto filtrado («4 de 4 registros», porque el periodo elegido cubría todos los registros del libro). Con la 2 vuelve al dataset completo. Con la 3 aparece la pestaña «Personalizado (revisión 1)» y la versión automática se conserva."],
    [
        [1, "Filtro de periodo", "Recalcula y avisa del subconjunto", "«Subconjunto filtrado: 4 de 4 registros · Periodo: 2026-01 a último mes»", OK],
        [2, "Quitar filtros", "Vuelve al dataset completo", "«Dataset completo» restablecido", OK],
        [3, "Personalizar y guardar", "Versión propia sin tocar la automática", "«Personalizado (revisión 1)» guardado", OK],
    ],
    [("e8_1_filtro", "Indicadores recalculados con el filtro de periodo"), ("e8_3_personalizado", "Versión personalizada del dashboard")],
    "Se usó la partición de equivalencia (sin filtro, con filtro, versión automática y personalizada) y una tabla de decisiones para el estado del dashboard tras aplicar, quitar y guardar.",
    "Módulo delivery (dashboard-design-v2), motor de exploración (subset) y tabla dashboard_customizations; interfaz features/dashboard.",
    "Abrir el proyecto del libro de Excel, pestaña «Dashboard», elegir el periodo, pulsar «Aplicar filtros», luego «Quitar filtros», después «Personalizar», cambiar el título y pulsar «Guardar mi versión».",
    ["Depende del escenario 4 (entrada 6: libro de Excel analizado, con fechas)."],
)

escenario(
    9,
    "Descarga y revisión del informe automático.",
    "La pestaña Informe muestra el documento generado, permite descargarlo en PDF y revisar los hallazgos (aprobar o rechazar) para generar una versión nueva con esa selección.",
    ["Enlace «Descargar PDF»", "Botones «Aprobar» / «Rechazar» de cada hallazgo", "Botón «Generar versión con mi selección»"],
    "Se llama al módulo delivery (automatic-report-v2), que dibuja el PDF al descargarlo, y a curation, que guarda las marcas de revisión.",
    ["Se descargó el informe en PDF.", "Se aprobó un hallazgo candidato.", "Se pidió la versión nueva con la selección."],
    ["Con la entrada 1 se descargó un PDF válido (12 KB, cabecera %PDF-). Con la 2 el hallazgo quedó «Aprobado» y se habilitó el botón de versión nueva, que antes estaba deshabilitado. Con la 3 la aplicación confirma que la versión nueva se está generando."],
    [
        [1, "Descargar PDF", "PDF válido", "PDF de 12 KB con cabecera %PDF-", OK],
        [2, "Aprobar un hallazgo", "Marcado como aprobado", "Botón antes deshabilitado; hallazgo «Aprobado»", OK],
        [3, "Generar versión", "Encola una versión nueva", "«Se está generando la versión nueva; mírala en «Informe» o en el historial.»", OK],
    ],
    [("e9_2_revision", "Revisión de hallazgos con un hallazgo aprobado")],
    "Se usó una tabla de decisiones sobre la revisión (sin marcas → botón deshabilitado; con una marca → habilitado) y la comprobación de integridad del archivo descargado.",
    "Módulos delivery (informe y PDF con ReportLab) y curation (finding_feedback); interfaz features/report.",
    "Abrir el proyecto analizado, pestaña «Informe», pulsar «Descargar PDF», ir a «Revisión de hallazgos», pulsar «Aprobar» y luego «Generar versión con mi selección».",
    ["Depende del escenario 4 (entrada 4: informe publicado)."],
)

escenario(
    10,
    "Cambio del objetivo del análisis.",
    "En la pestaña Comprensión el sistema propone un objetivo (lo que se quiere explicar). La persona puede cambiarlo con un clic entre los candidatos o volver al sugerido; el análisis se recalcula solo.",
    ["Grupo de opciones «Cambiar el objetivo»", "Botón «Volver al sugerido»"],
    "Se guarda la elección en analysis_targets y se encolan de nuevo la comprensión, la investigación, el dashboard y el informe.",
    ["Se eligió otro candidato («Región (porcentaje)»).", "Se pulsó «Volver al sugerido»."],
    ["Con la entrada 1 el objetivo cambió y quedó marcado «Elegido por ti» tras recalcular. Con la 2 se restableció el objetivo propuesto por el sistema."],
    [
        [1, "Elegir otro objetivo", "Recalcula y lo marca «Elegido por ti»", "Objetivo cambiado y marcado «Elegido por ti»", OK],
        [2, "Volver al sugerido", "Restablece el objetivo del sistema", "Objetivo sugerido restablecido", OK],
    ],
    [("e10_1_objetivo", "Objetivo elegido por la persona")],
    "Se usó la partición de equivalencia sobre el origen del objetivo (sugerido por el sistema o elegido por la persona).",
    "Módulo comprehension (business-comprehension-v6, objetivo con prioridad usuario › IA › reglas) e interfaz features/comprehension.",
    "Abrir el proyecto del libro de Excel, pestaña «Comprensión», elegir otro objetivo y esperar el recálculo; después pulsar «Volver al sugerido».",
    ["Depende del escenario 4 (entrada 6).", "Al cambiar el objetivo se regeneran los resultados de los escenarios 7 a 9 de ese proyecto."],
)

escenario(
    11,
    "Corrección del diccionario de datos.",
    "En la pestaña Dataset cada columna tiene una clasificación (rol analítico). La persona puede corregirla; la corrección es un metadato que nunca cambia el archivo y se hereda en las versiones siguientes.",
    ["Botón «Editar la clasificación de X»", "Campo «Rol analítico»", "Campo «Observación»"],
    "Se guarda en column_annotations y se recalcula la comprensión con la corrección encima.",
    ["Se cambió la clasificación de la columna «id», se guardó y se recargó la página."],
    ["La corrección sigue visible tras recargar, marcada «Corrección manual», y el archivo original no cambia."],
    [[1, "Corregir «id» y recargar", "Se guarda y persiste", "Corrección visible tras recargar («Corrección manual»)", OK]],
    [("e11_1_diccionario", "Columna con corrección manual en el diccionario")],
    "Se usó la partición de equivalencia (clasificación automática frente a corregida) y una comprobación de persistencia tras recargar.",
    "Módulo inspection (dataset-inspection-v3) y tabla column_annotations; interfaz de la pestaña Dataset.",
    "Abrir el proyecto analizado, pestaña «Dataset», pulsar «Editar la clasificación de id», cambiar el rol, escribir una observación, pulsar «Guardar corrección» y recargar.",
    ["Depende del escenario 4 (entrada 4)."],
)

escenario(
    12,
    "Seguridad de acceso a proyectos ajenos y cierre de sesión.",
    "Cada proyecto pertenece a una cuenta. Otra cuenta no debe poder verlo ni por la interfaz ni por la API. Al cerrar sesión la cookie se revoca en el servidor.",
    ["Dirección del proyecto (/workspace/{id})", "Ruta de la API /api/v1/projects/{id}", "Botón «Cerrar sesión»"],
    "Se llama al módulo identity (sesión) y a projects (control de propietario).",
    ["Con una segunda cuenta se abrió por URL un proyecto de la primera.", "Con la segunda cuenta se pidió ese proyecto directamente a la API.", "Se pulsó «Cerrar sesión»."],
    ["Con las entradas 1 y 2 no se muestran datos ajenos: la interfaz dice «Proyecto no encontrado» y la API responde 404 (no revela que exista). Con la entrada 3 la sesión queda revocada (/auth/me responde 401) y vuelve la pantalla de acceso."],
    [
        [1, "Proyecto ajeno por URL", "No muestra datos ajenos", "«No se pudo abrir el proyecto. Proyecto no encontrado.»", OK],
        [2, "Proyecto ajeno por la API", "Responde 404", "HTTP 404", OK],
        [3, "Cerrar sesión", "Revoca la sesión", "Sesión revocada (HTTP 401) y pantalla de acceso", OK],
    ],
    [("e12_1_ajeno", "Proyecto de otra cuenta: acceso denegado"), ("e12_3_logout", "Pantalla de acceso tras cerrar sesión")],
    "Se usó una tabla de decisiones: propietario o no × interfaz o API, más el caso de sesión cerrada.",
    "Módulos identity y projects; puerta de acceso de la interfaz.",
    "Crear una segunda cuenta, copiar la dirección de un proyecto de la primera y abrirla; repetir la petición contra la API; pulsar «Cerrar sesión» y consultar /api/v1/auth/me.",
    ["Depende de los escenarios 1 y 4 (dos cuentas y un proyecto existente).", "Es el último caso: deja la sesión cerrada."],
)

# ------------------------------------------------------------------ Hallazgos
doc.add_page_break()
doc.add_heading("Defectos y observaciones encontrados", level=1)
table(
    ["Código", "Descripción", "Severidad", "Casos", "Acción", "Estado"],
    [
        [
            "D-01",
            "Tras registrarse o iniciar sesión desde la dirección /login, la sesión se abre bien pero se muestra «Página no encontrada»: la aplicación no reconoce /login como página una vez autenticada.",
            "Menor",
            "E1.5, E2.5",
            "Con la sesión abierta, /login y /register se cambian por el inicio (/). Prueba E2E nueva: access.spec.ts.",
            "Corregido",
        ],
        [
            "O-02",
            "Con un archivo de sólo 6 registros la investigación planteó una única pregunta. Es coherente con las reglas (mínimo de registros por grupo), pero el resultado aporta poco.",
            "Observación",
            "E7.1",
            "Recomendación: avisar en la interfaz cuando el archivo es demasiado pequeño para investigar a fondo.",
            "Abierta",
        ],
    ],
    [1.4, 5.6, 1.9, 1.7, 4, 1.9],
)
doc.add_heading("Re-prueba del defecto D-01", level=1)
label("Corrección aplicada:")
p("En la puerta de acceso de la interfaz (features/identity/auth-gate.tsx), con la sesión abierta las direcciones /login y /register se reemplazan por el inicio (/). Además, /register sin sesión abre directamente el formulario «Crea tu cuenta». Los enlaces a una página concreta (por ejemplo, un proyecto) siguen llevando a esa página después de iniciar sesión. El cambio se integró en la rama develop con el PR #47, tras pasar la integración continua.")
label("Casos repetidos:")
table(
    ["N.º", "Entrada", "Resultado esperado", "Resultado obtenido", "Estado"],
    [
        ["E1.5", "Registro con datos válidos desde /register", "Crea la cuenta y muestra el inicio", "Cuenta creada; inicio «Hola, Lucía» en la dirección /", RE],
        ["E2.5", "Credenciales correctas desde /login", "Entra y muestra el inicio", "Inicio «Hola, Prueba» en la dirección /, sin «Página no encontrada»", RE],
        ["E2.7", "Abrir /login con la sesión ya iniciada", "Vuelve al inicio", "Redirige a / y muestra el inicio", RE],
    ],
    [1.3, 3.8, 3.4, 5.3, 2.4],
)
label("Método y herramientas:")
p("Se repitieron los casos con la misma partición de equivalencia de los escenarios 1 y 2. E1.5 y E2.7 se comprobaron con la prueba automática access.spec.ts (Playwright) sobre la versión compilada; E2.5 se repitió sobre la aplicación local reiniciada en Docker con la cuenta de prueba de este documento. También se repitió la prueba projects.spec.ts (registro y aislamiento entre cuentas) para descartar regresiones: ambas pasan.")
label("Estado final de las variables:")
figure("d01_corregido", "Inicio de sesión desde /login tras la corrección: se muestra el inicio")

doc.add_heading("Conclusiones", level=1)
bullets([
    "Las validaciones de entrada (cuenta, proyecto, archivos y conexión) responden con mensajes claros y específicos, y rechazan los valores fuera de los límites antes de enviar nada.",
    "El recorrido automático funciona de punta a punta: un CSV válido quedó analizado, con dashboard e informe publicados, en 91 segundos sin intervención; la lectura regional y la elección de la hoja de Excel se resolvieron solas.",
    "Las funciones de revisión (filtros, versión personalizada, objetivo, diccionario y revisión de hallazgos) guardan los cambios sin alterar el original ni la versión automática.",
    "La seguridad de acceso se comporta como se espera: los proyectos ajenos no se revelan (404) y el cierre de sesión revoca la sesión en el servidor.",
    "Se encontró un defecto menor de navegación (D-01); se corrigió el mismo día y la re-prueba confirma que registrarse o iniciar sesión desde /login lleva al inicio.",
])

doc.save(OUT)
print("OK", OUT, "figuras:", fig_no[0])
