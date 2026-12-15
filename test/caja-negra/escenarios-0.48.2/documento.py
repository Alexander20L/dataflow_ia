"""Anexo «Documento de Pruebas de Caja Negra» de DataFlow AI, con el formato del ejemplo del curso.

Lee los resultados de la ejecución (resultados-antes.json, resultados.json, integridad.json) y las
capturas de shots/, y escribe el .docx en Descargas.
"""

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).parent
SHOTS = HERE / "shots"
OUT = Path(r"C:\Users\alex_\Downloads\Anexo - Documento de Pruebas de Caja Negra - DataFlow AI.docx")
from condiciones_extra import PRE, FIN
FECHA = "10/12/2026"

runs = json.loads((HERE / "resultados-antes.json").read_text(encoding="utf-8"))
latest = json.loads((HERE / "resultados.json").read_text(encoding="utf-8"))
runs["E4"] = latest["E4"]  # capturas de E4 repetidas con el mensaje a la vista
integridad = json.loads((HERE / "integridad.json").read_text(encoding="utf-8"))

doc = Document()
base = doc.styles["Normal"]
base.font.name = "Arial"
base.font.size = Pt(11)
base.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
for section in doc.sections:
    section.left_margin = section.right_margin = Cm(2.5)
    section.top_margin = section.bottom_margin = Cm(2.5)

figure = 0


def para(text: str = "", bold: bool = False, size: int | None = None, align=None, italic=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold, run.italic = bold, italic
    if size:
        run.font.size = Pt(size)
    if align:
        p.alignment = align
    p.paragraph_format.space_after = Pt(6)
    return p


def label(name: str, text: str | None = None):
    p = doc.add_paragraph()
    p.add_run(name).bold = True
    p.paragraph_format.space_after = Pt(4)
    if text:
        body = doc.add_paragraph(text)
        body.paragraph_format.left_indent = Cm(0.6)
        body.paragraph_format.space_after = Pt(6)
        body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def bullets(items: list[str]):
    for item in items:
        p = doc.add_paragraph(item, style="List Bullet")
        p.paragraph_format.left_indent = Cm(1.2)


def numbered(items: list[str]):
    for i, item in enumerate(items, 1):
        p = doc.add_paragraph(f"{i}. {item}")
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.space_after = Pt(2)


def shade(cell, color: str):
    props = cell._tc.get_or_add_tcPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:color"), "auto")
    fill.set(qn("w:fill"), color)
    props.append(fill)


def table(headers: list[str], rows: list[list[str]], widths: list[float]):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(cell, "4338CA")
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(value)
            run.font.size = Pt(9)
            if i == len(row) - 1:
                run.bold = True
                shade(cells[i], "C6EFCE" if value.startswith("Conforme") else "FFEB9C")
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# Las pantallas de acceso se recortan al recuadro del formulario para que el mensaje se lea.
CROPS = {
    "form": (690, 90, 1200, 770),
    "verify": (190, 170, 660, 690),
}
CROP_OF = {
    **{n: "form" for n in ("e1-1-vacio.png", "e1-4-clave-11.png", "e2-11-incorrecta.png", "e3-1-neutro.png", "e3-3-codigo.png")},
    **{n: "verify" for n in ("e1-6-creada.png", "e2-0-login-sin-verificar-corregido.png", "e2-intento-1.png", "e2-intento-4.png")},
}


def image(name: str, caption: str):
    global figure
    figure += 1
    path = SHOTS / name
    if not path.exists():
        return
    width = Cm(15.5)
    if name in CROP_OF:
        from PIL import Image

        cropped = HERE / "recortes" / name
        cropped.parent.mkdir(exist_ok=True)
        Image.open(path).crop(CROPS[CROP_OF[name]]).save(cropped)
        path, width = cropped, Cm(8.5)
    doc.add_picture(str(path), width=width)
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = para(f"Ilustración {figure}: {caption}", italic=True, size=9, align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.space_after = Pt(0)
    para(f"Fuente: DataFlow AI (ejecución del {FECHA})", size=9, align=WD_ALIGN_PARAGRAPH.CENTER)


def observed(scenario: str, i: int) -> str:
    found = next((r for r in runs.get(scenario, []) if r["id"] == i), None)
    return (found["observed"] if found else "").strip()


HW = (
    "Equipo portátil con Windows 11 Home, procesador Intel Core i7-13650HX y 16 GB de memoria, "
    "con conexión a internet. La aplicación se ejecutó en local con Docker Desktop (Docker "
    "28.5.1, Docker Compose): API "
    "FastAPI y worker (Python 3.12), web Next.js 16 y PostgreSQL 17. Navegador Chromium "
    "(Playwright 1.64.1) con una ventana de 1366 × 860 píxeles. Versión de la aplicación: "
    "API 0.48.1 (rama develop, commit 12a622d); el defecto del escenario 2 se volvió a probar "
    "con la corrección (0.48.2). La IA de análisis (Claude, de Anthropic) estuvo activa."
)
TOOL = (
    "Las condiciones se ejecutaron con un script de Playwright (escenarios.cjs) que maneja la "
    "interfaz como lo haría una persona: escribe en los campos, elige archivos, pulsa botones, "
    "lee el mensaje que muestra la aplicación y guarda una captura. Las comprobaciones de "
    "integridad se hicieron contra la API pública con un cliente HTTP y huellas SHA-256. Se "
    "usaron cuentas de prueba con correos @example.com."
)

# --- Portada del anexo ---------------------------------------------------------------------------

para("Anexo: Documento de Pruebas de Caja Negra", bold=True, size=14)
label("Descripción del Caso de Prueba:")
label("Tipo de prueba a realizar:", "Pruebas de Caja Negra")
label(
    "Descripción:",
    "Se prueba DataFlow AI desde fuera, sólo por su interfaz web y su API pública, sin mirar el "
    "código: qué responde la aplicación a cada entrada válida e inválida y si los archivos que "
    "entran y salen se conservan íntegros. Para cada escenario se describe lo siguiente:",
)
bullets(
    [
        "Todo lo que está fuera de los módulos: formularios, pantallas, descargas y respuestas de la API.",
        "Interfaces: registro, inicio de sesión, verificación del correo, recuperación de la contraseña, carga de fuentes, Dataset, Dashboard, Informe y Proyectos.",
        "Respuesta a las entradas: valores válidos, inválidos y en los límites de cada campo o archivo.",
        "Integridad de archivos: el original descargado es idéntico al subido y las exportaciones se vuelven a leer sin cambios.",
        "Evaluar diferentes escenarios: diez escenarios con sus condiciones iniciales.",
        "Respuestas de la aplicación: mensajes, estados y pantallas que se muestran.",
        "Secuencia de mensajes: el orden de los avisos (por ejemplo, los intentos restantes del código de verificación).",
    ]
)

# --- Escenarios ------------------------------------------------------------------------------------

SCENARIOS = [
    {
        "key": "E1",
        "title": "Registro de una cuenta nueva en DataFlow AI",
        "entorno": "Para crear una cuenta se usa la pantalla «Crea tu cuenta» (/register), con los campos que guardan el nombre, el correo electrónico y la contraseña de la persona. La web valida los datos antes de enviarlos y la API los vuelve a validar al crear la cuenta.",
        "parametros": ["Campo Nombre (de 2 a 80 caracteres)", "Campo Correo electrónico (formato válido, único)", "Campo Contraseña (de 12 a 128 caracteres)", "Botón «Crear cuenta»"],
        "otros": "Se llama al módulo de identidad (identity), que crea la cuenta y la sesión, genera el código de verificación de 6 dígitos y lo envía por correo.",
        "conds": [
            ("Se dejaron vacíos el nombre, el correo y la contraseña.", "No deja enviar y muestra un mensaje en cada campo.", "Conforme"),
            ("Se puso un nombre de 1 carácter (límite inferior: 2).", "Pide al menos 2 caracteres.", "Conforme"),
            ("Se puso un correo sin «@».", "El navegador detiene el envío y pide el «@».", "Conforme"),
            ("Se puso una contraseña de 11 caracteres (límite inferior: 12).", "Pide al menos 12 caracteres.", "Conforme"),
            ("Se usó un correo que ya tiene una cuenta.", "No crea la cuenta y no revela que el correo existe.", "Conforme"),
            ("Se puso un nombre de 2 caracteres y una contraseña de 12 (límites exactos).", "Crea la cuenta y pide el código enviado al correo.", "Conforme"),
        ],
        "obs": {
            1: "«Escribe al menos 2 caracteres.», «Escribe un correo válido.» y «Utiliza al menos 12 caracteres.»",
            2: "«Escribe al menos 2 caracteres.»",
            3: "Aviso del navegador: incluir un signo «@» en la dirección de correo.",
            4: "«Utiliza al menos 12 caracteres.»",
            5: "«No se puede crear esta cuenta.»",
            6: "«Verifica tu correo. Enviamos un código de 6 dígitos a …@example.com. Caduca en 15 minutos.»",
        },
        "resumen": "Las entradas 1 a 4 no se envían y la aplicación muestra el mensaje de cada campo. La entrada 5 llega a la API, que rechaza la cuenta con un mensaje que no confirma si el correo existe. La entrada 6, en los límites exactos, crea la cuenta y lleva a la verificación del correo.",
        "imagenes": [("e1-1-vacio.png", "Registro con los campos vacíos"), ("e1-4-clave-11.png", "Contraseña de 11 caracteres"), ("e1-6-creada.png", "Cuenta creada: se pide el código de verificación")],
        "metodo": "Se usó la partición de equivalencia (valores vacíos, inválidos y válidos de cada campo) y el análisis de valores límite: 1 y 2 caracteres en el nombre, 11 y 12 en la contraseña.",
        "modulos": "Pantalla de acceso de la web (features/identity/auth-gate.tsx, validación con React Hook Form y Zod) y módulo de identidad de la API (presentation.py y application.py), con el envío de correos de integrations/email.",
        "dependencias": "No depende de otros casos. La cuenta creada en la condición 6 se usa en el escenario 2. Se debe estar sin sesión y en la pantalla de registro; se pulsa «Crear cuenta» tras llenar los campos.",
    },
    {
        "key": "E2",
        "title": "Inicio de sesión y verificación del correo",
        "entorno": "Para entrar se usa la pantalla «Bienvenido de nuevo» (/login) con el correo y la contraseña. Una cuenta que no verificó su correo sólo puede ver la pantalla «Verifica tu correo», donde se escribe el código de 6 dígitos; tiene 5 intentos por código.",
        "parametros": ["Campo Correo electrónico", "Campo Contraseña", "Campo Código de verificación (6 dígitos)", "Botones «Iniciar sesión», «Verificar correo», «Usar otra cuenta» y «Cerrar sesión»"],
        "otros": "Se llama al módulo de identidad (inicio de sesión, sesiones y verificación del correo). Todas las rutas de datos responden 403 EMAIL_NOT_VERIFIED mientras el correo no está verificado.",
        "conds": [
            ("Se inició sesión con la cuenta del escenario 1, que no verificó su correo.", "Pide el código de verificación.", "Defecto (corregido en 0.48.2)"),
            ("Se escribió un código de 5 dígitos.", "Pide los 6 dígitos.", "Conforme"),
            ("Se escribió un código incorrecto (intento 1 de 5).", "Rechaza el código e indica los intentos restantes.", "Conforme"),
            ("Se escribió un código incorrecto en los intentos 2, 3 y 4.", "Indica 3, 2 y 1 intentos restantes.", "Conforme"),
            ("Se escribió un código incorrecto en el intento 5.", "El código queda agotado y pide uno nuevo.", "Conforme"),
            ("Se abrió /projects sin verificar el correo.", "Sigue mostrando la verificación del correo.", "Conforme"),
            ("Se pulsó «Usar otra cuenta».", "Cierra la sesión y vuelve a /login.", "Conforme"),
            ("Se dejaron vacíos el correo y la contraseña.", "No deja enviar y muestra un mensaje en cada campo.", "Conforme"),
            ("Se usó un correo sin cuenta.", "Mensaje genérico, sin decir qué dato falla.", "Conforme"),
            ("Se usó una contraseña incorrecta.", "El mismo mensaje genérico.", "Conforme"),
            ("Se usaron el correo y la contraseña correctos de una cuenta verificada.", "Entra al inicio con la sesión abierta.", "Conforme"),
            ("Se pulsó «Cerrar sesión» en Configuración.", "Cierra la sesión y la dirección pasa a /login.", "Conforme"),
        ],
        "obs": {
            0: "Antes de la corrección: no pedía el código; mostraba «Hola, Ab» y el aviso «No se pudo cargar el resumen de datasets» (la API devolvía email_verified: true al iniciar sesión, mientras /auth/me devolvía false). Con la corrección (0.48.2): pide el código.",
            1: "«Escribe los 6 dígitos del código.»",
            2: "«El código no es correcto. Te quedan 4 intentos.»",
            3: "«Te quedan 3 intentos.», «Te quedan 2 intentos.» y «Te queda 1 intento.» (antes de 0.48.2 decía «Te quedan 1 intentos.»)",
            4: "«El código no es correcto. Pide uno nuevo.»",
            5: "«Verifica tu correo. Enviamos un código de 6 dígitos a …»",
            6: "URL /login, pantalla «Bienvenido de nuevo».",
            7: "«Escribe un correo válido.» y «Escribe tu contraseña.»",
            8: "«Correo o contraseña incorrectos.»",
            9: "«Correo o contraseña incorrectos.»",
            10: "URL /, sesión abierta.",
            11: "URL /login.",
        },
        "resumen": "La secuencia de mensajes del código es la esperada (4, 3, 2, 1 intentos y, al quinto, código agotado) y las rutas de datos quedan bloqueadas sin verificar. Se encontró un defecto: al volver a iniciar sesión con una cuenta sin verificar, la web mostraba la aplicación (con errores de carga) en lugar de pedir el código, porque la API respondía email_verified: true. Los datos nunca quedaron expuestos (la API devolvía 403). Se corrigió en la versión 0.48.2 y se volvió a probar: ahora pide el código.",
        "imagenes": [("e2-0-login-sin-verificar.png", "Defecto: cuenta sin verificar que entra al inicio (antes de la corrección)"), ("e2-0-login-sin-verificar-corregido.png", "Con la corrección (0.48.2): se pide el código"), ("e2-intento-1.png", "Código incorrecto: quedan 4 intentos"), ("e2-intento-4.png", "Último intento, en singular (0.48.2)"), ("e2-11-incorrecta.png", "Contraseña incorrecta")],
        "metodo": "Se usó la partición de equivalencia en el inicio de sesión (vacío, cuenta inexistente, contraseña incorrecta, correcta) y la transición de estados en la verificación: sin verificar → código incorrecto (5 intentos) → código agotado; sesión abierta → cerrada.",
        "modulos": "Pantallas de acceso y de verificación de la web (auth-gate.tsx, verify-email.tsx, auth-provider.tsx) y módulo de identidad de la API (inicio de sesión, sesiones y verificación del correo).",
        "dependencias": "Se necesita la cuenta sin verificar creada en el escenario 1 y una cuenta verificada para las condiciones 9 a 12.",
    },
    {
        "key": "E3",
        "title": "Recuperación de la contraseña con un código",
        "entorno": "Desde «¿Olvidaste tu contraseña?» se pide un código al correo y, con él, se elige una contraseña nueva. La aplicación responde igual exista o no la cuenta, para no revelar qué correos están registrados.",
        "parametros": ["Campo Correo electrónico", "Campo Código de 6 dígitos", "Campo Contraseña nueva (de 12 a 128 caracteres)", "Botones «Enviar código» y «Cambiar contraseña»"],
        "otros": "Se llama al módulo de identidad (password-reset y password-reset/confirm), que al cambiar la contraseña cierra todas las sesiones de la cuenta.",
        "conds": [
            ("Se pidió el código para un correo sin cuenta.", "Mensaje neutro, igual que con una cuenta existente.", "Conforme"),
            ("Se escribió una contraseña nueva de 10 caracteres.", "Pide al menos 12 caracteres.", "Conforme"),
            ("Se escribió un código incorrecto con una contraseña válida.", "Rechaza el código.", "Conforme"),
        ],
        "obs": {
            1: "«Si el correo tiene una cuenta, te enviamos un código. Revisa también la carpeta de spam.»",
            2: "«La contraseña nueva debe tener al menos 12 caracteres.»",
            3: "«El código no es correcto o ya caducó. Pide uno nuevo si hace falta.»",
        },
        "resumen": "La aplicación no revela si el correo existe, valida la longitud de la contraseña nueva y rechaza un código incorrecto sin cambiar nada.",
        "imagenes": [("e3-1-neutro.png", "Respuesta neutra al pedir el código"), ("e3-3-codigo.png", "Código incorrecto")],
        "metodo": "Se usó la partición de equivalencia (correo con y sin cuenta, contraseña corta y válida, código correcto e incorrecto) y el valor límite de la contraseña (10 frente a 12 caracteres).",
        "modulos": "Pantalla de recuperación de la web (features/identity) y módulo de identidad de la API (identity_password_resets).",
        "dependencias": "Se debe estar sin sesión, en la pantalla de inicio de sesión, y pulsar «¿Olvidaste tu contraseña?».",
    },
    {
        "key": "E4",
        "title": "Carga de un archivo (CSV, Excel o PDF)",
        "entorno": "En «Nuevo análisis» (/new), la opción «Cargar archivo» admite un CSV, un libro de Excel (.xlsx) o un PDF con tablas de hasta 50 MB. Al elegir el archivo, el nombre del proyecto se completa solo.",
        "parametros": ["Selector de archivo", "Campo Nombre del proyecto (de 3 a 80 caracteres)", "Botón «Continuar al análisis»"],
        "otros": "Se llama al módulo de ingesta (ingestion), que guarda el original sin cambios y encola el análisis automático (inspección, comprensión, investigación, dashboard e informe).",
        "conds": [
            ("Se eligió un archivo de texto (.txt).", "Lo rechaza indicando los formatos admitidos.", "Conforme"),
            ("Se eligió un Excel antiguo (.xls).", "Lo rechaza y pide guardarlo como .xlsx.", "Conforme"),
            ("Se eligió un CSV vacío (0 bytes).", "Avisa que el archivo está vacío.", "Conforme"),
            ("Se eligió un CSV de 50 MB + 1 byte (límite: 50 MB).", "Avisa del tamaño máximo.", "Conforme"),
            ("Se eligió un CSV válido (ventas_tiendas_2025.csv).", "Lo acepta y sugiere el nombre del proyecto.", "Conforme"),
            ("Se eligió un Excel .xlsx válido (personal_rotacion.xlsx).", "Lo acepta sin pedir la hoja.", "Conforme"),
            ("Se eligió un PDF con tablas (inventario_almacenes.pdf).", "Lo acepta.", "Conforme"),
            ("Se cambió el nombre del proyecto a 2 caracteres (límite: 3).", "Pide al menos 3 caracteres.", "Conforme"),
        ],
        "obs": {
            1: "«Selecciona un archivo CSV, un libro de Excel (.xlsx) o un PDF con tablas.»",
            2: "«Sólo se admiten libros .xlsx: guarda el archivo como «Libro de Excel (.xlsx)».»",
            3: "«El archivo está vacío.»",
            4: "«El archivo debe tener como máximo 50 MB.»",
            5: "«ventas_tiendas_2025.csv · 293.0 KB · seleccionado, sin subir»; nombre sugerido «ventas_tiendas_2025».",
            6: "«personal_rotacion.xlsx · 87.6 KB · seleccionado»; nombre sugerido «personal_rotacion».",
            7: "«inventario_almacenes.pdf · 33.0 KB · seleccionado»; nombre sugerido «inventario_almacenes».",
            8: "«Escribe al menos 3 caracteres.»",
        },
        "resumen": "Los archivos de formato no admitido, vacíos o por encima de 50 MB se rechazan antes de subirlos, con un mensaje que dice por qué. Los tres formatos admitidos se aceptan. En el plan de pruebas funcional, los tres se procesaron completos: el CSV, de 4.000 × 11, en unos 2 minutos; el Excel, de 1.500 × 12, sin elegir la hoja; y el PDF, de 400 × 8, igual que el archivo de referencia.",
        "imagenes": [("e4-1-txt.png", "Archivo de texto rechazado"), ("e4-4-grande.png", "Archivo de más de 50 MB rechazado"), ("e4-5-csv.png", "CSV aceptado con el nombre sugerido")],
        "metodo": "Se usó la partición de equivalencia por tipo de archivo (admitido, no admitido, vacío) y el análisis de valores límite en el tamaño (50 MB + 1 byte) y en el nombre del proyecto (2 frente a 3 caracteres).",
        "modulos": "Pantalla «Nuevo análisis» de la web (features/ingestion/import-project.tsx y csv-workspace.tsx) y módulo de ingesta de la API, con los límites de lib/limits.ts y DATAFLOW_MAX_UPLOAD_BYTES.",
        "dependencias": "Se debe iniciar sesión con una cuenta verificada e ir a «Nuevo análisis». Los archivos válidos son los de la carpeta «CSV de prueba - DataFlow AI».",
    },
    {
        "key": "E5",
        "title": "Carga de varios archivos relacionados y «Ver esquema»",
        "entorno": "La opción «Cargar varios archivos relacionados» admite de 2 a 5 CSV o Excel que comparten claves. «Ver esquema» muestra, sin guardar nada, las tablas, sus claves, las relaciones encontradas y las vistas que se analizarán.",
        "parametros": ["Selector de varios archivos", "Botón «Ver esquema»", "Botón «Continuar al análisis»"],
        "otros": "Se llama a la regla relations-v1 del módulo de ingesta: detecta claves, relaciones N:1 por nombre y valores, el papel de cada tabla (hechos, entidad, describe a otra) y las vistas unidas.",
        "conds": [
            ("Se eligió un solo archivo (mínimo: 2).", "Pide al menos 2 archivos.", "Conforme"),
            ("Se eligieron seis archivos (máximo: 5).", "Avisa del máximo de 5.", "Conforme"),
            ("Se eligieron un CSV y un PDF.", "Rechaza el PDF en esta opción.", "Conforme"),
            ("Se eligieron dos CSV sin una clave común.", "Indica que no hay claves comunes y que se analizan por separado.", "Conforme"),
            ("Se eligieron los cuatro CSV de la tienda online.", "Esquema con 4 tablas, sus relaciones y 2 vistas.", "Conforme"),
        ],
        "obs": {
            1: "«Elige al menos 2 archivos relacionados.»",
            2: "«Como mucho 5 archivos.»",
            3: "««inventario_almacenes.pdf»: en esta opción sólo se admiten CSV o Excel (.xlsx).»",
            4: "«No se encontraron claves comunes: cada tabla se analiza por separado.»",
            5: "«Se analizan 4 tablas y 2 vistas; se abre primero «detalle_pedidos (tablas unidas)».» Relaciones N:1 detalle_pedidos → pedidos, productos; pedidos → clientes.",
        },
        "resumen": "Los límites de número y tipo de archivos se validan antes de enviar. Con archivos sin clave común, la aplicación lo dice y no inventa relaciones; con la tienda online, encuentra las tres relaciones N:1, el papel de cada tabla y las dos vistas.",
        "imagenes": [("e5-2-seis.png", "Seis archivos: máximo de 5"), ("e5-4-sin-clave.png", "Dos archivos sin clave común"), ("e5-5-esquema.png", "Esquema de la tienda online")],
        "metodo": "Se usó la tabla de decisión (¿hay clave común?, ¿todos los valores existen en la otra tabla?, ¿qué tabla apunta a cuál?) y los valores límite en el número de archivos (1, 2 a 5 y 6).",
        "modulos": "Pantalla «Nuevo análisis» de la web (opción de archivos relacionados y diagrama del esquema, schema-diagram.tsx) y regla relations-v1 de la API (ingestion/relations.py), ruta POST /imports/related/inspect.",
        "dependencias": "Se debe iniciar sesión, ir a «Nuevo análisis» y elegir «Cargar varios archivos relacionados».",
    },
    {
        "key": "E6",
        "title": "Dataset: búsqueda de registros y diccionario",
        "entorno": "La pestaña Dataset muestra el resumen, los registros, las columnas, el diccionario y la calidad de la versión. En Registros se busca un texto literal en todas las columnas; en Diccionario se corrige la clasificación de una columna sin cambiar el archivo.",
        "parametros": ["Campo de búsqueda en los registros", "Botón «Editar la clasificación de <columna>»", "Diálogo con rol, naturaleza, datos personales, formato de fecha y observación"],
        "otros": "Se llama a la lectura de registros (/versions/{id}/preview) y a las correcciones del diccionario (column_annotations), que vuelven a calcular la comprensión, la investigación y el dashboard.",
        "conds": [
            ("Se buscó un identificador que aparece una vez («P0450»).", "Una fila, con el texto en singular.", "Conforme"),
            ("Se buscó un valor frecuente («Zapatillas»).", "Todas las filas que lo contienen.", "Conforme"),
            ("Se buscó un valor inexistente.", "Cero filas, con un mensaje claro.", "Conforme"),
            ("Se abrió la edición de la columna «region».", "Diálogo de corrección con sus campos.", "Conforme"),
        ],
        "obs": {
            1: "«1 registro contiene «P0450».»",
            2: "«193 registros contienen «Zapatillas».»",
            3: "«0 registros contienen «XYZ-no-existe».»",
            4: "Diálogo con rol, naturaleza, datos personales, formato de fecha y observación; «Guardar corrección» y «Confirmar la automática».",
        },
        "resumen": "La búsqueda es literal y cuenta bien las filas en los tres casos. El diccionario ofrece la corrección sin modificar el archivo original. En el plan de pruebas funcional, guardar una corrección volvió a calcular la comprensión.",
        "imagenes": [("e6-2-varios.png", "Búsqueda con varios resultados"), ("e6-4-diccionario.png", "Edición de una columna en el Diccionario")],
        "metodo": "Se usó la partición de equivalencia en la búsqueda (una coincidencia, varias, ninguna).",
        "modulos": "Pestaña Dataset de la web (features/dataset: records.tsx y dictionary.tsx), ruta de registros del módulo de ingesta e inspección (column_annotations).",
        "dependencias": "Se necesita un proyecto procesado (se usó «Banco de aciertos - Confusión», de 800 registros).",
    },
    {
        "key": "E7",
        "title": "Dashboard: filtros y origen de una cifra",
        "entorno": "La pestaña Dashboard muestra indicadores y gráficos diseñados automáticamente. Los filtros de periodo y de dimensiones recalculan, sobre todas las filas que los cumplen, las cifras que dependen de ellos; «Ver los registros» muestra los registros que forman una cifra.",
        "parametros": ["Selectores «Desde» y «Hasta» del periodo", "Casillas de la dimensión tienda", "Botón «Aplicar filtros»", "Botón «Ver los registros»"],
        "otros": "Se llama a /versions/{id}/dashboard/filter (recálculo exacto, no se guarda) y a /versions/{id}/dashboard/records (registros filtrados, paginados).",
        "conds": [
            ("Sin filtros.", "Dataset completo.", "Conforme"),
            ("Periodo con «Desde» (2025-06) posterior a «Hasta» (2025-01).", "No aplica el filtro y explica el error.", "Conforme"),
            ("Periodo desde 2025-01 y tienda Surco.", "Subconjunto filtrado con su número de registros.", "Conforme"),
            ("«Ver los registros» con esos filtros.", "Los registros del subconjunto, con su número de fila original.", "Conforme"),
        ],
        "obs": {
            1: "«Dataset completo: 1.462 registros»",
            2: "«El inicio del periodo es posterior a su final.»; el dashboard sigue mostrando el dataset completo.",
            3: "«Subconjunto filtrado: 365 de 1.462 registros · Periodo: 2025-01 a último mes · tienda: Surco»",
            4: "«365 registros cumplen los filtros: Periodo: 2025-01 a último mes · tienda: Surco.»; la primera fila es la 734 del archivo.",
        },
        "resumen": "El rango invertido se rechaza con un mensaje y sin recalcular. Con un filtro válido, las cifras se recalculan sobre 365 de 1.462 registros y su origen lleva exactamente a esos registros.",
        "imagenes": [("e7-2-invertido.png", "Periodo invertido"), ("e7-3-filtrado.png", "Subconjunto filtrado"), ("e7-4-registros.png", "Registros de la cifra filtrada")],
        "metodo": "Se usó la tabla de decisión (¿hay filtro de periodo?, ¿es válido?, ¿hay filtro de dimensión?) y la partición de equivalencia en el periodo (válido e invertido).",
        "modulos": "Pestaña Dashboard de la web (features/dashboard: dashboard-tab.tsx y filtered-records.tsx), módulo de entrega (delivery) y motor de la exploración (subset y numbered).",
        "dependencias": "Se necesita un proyecto con dashboard (se usó «Banco de aciertos - Serie con un cambio brusco», de 1.462 registros y 24 meses).",
    },
    {
        "key": "E8",
        "title": "Informe: documento, revisión de hallazgos e historial",
        "entorno": "La pestaña Informe muestra el informe automático de la versión, la revisión de hallazgos (aprobar o rechazar) y el historial de versiones del informe, cada una con su PDF.",
        "parametros": ["Pestañas «Informe», «Revisión de hallazgos» e «Historial»", "Botones «Aprobar», «Rechazar», «Generar versión con mi selección» y «Descargar PDF»"],
        "otros": "Se llama al módulo de entrega (delivery.report@2, reglas automatic-report-v3) y a las marcas de revisión (finding_feedback).",
        "conds": [
            ("Se abrió la pestaña Informe.", "Informe de la versión con sus secciones y «Descargar PDF».", "Conforme"),
            ("Se abrió la revisión de hallazgos.", "Lista de hallazgos con su clase, estado y botones con nombre.", "Conforme"),
            ("Se abrió el historial.", "Versiones con su motivo, aprobados, principales y PDF.", "Conforme"),
        ],
        "obs": {
            1: "«Versión 4 del informe … Descargar PDF», con resumen ejecutivo, dataset, calidad, hallazgos, investigaciones y conclusiones.",
            2: "Hallazgos con «Aprobado · Principal», «Pendiente de revisión» o «Rechazado»; botones «Aprobar <hallazgo>» y «Rechazar <hallazgo>».",
            3: "v4 «Dashboard actualizado», v3, v2 «Con tu selección» y v1 «Al cargar el archivo», cada una con «Ver» y «PDF».",
        },
        "resumen": "El informe, la revisión y el historial responden como se espera. En el plan de pruebas funcional, aprobar un hallazgo y generar una versión nueva dio «v2 · Con tu selección» con 1 aprobado y 1 principal, y conservó la versión anterior.",
        "imagenes": [("e8-2-revision.png", "Revisión de hallazgos"), ("e8-3-historial.png", "Historial de versiones del informe")],
        "metodo": "Se usó la partición de equivalencia en la revisión (aprobado, rechazado, pendiente) y la comprobación de la secuencia de versiones del historial.",
        "modulos": "Pestaña Informe de la web (features/report/report-tab.tsx), módulo de entrega (delivery/report.py) y el PDF del informe (delivery/pdf.py, ReportLab).",
        "dependencias": "Se necesita un proyecto con el informe generado y, para la revisión, hallazgos de la investigación.",
    },
    {
        "key": "E9",
        "title": "Proyectos: búsqueda, filtro, edición y archivo",
        "entorno": "La lista de proyectos se puede buscar por nombre y filtrar por estado. Cada proyecto se puede editar (nombre y descripción) y archivar; un proyecto archivado ya no se puede editar.",
        "parametros": ["Campo «Buscar un proyecto…»", "Selector de estado", "Diálogo «Editar proyecto» (nombre de 3 a 80 caracteres)", "Botón «Archivar»"],
        "otros": "Se llama al módulo de proyectos (projects), con revisiones inmutables y control de la revisión esperada.",
        "conds": [
            ("Se buscó «Confusión».", "Sólo ese proyecto.", "Conforme"),
            ("Se buscó un nombre inexistente.", "Mensaje de que no hay proyectos.", "Conforme"),
            ("Se filtró por «Archivado».", "Sólo los archivados.", "Conforme"),
            ("Se editó el nombre con 2 caracteres (límite: 3).", "No guarda y pide al menos 3 caracteres.", "Conforme"),
            ("Se abrió un proyecto archivado.", "«Editar proyecto» desactivado.", "Conforme"),
        ],
        "obs": {
            1: "«1 de 1 proyectos»",
            2: "«No encontramos proyectos. Prueba con otro nombre o estado.»",
            3: "«1 de 1 proyectos» (el archivado en el plan de pruebas funcional)",
            4: "El navegador detiene el envío y pide alargar el texto a 3 caracteres o más.",
            5: "Botón «Editar proyecto» desactivado.",
        },
        "resumen": "La búsqueda y el filtro responden bien, el nombre corto no se guarda y un proyecto archivado no se puede editar.",
        "imagenes": [("e9-2-sin-resultados.png", "Búsqueda sin resultados"), ("e9-5-archivado.png", "Proyecto archivado: edición desactivada")],
        "metodo": "Se usó la partición de equivalencia (búsqueda con y sin resultados, proyecto en borrador y archivado) y el valor límite del nombre (2 frente a 3 caracteres).",
        "modulos": "Pantalla de proyectos y espacio de trabajo de la web (features/projects) y módulo de proyectos de la API, con la última versión de cada proyecto (bootstrap/project_data.py).",
        "dependencias": "Se debe iniciar sesión; se necesita al menos un proyecto archivado.",
    },
]


def scenario(n: int, s: dict) -> None:
    para(f"Escenario {n}:", bold=True, size=12)
    label("Datos de Entrada:", s["title"])
    label("Entorno:", s["entorno"])
    label("Parámetros:")
    bullets(s["parametros"])
    label("Respuesta de otros módulos:", s["otros"])
    label("Precondiciones:")
    bullets(PRE[s["key"]])
    label("Condiciones iniciales:")
    numbered([c[0] for c in s["conds"]])
    label("Datos de Salida:")
    label("Resultados entregados:", s["resumen"])
    offset = 0 if s["key"] == "E2" else 1
    rows = []
    for i, (cond, expected, state) in enumerate(s["conds"]):
        rows.append([str(i + 1), cond, expected, s["obs"].get(i + offset, observed(s["key"], i + offset)), state])
    table(["N.º", "Condición", "Resultado esperado", "Resultado obtenido", "Estado"], rows, [1.0, 4.2, 3.6, 5.0, 2.2])
    label("Estado final de las variables:", FIN[s["key"]])
    para("Se adjuntan capturas de las pruebas:")
    for name, caption in s["imagenes"]:
        image(name, caption)
    label("Requisitos de configuración para hacer la prueba:")
    label("Método de Prueba:", s["metodo"])
    label("Módulos:", s["modulos"])
    label("Hardware y Software:", HW)
    label("Procedimientos o herramientas necesarios:", TOOL)
    label("Dependencias o relación con otros casos de prueba:", s["dependencias"])


for n, s in enumerate(SCENARIOS, 1):
    scenario(n, s)

# Escenario 10: integridad de archivos (por la API)
para("Escenario 10:", bold=True, size=12)
label("Datos de Entrada:", "Integridad de los archivos subidos, descargados y exportados")
label("Entorno:", "DataFlow AI conserva el original de cada versión sin cambios y permite descargarlo, exportar la tabla leída como «CSV estándar» (UTF-8, coma, punto decimal: se vuelve a importar sin cambios) o «Excel regional» (UTF-8 con BOM, punto y coma) y descargar el informe en PDF.")
label("Parámetros:")
bullets(["Archivo subido (CSV, Excel o PDF)", "Botón «Descargar original»", "Selector «CSV estándar / Excel regional» y botón «Exportar»", "Botón «Descargar PDF» del informe"])
label("Respuesta de otros módulos:", "Se llama al almacenamiento de objetos del módulo de datasets (original inmutable), a la exportación CSV (platform/csv_export.py) y al PDF del informe (delivery/pdf.py).")
label("Precondiciones:")
bullets(PRE["E10"])
label("Condiciones iniciales:")
numbered([r["condicion"] for r in integridad])
label("Datos de Salida:")
label("Resultados entregados:", "Los tres originales descargados tienen la misma huella SHA-256 que los subidos. El CSV estándar se vuelve a importar con las mismas filas, columnas y valores. El Excel regional usa BOM, «;» y saltos CRLF. El PDF del informe es válido. Una versión que no existe responde 404 sin datos.")
table(
    ["N.º", "Condición", "Resultado esperado", "Resultado obtenido", "Estado"],
    [[str(i + 1), r["condicion"], r["esperado"], r["obtenido"], "Conforme" if r["estado"] == "PASA" else "Defecto"] for i, r in enumerate(integridad)],
    [1.0, 4.2, 3.6, 5.0, 2.2],
)
label("Estado final de las variables:", "Se crean un proyecto, sus versiones y ejecuciones de prueba; los originales guardados no cambian (misma huella SHA-256) y las descargas no modifican la base de datos. Las huellas y las respuestas de la API se guardaron en integridad.json; no hay capturas porque las descargas no tienen pantalla propia.")
label("Requisitos de configuración para hacer la prueba:")
label("Método de Prueba:", "Se usó la comparación con un oráculo: la huella SHA-256 del archivo subido frente a la del descargado, y la ida y vuelta de la exportación (exportar e importar debe dar la misma tabla).")
label("Módulos:", "Módulo de datasets (originales inmutables), ingesta (lectura y registros) y entrega (PDF del informe).")
label("Hardware y Software:", HW)
label("Procedimientos o herramientas necesarios:", "Cliente HTTP (httpx, Python 3.12) contra la API pública con una cuenta de prueba: crear un proyecto, subir los archivos, esperar a que se procesen, descargar y comparar.")
label("Dependencias o relación con otros casos de prueba:", "Usa los mismos archivos del escenario 4. Complementa la prueba CN-11 del conjunto de pruebas de calidad del repositorio (test/caja-negra), hecha sobre la versión 0.47.0.")

# --- Listado técnico -----------------------------------------------------------------------------

para("Listado técnico:", bold=True, size=12)
label("Archivos Involucrados:", "Web (apps/web): pantallas de acceso y verificación (features/identity), carga de fuentes (features/ingestion), Dataset (features/dataset), Dashboard (features/dashboard), Informe (features/report) y Proyectos (features/projects), con el cliente HTTP generado desde el contrato OpenAPI (packages/api-client). API (apps/api): módulos identity, projects, ingestion, datasets, inspection, comprehension, exploration, delivery y curation, y su composición en bootstrap. Contrato OpenAPI (contracts/openapi/dataflow.json) y los scripts de esta prueba (escenarios.cjs e integridad).")
label("Sistemas y Bibliotecas:", "Entre las bibliotecas y sistemas utilizados se pueden listar los siguientes:")
bullets([
    "Next.js 16 y React 19 (interfaz web)",
    "TanStack Query, React Hook Form y Zod (datos y validación de formularios)",
    "ECharts (gráficos del dashboard)",
    "FastAPI, Pydantic y Uvicorn (API)",
    "SQLAlchemy, Alembic y PostgreSQL 17 (persistencia)",
    "Polars (cálculo sobre todas las filas)",
    "pdfplumber (lectura de PDF) y ReportLab (PDF del informe)",
    "Argon2 (contraseñas) y SMTP (códigos por correo)",
    "Anthropic (IA que explica y propone; no calcula)",
    "Docker Compose y Playwright (ejecución y automatización de las pruebas)",
])
label("Errores:")
bullets([
    "Al iniciar sesión con una cuenta que no verificó su correo, la aplicación mostraba el inicio con errores de carga («No se pudo cargar el resumen de datasets») en lugar de pedir el código. La API respondía email_verified: true al iniciar sesión, aunque bloqueaba los datos (403). Corregido en la versión 0.48.2 y vuelto a probar.",
    "El último intento del código de verificación decía «Te quedan 1 intentos.». Corregido en 0.48.2: «Te queda 1 intento.».",
    "Los avisos nativos del navegador (correo sin «@», texto demasiado corto) salen en el idioma del navegador y no en el de la aplicación; con un navegador en español se ven en español.",
])
label("Notas:")
bullets([
    "En la verificación del correo se podría mostrar cuánto falta para poder pedir otro código, en lugar de sólo avisar al pulsar «Enviar otro código».",
    "Las validaciones propias de la aplicación (en español) podrían sustituir a los avisos nativos del navegador en el correo y en el nombre del proyecto, para que todos los mensajes tengan el mismo estilo.",
    "Estas pruebas complementan el conjunto automatizado del repositorio (test/caja-negra, CN-01 a CN-12), que añade límites de carga, contrato OpenAPI, rendimiento, seguridad, CSV regionales, Excel, métricas frente a un oráculo y estadística frente a SciPy.",
])

doc.save(OUT)
print("guardado", OUT, "ilustraciones:", figure)
