"""Documento de pruebas de integración de DataFlow AI."""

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
OUT = r"C:\Users\alex_\Downloads\Anexo - Documento de Pruebas de Integración - DataFlow AI.docx"
FECHA = "11/12/2026"
exec(open(os.path.join(HERE, "ayudas.py"), encoding="utf-8").read())

IDS = [x.strip().replace("apps/api/", "") for x in open(os.path.join(HERE, "integracion.txt"), encoding="utf-8") if x.strip()]
CLAS = {c["id"]: c for c in json.load(open(os.path.join(HERE, "..", "unitarias", "clasificacion.json"), encoding="utf-8"))}
COV = json.load(open(os.path.join(HERE, "cobertura.json"), encoding="utf-8"))
COV_U = json.load(open(os.path.join(HERE, "..", "unitarias", "cobertura.json"), encoding="utf-8"))
COV_T = json.load(open(os.path.join(HERE, "..", "unitarias", "cobertura_total.json"), encoding="utf-8"))
SEL = json.load(open(os.path.join(HERE, "elegidas_lineas.json"), encoding="utf-8"))
LOG = open(os.path.join(HERE, "integracion.log"), encoding="utf-8").read().splitlines()
root = ET.parse(os.path.join(HERE, "integracion.xml")).getroot()
SUITE = root if root.tag == "testsuite" else root.find("testsuite")
CASES_X = SUITE.findall("testcase")
TOTAL = int(SUITE.get("tests"))
FAIL = int(SUITE.get("failures")) + int(SUITE.get("errors"))
SKIP = int(SUITE.get("skipped"))
TIME = float(SUITE.get("time"))
OK = TOTAL - FAIL - SKIP
ALL = len(CLAS)
MIGR = sum("test_migration_" in i for i in IDS)
CONC = sum("committed_engine" in CLAS[i]["fixtures"] for i in IDS)
NET = sum(not set(CLAS[i]["fixtures"]) & {"db", "client", "objects", "committed_engine", "test_engine"} and "test_migration_" not in i for i in IDS)
API_DB = TOTAL - MIGR - CONC - NET

AREA = [
    (r"test_migration_", "Migraciones de la base de datos"),
    (r"test_identity|test_phase3[569]|test_phase39_2", "Identidad, correo y seguridad"),
    (r"test_csv_ingestion|test_xlsx|test_executions|test_operation_runner|test_phase17", "Carga, cola de trabajos y worker"),
    (r"test_phase18|test_phase3[123]", "Fuentes: PDF, tablas relacionadas y bases de datos"),
    (r"test_cleaning|test_planning|test_semantics|test_quality|test_csv_export", "Limpieza, planes, semántica y exportación"),
]


def area(file):
    for pat, name in AREA:
        if re.search(pat, file):
            return name
    return "Análisis, comprensión, investigación, dashboard e informe"


# área, componentes integrados, objetivo, datos, esperado
INFO = {
    "PI-01": ("Identidad", "API (FastAPI) + servicio de identidad + PostgreSQL",
              "La sesión viaja en una cookie y lo guardado en la base no sirve para suplantar a nadie.",
              "Registro de alex@example.com; consulta de /auth/me; lectura directa de las tablas de usuarios y sesiones; cierre de sesión y reuso del token anterior.",
              "Sin sesión 401; con sesión, /auth/me devuelve el correo; contraseña guardada como hash argon2id; token de sesión guardado sólo como huella; tras cerrar sesión el token antiguo da 401."),
    "PI-02": ("Identidad y proyectos", "API + proyectos + PostgreSQL",
              "Una cuenta nunca ve ni modifica los proyectos de otra.",
              "Cuenta A crea «Proyecto privado»; cuenta B lista, lee, edita y archiva ese proyecto.",
              "B ve 0 proyectos y recibe 404 (no 403) en lectura, edición y archivo; un identificador inexistente también da 404."),
    "PI-03": ("Verificación del correo", "API + identidad + PostgreSQL + buzón de prueba (outbox en disco)",
              "Una cuenta nueva no puede usar nada hasta verificar el correo con el código enviado.",
              "Registro; lectura del código desde el correo enviado; código erróneo, con letras, sin CSRF y correcto con espacios; reenvío; nuevo inicio de sesión.",
              "403 EMAIL_NOT_VERIFIED antes de verificar; el correo incluye nombre y caducidad; sólo la huella del código en la base; error con intentos restantes; 403 sin CSRF; 200 al verificar; 409 al reenviar ya verificado; la verificación se conserva al volver a entrar."),
    "PI-04": ("Carga de CSV", "API + ingesta + almacén de objetos + cola + worker + PostgreSQL",
              "Una subida queda íntegra, es idempotente y su análisis es reproducible.",
              "CSV de 4 filas con un hueco, una fila repetida y espacios; misma clave de idempotencia dos veces y con otro contenido; segunda subida del mismo archivo.",
              "202 en cola con el SHA-256 del archivo; misma clave → misma versión, otro contenido → 409; original byte a byte; diagnóstico 409 antes de procesar y 200 después (4 filas, 4 columnas, 93,75 % de completitud); registros afectados por cada problema; la versión 2 da el mismo diagnóstico; 8 artefactos publicados."),
    "PI-05": ("Cola de cargas", "API + cola + worker + PostgreSQL",
              "Las subidas seguidas esperan en cola y se procesan todas, en orden.",
              "Tres CSV subidos seguidos al mismo proyecto; el worker procesa hasta vaciar la cola.",
              "Las tres responden 202 y terminan «succeeded» con los números 1, 2 y 3."),
    "PI-06": ("Recuperación del worker", "Repositorio de ejecuciones + cola con arrendamiento + worker + PostgreSQL",
              "Si un worker se queda colgado, otro retoma el trabajo y el primero ya no puede publicar.",
              "Un worker reclama la carga; se vence su arrendamiento en la base; un segundo worker la reclama; el primero intenta publicar.",
              "El segundo obtiene la misma ejecución con otro token; el primero no puede publicar ni marcarla; tras el reintento la carga termina con 3 intentos y 4 artefactos."),
    "PI-07": ("Concurrencia de workers", "Dos workers en hilos + PostgreSQL con transacciones reales (esquema confirmado)",
              "Dos workers a la vez nunca procesan el mismo trabajo dos veces.",
              "Dos análisis en cola y dos workers simultáneos (barrera); luego un único análisis y otra vez dos workers.",
              "Cada análisis termina con un solo intento; con un único trabajo, exactamente un worker lo adquiere ([False, True]) y publica un solo artefacto."),
    "PI-08": ("Importación de Excel", "API + lector OOXML (subproceso de ingesta) + almacén + worker + PostgreSQL",
              "Un libro de Excel se inspecciona, se importa y da exactamente las mismas cifras que su CSV equivalente.",
              "Libro generado de forma determinista con la hoja «Ventas»; extensión .xls, tipo de contenido erróneo y fila de cabecera equivocada; el CSV ventas_calidad.csv equivalente.",
              "Inspección con hoja y columnas; problemas de cabecera con código; .xls → 422 UNSUPPORTED_FORMAT; tipo erróneo → 415; importación 202 y «succeeded»; mismas filas, cifras y calidad que el CSV."),
    "PI-09": ("Tablas relacionadas", "API + regla relations-v1 + ingesta de varios archivos + worker + PostgreSQL",
              "Varios archivos relacionados se convierten en versiones propias y en vistas unidas que se analizan.",
              "Cuatro CSV (carreras, estudiantes, asistencia y notas) con claves comunes, subidos juntos dos veces con la misma clave.",
              "202; versión principal «estudiantes (vista general).csv» con origen relations-v1; misma clave → misma versión; 7 versiones (4 tablas + 2 vistas unidas + vista general); originales intactos; la vista general tiene una fila por estudiante y su promedio de nota."),
    "PI-10": ("Bases de datos públicas", "API + regla database-destination-v1 + configuración en modo público",
              "En modo público la API nunca se conecta a servidores internos ni devuelve la contraseña.",
              "Cuatro servidores: 127.0.0.1, localhost, 169.254.169.254 (metadatos de la nube) y un nombre inexistente; foto del esquema y copia.",
              "422 con DATABASE_HOST_PRIVATE en los tres primeros y DATABASE_HOST_UNKNOWN en el último, tanto en la foto como en la copia; la contraseña no aparece en la respuesta."),
    "PI-11": ("Diccionario del dataset", "API + inspección (trabajo de fondo) + anotaciones de columnas + PostgreSQL",
              "Las correcciones del usuario se guardan, se heredan y nunca cambian los datos.",
              "CSV conocido; correcciones válidas e inválidas de papel, naturaleza y formato de fecha; nueva versión del mismo archivo y otro archivo; otra cuenta.",
              "Combinaciones sin sentido → 422 y columna inexistente → 404; la corrección queda «corrected»; la inspección, las filas y el original no cambian; la versión siguiente la hereda y otro archivo no; otra cuenta recibe 404."),
    "PI-12": ("Investigación con IA", "Worker + inspección + comprensión + investigación + proveedor de IA falso + PostgreSQL",
              "Tras una carga se ejecuta la investigación completa con propuestas de la IA validadas por el motor.",
              "Conjunto de referencia (ventas mensuales) con el proveedor de IA falso; toda la cadena de trabajos.",
              "investigation-v6 completada; consultas de evolución, ranking y atípicos; al menos una propuesta de la IA y una investigación secundaria; cada resultado calculado sobre todas las filas; consumo registrado."),
    "PI-13": ("Cadena completa e informe", "API + cola + worker (6 trabajos encadenados) + IA falsa + ReportLab + PostgreSQL",
              "Una carga recorre todas las etapas en orden y termina con un informe PDF descargable.",
              "Conjunto de referencia; el worker ejecuta los trabajos uno a uno y se consulta el progreso y el informe entre cada uno.",
              "Etapas en cola/pendientes al inicio; el informe espera al dashboard (REPORT_NOT_READY antes); al final 5 etapas «done», informe automatic-report-v3 listo, PDF (%PDF) idéntico en cada descarga; otra cuenta recibe 404."),
    "PI-14": ("Revisiones concurrentes", "Servicio de planes + PostgreSQL con transacciones reales en dos hilos",
              "Dos revisiones simultáneas sobre la misma revisión esperada no se pisan.",
              "Plan creado en revisión 1; dos hilos revisan a la vez con expected_revision = 1.",
              "Uno obtiene la revisión 2 y el otro PLAN_REVISION_CONFLICT; quedan exactamente 2 registros de plan."),
    "PI-15": ("Banco del analista", "API + cadena completa (inspección, comprensión e investigación) sin IA + PostgreSQL",
              "El analista automático encuentra cada efecto sembrado en datos sintéticos y no da falsas alarmas.",
              "12 conjuntos sintéticos con un efecto conocido cada uno: factor, escala, continuo, azar, grupos pequeños, confusión, cambio, atípicos, fechas, claves, fórmula y datos personales.",
              "Cada efecto se encuentra y ninguna ausencia (por ejemplo, el caso «azar») produce un hallazgo falso; reglas business-comprehension-v8 e investigation-v6."),
    "PI-16": ("Migración 0032", "Alembic + PostgreSQL en un esquema temporal + paso de transición (cutover)",
              "La última migración es aditiva y reversible y deja la base igual que el modelo del código.",
              "Esquema nuevo; migrar hasta 0003, transición, hasta 0032; bajar a 0031; volver a subir.",
              "Al bajar desaparece la tabla identity_password_resets; al volver a subir, compare_metadata no encuentra diferencias con el modelo."),
}
SEL = SEL + [{"id": "PI-16", "file": "test_migration_0032.py", "name": "test_0032_is_additive_and_reversible", "start": 21, "end": 46}]

# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Anexo: Documento de Pruebas de Integración", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20, color="1F2A44")
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16, color="4F46E5")
p("Verificación de los módulos unidos con la API, PostgreSQL, la cola y el worker", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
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
p("Comprobar que los módulos de DataFlow AI funcionan **juntos** sobre la infraestructura real: la API HTTP (FastAPI), la base de "
  "datos PostgreSQL, el almacén de archivos, la cola de trabajos y el worker que analiza los archivos. Donde las pruebas unitarias "
  "verifican una regla aislada, estas verifican el recorrido entre capas y módulos: que una petición llegue a la base, que un "
  "trabajo en cola lo recoja el worker, que lo publicado se lea por la API y que las protecciones (sesión, CSRF, propiedad, "
  "idempotencia, concurrencia) se cumplan con datos reales.")
p("Se complementan con las demás pruebas del proyecto: **unitarias** y de **caja blanca** (reglas aisladas), **funcionales** y "
  "de **humo** (sistema completo desde la interfaz) y de **carga** (muchos usuarios a la vez).")

doc.add_heading("2. Criterio: qué es una prueba de integración en este proyecto", level=1)
p(f"El backend tiene una sola batería de pytest ({ALL} pruebas). Una prueba es de integración cuando usa al menos un recurso real:")
table(["Tipo", "Recurso real que usa", "Pruebas"], [
    ["API + base de datos", "Fixtures client y db: la aplicación FastAPI con TestClient sobre PostgreSQL, en una transacción que se deshace al terminar; objects: almacén de archivos en una carpeta temporal.", API_DB],
    ["Concurrencia", "Fixture committed_engine: transacciones confirmadas de verdad, para que dos hilos compitan como dos workers.", CONC],
    ["Migraciones", "Alembic contra PostgreSQL en un esquema temporal: subida, bajada y comparación con el modelo.", MIGR],
    ["Red", "Pruebas que abren una conexión real (conector de la Fase 32B y verificación TLS); se detectaron al ejecutar las unitarias sin base de datos.", NET],
    ["Total", "", TOTAL],
], [3.4, 10.4, 2.2], bold_last=True)
p("Fuera del alcance: las 592 pruebas unitarias (documento aparte) y la prueba con la IA real (sólo corre con "
  "DATAFLOW_AI_LIVE_TESTS=1 y clave). La IA se sustituye por el proveedor falso del proyecto y el correo por un buzón en disco, "
  "para que las pruebas sean deterministas.")

# ------------------------------------------------------------------ 3
doc.add_heading("3. Herramientas y entorno", level=1)
table(["Elemento", "Detalle"], [
    ["Equipo", "Laptop con Windows 11 Home (Intel Core i7-13650HX, 16 GB)."],
    ["Base de datos", "PostgreSQL 17 en Docker (contenedor dataflow-postgres-1, puerto 55432). Cada sesión de pruebas crea un esquema test_<uuid> propio y lo borra al terminar: nunca toca los datos de la aplicación."],
    ["Lenguaje", "Python 3.12.5 (apps/api/.venv); FastAPI TestClient, SQLAlchemy, Alembic, Polars 1.44.2."],
    ["Ejecutor", "pytest 9.1.1 en modo detallado (-v) con reporte JUnit XML."],
    ["Cobertura", "coverage.py 7.17.5 con medición de ramas, en una carpeta aparte sin cambiar las dependencias del proyecto."],
    ["Dobles", "Proveedor de IA falso (fake), buzón de correo en disco (outbox) y copias de bases en línea (InlineCopyRunner). SQL Server se simula; las copias de PostgreSQL leen un esquema real creado en la propia base de pruebas."],
    ["Código", "Rama develop, commit e6c28d8 (API 0.48.2)."],
], [3.6, 12.4])
p("Comando de ejecución (desde la raíz del repositorio, con PostgreSQL en marcha):", bold=True)
cmd = doc.add_table(rows=1, cols=1)
cmd.style = "Table Grid"
c = cmd.rows[0].cells[0]
shade(c, "F5F6FA")
r = c.paragraphs[0].add_run("python -m coverage run --branch --source=apps/api/src/dataflow -m pytest @integracion.txt -v --junitxml=integracion.xml")
r.font.name = "Consolas"
r.font.size = Pt(8)
doc.add_paragraph().paragraph_format.space_after = Pt(2)

doc.add_heading("4. Puntos de integración verificados", level=1)
table(["Integración", "Cómo se verifica"], [
    ["Interfaz HTTP ↔ servicios", "Cada petición pasa por las rutas reales, la validación Pydantic, la sesión por cookie, el CSRF, el origen permitido y los errores estables con code."],
    ["Servicios ↔ PostgreSQL", "Repositorios SQLAlchemy reales; se comprueban filas, huellas, inmutabilidad y bloqueos (advisory locks y SELECT … FOR UPDATE SKIP LOCKED)."],
    ["API ↔ cola ↔ worker", "La subida deja trabajos en cola; el worker (make_runner(...).run_once()) los reclama con arrendamiento, procesa y publica; la API lee lo publicado."],
    ["Worker ↔ almacén de archivos", "Originales y artefactos (tablas Parquet, perfiles, informes) se guardan y se leen del almacén; se comparan byte a byte."],
    ["Cadena de trabajos", "Inspección → comprensión → investigación → dashboard → informe, cada uno encolado por el anterior, con la IA falsa o sin IA."],
    ["Módulos entre sí", "Sólo por sus interfaces public/contracts y los puertos de bootstrap (verificado además por las pruebas de arquitectura)."],
    ["Esquema de la base", "Migraciones aditivas con ida y vuelta y sin diferencias con el modelo del código."],
], [4.4, 11.6])

# ------------------------------------------------------------------ 5 resumen
doc.add_heading("5. Resumen de resultados", level=1)
t = COV["totals"]
p(f"Se ejecutaron **{TOTAL} pruebas de integración**: **{OK} pasan**, **{FAIL} fallan** y {SKIP} se omiten, en "
  f"**{TIME / 60:.1f} minutos**".replace(".", ",", 1) +
  f". Por sí solas cubren el **{pct(t['covered_lines'], t['num_statements'])} de las sentencias** del backend; junto con las unitarias, "
  f"el **{pct(COV_T['totals']['covered_lines'], COV_T['totals']['num_statements'])}**.")
files = {i.split("::")[0] for i in IDS}
table(["Indicador", "Valor"], [
    ["Pruebas del backend (pytest)", ALL],
    ["Pruebas de integración", TOTAL],
    ["Pasan / fallan / omitidas", f"{OK} / {FAIL} / {SKIP}"],
    ["Tiempo de ejecución (con medición de cobertura)", f"{TIME:.1f} s".replace(".", ",")],
    ["Archivos de prueba con integración", len(files)],
    ["Cobertura de sentencias (sólo integración)", f"{t['covered_lines']} de {t['num_statements']} ({pct(t['covered_lines'], t['num_statements'])})"],
    ["Cobertura de ramas (sólo integración)", f"{t['covered_branches']} de {t['num_branches']} ({pct(t['covered_branches'], t['num_branches'])})"],
], [9, 7])
counts = collections.Counter(area(i.split("::")[0]) for i in IDS)
p("Pruebas de integración por área:", bold=True)
table(["Área", "Pruebas"], [[a, n] for a, n in counts.most_common()] + [["Total", TOTAL]], [12, 4], bold_last=True)
slow = sorted(((float(tc.get("time")), tc.get("classname").split(".")[-1] + "::" + tc.get("name")) for tc in CASES_X), reverse=True)[:5]
p("Las cinco pruebas más lentas:", bold=True)
table(["Prueba", "Tiempo"], [[n, f"{s:.1f} s".replace(".", ",")] for s, n in slow], [13, 3], size=8.5)

# ------------------------------------------------------------------ 6 cobertura
doc.add_heading("6. Cobertura por módulo", level=1)
p("Porcentaje de sentencias de cada módulo que ejecutan las pruebas de integración, comparado con las unitarias y con la batería completa:")
gi, gu, gt = group_cov(COV), group_cov(COV_U), group_cov(COV_T)
rows = []
for k, a in sorted(((k, a) for k, a in gi.items() if a[1]), key=lambda kv: -(kv[1][0] / kv[1][1])):
    rows.append([k, a[1], pct(a[0], a[1]), pct(gu[k][0], gu[k][1]), pct(gt[k][0], gt[k][1])])
table(["Módulo", "Sentencias", "Integración", "Unitarias", "Batería completa"], rows, [4.6, 2.6, 2.8, 2.8, 3.2], size=8.5)
p("Lectura: los módulos que dependen de la base de datos y de la API (identity, projects, executions, datasets, bootstrap) "
  "son los que más suben con estas pruebas respecto a las unitarias; las reglas puras ya estaban cubiertas por las unitarias. "
  "Juntas llegan a la cobertura de la última columna.", italic=True)

# ------------------------------------------------------------------ 7 casos
doc.add_page_break()
doc.add_heading("7. Casos de prueba de integración representativos", level=1)
p("Se eligió una prueba por cada integración importante. Para cada una se indican los componentes que une, los datos, el resultado "
  "esperado y el obtenido, el código de la prueba y su parte de la salida de pytest -v.")
etimes = collections.defaultdict(float)
ecount = collections.Counter()
for tc in CASES_X:
    name = tc.get("name").split("[")[0]
    etimes[name] += float(tc.get("time"))
    ecount[name] += 1
SUMMARY = []
for e in SEL:
    pid = e["id"]
    ar, comp, obj, data, exp = INFO[pid]
    n = ecount[e["name"]]
    raw = [x for x in LOG if f"::{e['name']}" in x and re.search(r" (PASSED|FAILED|ERROR|SKIPPED)", x)]
    passed = sum(" PASSED" in x for x in raw)
    okc = passed == n and n > 0
    doc.add_heading(f"{pid} · {ar}", level=2)
    case_table([
        ("Prueba", f"{e['file']}::{e['name']}"),
        ("Componentes integrados", comp),
        ("Objetivo", obj),
        ("Datos de entrada", data),
        ("Resultado esperado", exp),
        ("Resultado obtenido", f"{passed} de {n} ejecuciones pasan" + (" (una por cada caso parametrizado)" if n > 1 else "") +
         f", en {etimes[e['name']]:.2f} s.".replace(".", ",")),
        ("Estado", "Pasa" if okc else "Falla"),
    ])
    p("Código de la prueba:", bold=True).paragraph_format.keep_with_next = True
    code(os.path.join(TESTS, e["file"]), e["start"], e["end"])
    lines = [short(x) for x in raw]
    show = lines if len(lines) <= 14 else lines[:6] + [f"… ({len(lines) - 12} ejecuciones más) …"] + lines[-6:]
    figure(console(pid.lower(), show, f"pytest -v {e['file']}::{e['name'][:40]}"), f"Ejecución de {pid} ({e['name']})")
    SUMMARY.append([pid, ar, e["file"].replace("test_", "").replace(".py", ""), n, "Pasa" if okc else "Falla"])

# ------------------------------------------------------------------ 8
doc.add_heading("8. Resumen de los casos representativos", level=1)
table(["Caso", "Integración", "Archivo de prueba", "Ejecuciones", "Estado"], SUMMARY, [1.5, 4.8, 5.0, 2.2, 2.5], status_col=4)
tail = [x for x in LOG if re.search(r"\d+ passed", x)][-1:]
summary_lines = [f"{TOTAL} pruebas de integración seleccionadas (integracion.txt)", "",
                 *[short(x, 96) for x in [y for y in LOG if " PASSED" in y][-5:]], "", *[short(x, 96) for x in tail],
                 f"TOTAL cobertura: {t['covered_lines']}/{t['num_statements']} sentencias, {t['covered_branches']}/{t['num_branches']} ramas"]
figure(console("global", summary_lines, "coverage run --branch -m pytest @integracion.txt -v"), "Resultado de la ejecución completa de las pruebas de integración")

doc.add_heading("9. Observaciones", level=1)
bullets([
    f"{'No falló ninguna prueba de integración' if FAIL == 0 else f'Fallaron {FAIL} pruebas'}: las {TOTAL} se ejecutaron contra PostgreSQL real.",
    "Aislamiento: cada prueba con client/db trabaja dentro de una transacción que se deshace al terminar, y cada sesión de pytest usa "
    "un esquema temporal propio. Por eso pudieron ejecutarse con la aplicación en marcha sobre la misma base sin afectar a sus datos.",
    "Las pruebas de concurrencia (committed_engine) usan transacciones confirmadas en un esquema aparte: es la única forma de que dos "
    "workers o dos revisiones compitan de verdad por las mismas filas.",
    "La IA y el correo se sustituyen por dobles deterministas; la integración con el proveedor real se comprueba en las pruebas de humo "
    "(objetivo propuesto por la IA real) y en la prueba en vivo opcional.",
    "El tiempo incluye la medición de cobertura de ramas, que lo alarga; sin ella la batería es más rápida.",
])
doc.add_heading("10. Conclusiones", level=1)
bullets([
    f"Las {TOTAL} pruebas de integración {'pasan' if FAIL == 0 else 'se ejecutaron'} y verifican el recorrido completo entre la API, "
    "PostgreSQL, el almacén, la cola y el worker, además de la evolución del esquema con sus migraciones.",
    "Quedan comprobadas con datos reales las garantías que una prueba unitaria no puede ver: aislamiento entre cuentas, sesión y CSRF, "
    "idempotencia de las subidas, recuperación de workers colgados, un solo worker por trabajo, revisiones sin pisarse, originales "
    "inmutables y la cadena automática completa hasta el informe PDF.",
    f"Con las unitarias, la batería completa cubre el {pct(COV_T['totals']['covered_lines'], COV_T['totals']['num_statements'])} de las sentencias del backend.",
])

doc.save(OUT)
print("OK", OUT, TOTAL, "pasan", OK, "fallan", FAIL, "figuras", fig_no[0], {"api_db": API_DB, "conc": CONC, "migr": MIGR, "net": NET})
