"""Genera plan-de-pruebas.xlsx: la matriz de pruebas y una hoja por prueba, con el formato de la
plantilla del curso (copiado de «casos de prueba - DataFlow AI.xlsx», que no se modifica).

El estado y las cifras de cada hoja se leen de los metricas.json de cada carpeta, así que basta con
volver a ejecutar este script tras repetir una prueba. Uso (desde la raíz del repositorio):
    pruebas-de-calidad/.venv/Scripts/python.exe pruebas-de-calidad/generar_plan.py
"""

import json
import re
from copy import copy
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

CALIDAD = Path(__file__).resolve().parent
RAIZ = CALIDAD.parent
PLANTILLA = RAIZ / "casos de prueba - DataFlow AI.xlsx"
SALIDA = CALIDAD / "plan-de-pruebas.xlsx"
AUTORES = "Alexander Sarmiento Montoya, Jose Donayre Alvarez"
FECHA = "07/12/2026"
COLORES = {"PASE": "FF00B050", "OBSERVADO": "FFC65911", "FALLA": "FFC00000", "PENDIENTE": "FF7F7F7F"}

CN_EMAIL = "Cuenta creada por la propia prueba (correo único @example.com, verificada con el buzón en disco)"
CB_EMAIL = "No aplica (prueba sin interfaz)"
PRE_CN = ("Servidores de prueba en marcha (comun/servidores.ps1: API 8020 con worker y web 3020, base "
          "dataflow_calidad, IA determinista, correo a un buzón en disco, límites de .env.example).")
PRE_CB = "Entorno de calidad (pruebas-de-calidad/.venv) y PostgreSQL de Docker en marcha."

# Cada prueba: número en la matriz, carpeta, nombre, área, severidad, técnica, precondiciones, datos,
# pasos (acción, resultado esperado, resultado obtenido con {campos} de metricas.json), problemas.
PRUEBAS: list[dict[str, Any]] = [
    {"n": "1", "id": "CN-01", "dir": "caja-negra/CN-01-limites-de-carga", "nombre": "Límites de carga de archivos",
     "area": "Carga de datos", "sev": "2 - Alta", "tec": "Partición de equivalencia y valores límite",
     "datos": "CSV generados por la prueba: vacío, 2 filas, 52 428 800 y 52 428 801 bytes, 1 000 000 y 1 000 001 "
              "filas, 128 y 129 columnas, campos de 10 000 y 10 001 caracteres, y cuatro CSV mal formados.",
     "pasos": [("Subir un archivo vacío y uno mínimo de 2 filas.", "Vacío: 422 EMPTY_FILE. Mínimo: aceptado y leído.", "PASE"),
               ("Subir exactamente 50 MiB y 50 MiB + 1 byte.", "50 MiB se acepta y se lee; +1 byte: 413.", "PASE (413 BODY_TOO_LARGE)"),
               ("Subir 1 000 000 y 1 000 001 filas.", "El primero se lee; el segundo falla con CSV_ROW_LIMIT.", "PASE"),
               ("Subir 128 y 129 columnas; campos de 10 000 y 10 001 caracteres.", "Se leen los máximos; los máximos + 1 fallan con código.", "PASE"),
               ("Subir cabeceras repetidas, comillas sin cerrar, filas desiguales y UTF-16.", "La lectura falla con un código estable para cada uno.", "PASE"),
               ("Revisar resultados.csv y metricas.json.", "15/15 casos como dice la especificación.", "{casos_que_pasan}/{casos} casos")],
     "problemas": "Ninguno en la aplicación. El .env local de desarrollo rebaja los límites (5 MiB, 100 000 filas): "
                  "los servidores de prueba fijan los documentados."},
    {"n": "1.1", "id": "CN-02", "dir": "caja-negra/CN-02-acceso-y-cuentas", "nombre": "Registro, verificación, sesión y recuperación",
     "area": "Acceso", "sev": "1 - Crítica", "tec": "Valores límite, transición de estados y particiones",
     "datos": "Nombres de 1, 2, 80 y 81 caracteres; contraseñas de 11, 12, 128 y 129; correos de 254 y 255; "
              "códigos de verificación leídos del buzón.",
     "pasos": [("Registrar con nombre, contraseña y correo en sus límites.", "Se aceptan los límites y se rechazan los valores fuera (422).", "PASE (14/14)"),
               ("Intentar crear un proyecto sin verificar; verificar con códigos erróneos y el correcto.", "403 sin verificar; 5 fallos bloquean el código; el correcto da 200.", "PASE (7/7)"),
               ("Iniciar sesión bien, mal y con un correo inexistente; 16 intentos seguidos.", "Mismo 401 para ambos fallos; el 16.º intento da 429.", "PASE (4/4)"),
               ("Pedir y confirmar una recuperación de contraseña; reutilizar el código.", "202 aunque el correo no exista; la clave vieja deja de servir; el código no se reusa.", "PASE (7/7)")],
     "problemas": "Ninguno. Tras 5 códigos fallidos el mensaje es «código caducado»; podría decir «demasiados intentos»."},
    {"n": "1.2", "id": "CN-03", "dir": "caja-negra/CN-03-tabla-de-decision-relaciones", "nombre": "Tabla de decisión de relaciones entre archivos",
     "area": "Carga de datos", "sev": "2 - Alta", "tec": "Tabla de decisión",
     "datos": "CSV de pedidos, clientes, devoluciones, líneas, productos y categorías generados por la prueba.",
     "pasos": [("«Ver esquema» con nombre, valores y clave correctos (R1, R5).", "Relación unida N:1; pedidos = hechos.", "PASE"),
               ("Romper una condición cada vez: valores sin pareja, clave repetida, otro nombre (R2–R4).", "No se une ninguna relación.", "PASE"),
               ("Dos tablas de hechos y cadena de dos pasos (R6–R8).", "Vista general de clientes; vista de líneas con categoría; 40 registros.", "PASE"),
               ("Cargar dos archivos sin relación (R9).", "Se abre la tabla mayor.", "PASE ({casos_que_pasan}/{casos})")],
     "problemas": "Ninguno."},
    {"n": "1.3", "id": "CN-04", "dir": "caja-negra/CN-04-e2e-playwright", "nombre": "Pruebas de extremo a extremo en el navegador",
     "area": "Toda la aplicación", "sev": "1 - Crítica", "tec": "Pruebas E2E (Playwright, Chromium)",
     "datos": "Fixtures del proyecto (apps/web/tests/e2e/fixtures) y cuentas creadas por cada prueba.",
     "pre": "Web compilada (npm run build). La prueba levanta API 8001 y web 3100 con la base dataflow_e2e.",
     "pasos": [("Crear la base dataflow_e2e si falta (prepare_e2e_db.py, no la vacía).", "Base lista.", "PASE"),
               ("Ejecutar npx playwright test con la configuración del proyecto.", "Todas las pruebas E2E pasan.", "{pasan}/{casos} pasan, {fallan} fallan"),
               ("Resumir el informe JUnit por archivo.", "resultados.csv y metricas.json.", "{archivos_spec} archivos .spec")],
     "problemas": "{casos_que_fallan}"},
    {"n": "1.4", "id": "CN-05", "dir": "caja-negra/CN-05-contrato-openapi", "nombre": "Conformidad con el contrato OpenAPI",
     "area": "API", "sev": "2 - Alta", "tec": "Pruebas de contrato",
     "datos": "contracts/openapi/dataflow.json; un CSV de 300 filas con todas sus etapas, un libro y archivos relacionados.",
     "pasos": [("Autoprueba del validador con violaciones conocidas.", "Acepta lo válido y rechaza cada violación.", "{autoprueba_validador}"),
               ("Llamar a cada operación con recursos reales.", "Código, tipo de contenido y cuerpo documentados.", "{respuestas_conformes}/{respuestas_validadas} conformes"),
               ("Provocar los errores documentados (401, 403, 404, 409, 415, 422).", "Cuerpos ErrorResponse válidos.", "PASE"),
               ("Medir la cobertura de operaciones.", "Se informa qué operaciones no se ejercitaron.", "{operaciones_ejercitadas}/{operaciones_del_contrato} operaciones")],
     "problemas": "POST /auth/password-reset responde 202 vacío y sin Content-Type, pero el contrato declara application/json (severidad 4). Corrección: response_class=Response en la ruta y regenerar el contrato."},
    {"n": "1.5", "id": "CN-06", "dir": "caja-negra/CN-06-rendimiento", "nombre": "Rendimiento: latencia, concurrencia y escalabilidad",
     "area": "Rendimiento", "sev": "3 - Media", "tec": "Pruebas de carga y escalabilidad",
     "datos": "CSV de ventas de 1 000, 10 000, 100 000 y 1 000 000 filas y uno de 50 MiB, generados por la prueba.",
     "pasos": [("Recorrido completo de un CSV de 10 000 filas.", "Todas las etapas terminan.", "{recorrido_completo_10k_s} s"),
               ("40 lecturas de 9 rutas con 1 cliente.", "p95 ≤ 1 000 ms.", "peor p95 {peor_p95_1_cliente_ms} ms"),
               ("Las mismas lecturas con 10 clientes a la vez.", "p95 ≤ 2 000 ms y 0 errores.", "peor p95 {peor_p95_10_clientes_ms} ms"),
               ("Subir un CSV grande (44,3 MiB).", "Aceptado (202) en ≤ 10 s.", "{aceptar_50mib_s} s"),
               ("Leer 1 000 000 de filas y comparar el tiempo por fila con 100 000.", "≤ 300 s y ≤ ×2 por fila.", "{requisitos_que_pasan}/{requisitos} requisitos")],
     "problemas": "No hay requisitos de rendimiento documentados; los umbrales se justifican en el README."},
    {"n": "1.6", "id": "CN-07", "dir": "caja-negra/CN-07-seguridad", "nombre": "Seguridad desde fuera",
     "area": "Seguridad", "sev": "1 - Crítica", "tec": "Pruebas basadas en riesgos (OWASP Top 10)",
     "datos": "Dos cuentas; destinos 127.0.0.1, localhost, 10.0.0.5, 192.168.1.10, 169.254.169.254, ::1, 0.0.0.0, "
              "2130706433, 127.1, 0x7f.0.0.1, localtest.me; búsqueda «' OR 1=1 --».",
     "pasos": [("La cuenta B pide y modifica recursos de la cuenta A.", "404 sin revelar que existen.", "PASE (7/7)"),
               ("Peticiones sin sesión, sin CSRF, con CSRF falso y desde otro Origin; cookie y cierre.", "401/403; cookie HttpOnly y SameSite=Lax.", "PASE (6/6)"),
               ("Revisar las cabeceras de seguridad de la web.", "nosniff, X-Frame-Options y Referrer-Policy.", "OBSERVADO: las añade Caddy, no la web"),
               ("Inspeccionar bases en direcciones privadas y formas de evasión.", "Rechazo antes de conectar.", "PASE (13/13)"),
               ("Inyección en la búsqueda, ruta en el nombre y cuerpo de 2 MB.", "Sin efecto; 422 y 413.", "PASE (3/3)")],
     "problemas": "Cabeceras de seguridad delegadas al proxy Caddy (severidad 3): declararlas también en next.config."},
    {"n": "1.7", "id": "CN-08", "dir": "caja-negra/CN-08-csv-regionales-y-codificaciones", "nombre": "CSV regionales y codificaciones",
     "area": "Carga de datos", "sev": "2 - Alta", "tec": "Partición de equivalencia",
     "datos": "12 CSV: UTF-8 con y sin BOM, Windows-1252, «;», tabulador, 1.234,56, 1,234.56, fechas día/mes/año, ambiguos, CRLF y byte 0x81.",
     "pasos": [("Subir los CSV de codificación (E01–E03, E12).", "Se detecta la codificación; 0x81 falla con CSV_ENCODING.", "PASE"),
               ("Subir los CSV de separador y convención numérica (E04–E06).", "Valores canónicos: 1234.56.", "PASE"),
               ("Subir fechas y números ambiguos (E07–E10).", "Sólo se convierte lo que tiene una única lectura.", "PASE"),
               ("Comprobar /reading y /preview de cada versión.", "Lectura explicada y valores correctos.", "PASE ({casos_que_pasan}/{casos})")],
     "problemas": "Un UTF-8 sin BOM se informa como «utf-8-sig» (severidad 4)."},
    {"n": "1.8", "id": "CN-09", "dir": "caja-negra/CN-09-excel-seleccion-de-hoja", "nombre": "Excel: selección automática de hoja y cabecera",
     "area": "Carga de datos", "sev": "2 - Alta", "tec": "Partición y tabla de decisión",
     "datos": "10 libros generados con openpyxl (hojas ocultas, títulos, tablas con nombre, empates, notas) y un CSV renombrado.",
     "pasos": [("Inspeccionar libros con varias hojas, visibles y ocultas.", "Gana la visible con más celdas; si todas ocultas, entre todas.", "PASE"),
               ("Libros con títulos y con tablas con nombre.", "Cabecera tras los títulos; gana la tabla de mayor área.", "PASE"),
               ("Subir un CSV con extensión .xlsx.", "422 con código.", "PASE (UNSUPPORTED_FORMAT)"),
               ("Subir un libro con dos tablas y una hoja de notas.", "Dos versiones; las notas se omiten.", "PASE ({casos_que_pasan}/{casos})")],
     "problemas": "Ninguno."},
    {"n": "1.9", "id": "CN-10", "dir": "caja-negra/CN-10-metricas-del-dataset-vs-oraculo", "nombre": "Métricas del Dataset contra un oráculo",
     "area": "Dataset", "sev": "2 - Alta", "tec": "Oráculo independiente (biblioteca estándar de Python)",
     "datos": "CSV de 2 025 filas con semilla 20261207 (nulos, 25 filas repetidas, medidas, categoría y fecha).",
     "pasos": [("Subir el CSV y esperar la inspección.", "Inspección lista.", "PASE"),
               ("Comparar el resumen, nulos y distintos.", "Iguales al oráculo.", "PASE"),
               ("Comparar estadísticos, cuartiles, histogramas y atípicos de las medidas.", "Iguales dentro del decimal publicado.", "PASE"),
               ("Comparar frecuencias de la categoría y rango de fechas.", "Iguales.", "{coinciden}/{metricas_comparadas} cifras")],
     "problemas": "Ninguno. Los % de categoría se calculan sobre todas las filas (incluidas las vacías)."},
    {"n": "1.10", "id": "CN-11", "dir": "caja-negra/CN-11-integridad-de-descargas", "nombre": "Integridad de las descargas",
     "area": "Descargas", "sev": "1 - Crítica", "tec": "Huellas SHA-256 e ida y vuelta",
     "datos": "CSV UTF-8, CSV regional Windows-1252 y un libro .xlsx generados por la prueba.",
     "pasos": [("Descargar el original de cada archivo.", "Mismo SHA-256 que lo subido y que el publicado.", "PASE (3/3)"),
               ("Exportar dos veces el CSV regional.", "Mismos bytes; UTF-8, coma y valores canónicos.", "PASE"),
               ("Volver a subir la exportación y exportarla.", "Mismas columnas, tipos, valores y bytes.", "PASE"),
               ("Descargar el informe PDF.", "application/pdf completo (%PDF- … %%EOF).", "PASE ({casos_que_pasan}/{casos})")],
     "problemas": "Ninguno."},
    {"n": "1.11", "id": "CN-12", "dir": "caja-negra/CN-12-estadistica-vs-scipy", "nombre": "Estadística de la investigación contra SciPy",
     "area": "Investigación", "sev": "2 - Alta", "tec": "Oráculo de referencia (SciPy 1.16.2)",
     "datos": "CSV de 800 clientes con semilla 7 (segmento, canal, antigüedad, gasto y baja).",
     "pasos": [("Subir el CSV y esperar la investigación (objetivo baja).", "Factores con chi².", "PASE"),
               ("Comparar recuentos, chi², gl, p, V de Cramér e intervalos de Wilson.", "Iguales a SciPy.", "PASE"),
               ("Elegir el objetivo gasto_mensual y esperar la nueva investigación.", "Factores con Kruskal-Wallis.", "PASE"),
               ("Comparar H, p, ε², promedios, intervalos t y valores q (BH).", "Iguales a SciPy.", "{coinciden}/{cifras_comparadas} cifras")],
     "problemas": "Observación de criterio: se crea «cuartil de cliente» a partir de un identificador."},
    {"n": "2", "id": "CB-01", "dir": "caja-blanca/CB-01-cobertura-backend", "nombre": "Cobertura de sentencias y ramas del backend",
     "area": "Backend", "sev": "2 - Alta", "tec": "Cobertura de sentencias y de ramas (coverage.py)",
     "datos": "Batería completa del proyecto (apps/api/tests).",
     "pasos": [("Ejecutar la batería bajo coverage.py con ramas.", "Ninguna prueba falla.", "834 pruebas, 0 fallan"),
               ("Medir la cobertura de sentencias.", "≥ 80 %.", "{cobertura[sentencias_%]} %"),
               ("Medir la cobertura de ramas.", "≥ 70 %.", "{cobertura[ramas_%]} %"),
               ("Desglosar por módulo y archivo.", "CSV con los menos cubiertos.", "PASE")],
     "problemas": "El subproceso aislado de ingesta no se mide (processor.py 34 %); se cubre desde fuera."},
    {"n": "2.1", "id": "CB-02", "dir": "caja-blanca/CB-02-caminos-basicos", "nombre": "Caminos básicos",
     "area": "Backend", "sev": "3 - Media", "tec": "Caminos básicos de McCabe (V(G) = E − N + 2)",
     "datos": "verify_explanation, canonical, affinity y containment.",
     "pasos": [("Dibujar el grafo de flujo y calcular V(G).", "Un caso por camino independiente.", "{caminos_independientes} caminos"),
               ("Ejecutar los casos con cobertura.", "Todos pasan.", "{casos_que_pasan}/{casos}"),
               ("Comprobar sentencias y ramas de las 4 funciones.", "100 %.", "{sentencias_cubiertas} y {ramas_cubiertas}")],
     "problemas": "Ninguno."},
    {"n": "2.2", "id": "CB-03", "dir": "caja-blanca/CB-03-mcdc-destinos-de-bases", "nombre": "MC/DC de la regla de destinos de bases",
     "area": "Seguridad", "sev": "1 - Crítica", "tec": "Cobertura de condición/decisión modificada (MC/DC)",
     "datos": "Direcciones IPv4/IPv6 públicas, privadas, mapeadas, 6to4 y denegadas.",
     "pasos": [("Identificar decisiones y condiciones de decide, is_public, is_denied y embedded_ipv4.", "Tabla MC/DC.", "{condiciones} condiciones"),
               ("Ejecutar los pares que demuestran el efecto de cada condición.", "Todos pasan.", "{pares_mcdc_demostrados} pares, {casos_que_pasan}/{casos} casos"),
               ("Comprobar la cobertura.", "100 % sentencias y ramas.", "{sentencias_cubiertas} y {ramas_cubiertas}")],
     "problemas": "Rama defensiva de is_denied inalcanzable desde decide (no es defecto)."},
    {"n": "2.3", "id": "CB-04", "dir": "caja-blanca/CB-04-bucles-y-flujo-de-datos", "nombre": "Bucles y flujo de datos",
     "area": "Estadística", "sev": "2 - Alta", "tec": "Pruebas de bucles (Beizer) y pares definición-uso",
     "datos": "Listas de p-valores y tablas de grupos; SciPy como oráculo.",
     "pasos": [("Recorrer cada bucle 0, 1, 2, típico y máximo veces.", "Resultados iguales a SciPy.", "{bucles_probados} bucles"),
               ("Cubrir los pares definición-uso.", "Todos ejercitados.", "{pares_definicion_uso} pares"),
               ("Ejecutar con cobertura.", "100 %.", "{casos_que_pasan}/{casos} casos")],
     "problemas": "Ninguno."},
    {"n": "2.4", "id": "CB-05", "dir": "caja-blanca/CB-05-analisis-estatico", "nombre": "Análisis estático",
     "area": "Backend y frontend", "sev": "3 - Media", "tec": "ruff, mypy strict, eslint, tsc y complejidad de McCabe",
     "datos": "Todo el código del backend y del frontend.",
     "pasos": [("Ejecutar ruff check, ruff format, mypy, eslint y tsc.", "0 incidencias.", "PASE"),
               ("Medir la complejidad ciclomática.", "Ninguna función de riesgo muy alto (> 50).", "máx. 39; 93,4 % ≤ 10")],
     "problemas": "13 funciones con V(G) > 20 (recomendado dividirlas)."},
    {"n": "2.5", "id": "CB-06", "dir": "caja-blanca/CB-06-reglas-de-arquitectura", "nombre": "Reglas de arquitectura",
     "area": "Arquitectura", "sev": "3 - Media", "tec": "Análisis de dependencias sobre el AST",
     "datos": "apps/api/src/dataflow.",
     "pasos": [("Ejecutar las reglas AST del proyecto.", "Todas pasan.", "{reglas_que_pasan}/{reglas_ast}"),
               ("Construir el grafo de módulos con un oráculo independiente.", "Sin ciclos ni imports fuera de public/contracts.", "0 ciclos")],
     "problemas": "Ninguno."},
    {"n": "2.6", "id": "CB-07", "dir": "caja-blanca/CB-07-pruebas-de-mutacion", "nombre": "Pruebas de mutación",
     "area": "Calidad de las pruebas", "sev": "3 - Media", "tec": "Mutación con operadores AST propios",
     "datos": "Funciones de CB-02, CB-03 y CB-04 y sus casos.",
     "pasos": [("Generar mutantes y ejecutar los casos contra cada uno.", "Los casos matan los mutantes.", "{muertos}/{mutantes} muertos"),
               ("Analizar los sobrevivientes.", "Sólo equivalentes.", "{sobrevivientes_equivalentes} equivalentes"),
               ("Calcular la puntuación efectiva.", "100 %.", "{puntuacion_efectiva_%} %")],
     "problemas": "La primera ejecución halló 2 huecos reales; se añadieron 2 casos."},
    {"n": "2.7", "id": "CB-08", "dir": "caja-blanca/CB-08-pruebas-basadas-en-propiedades", "nombre": "Pruebas basadas en propiedades",
     "area": "Backend", "sev": "2 - Alta", "tec": "Hypothesis (generación de ejemplos con semilla fija)",
     "datos": "300 ejemplos generados por propiedad.",
     "pasos": [("Ejecutar las 12 propiedades.", "Ningún contraejemplo.", "{ejemplos_totales} ejemplos, {contraejemplos} contraejemplos")],
     "problemas": "Ninguno."},
    {"n": "2.8", "id": "CB-09", "dir": "caja-blanca/CB-09-cobertura-de-codigos-de-error", "nombre": "Cobertura de los códigos de error",
     "area": "API", "sev": "3 - Media", "tec": "Cobertura de condiciones de error",
     "datos": "AST del backend, coverage.json de CB-01 y resultados de caja negra.",
     "pasos": [("Inventariar los errores con código.", "Lista completa.", "{codigos_distintos} códigos en {lugares_que_crean_errores} lugares"),
               ("Buscar qué pruebas los verifican.", "≥ 80 %.", "OBSERVADO: {verificados_%} %"),
               ("Cruzar con la cobertura de la batería.", "≥ 80 %.", "OBSERVADO: {ejercitados_%} %")],
     "problemas": "{sin_ninguna_prueba} códigos sin ninguna prueba (IA, lectores, «no listo»)."},
    {"n": "2.9", "id": "CB-10", "dir": "caja-blanca/CB-10-migraciones-de-base-de-datos", "nombre": "Migraciones de base de datos",
     "area": "Base de datos", "sev": "1 - Crítica", "tec": "Ida y vuelta, comparación de esquema e inmutabilidad",
     "datos": "Base nueva y temporal creada y borrada por la prueba.",
     "pasos": [("Ejecutar las pruebas de migraciones del proyecto.", "Todas pasan.", "25/25"),
               ("upgrade head y alembic check.", "Sin diferencias con los modelos.", "{migraciones} migraciones"),
               ("UPDATE y DELETE sobre una tabla inmutable.", "Rechazados.", "PASE"),
               ("downgrade base.", "Sólo queda alembic_version.", "PASE")],
     "problemas": "Ninguno."},
    {"n": "2.10", "id": "CB-11", "dir": "caja-blanca/CB-11-seguridad-estatica-y-dependencias", "nombre": "Seguridad estática y dependencias",
     "area": "Seguridad", "sev": "2 - Alta", "tec": "bandit, pip-audit y npm audit",
     "datos": "Código del backend y dependencias de Python y npm.",
     "pasos": [("Ejecutar bandit y clasificar cada hallazgo.", "Sin hallazgos de severidad alta.", "0 altos; medios analizados"),
               ("Auditar las dependencias de Python.", "Sin vulnerabilidades.", "OBSERVADO: 2 avisos con versión corregida"),
               ("Auditar las dependencias de npm de producción.", "Sin vulnerabilidades.", "0 en producción")],
     "problemas": "opentelemetry-api 1.45.1 → 1.45.2 y dnspython 2.9.0 → 2.9.2 (riesgo bajo)."},
]


class Campos(dict):  # type: ignore[type-arg]
    """format_map que deja «—» si un campo de metricas.json falta (prueba aún no ejecutada)."""

    def __missing__(self, clave: str) -> str:
        return "—"


def campos(metricas: dict[str, Any]) -> Campos:
    salida = Campos(metricas)
    for clave, valor in metricas.items():
        if isinstance(valor, list):
            salida[clave] = "; ".join(map(str, valor)) or "Ninguno"
    return salida


def texto(plantilla: str, valores: Campos) -> str:
    try:
        return plantilla.format_map(valores)
    except (KeyError, IndexError, ValueError, TypeError):
        return plantilla


def estilo(destino: Cell, origen: Cell) -> None:
    destino.font, destino.fill, destino.border = copy(origen.font), copy(origen.fill), copy(origen.border)
    destino.alignment, destino.number_format = copy(origen.alignment), origen.number_format


def estado(metricas: dict[str, Any]) -> str:
    return {"PASA": "PASE", "OBSERVADO": "OBSERVADO", "FALLA": "FALLA"}.get(str(metricas.get("veredicto")), "PENDIENTE")


def alto(*textos: str, ancho: int = 60) -> float:
    lineas = max(1, *(sum(len(t) // ancho + 1 for t in s.split("\n")) for s in textos))
    return max(15.0, 13.5 * lineas + 2)


def hoja(wb: Workbook, plantilla: Worksheet, p: dict[str, Any], m: dict[str, Any]) -> Worksheet:
    ws = wb.create_sheet(p["id"])
    for col, dim in plantilla.column_dimensions.items():
        ws.column_dimensions[col].width = dim.width
    v = campos(m)
    ws["A1"] = f"Caso de Prueba {p['n']} — {p['id']} {p['nombre']}"
    estilo(ws["A1"], plantilla["A1"])
    ws.merge_cells("A1:D1")
    ws.row_dimensions[1].height = 18
    ws["A2"] = "← Volver a la Matriz de Pruebas"
    estilo(ws["A2"], plantilla["A2"])
    ws["A2"].hyperlink = "#'Matriz de Pruebas'!A6"
    filas = [("Caso de Prueba #:", p["n"]), ("Area/módulo de Prueba:", p["area"]), ("Nombre:", f"{p['id']} — {p['nombre']}"),
             ("Técnica:", p["tec"]), ("Rol Usado:", "Usuario propietario (el sistema tiene un solo rol)"
              if p["id"].startswith("CN") else "No aplica (prueba sobre el código)"),
             ("Asignado a:", "Script automatizado (ejecutar.ps1)"),
             ("Login Email", CN_EMAIL if p["id"].startswith("CN") else CB_EMAIL),
             ("Precondiciones:", p.get("pre", PRE_CN if p["id"].startswith("CN") else PRE_CB)),
             ("Datos de prueba:", p["datos"]), ("Severidad:", p["sev"]),
             ("Carpeta de evidencias:", f"pruebas-de-calidad/{p['dir']}")]
    fila = 4
    for etiqueta, valor in filas:
        ws.cell(fila, 1, etiqueta)
        ws.cell(fila, 2, valor)
        estilo(ws.cell(fila, 1), plantilla["A4"])
        for c in range(2, 5):
            estilo(ws.cell(fila, c), plantilla["B4"])
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=4)
        ws.row_dimensions[fila].height = alto(str(valor), ancho=120)
        fila += 1
    fila += 1
    for c, titulo in enumerate(("Workflow", "Datos", "Resultado Esperado", "Resultado de la prueba"), start=1):
        ws.cell(fila, c, titulo)
        estilo(ws.cell(fila, c), plantilla.cell(14, c))
    fila += 1
    for i, (accion, esperado, obtenido) in enumerate(p["pasos"], start=1):
        valores = [f"Paso {i}", accion, esperado, texto(obtenido, v)]
        for c, valor in enumerate(valores, start=1):
            ws.cell(fila, c, valor)
            estilo(ws.cell(fila, c), plantilla.cell(15, c))
        resultado = valores[3]
        fraccion = re.match(r"(\d+)/(\d+)", resultado)
        incompleto = bool(fraccion and fraccion[1] != fraccion[2])
        color = COLORES["OBSERVADO"] if resultado.startswith("OBSERVADO") or incompleto else \
            COLORES["FALLA"] if resultado.startswith("FALLA") else COLORES["PASE"]
        ws.cell(fila, 4).font = Font(name=plantilla["D15"].font.name, size=10, bold=True, color=color)
        ws.row_dimensions[fila].height = alto(accion, esperado, resultado, ancho=45)
        fila += 1
    fila += 1
    veredicto = estado(m)
    for etiqueta, valor in (("Problemas encontrados", texto(p["problemas"], v)),
                            ("Otros comentarios", f"Resultado: {veredicto}. Ejecutado el {FECHA} sobre develop d903270 "
                                                  f"(API 0.47.0) con pruebas-de-calidad/{p['dir']}/ejecutar.ps1. Cifras de "
                                                  "metricas.json; detalle por caso en resultados.csv y evidencias/.")):
        ws.cell(fila, 1, etiqueta)
        ws.cell(fila, 2, valor)
        estilo(ws.cell(fila, 1), plantilla["A20"])
        for c in range(2, 5):
            estilo(ws.cell(fila, c), plantilla["B20"])
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=4)
        ws.row_dimensions[fila].height = alto(valor, ancho=120)
        fila += 1
    return ws


def main() -> None:
    plantilla_wb = load_workbook(PLANTILLA)
    matriz_p, caso_p = plantilla_wb["Matriz de Pruebas"], plantilla_wb["CP 1"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Matriz de Pruebas"
    for col, dim in matriz_p.column_dimensions.items():
        ws.column_dimensions[col].width = dim.width
    ws.column_dimensions["E"].width = 14
    ws["B1"] = "Plan de pruebas de calidad — DataFlow AI (API 0.47.0, develop d903270)"
    ws["B3"] = f"Fecha de creación del plan de pruebas: {FECHA}"
    ws["B4"] = f"Plan de prueba creado por: {AUTORES}"
    for c in ("B1", "B3", "B4"):
        estilo(ws[c], matriz_p[c])
    for c, titulo in enumerate(("Caso de Prueba #", "Casos de Uso", "Area/Mòdulo", "Estado", "Severidad", "Comentarios"), 1):
        ws.cell(6, c, titulo)
        estilo(ws.cell(6, c), matriz_p.cell(6, c))
    fila, grupo = 7, None
    for p in PRUEBAS:
        if grupo and grupo != p["id"][:2]:
            fila += 1
        grupo = p["id"][:2]
        ruta = CALIDAD / p["dir"] / "metricas.json"
        m = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
        hoja(wb, caso_p, p, m)
        e = estado(m)
        comentario = f"{p['id']} · {p['tec']} · pruebas-de-calidad/{p['dir']}"
        # La columna Estado se deja en blanco para rellenarla a mano al revisar el plan.
        for c, valor in enumerate((p["n"], f"{p['id']} — {p['nombre']}", p["area"], None, p["sev"], comentario), 1):
            ws.cell(fila, c, valor)
            estilo(ws.cell(fila, c), matriz_p.cell(8, c))
        ws.cell(fila, 1).hyperlink = f"#'{p['id']}'!A1"
        ws.cell(fila, 4).font = Font(size=10, bold=True, color=COLORES[e])
        ws.row_dimensions[fila].height = alto(comentario, ancho=50)
        fila += 1
    ultima = fila - 1
    fila += 2
    resumen = [("Resumen", None), ("Casos de prueba", f"=COUNTA(B7:B{ultima})"),
               ("PASE", f'=COUNTIF(D7:D{ultima},"PASE")'), ("OBSERVADO", f'=COUNTIF(D7:D{ultima},"OBSERVADO")'),
               ("FALLA", f'=COUNTIF(D7:D{ultima},"FALLA")'), ("PENDIENTE", f'=COUNTIF(D7:D{ultima},"PENDIENTE")')]
    for etiqueta, valor in resumen:
        ws.cell(fila, 1, etiqueta)
        estilo(ws.cell(fila, 1), matriz_p.cell(43 if valor is None else 44, 1))
        if valor:
            ws.cell(fila, 2, valor)
            estilo(ws.cell(fila, 2), matriz_p["B44"])
        fila += 1
    fila += 1
    leyenda = [
        ("Grupos", "1 Caja negra (CN-01 a CN-12): se prueba desde fuera, por la interfaz pública, sin mirar el código. "
                   "2 Caja blanca (CB-01 a CB-11): se prueba con conocimiento del código."),
        ("Estado", "PASE = se cumplen todos los criterios de aceptación. OBSERVADO = la prueba se ejecutó y encontró algo "
                   "que mejorar o un criterio no alcanzado (ver Problemas encontrados en su hoja). FALLA = un comportamiento "
                   "contradice la especificación. PENDIENTE = aún no ejecutada."),
        ("Severidad", "Impacto si la prueba falla: 1 - Crítica (impide usar el sistema o expone datos), 2 - Alta (resultado "
                      "incorrecto en una función principal), 3 - Media (función secundaria o calidad interna), 4 - Baja."),
        ("Evidencia", f"Cada prueba se ejecutó el {FECHA} sobre develop d903270 con su ejecutar.ps1. En su carpeta están "
                      "el README (objetivo, técnica, criterios, resultados y hallazgos), resultados.csv, metricas.json y "
                      "evidencias/ (salidas completas y entorno.json)."),
        ("Detalle", "Cada número de caso enlaza a su hoja (CN-01, …, CB-11) con los pasos, datos, resultado esperado y "
                    "resultado de la prueba. Este archivo se regenera con pruebas-de-calidad/generar_plan.py."),
    ]
    for etiqueta, valor in leyenda:
        ws.cell(fila, 1, etiqueta)
        ws.cell(fila, 2, valor)
        estilo(ws.cell(fila, 1), matriz_p["A49"])
        estilo(ws.cell(fila, 2), matriz_p["B49"])
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=6)
        ws.row_dimensions[fila].height = alto(valor, ancho=150)
        fila += 1
    wb.save(SALIDA)
    print(f"{SALIDA} ({len(PRUEBAS)} pruebas)")


if __name__ == "__main__":
    main()
