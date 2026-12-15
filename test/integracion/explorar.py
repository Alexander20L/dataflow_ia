"""Paso previo: crea la cuenta y el proyecto de integración, sube el CSV y espera el análisis.
Guarda los identificadores en estado.json y la forma de cada respuesta para diseñar los casos."""

import csv
import io
import json
import os
import random
import secrets
import time
import uuid

import httpx

OUT = os.path.dirname(os.path.abspath(__file__))
API = "http://127.0.0.1:8000/api/v1"


def make_csv() -> bytes:
    rnd = random.Random(2026)
    regions = ["Norte", "Sur", "Centro", "Este"]
    products = ["Laptop", "Monitor", "Teclado", "Mouse", "Impresora"]
    channels = ["Tienda", "Web"]
    price = {"Laptop": 2500, "Monitor": 700, "Teclado": 90, "Mouse": 45, "Impresora": 600}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id_venta", "fecha", "region", "producto", "canal", "unidades", "importe"])
    for i in range(1, 601):
        month = 1 + (i - 1) // 50
        day = 1 + rnd.randrange(28)
        p = rnd.choice(products)
        r = rnd.choices(regions, weights=[4, 2, 3, 1])[0]
        c = rnd.choice(channels)
        u = rnd.randint(1, 6) + (2 if c == "Web" else 0)
        w.writerow([f"V{i:04d}", f"2026-{month:02d}-{day:02d}", r, p, c, u, round(u * price[p] * rnd.uniform(0.9, 1.1), 2)])
    return buf.getvalue().encode()


def main() -> None:
    data = make_csv()
    open(os.path.join(OUT, "ventas_integracion.csv"), "wb").write(data)
    c = httpx.Client(base_url=API, timeout=60, headers={"Origin": "http://localhost:3002"})
    email = f"integracion-{secrets.token_hex(3)}@example.com"
    password = "Integracion-" + secrets.token_urlsafe(9)
    r = c.post("/auth/register", json={"name": "Prueba Integración", "email": email, "password": password})
    r.raise_for_status()
    csrf = r.json()["csrf_token"]
    h = {"X-CSRF-Token": csrf}
    open(os.path.join(OUT, "cuenta.txt"), "w").write(f"{email} {password}\n")
    pr = c.post("/projects", json={"name": "Integración · ventas", "file_name": "ventas_integracion.csv"}, headers={**h, "Idempotency-Key": str(uuid.uuid4())})
    print("proyecto", pr.status_code, pr.text[:200])
    pid = pr.json()["id"]
    t0 = time.time()
    up = c.post(f"/projects/{pid}/imports", params={"file_name": "ventas_integracion.csv"}, content=data,
                headers={**h, "Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())})
    print("carga", up.status_code, up.text[:300])
    vid = up.json()["id"]
    last = None
    while time.time() - t0 < 900:
        g = c.get(f"/versions/{vid}/progress").json()
        states = [(s["id"], s["state"]) for s in g["stages"]]
        if states != last:
            print(round(time.time() - t0), states)
            last = states
        if g["complete"]:
            break
        time.sleep(5)
    print("completo en", round(time.time() - t0), "s")
    json.dump({"project": pid, "version": vid, "csrf": csrf, "seconds": round(time.time() - t0),
               "progress": g}, open(os.path.join(OUT, "estado.json"), "w"), indent=1)
    shapes = {}
    for path in ["inspection", "comprehension", "investigation", "exploration", "dashboard", "report", "report/review", "report/history", "executions", "lineage", "reading"]:
        rr = c.get(f"/versions/{vid}/{path}")
        body = rr.json() if rr.headers.get("content-type", "").startswith("application/json") else None
        shapes[path] = {"status": rr.status_code, "keys": list(body.keys()) if isinstance(body, dict) else type(body).__name__}
        json.dump(body, open(os.path.join(OUT, f"resp_{path.replace('/', '_')}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(shapes, indent=1, ensure_ascii=False))
    c.cookies.save = None


main()
