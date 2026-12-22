"""Condiciones del anexo de caja negra, repetibles en cualquier equipo.

Son las del «Documento de Pruebas de Caja Negra» que responde el sistema (no los avisos que muestra el
navegador antes de enviar), hechas por la API pública. `esperado` se escribió a partir de ese
documento y de las reglas publicadas: la prueba pasa sólo si lo obtenido es idéntico.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import uuid
from collections.abc import Callable
from typing import Any

import httpx
from analisis import DATOS, Analisis
from entorno import CLAVE, Cliente, Servidor

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def dice(r: httpx.Response) -> str:
    """Estado HTTP, código estable y mensaje (o el campo rechazado, si es de validación)."""
    if not r.content or "json" not in r.headers.get("content-type", ""):
        return str(r.status_code)
    cuerpo = r.json()
    if "code" not in cuerpo:
        return str(r.status_code)
    if cuerpo["code"] == "VALIDATION_ERROR":
        campos = ", ".join(sorted(d["field"] for d in cuerpo["details"]))
        return f"{r.status_code} VALIDATION_ERROR: {campos}"
    return f"{r.status_code} {cuerpo['code']}: {cuerpo['message']}"


def adjunto(nombre: str, contenido: bytes) -> dict[str, str]:
    return {"name": nombre, "content_base64": base64.b64encode(contenido).decode()}


def ejecutar(servidor: Servidor, c: Cliente, hechos: dict[str, Analisis]) -> list[dict[str, Any]]:
    """`c` es la cuenta verificada que hizo los análisis de `hechos`."""
    filas: list[dict[str, Any]] = []

    def caso(id_: str, condicion: str, esperado: str, obtener: Callable[[], str]) -> None:
        try:
            obtenido = obtener()
        except Exception as exc:  # un fallo del caso no debe ocultar los demás
            obtenido = f"{type(exc).__name__}: {exc}"
        filas.append(
            {
                "id": id_,
                "condicion": condicion,
                "esperado": esperado,
                "obtenido": obtenido,
                "resultado": "PASA" if obtenido == esperado else "FALLA",
            }
        )

    # ------------------------------------------------------------------ 1. Registro
    nuevo = Cliente()
    correo = "nueva@example.com"

    def alta(nombre: str, email: str, clave: str) -> str:
        return dice(Cliente().registrar(email, nombre, clave))

    caso(
        "1.1",
        "Nombre, correo y contraseña vacíos",
        "422 VALIDATION_ERROR: body.email, body.name, body.password",
        lambda: alta("", "", ""),
    )
    caso(
        "1.2",
        "Nombre de 1 carácter (límite: 2)",
        "422 VALIDATION_ERROR: body.name",
        lambda: alta("A", correo, CLAVE),
    )
    caso(
        "1.3",
        "Correo sin «@»",
        "422 VALIDATION_ERROR: body.email",
        lambda: alta("Ana", "ana.example.com", CLAVE),
    )
    caso(
        "1.4",
        "Contraseña de 11 caracteres (límite: 12)",
        "422 VALIDATION_ERROR: body.password",
        lambda: alta("Ana", correo, "a" * 11),
    )
    caso(
        "1.5",
        "Correo que ya tiene una cuenta",
        "409 ACCOUNT_UNAVAILABLE: No se puede crear esta cuenta.",
        lambda: alta("Ana", "analista@example.com", CLAVE),
    )
    caso(
        "1.6",
        "Nombre de 2 caracteres y contraseña de 12 (límites exactos)",
        "201; correo verificado: False",
        lambda: (lambda r: f"{r.status_code}; correo verificado: {r.json()['email_verified']}")(
            nuevo.registrar(correo, "Ab", "b" * 12)
        ),
    )

    # ------------------------------------------------------------------ 2. Sesión y verificación
    def codigo(valor: str) -> str:
        return dice(nuevo.post("/auth/email-verification", json={"code": valor}))

    # Un código que con seguridad no es el enviado (el real es aleatorio en cada ejecución).
    malo = f"{(int(servidor.codigo(correo)) + 1) % 10**6:06d}"
    caso(
        "2.1",
        "Iniciar sesión sin haber verificado el correo",
        "200; correo verificado: False",
        lambda: (lambda r: f"{r.status_code}; correo verificado: {r.json()['email_verified']}")(
            nuevo.post("/auth/login", json={"email": correo, "password": "b" * 12})
        ),
    )
    caso("2.2", "Código de 5 dígitos", "422 VALIDATION_ERROR: body.code", lambda: codigo("12345"))
    for n, resto in (
        (1, "Te quedan 4 intentos."),
        (2, "Te quedan 3 intentos."),
        (3, "Te quedan 2 intentos."),
        (4, "Te queda 1 intento."),
        (5, "Pide uno nuevo."),
    ):
        caso(
            f"2.{n + 2}",
            f"Código incorrecto, intento {n} de 5",
            f"422 EMAIL_CODE_INVALID: El código no es correcto. {resto}",
            lambda: codigo(malo),
        )
    caso(
        "2.8",
        "Usar los datos sin verificar el correo",
        "403 EMAIL_NOT_VERIFIED: Verifica tu correo para continuar.",
        lambda: dice(nuevo.get("/projects")),
    )
    generico = "401 INVALID_CREDENTIALS: Correo o contraseña incorrectos."
    caso(
        "2.9",
        "Correo sin cuenta",
        generico,
        lambda: dice(
            Cliente().post("/auth/login", json={"email": "nadie@example.com", "password": CLAVE})
        ),
    )
    caso(
        "2.10",
        "Contraseña incorrecta (el mismo mensaje)",
        generico,
        lambda: dice(
            Cliente().post(
                "/auth/login", json={"email": "analista@example.com", "password": "x" * 12}
            )
        ),
    )
    sesion = Cliente()
    caso(
        "2.11",
        "Correo y contraseña correctos de una cuenta verificada",
        "200; correo verificado: True",
        lambda: (lambda r: f"{r.status_code}; correo verificado: {r.json()['email_verified']}")(
            sesion.post("/auth/login", json={"email": "analista@example.com", "password": CLAVE})
        ),
    )
    caso(
        "2.12",
        "Cerrar la sesión y volver a pedir los datos",
        "204; después 401 UNAUTHENTICATED: Inicia sesión para continuar.",
        lambda: (
            f"{sesion.post('/auth/logout').status_code}; después {dice(sesion.get('/projects'))}"
        ),
    )

    # ------------------------------------------------------------------ 3. Recuperar la contraseña
    caso(
        "3.1",
        "Pedir el código para un correo con cuenta y para otro sin cuenta (misma respuesta)",
        "202 y 202",
        lambda: " y ".join(
            dice(Cliente().post("/auth/password-reset", json={"email": e}))
            for e in ("analista@example.com", "nadie@example.com")
        ),
    )

    def cambiar(cod: str, clave: str) -> str:
        return dice(
            Cliente().post(
                "/auth/password-reset/confirm",
                json={"email": "analista@example.com", "code": cod, "password": clave},
            )
        )

    caso(
        "3.2",
        "Contraseña nueva de 10 caracteres (límite: 12)",
        "422 VALIDATION_ERROR: body.password",
        lambda: cambiar("123456", "c" * 10),
    )

    # ------------------------------------------------------------------ 4. Carga de un archivo
    proyecto = c.proyecto("Cargas rechazadas")
    caso(
        "4.1",
        "Archivo de texto (.txt)",
        "422 CSV_REQUIRED: Selecciona un nombre de archivo CSV válido.",
        lambda: dice(c.subir(proyecto, "notas.txt", b"esto no es una tabla\n")),
    )
    caso(
        "4.2",
        "Excel antiguo (.xls)",
        "422 UNSUPPORTED_FORMAT: Sólo se admiten libros .xlsx; guarda el archivo como «Libro de "
        "Excel (.xlsx)».",
        lambda: dice(
            c.post(
                f"/projects/{proyecto}/imports/xlsx",
                params={"file_name": "a.xls"},
                content=b"\xd0\xcf\x11\xe0",
                headers={"Content-Type": XLSX},
            )
        ),
    )
    caso(
        "4.3",
        "CSV vacío (0 bytes)",
        "422 EMPTY_FILE: El archivo está vacío.",
        lambda: dice(c.subir(proyecto, "vacio.csv", b"")),
    )
    caso(
        "4.4",
        "CSV de 50 MB + 1 byte (límite: 50 MB)",
        "413 FILE_TOO_LARGE: El CSV supera el límite de 50 MB.",
        lambda: dice(c.subir(proyecto, "grande.csv", b"9" * (50 * 1024 * 1024 + 1))),
    )
    caso(
        "4.5",
        "Ningún archivo rechazado crea una versión",
        "0 versiones",
        lambda: f"{len(c.get(f'/projects/{proyecto}/versions').json()['items'])} versiones",
    )
    caso(
        "4.6",
        "Nombre del proyecto de 2 caracteres (límite: 3)",
        "422 VALIDATION_ERROR: body.name",
        lambda: dice(c.post("/projects", json={"name": "ab"})),
    )

    # ------------------------------------------------------------------ 5. Archivos relacionados
    def esquema(archivos: list[dict[str, str]]) -> httpx.Response:
        return c.post("/imports/related/inspect", json={"files": archivos})

    a, b = (
        adjunto("a.csv", b"id_a,valor\n1,10\n2,20\n"),
        adjunto("b.csv", b"codigo,precio\nX,5\nY,7\n"),
    )
    limites = "422 RELATED_INVALID: Elige entre 2 y 5 archivos CSV o .xlsx."
    caso("5.1", "Un solo archivo (mínimo: 2)", limites, lambda: dice(esquema([a])))
    caso(
        "5.2",
        "Seis archivos (máximo: 5)",
        limites,
        lambda: dice(
            esquema([adjunto(f"t{i}.csv", f"id_{i},v\n1,1\n".encode()) for i in range(6)])
        ),
    )
    caso(
        "5.3",
        "Un CSV y un PDF",
        "422 RELATED_FORMAT: «b.pdf»: sólo se admiten archivos CSV o .xlsx.",
        lambda: dice(esquema([a, adjunto("b.pdf", b"%PDF-1.4")])),
    )
    caso(
        "5.4",
        "Dos CSV sin una clave común",
        "2 tablas por separado, 0 relaciones, 0 vistas",
        lambda: (
            lambda j: (
                f"{sum(t['role'] == 'separate' for t in j['tables'])} tablas por separado, "
                f"{len(j['relations'])} relaciones, {len(j['views'])} vistas"
            )
        )(esquema([a, b]).json()),
    )

    def tienda() -> str:
        rutas = sorted((DATOS / "tienda-online").glob("*.csv"))
        j = esquema([adjunto(r.name, r.read_bytes()) for r in rutas]).json()
        relaciones = ", ".join(
            sorted(
                f"{r['table'][:-4]} → {r['references_table'][:-4]} ({r['cardinality']})"
                for r in j["relations"]
            )
        )
        return f"{len(j['tables'])} tablas, {len(j['views'])} vistas; primero «{j['main']}»; {relaciones}"

    caso(
        "5.5",
        "Los cuatro CSV de la tienda online",
        "4 tablas, 2 vistas; primero «detalle_pedidos (tablas unidas)»; detalle_pedidos → pedidos "
        "(N:1), detalle_pedidos → productos (N:1), pedidos → clientes (N:1)",
        tienda,
    )

    # ------------------------------------------------------------------ 6. Dataset: búsqueda
    confusion = hechos["confusion"].version
    for n, (valor, total) in enumerate(
        (("P0450", 1), ("Zapatillas", 193), ("XYZ-no-existe", 0)), start=1
    ):
        caso(
            f"6.{n}",
            f"Buscar «{valor}» en 800 registros",
            f"{total} registros",
            lambda valor=valor: (
                f"{c.get(f'/versions/{confusion}/preview', params={'search': valor}).json()['total']} registros"
            ),
        )

    # ------------------------------------------------------------------ 7. Dashboard: filtros
    cambio = hechos["cambio"].version

    def filtro(
        desde: str | None, hasta: str | None, tiendas: list[str], ruta: str = "filter"
    ) -> httpx.Response:
        categorias = [{"column": "tienda", "values": tiendas}] if tiendas else []
        return c.post(
            f"/versions/{cambio}/dashboard/{ruta}",
            json={"period_from": desde, "period_to": hasta, "categories": categorias},
        )

    caso(
        "7.1",
        "Sin filtros",
        "1462 de 1462 registros",
        lambda: "{rows} de {total_rows} registros".format(**filtro(None, None, []).json()),
    )
    caso(
        "7.2",
        "«Desde» (2025-06) posterior a «Hasta» (2025-01)",
        "422 DASHBOARD_FILTER_INVALID: El inicio del periodo es posterior a su final.",
        lambda: dice(filtro("2025-06", "2025-01", [])),
    )
    caso(
        "7.3",
        "Desde 2025-01 y tienda Surco",
        "365 de 1462 registros",
        lambda: "{rows} de {total_rows} registros".format(
            **filtro("2025-01", None, ["Surco"]).json()
        ),
    )
    caso(
        "7.4",
        "«Ver los registros» con esos filtros",
        "365 registros; el primero es la fila 734 del archivo",
        lambda: (
            lambda j: (
                f"{j['total']} registros; el primero es la fila {j['rows'][0]['row_number']} del archivo"
            )
        )(filtro("2025-01", None, ["Surco"], "records").json()),
    )

    # ------------------------------------------------------------------ 8. Informe
    def historial() -> str:
        items = c.get(f"/versions/{cambio}/report/history").json()["items"]
        return ", ".join(f"v{i['number']} {i['trigger']} {i['state']}" for i in items)

    caso("8.1", "Historial del informe tras la carga", "v1 load succeeded", historial)
    hallazgo = c.get(f"/versions/{cambio}/report/review").json()["items"][0]["item"]

    def revisar(estado: str) -> str:
        r = c.post(f"/versions/{cambio}/report/review", json={"item": hallazgo, "status": estado})
        if r.status_code != 200:
            return dice(r)
        items = c.get(f"/versions/{cambio}/report/review").json()["items"]
        return str(next(i["status"] for i in items if i["item"] == hallazgo))

    caso("8.2", "Aprobar un hallazgo", "approved", lambda: revisar("approved"))
    caso("8.3", "Rechazar el mismo hallazgo", "rejected", lambda: revisar("rejected"))

    # ------------------------------------------------------------------ 9. Proyectos
    def buscar(**filtros: str) -> str:
        j = c.get("/projects", params=filtros).json()
        return f"{j['total']}: " + ", ".join(p["name"] for p in j["items"])

    caso("9.1", "Buscar «Confusión»", "1: Confusión", lambda: buscar(q="Confusión"))
    caso("9.2", "Buscar un nombre inexistente", "0: ", lambda: buscar(q="no-existe-xyz"))
    archivado = c.proyecto("Proyecto archivado")
    c.post(f"/projects/{archivado}/archive", json={"expected_revision": 1})
    caso(
        "9.3", "Filtrar por «Archivado»", "1: Proyecto archivado", lambda: buscar(status="archived")
    )
    caso(
        "9.4",
        "Cambiar el nombre a 2 caracteres (límite: 3)",
        "422 VALIDATION_ERROR: body.name",
        lambda: dice(
            c.pedir("PATCH", f"/projects/{proyecto}", json={"name": "ab", "expected_revision": 1})
        ),
    )
    caso(
        "9.5",
        "Editar un proyecto archivado",
        "409 PROJECT_ARCHIVED: El proyecto está archivado.",
        lambda: dice(
            c.pedir(
                "PATCH", f"/projects/{archivado}", json={"name": "Otro", "expected_revision": 2}
            )
        ),
    )

    # ------------------------------------------------------------------ 10. Integridad
    for n, (archivo, huella) in enumerate(
        (
            (
                "ventas_tiendas_2025.csv",
                "210a72be5572505b7cc91b6a6c2318ea8fd3372a1dad3d1f38b9ce4e934edc4a",
            ),
            (
                "personal_rotacion.xlsx",
                "2aec3a1e0f3b515d4000c09b8431b5f3703031e258e572dc347599d42c1aa6ae",
            ),
            (
                "inventario_almacenes.pdf",
                "d638050cbe1e7b6694a47128da71c02a9d01c9225d1797d0569518af763cfbfe",
            ),
        ),
        start=1,
    ):
        caso(
            f"10.{n}",
            f"Descargar el original de {archivo}",
            f"SHA-256 {huella}",
            lambda archivo=archivo: (
                "SHA-256 "
                + hashlib.sha256(
                    c.get(f"/versions/{hechos[archivo].version}/original").content
                ).hexdigest()
            ),
        )
    ventas = hechos["ventas_tiendas_2025.csv"].version

    def ida_y_vuelta() -> str:
        original = list(
            csv.reader(io.StringIO((DATOS / "ventas_tiendas_2025.csv").read_text("utf-8")))
        )
        exportado = list(
            csv.reader(
                io.StringIO(
                    c.get(
                        f"/versions/{ventas}/export.csv", params={"profile": "standard"}
                    ).content.decode("utf-8")
                )
            )
        )
        return f"{len(exportado) - 1} filas, {len(exportado[0])} columnas, idénticas: {exportado == original}"

    caso(
        "10.4",
        "Exportar «CSV estándar»: mismas filas, columnas y valores",
        "4000 filas, 11 columnas, idénticas: True",
        ida_y_vuelta,
    )
    caso(
        "10.5",
        "Exportar «Excel regional»",
        "BOM: True, «;»: True, CRLF: True",
        lambda: (
            lambda x: (
                f"BOM: {x[:3] == b'\xef\xbb\xbf'}, «;»: {b';' in x.splitlines()[0]}, "
                f"CRLF: {x.count(b'\r\n') == x.count(b'\n')}"
            )
        )(c.get(f"/versions/{ventas}/export.csv", params={"profile": "excel_regional"}).content),
    )
    caso(
        "10.6",
        "Descargar el informe en PDF",
        "200 application/pdf %PDF-",
        lambda: (lambda r: f"{r.status_code} {r.headers['content-type']} {r.content[:5].decode()}")(
            c.get(f"/versions/{ventas}/report.pdf")
        ),
    )
    caso(
        "10.7",
        "Original de una versión que no existe",
        "404 VERSION_NOT_FOUND: Versión no encontrada.",
        lambda: dice(c.get(f"/versions/{uuid.UUID(int=0)}/original")),
    )
    ajeno = Cliente()
    ajeno.cuenta_verificada(servidor, "otra@example.com")
    caso(
        "10.8",
        "Original de otra cuenta",
        "404 VERSION_NOT_FOUND: Versión no encontrada.",
        lambda: dice(ajeno.get(f"/versions/{ventas}/original")),
    )
    return filas
