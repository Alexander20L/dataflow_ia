"""Retoma la carga ya enviada: espera el análisis y guarda la forma de cada respuesta."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import OUT, Api, account, wait_complete  # noqa: E402

VID = sys.argv[1]
api = Api()
print("login", api.login(*account()).status_code)
g, secs = wait_complete(api, VID)
print("completo:", g.get("complete"), round(secs), "s")
pid = api.get(f"/versions/{VID}").json().get("project_id")
json.dump({"project": pid, "version": VID, "progress": g}, open(os.path.join(OUT, "estado.json"), "w"), indent=1)
shapes = {}
for path in ["", "/inspection", "/comprehension", "/investigation", "/exploration", "/dashboard", "/report",
             "/report/review", "/report/history", "/executions", "/lineage", "/reading"]:
    rr = api.get(f"/versions/{VID}{path}")
    body = rr.json() if rr.headers.get("content-type", "").startswith("application/json") else None
    shapes[path or "/"] = {"status": rr.status_code, "keys": list(body.keys()) if isinstance(body, dict) else type(body).__name__}
    name = (path or "/version").strip("/").replace("/", "_")
    json.dump(body, open(os.path.join(OUT, f"resp_{name}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(shapes, indent=1, ensure_ascii=False))
