"""Entorno aislado de las pruebas deterministas.

Cada servidor usa una base de datos nueva, un almacén de archivos nuevo y un buzón de correo nuevo, y
nunca llama a la IA real (sin clave, sin coste y sin red). Hay dos modos:

- `disabled`: sin IA; deciden las reglas y la estadística;
- `fake`: la IA simulada del proyecto, un doble con respuestas fijas que recorre el mismo camino que la
  real (propuesta, validación, juicio y narrativa) pero no razona.

Nunca toca la base de desarrollo: sólo crea y borra bases cuyo nombre empieza por
`dataflow_determinismo_`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Literal

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
API_DIR = RAIZ / "apps" / "api"
TRABAJO = RAIZ / ".data" / "determinismo"
PUERTO = int(os.environ.get("DETERMINISMO_PUERTO", "8030"))
URL = f"http://127.0.0.1:{PUERTO}"
SERVIDOR_BD = os.environ.get(
    "DETERMINISMO_DATABASE_URL",
    "postgresql+psycopg://dataflow:dataflow_local@127.0.0.1:55432/postgres",
)
PREFIJO = "dataflow_determinismo_"
CLAVE = "Clave-Determinista-2026"  # sólo existe en la base temporal de cada pasada


def base_nueva(nombre: str) -> str:
    """Crea vacía la base `nombre` (borra la de una ejecución anterior) y devuelve su URL."""
    if not re.fullmatch(PREFIJO + r"[a-z0-9]+", nombre):
        raise SystemExit(f"Nombre de base no permitido: {nombre}")
    engine = create_engine(
        make_url(SERVIDOR_BD), isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 5}
    )
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{nombre}"'))
    finally:
        engine.dispose()
    return make_url(SERVIDOR_BD).set(database=nombre).render_as_string(hide_password=False)


def borrar_base(nombre: str) -> None:
    if not re.fullmatch(PREFIJO + r"[a-z0-9]+", nombre):
        raise SystemExit(f"Nombre de base no permitido: {nombre}")
    engine = create_engine(make_url(SERVIDOR_BD), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
    finally:
        engine.dispose()


class Servidor:
    """API y worker reales en un proceso aparte, con toda su configuración explícita."""

    def __init__(self, pasada: int, ia: Literal["disabled", "fake"]) -> None:
        self.ia = ia
        self.nombre = f"{PREFIJO}p{pasada}{ia}"
        self.carpeta = TRABAJO / f"p{pasada}-{ia}"
        self.buzon = self.carpeta / "buzon"
        self.proceso: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> Servidor:
        try:
            httpx.get(f"{URL}/health/live", timeout=2)
        except httpx.HTTPError:
            pass
        else:
            raise SystemExit(f"El puerto {PUERTO} está ocupado (DETERMINISMO_PUERTO lo cambia).")
        shutil.rmtree(self.carpeta, ignore_errors=True)
        self.buzon.mkdir(parents=True)
        # Ninguna variable DATAFLOW_* de quien ejecuta: el resultado no depende de su equipo.
        env = {k: v for k, v in os.environ.items() if not k.startswith("DATAFLOW_")}
        env |= {
            "PYTHONUTF8": "1",
            "DATAFLOW_DATABASE_URL": base_nueva(self.nombre),
            "DATAFLOW_STORAGE_PATH": str(self.carpeta / "objetos"),
            "DATAFLOW_ALLOWED_ORIGINS": json.dumps([URL]),
            "DATAFLOW_AI_PROVIDER": self.ia,
            "DATAFLOW_EMAIL_PROVIDER": "outbox",
            "DATAFLOW_EMAIL_VERIFICATION": "required",
            "DATAFLOW_EMAIL_OUTBOX_PATH": str(self.buzon),
            "DATAFLOW_EMAIL_FROM": "DataFlow AI <no-responder@example.com>",
        }
        self.registro = (self.carpeta / "servidor.log").open("wb")
        # Desde la carpeta de trabajo: así tampoco se lee un `.env` local de apps/api.
        self.proceso = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "dataflow.bootstrap.run",
                "--port",
                str(PUERTO),
                "--with-worker",
            ],
            cwd=self.carpeta,
            env=env,
            stdout=self.registro,
            stderr=subprocess.STDOUT,
        )
        limite = time.time() + 120
        while time.time() < limite:
            if self.proceso.poll() is not None:
                break
            try:
                if httpx.get(f"{URL}/health/ready", timeout=3).status_code == 200:
                    return self
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        self.__exit__()
        cola = (self.carpeta / "servidor.log").read_text(encoding="utf-8", errors="replace")[-2000:]
        raise SystemExit(f"La API no arrancó:\n{cola}")

    def __exit__(self, *_: object) -> None:
        if self.proceso and self.proceso.poll() is None:
            if sys.platform == "win32":  # también el worker y sus subprocesos
                subprocess.run(
                    ["taskkill", "/PID", str(self.proceso.pid), "/T", "/F"], capture_output=True
                )
            else:
                self.proceso.terminate()
            self.proceso.wait(timeout=20)
        self.registro.close()
        borrar_base(self.nombre)

    def codigo(self, correo: str) -> str:
        """Último código de 6 dígitos enviado a `correo` (se lee del buzón en disco)."""
        limite = time.time() + 20
        while time.time() < limite:
            for ruta in sorted(self.buzon.glob("*.json"), reverse=True):
                datos = json.loads(ruta.read_text(encoding="utf-8"))
                if datos["to"].lower() == correo.lower():
                    hallado = re.search(r"\b(\d{6})\b", datos["text"])
                    if hallado:
                        return hallado.group(1)
            time.sleep(0.2)
        raise TimeoutError(f"No llegó ningún código para {correo}")


class Cliente:
    """Navegador mínimo: cookie de sesión, token CSRF, Origin e Idempotency-Key."""

    def __init__(self) -> None:
        self.http = httpx.Client(base_url=f"{URL}/api/v1", timeout=300, headers={"Origin": URL})
        self.csrf = ""

    def pedir(self, metodo: str, ruta: str, **kw: Any) -> httpx.Response:
        cabeceras = {"X-CSRF-Token": self.csrf} if self.csrf else {}
        if metodo != "GET":
            cabeceras["Idempotency-Key"] = str(uuid.uuid4())
        cabeceras |= kw.pop("headers", {})
        r = self.http.request(metodo, ruta, headers=cabeceras, **kw)
        if ruta.startswith("/auth/") and r.status_code in (200, 201) and r.content:
            self.csrf = r.json().get("csrf_token", self.csrf)
        return r

    def get(self, ruta: str, **kw: Any) -> httpx.Response:
        return self.pedir("GET", ruta, **kw)

    def post(self, ruta: str, **kw: Any) -> httpx.Response:
        return self.pedir("POST", ruta, **kw)

    def registrar(self, correo: str, nombre: str = "Prueba", clave: str = CLAVE) -> httpx.Response:
        return self.post(
            "/auth/register", json={"name": nombre, "email": correo, "password": clave}
        )

    def cuenta_verificada(self, servidor: Servidor, correo: str) -> None:
        assert self.registrar(correo).status_code == 201
        r = self.post("/auth/email-verification", json={"code": servidor.codigo(correo)})
        assert r.status_code == 200, r.text

    def proyecto(self, nombre: str) -> str:
        r = self.post("/projects", json={"name": nombre})
        assert r.status_code == 201, r.text
        return str(r.json()["id"])

    def subir(self, proyecto: str, nombre: str, contenido: bytes) -> httpx.Response:
        tipos = {
            "csv": ("imports", "text/csv"),
            "xlsx": (
                "imports/xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            "pdf": ("imports/pdf", "application/pdf"),
        }
        ruta, tipo = tipos.get(nombre.rsplit(".", 1)[-1], tipos["csv"])
        return self.post(
            f"/projects/{proyecto}/{ruta}",
            params={"file_name": nombre},
            content=contenido,
            headers={"Content-Type": tipo},
        )

    def esperar(self, version: str, segundos: int = 300) -> dict[str, Any]:
        """Espera a que terminen todas las etapas del análisis."""
        limite = time.time() + segundos
        while time.time() < limite:
            progreso: dict[str, Any] = self.get(f"/versions/{version}/progress").json()
            if progreso["complete"]:
                return progreso
            time.sleep(0.5)
        raise TimeoutError(f"El análisis no terminó: {progreso}")
