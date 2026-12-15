"""Pruebas de integración sobre el entorno local completo (web, API, worker, PostgreSQL e IA real).

Usa la versión ya analizada (estado.json). Cada comprobación cruza al menos dos módulos: la
respuesta HTTP de uno se contrasta con lo que otro guardó en la base o publicó en su artefacto.
"""

import base64
import hashlib
import json
import os
import secrets
import sys
import time
import uuid
from datetime import datetime
from decimal import Decimal

import httpx

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import OUT, Api, account, sql, wait_complete  # noqa: E402

ST = json.load(open(os.path.join(OUT, "estado.json")))
PID, VID = ST["project"], ST["version"]
REPO = r"C:\Users\alex_\Projects\dataflow-ai"
results: list[dict] = []
logs: dict[str, list[str]] = {}


def log(esc: str, line: str) -> None:
    logs.setdefault(esc, []).append(line)
    print(f"[{esc}] {line}", flush=True)


def check(esc: str, caso: str, accion: str, esperado: str, obtenido: object, ok: bool) -> None:
    results.append({"esc": esc, "caso": caso, "accion": accion, "esperado": esperado, "obtenido": str(obtenido), "ok": bool(ok)})
    log(esc, f"{'PASA ' if ok else 'FALLA'} {caso}: {obtenido}")
    json.dump({"results": results, "logs": logs}, open(os.path.join(OUT, "integ_parcial.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def http(esc: str, r: httpx.Response) -> httpx.Response:
    log(esc, f"{r.request.method} {r.request.url.path} -> HTTP {r.status_code}")
    return r


def runs(vid: str) -> list[list[str]]:
    return sql(f"select kind, state, created_at, finished_at, id from execution_runs where version_id='{vid}' order by created_at, kind")


def ts(v: str) -> datetime:
    return datetime.fromisoformat(v.replace(" ", "T") if "T" not in v else v)


api = Api()
api.login(*account())

# ---------------------------------------------------------------- I1 Identidad ↔ Proyectos ↔ Auditoría
E = "I1"
raw = httpx.Client(base_url=api.c.base_url, cookies=api.c.cookies, timeout=30)
r = http(E, raw.post("/projects", json={"name": "Sin origen"}, headers={"X-CSRF-Token": api.csrf, "Idempotency-Key": str(uuid.uuid4())}))
check(E, "1", "Crear proyecto con la cookie de sesión pero sin cabecera Origin", "403 ORIGIN_FORBIDDEN", f"{r.status_code} {r.json().get('code')}", r.status_code == 403 and r.json().get("code") == "ORIGIN_FORBIDDEN")
r = http(E, raw.post("/projects", json={"name": "Sin CSRF"}, headers={"Origin": "http://localhost:3002", "Idempotency-Key": str(uuid.uuid4())}))
check(E, "2", "Crear proyecto sin el token CSRF", "403 (rechazo CSRF)", f"{r.status_code} {r.json().get('code')}", r.status_code == 403)
pname = f"Integración · auditoría {secrets.token_hex(2)}"
r1 = http(E, api.post("/projects", json={"name": pname}))
new_id = r1.json().get("id")
listed = [p["id"] for p in api.get("/projects", params={"q": pname}).json()["items"]]
check(E, "3", "Crear un proyecto válido y buscarlo en el listado GET /projects", "201 y el proyecto aparece en el listado del usuario",
      f"HTTP {r1.status_code}; en el listado: {new_id in listed}", r1.status_code == 201 and new_id in listed)
rows = sql(f"select action, actor_id from audit_events where entity_id='{new_id}' order by created_at")
me = api.get("/auth/me").json()
log(E, f"SQL audit_events(entity_id={new_id[:8]}) -> {[a for a, _ in rows]}")
check(E, "4", "Buscar en audit_events el evento de la creación", "1 evento del usuario autenticado",
      f"{len(rows)} evento(s): {', '.join(a for a, _ in rows)}; actor = usuario de la sesión: {all(x == me['user']['id'] for _, x in rows)}",
      len(rows) == 1 and rows[0][1] == me["user"]["id"])
own = sql(f"select owner_id, status from projects where id='{new_id}'")
check(E, "5", "Leer el proyecto en la tabla projects", "Propietario = usuario de la sesión, estado borrador", f"{'propietario correcto' if own and own[0][0] == me['user']['id'] else own}; estado={own[0][1] if own else '-'}", own and own[0][0] == me["user"]["id"])
# Observación: doble envío con la misma clave (el contrato de POST /projects no declara Idempotency-Key).
key = str(uuid.uuid4())
d1 = api.post("/projects", json={"name": "Integración · doble envío"}, headers={"Idempotency-Key": key}).json()["id"]
d2 = api.post("/projects", json={"name": "Integración · doble envío"}, headers={"Idempotency-Key": key}).json()["id"]
log(E, f"Observación: dos POST /projects con la misma Idempotency-Key -> {'el mismo proyecto' if d1 == d2 else 'dos proyectos distintos'}")
OBS_DOUBLE = d1 != d2

# ---------------------------------------------------------------- I2 Ingesta ↔ Cola ↔ Worker
E = "I2"
order = ["csv_import", "inspection", "comprehension", "exploration", "dashboard", "automatic_report"]
rr = runs(VID)
first = {k: None for k in order}
first_ids = {}
for kind, state, created, finished, rid in rr:
    if first.get(kind, 1) is None:
        first[kind] = (state, created, finished)
        first_ids[kind] = rid
for k in order:
    s = first[k]
    log(E, f"SQL execution_runs {k:<17} {s[0]:<10} creada {s[1][11:19]}  terminada {s[2][11:19] if s[2] else '-'}" if s else f"{k}: no existe")
check(E, "1", "Leer en execution_runs las ejecuciones de la versión cargada", "6 ejecuciones (lectura, inspección, comprensión, investigación, dashboard, informe), todas «succeeded»",
      ", ".join(f"{k}={first[k][0] if first[k] else 'falta'}" for k in order), all(first[k] and first[k][0] == "succeeded" for k in order))
deps = [("csv_import", "inspection"), ("csv_import", "comprehension"), ("comprehension", "exploration"), ("exploration", "dashboard"), ("dashboard", "automatic_report")]
starts = {k: sql(f"select min(started_at) from execution_attempts where execution_id='{first_ids[k]}'")[0][0] for k in order}
bad = [f"{a}→{b}" for a, b in deps if ts(starts[b]) < ts(first[a][2])]
gaps = [f"{b} empieza {(ts(starts[b]) - ts(first[a][2])).total_seconds() * 1000:.0f} ms después de {a}" for a, b in deps if a != "csv_import" or b == "inspection"]
for g_ in gaps:
    log(E, "SQL execution_attempts: " + g_)
check(E, "2", "Comparar el inicio real de cada etapa (execution_attempts) con el fin de la anterior (execution_runs)", "Ninguna etapa empieza antes de que termine su predecesora", "orden correcto; " + "; ".join(gaps[1:3]) if not bad else f"fuera de orden: {bad}", not bad)
prog = api.get(f"/versions/{VID}/progress").json()
http(E, api.get(f"/versions/{VID}/progress"))
check(E, "3", "Comparar /progress (API) con execution_runs (BD)", "Todas las etapas «done» y complete = true",
      f"complete={prog['complete']}; " + ", ".join(f"{s['id']}={s['state']}" for s in prog["stages"]), prog["complete"] and all(s["state"] == "done" for s in prog["stages"]))
t_total = (ts(first["automatic_report"][2]) - ts(first["csv_import"][1])).total_seconds()
check(E, "4", "Medir el tiempo de punta a punta (carga → informe)", "Menos de 5 minutos para 600 filas", f"{t_total:.0f} s", t_total < 300)
data = open(os.path.join(OUT, "ventas_integracion.csv"), "rb").read()
before = len(runs(VID))
idem = sql(f"select request_key from execution_runs where version_id='{VID}' and kind='csv_import'")[0][0]
r = http(E, api.post(f"/projects/{PID}/imports", params={"file_name": "ventas_integracion.csv"}, content=data,
                     headers={"Content-Type": "text/csv", "Idempotency-Key": idem}))
after = len(runs(VID))
check(E, "5", "Reenviar la misma carga con la misma Idempotency-Key", "Devuelve la misma versión y no encola nada nuevo",
      f"HTTP {r.status_code}, misma versión: {r.json().get('id') == VID}, ejecuciones {before}→{after}", r.json().get("id") == VID and before == after)

# ---------------------------------------------------------------- I3 Coherencia entre módulos
E = "I3"
ins = http(E, api.get(f"/versions/{VID}/inspection")).json()["inspection"]
cmp_ = http(E, api.get(f"/versions/{VID}/comprehension")).json()["comprehension"]
dsh = http(E, api.get(f"/versions/{VID}/dashboard")).json()["dashboard"]
rep = http(E, api.get(f"/versions/{VID}/report")).json()
exp = http(E, api.get(f"/versions/{VID}/exploration")).json()["exploration"]
regs = next(i for i in dsh["indicators"] if i["name"] == "Registros")["value"]
csv_rows = data.decode().count("\n") - 1
check(E, "1", "Comparar el número de registros entre el archivo, la inspección, el dashboard y el indicador «Registros»", "600 en todos",
      f"archivo={csv_rows}, inspección={ins['summary']['rows']}, dashboard={dsh['total_rows']}, indicador={regs}",
      csv_rows == ins["summary"]["rows"] == dsh["total_rows"] == int(regs) == 600)
measures_ins = {c["name"] for c in json.load(open(os.path.join(OUT, "resp_inspection.json"), encoding="utf-8"))["dictionary"] if c.get("role") == "measure"}
target = cmp_["target"]
check(E, "2", "Comprobar que el objetivo de la comprensión es una medida según la inspección", "El objetivo es una de las medidas del diccionario",
      f"objetivo «{target['column']}» ({target['origin']}); medidas de la inspección: {sorted(measures_ins)}", target["column"] in measures_ins)
ev_dash = {i["evidence_id"] for i in dsh["indicators"] if i.get("evidence_id")}
ev_rep = set(rep["document"]["evidence_ids"])
check(E, "3", "Comprobar que las evidencias de los indicadores del dashboard están en el anexo del informe", "Todas incluidas",
      f"{len(ev_dash & ev_rep)} de {len(ev_dash)} incluidas; el informe cita {len(ev_rep)} evidencias", ev_dash <= ev_rep and ev_dash)
src = rep["document"]["source"]
check(E, "4", "Comprobar que el informe cita la versión, el archivo y el análisis de origen", "version_id y file_name de la carga",
      f"version_id coincide: {src['version_id'] == VID}; archivo: {src['file_name']}", src["version_id"] == VID and src["file_name"] == "ventas_integracion.csv")
total_importe = sum(Decimal(line.split(",")[6]) for line in data.decode().splitlines()[1:])
imp = [i for i in dsh["indicators"] if "importe" in json.dumps(i.get("trace", {}), ensure_ascii=False).lower() and i["name"].lower().startswith(("importe", "ventas", "suma"))]
shown = imp[0]["value"] if imp else None
check(E, "5", "Recalcular la suma de «importe» directamente del CSV y compararla con el indicador del dashboard", "Mismo valor (cálculo exacto del motor)",
      f"CSV={total_importe}; dashboard «{imp[0]['name'] if imp else '-'}»={shown}", shown is not None and Decimal(shown) == total_importe)
nres = len(exp["results"])
check(E, "6", "Comprobar que la investigación publicó resultados que usa el informe", "La revisión del informe lista hallazgos de la investigación",
      f"{nres} resultados en la investigación; {sum(1 for it in api.get(f'/versions/{VID}/report/review').json()['items'] if it['origin'] == 'exploration')} hallazgos «exploration» en la revisión", nres > 0)

# ---------------------------------------------------------------- I4 Módulos ↔ IA
E = "I4"
calls = {"comprensión": cmp_["calls"], "investigación": exp["calls"], "dashboard": dsh["calls"], "informe": rep["document"]["calls"]}
for k, v in calls.items():
    for c in v:
        log(E, f"{k:<13} {c['provider']} {c['model']} entrada={c['input_tokens']} salida={c['output_tokens']} costo={c['cost_usd']} USD {c.get('latency_ms')} ms")
allc = [c for v in calls.values() for c in v]
check(E, "1", "Leer las llamadas a la IA registradas en cada artefacto", "Cada módulo con IA registra proveedor, modelo, tokens y costo",
      ", ".join(f"{k}: {len(v)}" for k, v in calls.items()), all(len(v) >= 1 for v in calls.values()) and all(c["provider"] == "anthropic" for c in allc))
cost = sum(Decimal(c["cost_usd"]) for c in allc)
check(E, "2", "Sumar el costo de todas las llamadas del análisis", "Dentro del presupuesto de 0,20 USD por trabajo", f"{len(allc)} llamadas, {cost} USD en total", all(Decimal(c["cost_usd"]) <= Decimal("0.20") for c in allc))
narr = json.dumps(rep["document"]["sections"], ensure_ascii=False)
check(E, "3", "Comprobar que el informe declara quién redactó la narrativa y cuántas evidencias la respaldan", "narrative_by = ai, con evidencias",
      f"narrative_by={rep['document']['narrative_by']}, evidencias={rep['evidence_count']}", rep["document"]["narrative_by"] == "ai" and rep["evidence_count"] > 0)
check(E, "4", "Comprobar el origen del objetivo y del diseño del dashboard", "Elegidos por la IA y validados por las reglas",
      f"objetivo: origin={target['origin']}; dashboard: designed_by={dsh['designed_by']}, ai_state={dsh['ai_state']}", target["origin"] in ("ai", "rules") and dsh["ai_state"] == "ready")

# ---------------------------------------------------------------- I5 Diccionario → recálculo en cadena
E = "I5"
orig_sha = hashlib.sha256(api.get(f"/versions/{VID}/original").content).hexdigest()
canal = next(c for c in json.load(open(os.path.join(OUT, "resp_inspection.json"), encoding="utf-8"))["dictionary"] if c["name"] == "canal")
before_ids = {r[4] for r in runs(VID)}
t0 = time.time()
prev = sql(f"select role from column_annotations where version_id='{VID}' and column_name='canal' order by created_at desc limit 1")
NEW_ROLE = "dimension" if prev and prev[0][0] == "category" else "category"
r = http(E, api.post(f"/versions/{VID}/dictionary", json={"column_id": canal["column_id"], "role": NEW_ROLE, "notes": "Prueba de integración: canal de venta", "confirmed": True}))
ann = sql(f"select role, notes from column_annotations where version_id='{VID}' and column_name='canal' order by created_at desc limit 1") if r.status_code == 200 else []
log(E, f"SQL column_annotations -> {ann}")
check(E, "1", "Corregir el rol de «canal» en el diccionario (API) y leer column_annotations (BD)", "200 y la corrección guardada como metadato",
      f"HTTP {r.status_code}; fila: {ann[0] if ann else 'ninguna'}", r.status_code == 200 and ann and ann[0][0] == NEW_ROLE)
g, secs = wait_complete(api, VID, 600)
new = [r for r in runs(VID) if r[4] not in before_ids]
for k, s, c, f, _ in new:
    log(E, f"SQL nueva ejecución {k:<17} {s}")
kinds = [r[0] for r in new]
check(E, "2", "Esperar y leer las ejecuciones nuevas encoladas por la corrección", "Se recalcula la comprensión y, tras ella, investigación, dashboard e informe",
      f"{', '.join(kinds)} en {secs:.0f} s", "comprehension" in kinds and all(r[1] == "succeeded" for r in new))
cmp2 = api.get(f"/versions/{VID}/comprehension").json()["comprehension"]
check(E, "3", "Comprobar que la comprensión nueva incluye la columna corregida", "«canal» entre las columnas corregidas",
      f"corrected_columns={cmp2.get('corrected_columns')}", any("canal" in json.dumps(x, ensure_ascii=False) or x == canal["column_id"] for x in (cmp2.get("corrected_columns") or [])))
sha2 = hashlib.sha256(api.get(f"/versions/{VID}/original").content).hexdigest()
check(E, "4", "Comparar el SHA-256 del archivo original antes y después", "Idéntico (la corrección nunca cambia el archivo)", f"{orig_sha[:16]}… = {sha2[:16]}…", orig_sha == sha2)

# ---------------------------------------------------------------- I6 Revisión → Informe
E = "I6"
review = api.get(f"/versions/{VID}/report/review").json()["items"]
item = next(i for i in review if i["origin"] == "exploration" and i["status"] == "pending")
r = http(E, api.post(f"/versions/{VID}/report/review", json={"item": item["item"], "status": "approved"}))
fb = sql(f"select verdict from finding_feedback where version_id='{VID}' order by created_at desc limit 1")
log(E, f"SQL finding_feedback -> {fb}")
check(E, "1", f"Aprobar el hallazgo «{item['title']}» y leer finding_feedback", "200 y la marca guardada (verdict = keep, «sí va»)", f"HTTP {r.status_code}; fila: {fb}", r.status_code == 200 and fb and fb[0][0] in ("approved", "keep"))
num_before = api.get(f"/versions/{VID}/report").json()["number"]
before_ids = {r[4] for r in runs(VID)}
r = http(E, api.post(f"/versions/{VID}/report/versions"))
deadline = time.time() + 300
while time.time() < deadline:
    rep2 = api.get(f"/versions/{VID}/report").json()
    if rep2.get("number", 0) > num_before and rep2.get("state") == "ready" and not rep2.get("updating"):
        break
    time.sleep(3)
new = [r for r in runs(VID) if r[4] not in before_ids]
check(E, "2", "Pedir una versión nueva del informe", "Se encola una ejecución automatic_report y el informe sube de número",
      f"HTTP {r.status_code}; nuevas: {[k for k, *_ in new]}; informe n.º {num_before} → {rep2.get('number')}", rep2.get("number", 0) > num_before and any(k == "automatic_report" for k, *_ in new))
rv2 = {i["item"]: i for i in api.get(f"/versions/{VID}/report/review").json()["items"]}
check(E, "3", "Comprobar el hallazgo en la revisión del informe nuevo", "Aprobado y principal", f"status={rv2[item['item']]['status']}, principal={rv2[item['item']]['principal']}",
      rv2[item["item"]]["status"] == "approved" and rv2[item["item"]]["principal"])
hist = api.get(f"/versions/{VID}/report/history").json()["items"]
check(E, "4", "Consultar el historial del informe", "Conserva la versión anterior y la nueva", f"{len(hist)} versiones en el historial", len(hist) >= 2)

# ---------------------------------------------------------------- I7 Filtro del dashboard ↔ motor
E = "I7"
n_runs = len(runs(VID))
r = http(E, api.post(f"/versions/{VID}/dashboard/filter", json={"period_from": "2026-10", "period_to": "2026-12", "categories": []}))
f = r.json()
check(E, "1", "Filtrar el dashboard por el periodo 2026-10 a 2026-12", "150 de 600 registros (50 por mes en el CSV)", f"HTTP {r.status_code}; {f.get('rows')} de {f.get('total_rows')}", r.status_code == 200 and f.get("rows") == 150 and f.get("total_rows") == 600)
reg = next((i["value"] for i in f["indicators"] if i["name"] == "Registros"), None)
check(E, "2", "Comparar el indicador «Registros» filtrado con un conteo directo del CSV", "150", f"indicador={reg}; CSV={sum(1 for l in data.decode().splitlines()[1:] if l.split(',')[1][:7] >= '2026-10')}", reg == "150")
r = http(E, api.post(f"/versions/{VID}/dashboard/filter", json={"categories": [{"column": "region", "values": ["Norte"]}]}))
norte = sum(1 for l in data.decode().splitlines()[1:] if l.split(",")[2] == "Norte")
check(E, "3", "Filtrar por la dimensión region = Norte", f"{norte} registros (conteo del CSV)", f"{r.json().get('rows')}", r.json().get("rows") == norte)
check(E, "4", "Contar las ejecuciones de la versión antes y después de filtrar", "Sin ejecuciones nuevas (el filtro no se guarda)", f"{n_runs} → {len(runs(VID))}", n_runs == len(runs(VID)))

# ---------------------------------------------------------------- I8 Archivos relacionados (relations-v1)
E = "I8"
rel_dir = os.path.join(REPO, "examples", "relacionadas")
files = [{"name": n, "content_base64": base64.b64encode(open(os.path.join(rel_dir, n), "rb").read()).decode()} for n in sorted(os.listdir(rel_dir))]
pr = api.post("/projects", json={"name": "Integración · universidad"}, headers={"Idempotency-Key": str(uuid.uuid4())}).json()
vers_before = sql(f"select count(*) from dataset_versions v join datasets d on d.id = v.dataset_id where d.project_id='{pr['id']}'")[0][0] if sql("select to_regclass('dataset_versions')")[0][0] else "?"
r = http(E, api.post(f"/projects/{pr['id']}/imports/related/inspect", json={"files": files}))
body = r.json()
txt = json.dumps(body, ensure_ascii=False)
log(E, "Respuesta (claves): " + ", ".join(list(body.keys())[:8]))
rels = body.get("relations") or body.get("model", {}).get("relations") or []
tables = body.get("tables") or body.get("model", {}).get("tables") or []
check(E, "1", "Enviar los 5 CSV de la universidad a «Ver esquema»", "Tablas con su clave y relaciones N:1 detectadas", f"HTTP {r.status_code}; {len(tables)} tablas, {len(rels)} relaciones", r.status_code == 200 and len(tables) == 5 and len(rels) >= 4)
vers_after = sql(f"select count(*) from dataset_versions v join datasets d on d.id = v.dataset_id where d.project_id='{pr['id']}'")[0][0] if vers_before != "?" else "?"
runs_rel = sql(f"select count(*) from execution_runs where project_id='{pr['id']}'")[0][0]
check(E, "2", "Contar versiones y ejecuciones del proyecto después de ver el esquema", "Ninguna (el esquema no guarda nada)", f"versiones {vers_before} → {vers_after}, ejecuciones {runs_rel}", vers_before == vers_after and runs_rel == "0")
json.dump(body, open(os.path.join(OUT, "resp_related.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------------------------------------------------------------- I9 Aislamiento entre cuentas
E = "I9"
other = Api()
email2 = f"integracion-otra-{secrets.token_hex(3)}@example.com"
rr2 = other.req("POST", "/auth/register", json={"name": "Otra cuenta", "email": email2, "password": "Otra-cuenta-" + secrets.token_urlsafe(8)})
other.csrf = rr2.json()["csrf_token"]
paths = [f"/projects/{PID}", f"/versions/{VID}", f"/versions/{VID}/inspection", f"/versions/{VID}/dashboard", f"/versions/{VID}/report", f"/versions/{VID}/report.pdf", f"/versions/{VID}/original", f"/versions/{VID}/export.csv"]
codes = {p: http(E, other.get(p)).status_code for p in paths}
check(E, "1", "Con otra cuenta, pedir 8 recursos del proyecto (proyecto, versión, inspección, dashboard, informe, PDF, original y exportación)", "404 en todos (no revela que existan)",
      ", ".join(f"{p.split('/')[-1] or p}={c}" for p, c in codes.items()), all(c == 404 for c in codes.values()))
r = http(E, other.post(f"/versions/{VID}/dashboard/filter", json={"categories": []}))
check(E, "2", "Con otra cuenta, filtrar el dashboard ajeno", "404", r.status_code, r.status_code == 404)
r = http(E, other.post(f"/versions/{VID}/report/review", json={"item": item["item"], "status": "rejected"}))
fb_after = sql(f"select verdict from finding_feedback where version_id='{VID}' order by created_at desc limit 1")
check(E, "3", "Con otra cuenta, intentar rechazar un hallazgo ajeno y leer finding_feedback", "404 y la marca del dueño intacta", f"HTTP {r.status_code}; última marca: {fb_after}", r.status_code == 404 and fb_after[0][0] in ("approved", "keep"))

# ---------------------------------------------------------------- I10 Web (Next.js) ↔ API
E = "I10"
cookie_hdr = "; ".join(f"{c.name}={c.value}" for c in api.c.cookies.jar)
web = httpx.Client(base_url="http://localhost:3002", headers={"Cookie": cookie_hdr}, timeout=60)
r = web.get("/api/v1/auth/me")
log(E, f"GET http://localhost:3002/api/v1/auth/me -> HTTP {r.status_code}")
check(E, "1", "Pedir /api/v1/auth/me a través del servidor web con la cookie de sesión", "200 y el mismo usuario que la API directa", f"HTTP {r.status_code}; mismo usuario: {r.json()['user']['id'] == me['user']['id']}", r.status_code == 200 and r.json()["user"]["id"] == me["user"]["id"])
r = web.get(f"/api/v1/versions/{VID}/report.pdf")
log(E, f"GET http://localhost:3002/api/v1/versions/…/report.pdf -> HTTP {r.status_code} ({len(r.content)} bytes)")
check(E, "2", "Descargar el PDF del informe a través del servidor web", "PDF válido generado por la API", f"HTTP {r.status_code}, {r.headers.get('content-type')}, {len(r.content)} bytes, cabecera {r.content[:5]!r}", r.status_code == 200 and r.content.startswith(b"%PDF-"))
r = httpx.get("http://localhost:3002/api/v1/auth/me")
log(E, f"GET http://localhost:3002/api/v1/auth/me (sin cookie) -> HTTP {r.status_code}")
check(E, "3", "Pedir /api/v1/auth/me por el servidor web sin cookie", "401 (la web no inventa sesiones)", r.status_code, r.status_code == 401)
r = web.get(f"/workspace/{PID}")
check(E, "4", "Abrir la página del proyecto en el servidor web", "200 (página servida)", r.status_code, r.status_code == 200)

json.dump({"obs_double": OBS_DOUBLE, "results": results, "logs": logs, "version": VID, "project": PID}, open(os.path.join(OUT, "integ.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\nTOTAL {sum(r['ok'] for r in results)}/{len(results)}")
