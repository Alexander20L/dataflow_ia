"""CN-17 — Copia de seguridad y restauración completas (caja negra).

Usa los mismos comandos que infrastructure/production/backup.sh y docs/operations/deployment.md
(pg_dump, pg_restore --clean --if-exists y tar), pero restaura en un PostgreSQL desechable de Docker:
no toca ninguna base existente. Uso: python prueba.py
"""

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))
os.environ.setdefault("DETERMINISMO_PUERTO", "8037")

import hashlib  # noqa: E402
import subprocess  # noqa: E402
import tarfile  # noqa: E402
import time  # noqa: E402
import uuid  # noqa: E402
from typing import Any  # noqa: E402

from aislado import Caso, Cliente, Instancia, extraer  # noqa: E402
from cliente import guardar_json  # noqa: E402
from entorno import CLAVE  # noqa: E402

DATOS = CALIDAD / "determinismo/datos"
ARCHIVOS = ["ventas_tiendas_2025.csv", "personal_rotacion.xlsx", "inventario_almacenes.pdf"]
CONTENEDOR = f"dataflow-cn17-{uuid.uuid4().hex[:8]}"
PUERTO_BD = 55437
CORREO = "cn17@example.com"
caso = Caso("CN-17", AQUI)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def docker(*args: str, entrada: bytes | None = None) -> bytes:
    r = subprocess.run(["docker", *args], input=entrada, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace")[-1500:])
    return r.stdout


def restaurar(copia: bytes) -> None:
    docker("exec", "-i", CONTENEDOR, "pg_restore", "-U", "dataflow", "-d", "dataflow", "--clean", "--if-exists", entrada=copia)


def tablas(s: Instancia) -> dict[str, int]:
    nombres = [f[0] for f in s.sql("select tablename from pg_tables where schemaname = 'public' order by 1")]
    return {t: s.sql(f'select count(*) from "{t}"')[0][0] for t in nombres}


def todo(c: Cliente, versiones: dict[str, str]) -> dict[str, Any]:
    """Lo que la persona ve y descarga, con sus identificadores: la copia debe conservarlos."""
    return {
        a: {"publicado": extraer(c, v)}
        | {r: sha(c.get(f"/versions/{v}/{r}").content) for r in ("original", "export.csv", "report.pdf")}
        for a, v in versiones.items()
    }


with Instancia("cn17", workers=3) as s:
    c = s.cuenta(CORREO)
    proyecto = c.proyecto("Antes de la copia")
    versiones = {}
    for archivo in ARCHIVOS:
        r = c.subir(proyecto, archivo, (DATOS / archivo).read_bytes())
        assert r.status_code == 202, r.text
        versiones[archivo] = str(r.json()["id"])
    for v in versiones.values():
        c.esperar(v)
    antes, filas_antes = todo(c, versiones), tablas(s)
    t = time.time()
    copia_bd = docker("exec", "dataflow-postgres-1", "pg_dump", "-U", "dataflow", "-d", str(s.base), "--format=custom")
    copia_objetos = s.carpeta / "objetos.tar.gz"
    with tarfile.open(copia_objetos, "w:gz") as tar:
        tar.add(s.objetos, arcname=".")
    segundos_copia = round(time.time() - t, 1)
    n_objetos = sum(p.is_file() for p in s.objetos.rglob("*"))
# Aquí la instancia original ya no existe: su base se borró y sus procesos se detuvieron.

try:
    docker("run", "--rm", "-d", "--name", CONTENEDOR, "-e", "POSTGRES_USER=dataflow", "-e", "POSTGRES_DB=dataflow",
           "-e", "POSTGRES_PASSWORD=cn17-local", "-p", f"127.0.0.1:{PUERTO_BD}:5432", "postgres:17-alpine")  # fmt: skip
    for _ in range(60):
        # Por TCP: el arranque inicial de la imagen sólo escucha en el socket local.
        if subprocess.run(["docker", "exec", CONTENEDOR, "pg_isready", "-h", "127.0.0.1", "-U", "dataflow"], capture_output=True).returncode == 0:
            break
        time.sleep(1)
    t = time.time()
    restaurar(copia_bd)
    destino = copia_objetos.parent / "objetos-restaurados"
    with tarfile.open(copia_objetos) as tar:
        tar.extractall(destino, filter="data")
    segundos_restauracion = round(time.time() - t, 1)
    url = f"postgresql+psycopg://dataflow:cn17-local@127.0.0.1:{PUERTO_BD}/dataflow"
    with Instancia("cn17r", puerto=8137, url_bd=url, objetos=destino, workers=2) as s2:
        filas_despues = tablas(s2)
        distintas = {t: (n, filas_despues.get(t)) for t, n in filas_antes.items() if filas_despues.get(t) != n}
        caso("B01", "Todas las tablas vuelven con las mismas filas", "0 tablas distintas",
             f"{len(filas_antes)} tablas, {sum(filas_antes.values())} filas, {len(distintas)} distintas", not distintas)  # fmt: skip
        c2 = s2.cliente()
        r = c2.post("/auth/login", json={"email": CORREO, "password": CLAVE})
        caso("B02", "La cuenta entra con su contraseña de siempre", "200", r.status_code, r.status_code == 200)
        despues = todo(c2, versiones)
        for i, a in enumerate(ARCHIVOS, 3):
            iguales = [k for k in antes[a] if antes[a][k] == despues[a][k]]
            caso(f"B0{i}", f"{a}: análisis, original, CSV e informe idénticos", "4/4", f"{len(iguales)}/4 {iguales}", len(iguales) == 4)
        guardar_json(EV / "huellas.json", {a: {k: (antes[a][k], despues[a][k]) for k in ("original", "export.csv", "report.pdf")} for a in ARCHIVOS})
        nueva = c2.subir(proyecto, "ventas_tiendas_2025.csv", (DATOS / "ventas_tiendas_2025.csv").read_bytes())
        p = c2.esperar(str(nueva.json()["id"]))
        estados = {e["id"]: e["state"] for e in p["stages"]}
        hechas = sum(e == "done" for e in estados.values())
        caso("B06", "El sistema restaurado analiza un archivo nuevo", "todas las etapas terminadas", f"{hechas}/{len(estados)} {estados}",
             hechas + sum(e == "skipped" for e in estados.values()) == len(estados) and hechas > 0)  # fmt: skip
    # Restauración sobre una base con cambios posteriores, como dice el manual: vuelve al día de la copia.
    restaurar(copia_bd)
    with Instancia("cn17s", puerto=8137, url_bd=url, objetos=destino, workers=1) as s3:
        otra = tablas(s3)
        distintas = {t: (n, otra.get(t)) for t, n in filas_antes.items() if otra.get(t) != n}
        c3 = s3.cliente()
        c3.post("/auth/login", json={"email": CORREO, "password": CLAVE})
        r = c3.get(f"/versions/{nueva.json()['id']}")
        caso("B07", "Restaurar encima de una base con cambios vuelve al momento de la copia", "0 tablas distintas; 404 en lo posterior",
             f"{len(distintas)} distintas; {r.status_code}", not distintas and r.status_code == 404)  # fmt: skip
finally:
    subprocess.run(["docker", "stop", CONTENEDOR], capture_output=True)  # --rm: se borra al detenerse
caso.cerrar(tablas=len(filas_antes), filas=sum(filas_antes.values()), objetos=n_objetos, copia_kib=len(copia_bd) // 1024,
            segundos_copia=segundos_copia, segundos_restauracion=segundos_restauracion)  # fmt: skip
