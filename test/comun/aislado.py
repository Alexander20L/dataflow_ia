"""Instancia propia de DataFlow AI para una sola prueba: base, almacén, API y workers nuevos.

La usan las pruebas que detienen procesos a propósito o cargan mucho el sistema (CN-15 a CN-18): así
no afectan a otras. Reutiliza el entorno de `test/determinismo` (IA simulada o sin IA, sin red) y borra
al terminar sólo la base temporal que creó (`dataflow_determinismo_…`).

El puerto se fija con DETERMINISMO_PUERTO antes de importar este módulo.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "determinismo"))
import entorno  # noqa: E402
from analisis import RESULTADOS, texto_pdf  # noqa: E402
from entorno import Cliente  # noqa: E402
from normalizar import neutralizar  # noqa: E402

__all__ = ["Caso", "Cliente", "Instancia", "extraer", "normalizado"]


class Caso:
    """Acumula los casos y escribe resultados.csv y metricas.json junto a la prueba."""

    def __init__(self, prueba: str, carpeta: Path) -> None:
        self.prueba, self.carpeta = prueba, carpeta
        self.filas: list[dict[str, Any]] = []

    def __call__(self, ident: str, que: str, esperado: str, obtenido: Any, resultado: bool | str) -> None:
        r = resultado if isinstance(resultado, str) else "PASA" if resultado else "FALLA"
        self.filas.append(
            {"caso": ident, "descripcion": que, "esperado": esperado, "obtenido": str(obtenido), "resultado": r}
        )  # fmt: skip
        print(f"{ident:5} {que[:70]:70} {str(obtenido)[:70]:70} {r}", flush=True)

    def cerrar(self, **mas: Any) -> None:
        from cliente import guardar_csv, guardar_json

        total = len(self.filas)
        pasan = sum(f["resultado"] == "PASA" for f in self.filas)
        estados = {f["resultado"] for f in self.filas}
        veredicto = "FALLA" if "FALLA" in estados else "OBSERVADO" if "OBSERVADO" in estados else "PASA"
        guardar_csv(self.carpeta / "resultados.csv", self.filas)
        guardar_json(
            self.carpeta / "metricas.json",
            {"prueba": self.prueba, "fecha": datetime.now(UTC).date().isoformat(), "casos": total, "casos_que_pasan": pasan}
            | mas
            | {"veredicto": veredicto},
        )  # fmt: skip
        print(f"{self.prueba}: {pasan}/{total} · {veredicto}")


def matar(proceso: subprocess.Popen[bytes]) -> None:
    """Corte brusco del proceso y de sus hijos, como un fallo del equipo (no un cierre ordenado)."""
    if proceso.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(proceso.pid), "/T", "/F"], capture_output=True)
        else:
            proceso.kill()
        proceso.wait(timeout=20)


class Instancia:
    def __init__(self, nombre: str, *, puerto: int | None = None, ia: str = "fake", url_bd: str | None = None,
                 objetos: Path | None = None, workers: int = 1) -> None:  # fmt: skip
        self.puerto = puerto or entorno.PUERTO
        self.url = f"http://127.0.0.1:{self.puerto}"
        self.base = None if url_bd else f"{entorno.PREFIJO}{nombre}"
        self.carpeta = entorno.TRABAJO / nombre
        shutil.rmtree(self.carpeta, ignore_errors=True)
        self.buzon = self.carpeta / "buzon"
        self.buzon.mkdir(parents=True)
        self.objetos = objetos or self.carpeta / "objetos"
        self.url_bd = url_bd or entorno.base_nueva(str(self.base))
        self.n_workers = workers
        self.workers: list[subprocess.Popen[bytes]] = []
        self.api: subprocess.Popen[bytes] | None = None
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("DATAFLOW_")} | {
            "PYTHONUTF8": "1",
            "DATAFLOW_DATABASE_URL": self.url_bd,
            "DATAFLOW_STORAGE_PATH": str(self.objetos),
            "DATAFLOW_ALLOWED_ORIGINS": json.dumps([self.url]),
            "DATAFLOW_AI_PROVIDER": ia,
            "DATAFLOW_EMAIL_PROVIDER": "outbox",
            "DATAFLOW_EMAIL_VERIFICATION": "required",
            "DATAFLOW_EMAIL_OUTBOX_PATH": str(self.buzon),
            "DATAFLOW_EMAIL_FROM": "DataFlow AI <no-responder@example.com>",
            # Plazo corto: un trabajo interrumpido se retoma a los 120 s (el mínimo) y no a los 330 s.
            "DATAFLOW_PROCESSING_TIMEOUT_SECONDS": "60",
            "DATAFLOW_AI_JOB_TIMEOUT_SECONDS": "60",
        }

    def __enter__(self) -> Instancia:
        try:
            self.arrancar_api()
            self.arrancar_workers()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        for p in [*self.workers, *([self.api] if self.api else [])]:
            matar(p)
        if self.base:
            entorno.borrar_base(self.base)

    def proceso(self, *args: str) -> subprocess.Popen[bytes]:
        with (self.carpeta / "servidor.log").open("ab") as registro:
            return subprocess.Popen(
                [sys.executable, "-m", *args], cwd=self.carpeta, env=self.env, stdout=registro, stderr=subprocess.STDOUT
            )  # fmt: skip

    def arrancar_api(self) -> None:
        self.api = self.proceso("dataflow.bootstrap.run", "--port", str(self.puerto))
        limite = time.time() + 120
        while time.time() < limite and self.api.poll() is None:
            try:
                if httpx.get(f"{self.url}/health/ready", timeout=3).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        raise SystemExit((self.carpeta / "servidor.log").read_text(encoding="utf-8", errors="replace")[-2000:])

    def arrancar_workers(self) -> None:
        self.workers = [self.proceso("dataflow.bootstrap.worker") for _ in range(self.n_workers)]

    def matar_workers(self) -> None:
        for p in self.workers:
            matar(p)
        self.workers = []

    def cliente(self) -> Cliente:
        c = Cliente()
        c.http = httpx.Client(base_url=f"{self.url}/api/v1", timeout=300, headers={"Origin": self.url})
        return c

    def codigo(self, correo: str) -> str:
        return entorno.Servidor.codigo(self, correo)  # type: ignore[arg-type]

    def cuenta(self, correo: str) -> Cliente:
        c = self.cliente()
        c.cuenta_verificada(self, correo)  # type: ignore[arg-type]
        return c

    def sql(self, consulta: str) -> list[tuple[Any, ...]]:
        """Consulta de sólo lectura sobre la base de la instancia, para las evidencias."""
        from sqlalchemy import create_engine, text

        engine = create_engine(self.url_bd)
        try:
            with engine.connect() as con:
                con.execute(text("SET TRANSACTION READ ONLY"))
                return [tuple(f) for f in con.execute(text(consulta))]
        finally:
            engine.dispose()


def extraer(c: Cliente, version: str) -> dict[str, Any]:
    """Todo lo publicado de una versión, tal cual, por la API."""
    crudo: dict[str, Any] = {}
    for parte in RESULTADOS:
        r = c.get(f"/versions/{version}/{parte}")
        assert r.status_code == 200, f"{parte}: {r.text}"
        crudo[parte] = r.json()
    return crudo


def normalizado(c: Cliente, version: str) -> dict[str, Any]:
    """Lo publicado sin los identificadores y fechas propios de cada ejecución (ver normalizar.py)."""
    crudo = extraer(c, version)
    crudo["pdf"] = texto_pdf(c.get(f"/versions/{version}/report.pdf").content, crudo)
    salida = neutralizar(crudo)
    salida["pdf"] = sorted(set(salida["pdf"].split()))
    return dict(salida)
