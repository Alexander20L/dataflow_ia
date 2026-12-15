"""Documento de pruebas de humo de DataFlow AI."""

import json
import os
import re

from comun import *  # noqa: F403  (doc, p, bullets, table, case_table, figure, ...)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:\Users\alex_\Downloads\Anexo - Documento de Pruebas de Humo - DataFlow AI.docx"
R = {r["id"]: r for r in json.load(open(os.path.join(HERE, "resultados.json"), encoding="utf-8"))}
P1 = json.load(open(os.path.join(HERE, "resultados_pasada1.json"), encoding="utf-8"))
P2 = json.load(open(os.path.join(HERE, "resultados_pasada2.json"), encoding="utf-8"))


def secs(v):
    return f"{v / 1000:.1f} s".replace(".", ",")


def clean(t):
    # sin correos en el documento
    return re.sub(r"[\w.+-]+@[\w.-]+", "(correo de prueba)", t)


# id, comprobación, área, crítica, pasos, esperado, captura y pie
CASES = [
    ("PH-01", "Servicios en marcha", "Infraestructura", True,
     "Listar los contenedores del despliegue (docker ps).",
     "postgres, api, worker y web en estado Up y ninguno «unhealthy».", None),
    ("PH-02", "API viva y conectada a la base de datos", "API", True,
     "GET /health/live y GET /health/ready.", "200 en ambas y {\"status\": \"ready\"}.", None),
    ("PH-03", "Versión desplegada correcta", "API", True,
     "GET /openapi.json y comparar info.version con contracts/openapi/dataflow.json.",
     "La versión publicada coincide con la del repositorio (0.48.2).", None),
    ("PH-04", "La web carga", "Interfaz", True,
     "Abrir http://localhost:3002.", "200 y formulario de acceso visible.", ("ph04_inicio", "Pantalla de acceso")),
    ("PH-05", "Rutas protegidas sin sesión", "Seguridad", True,
     "GET /api/v1/projects sin cookie de sesión, a través de la web.", "401 UNAUTHENTICATED.", None),
    ("PH-06", "Registro de cuenta", "Usuarios", True,
     "«Crear cuenta» con nombre, correo y contraseña.", "Cuenta creada y pantalla «Verifica tu correo»; correo aún sin verificar.",
     ("ph06_registro", "Verificación del correo tras el registro")),
    ("PH-07", "Inicio de sesión", "Usuarios", True,
     "Verificar el correo (en local, directamente en la base de datos), borrar la cookie e iniciar sesión con correo y contraseña.",
     "Sesión abierta, correo verificado y lista de proyectos accesible.", ("ph07_inicio_sesion", "Inicio tras iniciar sesión")),
    ("PH-08", "Subida de un CSV", "Carga de datos", True,
     "Nuevo análisis → elegir ventas_mensuales.csv (fixture del E2E) → «Continuar al análisis».",
     "Proyecto creado, versión registrada y espacio de trabajo abierto.", ("ph08_carga", "Proyecto recién creado, con el análisis en cola")),
    ("PH-09", "Análisis automático completo", "Worker e IA", True,
     "Consultar /versions/{id}/progress cada 3 s (máximo 10 min).",
     "Las 5 etapas (archivo, entendimiento, investigación, dashboard e informe) terminan sin fallos.", None),
    ("PH-10", "Pestaña Dataset", "Resultados", False, "Abrir la pestaña Dataset.",
     "Resumen con registros y columnas del archivo.", ("ph10_dataset", "Pestaña Dataset")),
    ("PH-11", "Pestaña Comprensión", "Resultados", False, "Abrir la pestaña Comprensión.",
     "200, tema del negocio y objetivo del análisis.", ("ph11_comprension", "Pestaña Comprensión")),
    ("PH-12", "Pestaña Investigación", "Resultados", False, "Abrir la pestaña Investigación.",
     "200 y la investigación con sus resultados.", ("ph12_investigacion", "Pestaña Investigación")),
    ("PH-13", "Pestaña Dashboard", "Resultados", False, "Abrir la pestaña Dashboard (vista Automático).",
     "Al menos un indicador visible.", ("ph13_dashboard", "Pestaña Dashboard")),
    ("PH-14", "Informe y PDF", "Resultados", False, "Abrir la pestaña Informe y pulsar «Descargar PDF».",
     "200 y un archivo que empieza por %PDF-.", ("ph14_informe", "Pestaña Informe")),
    ("PH-15", "Exportación CSV", "Resultados", False, "GET /versions/{id}/export.csv.",
     "200, text/csv y la cabecera de columnas.", None),
    ("PH-16", "Cierre de sesión", "Usuarios", False, "Configuración → «Cerrar sesión».",
     "Vuelve la pantalla de acceso y /auth/me responde 401.", None),
]
total_ms = sum(r["ms"] for r in R.values())
ok = sum(r["ok"] for r in R.values())

# ------------------------------------------------------------------ portada
for _ in range(5):
    p()
p("Anexo: Documento de Pruebas de Humo", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20, color="1F2A44")
p("DataFlow AI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=16, color="4F46E5")
p("Comprobación rápida de que el despliegue funciona de punta a punta", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12)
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
p("Las pruebas de humo responden a una sola pregunta: **¿el sistema recién desplegado funciona lo suficiente como para "
  "seguir probándolo o usarlo?** No buscan errores finos, sino fallos graves que impidan el uso: un servicio caído, la base "
  "de datos inaccesible, una versión equivocada, el acceso roto o el análisis automático detenido.")
p("Recorren el camino crítico de DataFlow AI tal como lo usaría una persona: entrar, subir un archivo, esperar el análisis "
  "automático y ver sus resultados en cada pestaña. Se ejecutan después de cada despliegue y antes de las pruebas funcionales, "
  "de carga o de aceptación; si fallan, el despliegue no se da por bueno.")
p("Se complementan con las demás pruebas del proyecto: las **unitarias** y de **caja blanca** verifican reglas aisladas, las "
  "**funcionales** cada historia de usuario en detalle y las de **carga** el comportamiento con muchos usuarios a la vez.")

# ------------------------------------------------------------------ 2
doc.add_heading("2. Entorno y herramientas", level=1)
table(["Elemento", "Detalle"], [
    ["Equipo", "Laptop con Windows 11 Home, Intel Core i7-13650HX, 16 GB de RAM."],
    ["Despliegue", "Docker Compose del proyecto (infrastructure/compose/compose.yaml) con las imágenes de develop: postgres 17, api, worker y web (http://localhost:3002)."],
    ["Configuración", "La habitual del despliegue: IA en modo auto con el proveedor real (Anthropic) activo por tener clave; verificación de correo activada."],
    ["Herramienta", "Guion propio en Node.js con Playwright (Chromium sin interfaz, ventana de 1440 × 900): navega como una persona, consulta la API y guarda una captura de cada pantalla."],
    ["Datos", "Cuenta nueva creada por la propia prueba y el archivo ventas_mensuales.csv de las pruebas E2E del proyecto (276 filas, 9 columnas)."],
    ["Código", "Rama develop, commit e6c28d8 (API 0.48.2)."],
], [3.6, 12.4])

doc.add_heading("3. Criterios", level=1)
bullets([
    "**Comprobaciones críticas (PH-01 a PH-09):** si una falla, la batería se detiene y el despliegue se rechaza; las siguientes "
    "dependerían de ella (sin servicios no hay acceso; sin acceso no hay carga; sin carga no hay resultados).",
    "**Comprobaciones no críticas (PH-10 a PH-16):** se ejecutan todas aunque alguna falle, para saber qué pantallas están afectadas.",
    "**Aprobado:** las 16 pasan. Se espera que toda la batería dure menos de 5 minutos, casi todo el tiempo en el análisis automático.",
    "**Independencia:** cada ejecución crea su propia cuenta y su propio proyecto; no depende de datos anteriores.",
])

# ------------------------------------------------------------------ 4
doc.add_heading("4. Resumen de resultados", level=1)
p(f"En la ejecución final pasaron **{ok} de {len(R)} comprobaciones** en **{secs(total_ms)}** "
  f"({secs(R['PH-09']['ms'])} de ellos esperando el análisis automático con la IA real). El despliegue queda **aprobado**.")
table(["ID", "Comprobación", "Área", "Crítica", "Tiempo", "Estado"],
      [[c[0], c[1], c[2], "Sí" if c[3] else "No", secs(R[c[0]]["ms"]), "Pasa" if R[c[0]]["ok"] else "No pasa"] for c in CASES]
      + [["", "Total", "", "", secs(total_ms), f"Pasan {ok} de {len(R)}" if ok == len(R) else f"{ok} de {len(R)}"]],
      [1.5, 5.4, 3.0, 1.6, 2.0, 2.5], status_col=5, size=8.5)

# ------------------------------------------------------------------ 5
doc.add_heading("5. Casos de prueba", level=1)
for cid, name, area, crit, steps, exp, sh in CASES:
    r = R[cid]
    doc.add_heading(f"{cid} · {name}", level=2)
    case_table([("Área", area), ("Crítica", "Sí: si falla, se detiene la batería" if crit else "No"),
                ("Pasos", steps), ("Resultado esperado", exp), ("Resultado obtenido", clean(r["obtenido"])),
                ("Tiempo", secs(r["ms"])), ("Estado", "Pasa" if r["ok"] else "No pasa")])
    if sh:
        figure(os.path.join(HERE, "shots", sh[0] + ".png"), sh[1], width=14.5)

# ------------------------------------------------------------------ 6
doc.add_heading("6. Historial de ejecuciones", level=1)
p("La batería se ejecutó tres veces el mismo día. Las dos primeras se detuvieron por fallos del propio guion de prueba, no de "
  "la aplicación; se corrigió el guion y se repitió completa:")


def fails(pp):
    return ", ".join(r["id"] for r in pp if not r["ok"] and not r["obtenido"].startswith("No ejecutada"))


table(["Ejecución", "Pasan", "Falla", "Causa", "Corrección"], [
    ["1.ª", f"{sum(r['ok'] for r in P1)} de {len(P1)}", fails(P1),
     "Tras verificar el correo la sesión seguía abierta, así que no apareció el formulario de acceso que esperaba el guion. "
     "PH-08 a PH-16 no se ejecutaron por ser PH-07 crítica.",
     "Borrar la cookie de sesión antes de iniciar sesión."],
    ["2.ª", f"{sum(r['ok'] for r in P2)} de {len(P2)}", fails(P2),
     "El botón «Cerrar sesión» está en Configuración, no en el espacio de trabajo.",
     "Abrir /settings antes de cerrar la sesión."],
    ["3.ª (final)", f"{ok} de {len(R)}", "—", "—", "—"],
], [2.0, 1.8, 1.6, 6.6, 4.0], size=8.5)

# ------------------------------------------------------------------ 7
doc.add_heading("7. Observaciones", level=1)
bullets([
    f"**El análisis es la parte lenta:** {secs(R['PH-09']['ms'])} para 276 filas con la IA real (entendimiento, investigación, "
    "dashboard e informe consultan al modelo). El resto de comprobaciones tarda entre milisegundos y pocos segundos.",
    "**La IA real está activa:** el objetivo del análisis lo propuso la IA (origen «ai» en la comprensión), lo que confirma que la "
    "clave del proveedor está montada y que el presupuesto diario de la cuenta no estaba agotado.",
    "**Verificación del correo:** en el entorno local no se lee el buzón; el código se da por validado en la base de datos. "
    "En el VPS de producción este paso debe hacerse con un buzón de prueba real.",
    "**Las capturas** muestran el nombre «Prueba de humo» y el correo de la cuenta de prueba (dominio example.com), no datos personales.",
])

doc.add_heading("8. Conclusiones", level=1)
p(f"El despliegue de develop (commit e6c28d8, API 0.48.2) supera las {len(R)} pruebas de humo: los cuatro servicios están en "
  "marcha, la API responde y conecta con la base de datos, la versión publicada es la esperada, el acceso y la protección de "
  "rutas funcionan, y un archivo recién subido completa el análisis automático con la IA real y muestra sus resultados en las "
  "cinco pestañas, con el informe en PDF y la exportación CSV. Se puede continuar con las pruebas más profundas.")
p("Recomendación: añadir este guion al flujo de despliegue (.github/workflows/deploy.yml) para que se ejecute automáticamente "
  "contra el VPS tras cada fusión en main y revierta o avise si alguna comprobación crítica falla.")

doc.save(OUT)
print("OK", OUT, ok, "de", len(R), secs(total_ms))
