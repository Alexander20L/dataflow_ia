"""Prepara la cuenta y los datos de la prueba de carga (no imprime credenciales)."""

import json
import os
import secrets
import subprocess
import sys
import time
import uuid

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "C:/Users/alex_/Projects/dataflow-ai"
sys.path.insert(0, ROOT + "/apps/api/tests")
from reference_sales import reference_csv  # noqa: E402

API = "http://localhost:8000"
ORIGIN = "http://localhost:3002"
ACC = os.path.join(HERE, "cuenta.txt")


def synthetic_csv(rows: int) -> bytes:
    import random

    rnd = random.Random(42)
    regions = ["Norte", "Sur", "Este", "Oeste", "Centro"]
    products = [f"P{i:03d}" for i in range(40)]
    out = ["pedido,fecha,region,producto,cliente,unidades,precio,importe"]
    for i in range(rows):
        u = rnd.randint(1, 20)
        p = round(rnd.uniform(2, 300), 2)
        out.append(
            f"{i + 1},2025-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d},{rnd.choice(regions)},"
            f"{rnd.choice(products)},C{rnd.randint(1, 5000):05d},{u},{p:.2f},{u * p:.2f}"
        )
    return ("\n".join(out) + "\n").encode()


def main() -> None:
    if os.path.exists(ACC):
        email, password = open(ACC, encoding="utf-8").read().split()[:2]
        new = False
    else:
        email = f"carga-{uuid.uuid4().hex[:8]}@example.com"
        password = secrets.token_urlsafe(18)
        open(ACC, "w", encoding="utf-8", newline="\n").write(f"{email} {password}\n")
        new = True
    c = httpx.Client(base_url=API, headers={"Origin": ORIGIN}, timeout=120)
    if new:
        r = c.post("/api/v1/auth/register", json={"email": email, "password": password, "name": "Prueba de carga"})
        assert r.status_code == 201, r.text
        subprocess.run(
            ["docker", "exec", "dataflow-postgres-1", "psql", "-U", "dataflow", "-d", "dataflow", "-c",
             f"update identity_email_verifications set verified_at = now(), code_hash = null "
             f"where user_id = (select id from identity_users where email = '{email}')"],
            check=True, capture_output=True,
        )
    r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    csrf = r.json()["csrf_token"]
    c.headers["X-CSRF-Token"] = csrf
    datos = {}
    files = {"ventas_referencia.csv": reference_csv(), "pedidos_100k.csv": synthetic_csv(100_000)}
    for name, body in files.items():
        open(os.path.join(HERE, name), "wb").write(body)
        r = c.post("/api/v1/projects", json={"name": f"Carga · {name}"},
                   headers={"Idempotency-Key": str(uuid.uuid4())})
        assert r.status_code == 201, r.text
        pid = r.json()["id"]
        t0 = time.perf_counter()
        r = c.post(f"/api/v1/projects/{pid}/imports", params={"file_name": name}, content=body,
                   headers={"Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())})
        assert r.status_code in (200, 201, 202), r.text
        vid = r.json()["id"]
        while True:
            p = c.get(f"/api/v1/versions/{vid}/progress").json()
            if p["complete"]:
                break
            time.sleep(2)
        datos[name] = {"project": pid, "version": vid, "bytes": len(body),
                       "rows": body.count(b"\n") - 1, "pipeline_s": round(time.perf_counter() - t0, 1),
                       "stages": [(s.get("key") or s.get("stage"), s.get("state") or s.get("status")) for s in p["stages"]]}
        print(name, datos[name]["rows"], "filas", datos[name]["pipeline_s"], "s", datos[name]["stages"])
    json.dump(datos, open(os.path.join(HERE, "datos.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
