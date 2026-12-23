"""CN-18 — Peticiones simultáneas: nada se duplica ni se pisa (caja negra).

Uso: python prueba.py
"""

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))
os.environ.setdefault("DETERMINISMO_PUERTO", "8038")

import uuid  # noqa: E402
from collections import Counter  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from threading import Barrier  # noqa: E402
from typing import Any  # noqa: E402

import httpx  # noqa: E402
from aislado import Caso, Cliente, Instancia, normalizado  # noqa: E402
from cliente import guardar_json  # noqa: E402
from normalizar import diferencias  # noqa: E402

DATOS = (CALIDAD / "determinismo/datos/ventas_tiendas_2025.csv").read_bytes()
caso = Caso("CN-18", AQUI)


def a_la_vez(n: int, accion: Any) -> list[httpx.Response]:
    """Lanza n peticiones a la vez, cada una con su conexión; la barrera las alinea."""
    barrera = Barrier(n)

    def una(i: int) -> httpx.Response:
        barrera.wait()
        return accion(i)

    with ThreadPoolExecutor(n) as p:
        return list(p.map(una, range(n)))


def codigos(rs: list[httpx.Response]) -> dict[int, int]:
    return dict(sorted(Counter(r.status_code for r in rs).items()))


with Instancia("cn18", workers=3) as s:
    base = s.cuenta("cn18@example.com")
    clientes = [s.cliente() for _ in range(20)]
    for x in clientes:
        x.http.cookies.update(base.http.cookies)
        x.csrf = base.csrf

    def subir(c: Cliente, proyecto: str, clave: str, datos: bytes) -> httpx.Response:
        return c.post(f"/projects/{proyecto}/imports", params={"file_name": "ventas.csv"}, content=datos,
                      headers={"Content-Type": "text/csv", "Idempotency-Key": clave})  # fmt: skip

    # 1. Doble clic o reintento de red: 20 envíos iguales con la misma clave.
    proyecto, clave = base.proyecto("Reintentos"), str(uuid.uuid4())
    rs = a_la_vez(20, lambda i: subir(clientes[i], proyecto, clave, DATOS))
    ids = {r.json().get("id") for r in rs if r.status_code < 300}
    en_bd = s.sql(f"select count(*) from execution_runs where project_id = '{proyecto}' and kind = 'csv_import'")
    guardar_json(EV / "reintentos.json", [(r.status_code, r.text[:300]) for r in rs])
    caso("C01", "20 envíos simultáneos del mismo archivo con la misma clave", "una sola versión",
         f"{codigos(rs)}, {len(ids)} versión", len(ids) == 1)  # fmt: skip
    caso("C02", "Ninguno de esos envíos da error del servidor", "0", sum(r.status_code >= 500 for r in rs), all(r.status_code < 500 for r in rs))
    r = subir(base, proyecto, clave, DATOS + b"\n")
    caso("C03", "La misma clave con otro contenido se rechaza", "409", f"{r.status_code} {r.json().get('code')}", r.status_code == 409)

    # 2. Dos pestañas guardan a la vez partiendo de la misma revisión.
    ganadores, choques, otros, coherentes = 0, 0, 0, 0
    ediciones: list[dict[str, Any]] = []
    for ronda in range(5):
        p = base.post("/projects", json={"name": f"Edición {ronda}"}).json()
        rs = a_la_vez(10, lambda i, p=p: clientes[i].pedir("PATCH", f"/projects/{p['id']}",  # type: ignore[misc]
                      json={"name": f"Nombre {i}", "description": "", "expected_revision": p["revision"]}))  # fmt: skip
        ganadores += sum(r.status_code == 200 for r in rs)
        choques += sum(r.status_code == 409 for r in rs)
        otros += sum(r.status_code not in (200, 409) for r in rs)
        final = base.get(f"/projects/{p['id']}").json()["name"]
        ediciones.append({"respuestas": [(r.status_code, r.json().get("code")) for r in rs], "final": final})
        coherentes += [r.json()["name"] for r in rs if r.status_code == 200] == [final]
    caso("C04", "5 rondas de 10 ediciones simultáneas: sólo una gana", "5 guardadas y 45 rechazadas (409)",
         f"{ganadores} guardadas, {choques} con 409, {otros} con otro código", (ganadores, choques, otros) == (5, 45, 0))  # fmt: skip
    guardar_json(EV / "ediciones.json", ediciones)
    caso("C04b", "El nombre guardado es el de la única edición aceptada", "5/5", f"{coherentes}/5", coherentes == 5)

    # 3. Registro simultáneo con el mismo correo.
    rs = a_la_vez(8, lambda i: s.cliente().registrar("repetido@example.com"))
    n = s.sql("select count(*) from identity_users where email = 'repetido@example.com'")[0][0]
    caso("C05", "8 registros simultáneos con el mismo correo", "1 cuenta y 0 errores 5xx", f"{codigos(rs)}, {n} cuenta",
         n == 1 and all(r.status_code < 500 for r in rs))  # fmt: skip

    # 4. Tres workers y diez análisis a la vez.
    rs = a_la_vez(10, lambda i: clientes[i].subir(clientes[i].proyecto(f"Paralelo {i}"), "ventas_tiendas_2025.csv", DATOS))
    versiones = [str(r.json()["id"]) for r in rs if r.status_code == 202]
    caso("C06", "10 archivos subidos a la vez se aceptan", "10", len(versiones), len(versiones) == 10)
    malas = [e for v in versiones for e in base.esperar(v, 600)["stages"] if e["state"] in {"failed", "cancelled"}]
    primero = normalizado(base, versiones[0])
    dif = sum(bool(diferencias(primero, normalizado(base, v))) for v in versiones[1:])
    caso("C07", "Los diez terminan y sus resultados son idénticos entre sí", "0 distintos", f"{len(malas)} etapas fallidas, {dif} distintos", not malas and not dif)
    dobles = s.sql("select execution_id from execution_attempts group by execution_id having count(*) > 1")
    caso("C08", "Con tres workers, ningún trabajo se toma dos veces", "0", len(dobles), not dobles)
caso.cerrar(peticiones=20 + 1 + 50 + 8 + 10, workers=3)
