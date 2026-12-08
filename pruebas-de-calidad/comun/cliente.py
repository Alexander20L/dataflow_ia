"""Cliente HTTP común de las pruebas de caja negra.

Habla con DataFlow AI sólo por su interfaz pública (la web en el puerto 3020, que reenvía /api/v1 a la
API), como lo haría un navegador: cookie de sesión, token CSRF, cabecera Origin e Idempotency-Key.
Lee los códigos de verificación del buzón en disco de los servidores de prueba.
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

RAIZ = Path(__file__).resolve().parents[2]
WEB = os.environ.get("CALIDAD_WEB_URL", "http://127.0.0.1:3020")
ORIGEN = "http://127.0.0.1:3020"
BUZON = RAIZ / ".data/calidad-outbox"
CLAVE = "Prueba-Calidad-2026!"


def correo_unico(prefijo: str) -> str:
    return f"{prefijo}-{uuid.uuid4().hex[:10]}@example.com"


def codigo_del_buzon(correo: str, desde: float, asunto: str = "") -> str:
    """Último código de 6 dígitos enviado a `correo` después de `desde` (epoch)."""
    limite = time.time() + 20
    while time.time() < limite:
        candidatos = []
        for p in BUZON.glob("*.json"):
            if int(p.name.split("-")[0]) / 1e9 < desde:
                continue
            datos = json.loads(p.read_text(encoding="utf-8"))
            if datos["to"].lower() == correo.lower() and asunto.lower() in datos["subject"].lower():
                candidatos.append((p.name, datos))
        if candidatos:
            texto = sorted(candidatos)[-1][1]["text"]
            m = re.search(r"\b(\d{6})\b", texto)
            if m:
                return m.group(1)
        time.sleep(0.5)
    raise TimeoutError(f"No llegó ningún código para {correo}")


@dataclass
class Sesion:
    http: httpx.Client = field(default_factory=lambda: httpx.Client(base_url=WEB, timeout=120))
    csrf: str | None = None

    def cabeceras(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        h = {"Origin": ORIGEN}
        if self.csrf:
            h["X-CSRF-Token"] = self.csrf
        return {**h, **(extra or {})}

    def get(self, ruta: str, **kw: Any) -> httpx.Response:
        return self.http.get(f"/api/v1{ruta}", headers=self.cabeceras(kw.pop("headers", None)), **kw)

    def post(self, ruta: str, **kw: Any) -> httpx.Response:
        return self.http.post(f"/api/v1{ruta}", headers=self.cabeceras(kw.pop("headers", None)), **kw)

    def refrescar_csrf(self) -> None:
        r = self.get("/auth/me")
        if r.status_code == 200:
            self.csrf = r.json().get("csrf_token")

    # ---------------------------------------------------------------- identidad
    def registrar(self, correo: str, clave: str = CLAVE, nombre: str = "Tester Calidad",
                  verificar: bool = True) -> httpx.Response:
        desde = time.time()
        r = self.post("/auth/register", json={"name": nombre, "email": correo, "password": clave})
        if r.status_code == 201:
            self.refrescar_csrf()
            if verificar:
                codigo = codigo_del_buzon(correo, desde)
                v = self.post("/auth/email-verification", json={"code": codigo})
                assert v.status_code == 200, v.text
                self.refrescar_csrf()
        return r

    def entrar(self, correo: str, clave: str = CLAVE) -> httpx.Response:
        r = self.post("/auth/login", json={"email": correo, "password": clave})
        if r.status_code == 200:
            self.refrescar_csrf()
        return r

    # ---------------------------------------------------------------- proyectos y cargas
    def proyecto(self, nombre: str = "Proyecto de calidad") -> str:
        r = self.post("/projects", json={"name": nombre}, headers={"Idempotency-Key": str(uuid.uuid4())})
        assert r.status_code in (200, 201), r.text
        return str(r.json()["id"])

    def subir_csv(self, proyecto: str, nombre: str, contenido: bytes) -> httpx.Response:
        return self.post(f"/projects/{proyecto}/imports", params={"file_name": nombre},
                         content=contenido,
                         headers={"Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())})

    def subir_xlsx(self, proyecto: str, nombre: str, contenido: bytes) -> httpx.Response:
        tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return self.post(f"/projects/{proyecto}/imports/xlsx", params={"file_name": nombre},
                         content=contenido,
                         headers={"Content-Type": tipo, "Idempotency-Key": str(uuid.uuid4())})

    def esperar_version(self, version: str, segundos: int = 240) -> dict[str, Any]:
        """Espera a que la versión termine (todas sus etapas) o falle alguna etapa."""
        limite = time.time() + segundos
        progreso: dict[str, Any] = {}
        while time.time() < limite:
            progreso = self.get(f"/versions/{version}/progress").json()
            estados = [s["state"] for s in progreso.get("stages", [])]
            if progreso.get("complete") or "failed" in estados:
                return progreso
            time.sleep(2)
        return progreso


    def esperar_lectura(self, version: str, segundos: int = 240) -> dict[str, Any]:
        """Espera sólo a que la versión quede leída (succeeded) o falle; no a las etapas posteriores."""
        limite = time.time() + segundos
        datos: dict[str, Any] = {}
        while time.time() < limite:
            datos = self.get(f"/versions/{version}").json()
            if datos.get("state") in {"succeeded", "failed", "canceled"}:
                return datos
            time.sleep(1)
        return datos


def guardar_csv(ruta: Path, filas: list[dict[str, Any]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def guardar_json(ruta: Path, datos: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
