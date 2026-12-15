"""Generador de carga de DataFlow AI (asyncio + httpx). Uso: python cargar.py PC-01 [PC-02 ...]"""

import asyncio
import json
import os
import random
import subprocess
import sys
import threading
import time
import uuid

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultados")
os.makedirs(OUT, exist_ok=True)
API = "http://localhost:8000"
WEB = "http://localhost:3002"
ORIGIN = "http://localhost:3002"
DATOS = json.load(open(os.path.join(HERE, "datos.json"), encoding="utf-8"))
VERSIONS = [d["version"] for d in DATOS.values()]
PROJECTS = [d["project"] for d in DATOS.values()]
BIG = DATOS["pedidos_100k.csv"]["version"]

MIX = [  # (etiqueta, peso, ruta)
    ("auth/me", 1, lambda v, p: "/api/v1/auth/me"),
    ("projects", 1, lambda v, p: "/api/v1/projects"),
    ("versions", 1, lambda v, p: f"/api/v1/projects/{p}/versions"),
    ("progress", 1, lambda v, p: f"/api/v1/versions/{v}/progress"),
    ("dashboard", 2, lambda v, p: f"/api/v1/versions/{v}/dashboard"),
    ("inspection", 1, lambda v, p: f"/api/v1/versions/{v}/inspection"),
    ("comprehension", 1, lambda v, p: f"/api/v1/versions/{v}/comprehension"),
    ("report", 1, lambda v, p: f"/api/v1/versions/{v}/report"),
    ("preview", 1, lambda v, p: f"/api/v1/versions/{v}/preview?limit=50"),
]
WEIGHTED = [m for m in MIX for _ in range(m[1])]


def login(email: str, password: str) -> tuple[dict, str]:
    with httpx.Client(base_url=API, headers={"Origin": ORIGIN}, timeout=60) as c:
        r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        return dict(c.cookies), r.json()["csrf_token"]


def account(name: str = "cuenta.txt") -> tuple[str, str]:
    e, p = open(os.path.join(HERE, name), encoding="utf-8").read().split()[:2]
    return e, p


class Stats(threading.Thread):
    """Muestra CPU y memoria de los contenedores cada pocos segundos."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.samples: list[dict] = []
        self.stop = threading.Event()
        self.t0 = time.perf_counter()

    def run(self) -> None:
        while not self.stop.is_set():
            out = subprocess.run(
                ["docker", "stats", "--no-stream", "--format", "{{.Name}};{{.CPUPerc}};{{.MemUsage}}",
                 "dataflow-api-1", "dataflow-worker-1", "dataflow-postgres-1", "dataflow-web-1"],
                capture_output=True, text=True,
            ).stdout
            t = round(time.perf_counter() - self.t0, 1)
            for line in out.strip().splitlines():
                n, cpu, mem = line.split(";")
                used = mem.split("/")[0].strip()
                mb = float(used[:-3]) * (1024 if used.endswith("GiB") else 1) if used[-3:] in ("GiB", "MiB") else 0.0
                self.samples.append({"t": t, "c": n.replace("dataflow-", "").replace("-1", ""),
                                     "cpu": float(cpu.rstrip("%")), "mem_mb": round(mb, 1)})
            self.stop.wait(3)


async def user(uid, cookies, csrf, deadline, think, recs, t0, picker):
    async with httpx.AsyncClient(base_url=API, cookies=cookies, timeout=60,
                                 headers={"Origin": ORIGIN, "X-CSRF-Token": csrf}) as c:
        rnd = random.Random(uid)
        while time.perf_counter() < deadline:
            label, method, url, body = picker(rnd)
            s = time.perf_counter()
            try:
                r = await (c.post(url, json=body) if method == "POST" else c.get(url))
                st, size = r.status_code, len(r.content)
            except Exception as exc:  # noqa: BLE001
                st, size = f"EXC:{type(exc).__name__}", 0
            recs.append({"u": uid, "l": label, "t": round(s - t0, 3),
                         "ms": round((time.perf_counter() - s) * 1000, 1), "s": st, "b": size})
            if think:
                await asyncio.sleep(think * rnd.uniform(0.5, 1.5))


def mix_picker(rnd):
    label, _, f = rnd.choice(WEIGHTED)
    i = rnd.randrange(len(VERSIONS))
    return label, "GET", f(VERSIONS[i], PROJECTS[i]), None


FILTER_CACHE: dict = {}


def filter_picker(rnd):
    cats = FILTER_CACHE.get("cats") or []
    months = FILTER_CACHE.get("months") or []
    m = sorted(rnd.sample(months, 2)) if months and rnd.random() < 0.5 else [None, None]
    body = {"categories": [rnd.choice(cats)] if cats and rnd.random() < 0.7 else [],
            "period_from": m[0], "period_to": m[1]}
    return "dashboard/filter", "POST", f"/api/v1/versions/{BIG}/dashboard/filter", body


async def run_stages(stages, picker, cookies, csrf, think):
    """stages: lista de (usuarios, segundos). Los usuarios se añaden escalón a escalón."""
    recs: list[dict] = []
    t0 = time.perf_counter()
    marks = []
    tasks = []
    total = sum(s for _, s in stages)
    end = t0 + total
    started = 0
    elapsed = 0.0
    for users, secs in stages:
        marks.append({"desde": elapsed, "hasta": elapsed + secs, "usuarios": users})
        for k in range(started, users):
            tasks.append(asyncio.create_task(user(k, cookies, csrf, end, think, recs, t0, picker)))
        started = max(started, users)
        elapsed += secs
        await asyncio.sleep(max(0, t0 + elapsed - time.perf_counter()))
    await asyncio.gather(*tasks)
    return recs, marks


def save(name, meta, recs, stats, marks=None):
    json.dump({"meta": meta, "marks": marks or [], "recs": recs, "stats": stats},
              open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8"))
    ok = sum(1 for r in recs if r["s"] == 200)
    print(name, len(recs), "peticiones", ok, "OK", flush=True)


def scenario_load(name, stages, think, picker=mix_picker, note=""):
    cookies, csrf = login(*account())
    if picker is filter_picker and not FILTER_CACHE:
        with httpx.Client(base_url=API, cookies=cookies, headers={"Origin": ORIGIN, "X-CSRF-Token": csrf}) as c:
            d = c.get(f"/api/v1/versions/{BIG}/dashboard").json()
            f = d["dashboard"]["filters"]
            FILTER_CACHE["cats"] = [{"column": x["column"], "values": [v]} for x in f["dimensions"] for v in x["values"]]
            FILTER_CACHE["months"] = f["months"]
            print("filtros", len(FILTER_CACHE["cats"]), "dashboard", len(json.dumps(d)))
    st = Stats()
    st.start()
    recs, marks = asyncio.run(run_stages(stages, picker, cookies, csrf, think))
    st.stop.set()
    st.join()
    save(name, {"stages": stages, "think": think, "note": note}, recs, st.samples, marks)


async def uploads(n, body, file_name):
    cookies, csrf = login(*account())
    async with httpx.AsyncClient(base_url=API, cookies=cookies, timeout=300,
                                 headers={"Origin": ORIGIN, "X-CSRF-Token": csrf}) as c:
        r = await c.post("/api/v1/projects", json={"name": f"Carga simultánea {n}"},
                         headers={"Idempotency-Key": str(uuid.uuid4())})
        pid = r.json()["id"]
        t0 = time.perf_counter()

        async def one(i):
            s = time.perf_counter()
            r = await c.post(f"/api/v1/projects/{pid}/imports", params={"file_name": f"{i:02d}_{file_name}"},
                             content=body, headers={"Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())})
            accepted = time.perf_counter() - s
            if r.status_code not in (200, 201, 202):
                return {"i": i, "status": r.status_code, "code": r.json().get("code"), "accept_s": accepted}
            vid = r.json()["id"]
            first_running = None
            while True:
                p = (await c.get(f"/api/v1/versions/{vid}/progress")).json()
                states = [x["state"] for x in p["stages"]]
                if first_running is None and any(x not in ("pending", "queued", "waiting") for x in states):
                    first_running = time.perf_counter() - t0
                if p["complete"] or any(x == "failed" for x in states):
                    break
                await asyncio.sleep(1)
            return {"i": i, "status": r.status_code, "accept_s": round(accepted, 3),
                    "start_s": round(first_running or 0, 1), "end_s": round(time.perf_counter() - t0, 1),
                    "states": states}

        res = await asyncio.gather(*(one(i) for i in range(n)))
        return res, round(time.perf_counter() - t0, 1)


def scenario_uploads(name, n):
    body = open(os.path.join(HERE, "pedidos_100k.csv"), "rb").read()
    st = Stats()
    st.start()
    res, total = asyncio.run(uploads(n, body, "pedidos_100k.csv"))
    st.stop.set()
    st.join()
    json.dump({"meta": {"n": n, "bytes": len(body), "total_s": total}, "res": res, "stats": st.samples},
              open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8"))
    print(name, total, "s", [(r["i"], r["status"], r.get("end_s")) for r in res], flush=True)


async def logins(n, email, password):
    async with httpx.AsyncClient(base_url=API, timeout=60, headers={"Origin": ORIGIN}) as c:
        t0 = time.perf_counter()

        async def one(i):
            s = time.perf_counter()
            r = await c.post("/api/v1/auth/login", json={"email": email, "password": password})
            return {"i": i, "t": round(s - t0, 3), "ms": round((time.perf_counter() - s) * 1000, 1),
                    "s": r.status_code, "code": r.json().get("code") if r.status_code != 200 else None}

        return await asyncio.gather(*(one(i) for i in range(n)))


def scenario_login(name, n):
    acc = os.path.join(HERE, "cuenta_login.txt")
    if not os.path.exists(acc):
        import secrets

        email = f"carga-login-{uuid.uuid4().hex[:8]}@example.com"
        pw = secrets.token_urlsafe(18)
        open(acc, "w", encoding="utf-8", newline="\n").write(f"{email} {pw}\n")
        with httpx.Client(base_url=API, headers={"Origin": ORIGIN}, timeout=60) as c:
            r = c.post("/api/v1/auth/register", json={"email": email, "password": pw, "name": "Carga login"})
            assert r.status_code == 201, r.text
    email, pw = account("cuenta_login.txt")
    res = asyncio.run(logins(n, email, pw))
    json.dump({"meta": {"n": n, "prior_attempts": 1}, "recs": res},
              open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8"))
    print(name, sorted((r["s"], r["code"]) for r in res), flush=True)


def scenario_web(name, users, secs):
    pages = ["/login", "/register", "/"]

    async def go():
        recs: list[dict] = []
        t0 = time.perf_counter()
        end = t0 + secs

        async def u(k):
            async with httpx.AsyncClient(base_url=WEB, timeout=60, follow_redirects=True) as c:
                rnd = random.Random(k)
                while time.perf_counter() < end:
                    p = rnd.choice(pages)
                    s = time.perf_counter()
                    try:
                        r = await c.get(p)
                        st, b = r.status_code, len(r.content)
                    except Exception as exc:  # noqa: BLE001
                        st, b = f"EXC:{type(exc).__name__}", 0
                    recs.append({"u": k, "l": "web" + p, "t": round(s - t0, 3),
                                 "ms": round((time.perf_counter() - s) * 1000, 1), "s": st, "b": b})
                    await asyncio.sleep(rnd.uniform(0.5, 1.5))

        await asyncio.gather(*(u(k) for k in range(users)))
        return recs

    st = Stats()
    st.start()
    recs = asyncio.run(go())
    st.stop.set()
    st.join()
    save(name, {"stages": [[users, secs]], "think": 1.0}, recs, st.samples)


SCENARIOS = {
    "PC-01": lambda: scenario_load("PC-01", [(1, 60)], 0.0, note="línea base, un usuario sin pausa"),
    "PC-02": lambda: scenario_load("PC-02", [(10, 120)], 1.0, note="carga nominal"),
    "PC-03": lambda: scenario_load("PC-03", [(30, 120)], 1.0, note="carga alta"),
    "PC-04": lambda: scenario_load("PC-04", [(10, 45), (20, 45), (40, 45), (80, 45)], 0.0, note="estrés por escalones"),
    "PC-05": lambda: scenario_load("PC-05", [(5, 45), (10, 45), (20, 45)], 0.0, picker=filter_picker,
                                   note="filtros del dashboard sobre 100 000 filas"),
    "PC-04b": lambda: scenario_load("PC-04b", [(10, 45), (20, 45), (40, 45), (80, 45)], 0.0, note="repetición del estrés"),
    "PC-05a": lambda: scenario_load("PC-05a", [(1, 45)], 0.0, picker=filter_picker, note="un filtro cada vez"),
    "PC-06": lambda: scenario_uploads("PC-06", 10),
    "PC-07": lambda: scenario_login("PC-07", 20),
    "PC-08": lambda: scenario_load("PC-08", [(15, 600)], 1.0, note="resistencia 10 min"),
    "PC-09": lambda: scenario_web("PC-09", 20, 90),
}

if __name__ == "__main__":
    for s in sys.argv[1:]:
        print("==>", s, time.strftime("%H:%M:%S"), flush=True)
        SCENARIOS[s]()
