"""Utilidades compartidas: cliente HTTP con sesión, reintento ante cierres de conexión y consultas a la BD."""

import os
import subprocess
import time

import httpx

OUT = os.path.dirname(os.path.abspath(__file__))
API = "http://127.0.0.1:8000/api/v1"
ORIGIN = {"Origin": "http://localhost:3002"}


class Api:
    def __init__(self) -> None:
        self.c = httpx.Client(base_url=API, timeout=120, headers=ORIGIN,
                              transport=httpx.HTTPTransport(retries=3))
        self.csrf = ""

    def login(self, email: str, password: str) -> httpx.Response:
        r = self.req("POST", "/auth/login", json={"email": email, "password": password})
        if r.status_code == 200:
            self.csrf = r.json()["csrf_token"]
        return r

    def req(self, method: str, path: str, **kw) -> httpx.Response:
        headers = dict(kw.pop("headers", {}) or {})
        if method != "GET" and self.csrf:
            headers.setdefault("X-CSRF-Token", self.csrf)
        for attempt in range(4):
            try:
                return self.c.request(method, path, headers=headers, **kw)
            except (httpx.RemoteProtocolError, httpx.ReadError):
                time.sleep(1 + attempt)
        return self.c.request(method, path, headers=headers, **kw)

    def get(self, path: str, **kw) -> httpx.Response:
        return self.req("GET", path, **kw)

    def post(self, path: str, **kw) -> httpx.Response:
        return self.req("POST", path, **kw)


def account() -> tuple[str, str]:
    email, password = open(os.path.join(OUT, "cuenta.txt")).read().split()
    return email, password


def sql(query: str) -> list[list[str]]:
    """Consulta de sólo lectura a la base del entorno local (psql dentro del contenedor)."""
    out = subprocess.run(
        ["docker", "exec", "dataflow-postgres-1", "psql", "-U", "dataflow", "-d", "dataflow",
         "-At", "-F", "|", "-c", query],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    return [line.split("|") for line in out.strip().splitlines() if line]


def wait_complete(api: Api, vid: str, limit: int = 900) -> tuple[dict, float]:
    t0 = time.time()
    last = None
    g: dict = {}
    while time.time() - t0 < limit:
        g = api.get(f"/versions/{vid}/progress").json()
        states = [(s["id"], s["state"]) for s in g["stages"]]
        if states != last:
            print(round(time.time() - t0), states, flush=True)
            last = states
        if g["complete"]:
            break
        time.sleep(3)
    return g, time.time() - t0
