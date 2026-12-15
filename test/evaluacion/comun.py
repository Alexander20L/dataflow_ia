"""Base común de los experimentos de la sección 5: cliente de la API de medición (8011),
carga de CSV, espera del recorrido y tiempos por etapa desde la base de medición."""

import json
import secrets
import subprocess
import time
import uuid
from pathlib import Path

import httpx

API = "http://127.0.0.1:8011/api/v1"
ORIGIN = {"Origin": "http://127.0.0.1:8011"}
DB = "dataflow_bench_048"
OUT = Path(__file__).resolve().parent / "resultados"
OUT.mkdir(exist_ok=True)


class Cuenta:
    def __init__(self, nombre: str = "Evaluación") -> None:
        self.c = httpx.Client(base_url=API, timeout=600, headers=ORIGIN)
        r = self.c.post(
            "/auth/register",
            json={
                "name": nombre,
                "email": f"eval-{uuid.uuid4().hex[:12]}@example.com",
                "password": "Evaluacion-" + secrets.token_urlsafe(12),
            },
        )
        r.raise_for_status()
        self.h = {"X-CSRF-Token": r.json()["csrf_token"]}

    def proyecto(self, nombre: str) -> str:
        r = self.c.post(
            "/projects",
            json={"name": nombre[:80]},
            headers={**self.h, "Idempotency-Key": str(uuid.uuid4())},
        )
        r.raise_for_status()
        return str(r.json()["id"])

    def subir(self, pid: str, nombre: str, data: bytes) -> str:
        r = self.c.post(
            f"/projects/{pid}/imports",
            params={"file_name": nombre},
            content=data,
            headers={**self.h, "Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())},
        )
        r.raise_for_status()
        return str(r.json()["id"])

    def esperar(self, vid: str, limite: float = 3600) -> float:
        t0 = time.time()
        while time.time() - t0 < limite:
            g = self.c.get(f"/versions/{vid}/progress").json()
            if g.get("complete"):
                return time.time() - t0
            time.sleep(1)
        raise TimeoutError(vid)

    def get(self, path: str) -> dict:
        r = self.c.get(path)
        r.raise_for_status()
        return r.json()


def sql(q: str) -> list[list[str]]:
    out = subprocess.run(
        ["docker", "exec", "dataflow-postgres-1", "psql", "-U", "dataflow", "-d", DB,
         "-At", "-F", "|", "-c", q],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    return [line.split("|") for line in out.strip().splitlines() if line]


def etapas(vid: str) -> dict[str, float]:
    """Duración en segundos de cada trabajo (primer intento terminado) de una versión."""
    filas = sql(
        "select r.kind, extract(epoch from (a.finished_at - a.started_at)) "
        "from execution_runs r join execution_attempts a on a.execution_id = r.id "
        f"where r.version_id = '{vid}' and a.finished_at is not null order by a.started_at"
    )
    res: dict[str, float] = {}
    for kind, seg in filas:
        res[kind] = res.get(kind, 0.0) + float(seg)
    return res


def guardar(nombre: str, datos: object) -> None:
    (OUT / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
