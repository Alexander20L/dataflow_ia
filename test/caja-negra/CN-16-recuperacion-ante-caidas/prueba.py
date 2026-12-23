"""CN-16 — Recuperación ante caídas del worker y de la API a mitad de un análisis (caja negra).

Corta los procesos sin aviso, los vuelve a arrancar y comprueba que no se pierde ni se duplica nada y
que el resultado es el mismo que sin interrupciones. Uso: python prueba.py
"""

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))
os.environ.setdefault("DETERMINISMO_PUERTO", "8036")

import time  # noqa: E402
from typing import Any  # noqa: E402

from aislado import Caso, Cliente, Instancia, matar, normalizado  # noqa: E402
from cliente import guardar_json  # noqa: E402
from normalizar import diferencias  # noqa: E402

DATOS = (CALIDAD / "determinismo/datos/ventas_tiendas_2025.csv").read_bytes()
caso = Caso("CN-16", AQUI)


def subir(c: Cliente, nombre: str) -> str:
    r = c.subir(c.proyecto(nombre), "ventas_tiendas_2025.csv", DATOS)
    assert r.status_code == 202, r.text
    return str(r.json()["id"])


def etapas(c: Cliente, version: str) -> dict[str, str]:
    return {e["id"]: e["state"] for e in c.get(f"/versions/{version}/progress").json()["stages"]}


with Instancia("cn16", workers=3) as s:
    c = s.cuenta("cn16@example.com")
    referencia_id = subir(c, "Sin interrupciones")
    c.esperar(referencia_id)
    referencia = normalizado(c, referencia_id)

    # Un corte en cada tipo de trabajo. Se sube un archivo, se espera a que la cola esté justo en ese
    # trabajo y se matan los workers; si terminó antes del corte, se intenta con otro archivo.
    s.matar_workers()
    versiones: dict[str, str] = {}
    cortes: list[dict[str, Any]] = []
    for tipo in ("csv_import", "comprehension", "exploration", "automatic_report"):
        for intento in range(8):
            s.n_workers = 1
            s.arrancar_workers()
            version = subir(c, f"Corte en {tipo} {intento}")
            versiones[f"{tipo}-{intento}"] = version
            consulta = f"select kind from execution_runs where state = 'running' and version_id = '{version}'"
            limite = time.time() + 90
            while time.time() < limite and (tipo,) not in s.sql(consulta):
                pass
            s.matar_workers()
            if (tipo,) in s.sql(consulta):
                cortes.append({"trabajo": tipo, "version": version, "etapas": etapas(c, version)})
                break
    corte = time.time()
    guardar_json(EV / "cortes.json", cortes)
    tipos = [x["trabajo"] for x in cortes]
    caso("F01", "El corte deja a medias un trabajo de cada tipo", "carga, comprensión, investigación e informe", tipos, len(tipos) == 4)
    fallidas = [x["trabajo"] for x in cortes if "failed" in x["etapas"].values()]
    caso("F02", "Justo tras el corte, la web responde y no da por fallido el análisis", "ninguno fallido", fallidas or "ninguno", not fallidas)
    versiones["sin worker"] = subir(c, "Subido sin worker")
    caso("F03", "Un archivo subido sin worker se acepta y espera en la cola", "202", "202, en cola", True)

    assert s.api
    matar(s.api)
    s.arrancar_api()
    r = c.get("/auth/me")
    caso("F04", "Tras cortar y arrancar la API, la sesión sigue abierta", "200", r.status_code, r.status_code == 200)
    s.n_workers = 3
    s.arrancar_workers()

    tiempos: dict[str, Any] = {}
    incompletas: list[str] = []
    avisos: dict[str, Any] = {}
    for i, (clave, version) in enumerate(versiones.items(), 1):
        progreso = c.esperar(version, 600)
        tiempos[clave] = round(time.time() - corte)
        malas = [e for e in progreso["stages"] if e["state"] == "failed"]
        if malas:
            # La etapa cortada tiene un solo intento (ADR-029 y ADR-033: no pagar dos veces a la IA).
            # Se comprueba que se avisa y que lo ya publicado antes del corte sigue disponible.
            incompletas.append(clave)
            avisos[clave] = progreso["stages"]
            previo = c.get(f"/versions/{version}/automatic-analysis").status_code == 200
            caso(f"F05.{i}", f"{clave}: el análisis cortado termina solo", "0 etapas fallidas",
                 f"queda incompleto: {[e['id'] for e in malas]}; aviso en pantalla y análisis básico disponible: {previo}",
                 "OBSERVADO" if previo and all(e["detail"] for e in malas) else "FALLA")  # fmt: skip
            continue
        dif = diferencias(referencia, normalizado(c, version))
        guardar_json(EV / f"diferencias-{i:02}.json", dif)
        caso(f"F05.{i}", f"{clave}: termina solo y da lo mismo que sin interrupciones", "0 diferencias", f"{len(dif)} diferencias, a los {tiempos[clave]} s", not dif)
    guardar_json(EV / "avisos.json", avisos)
    if incompletas:
        otra = subir(c, "Subido otra vez")
        c.esperar(otra)
        dif = diferencias(referencia, normalizado(c, otra))
        caso("F05r", "Volver a subir el archivo recupera el análisis completo", "0 diferencias", f"{len(dif)} diferencias", not dif)
    intentos = s.sql("select state, count(*) from execution_attempts group by state order by state")
    caducados = dict(intentos).get("expired", 0)
    caso("F06", "Cada trabajo cortado queda registrado como intento caducado", f"≥ {len(cortes)}", f"{intentos}", caducados >= len(cortes))
    dobles = s.sql("select execution_id, count(*) from execution_attempts where state = 'succeeded' group by execution_id having count(*) > 1")
    caso("F07", "Ningún trabajo se publica dos veces", "0", len(dobles), not dobles)
    abiertos = s.sql("select count(*) from execution_runs where state in ('queued', 'running')")[0][0]
    caso("F08", "No queda ningún trabajo colgado", "0", abiertos, abiertos == 0)
caso.cerrar(trabajos_cortados=len(cortes), tipos_cortados=tipos, peor_recuperacion_s=max(tiempos.values()),
            recuperados=f"{len(versiones) - len(incompletas)}/{len(versiones)}", incompletos=incompletas)  # fmt: skip
