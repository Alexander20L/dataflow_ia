"""CN-05 — Conformidad de las respuestas con el contrato OpenAPI (caja negra).

Para cada operación que se puede ejercitar con recursos reales (una cuenta, un proyecto, un CSV con
todas sus etapas terminadas, un libro y un conjunto relacionado) se comprueba que: (1) el código HTTP
está documentado en contracts/openapi/dataflow.json, (2) el tipo de contenido es el documentado y
(3) el cuerpo JSON valida contra su esquema (validador.py). También se provocan los errores
documentados (401, 403, 404, 409, 415, 422) para validar ErrorResponse. Antes, una autoprueba
demuestra que el validador detecta violaciones. Uso: python prueba.py <evidencias>
"""

import base64
import io
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cliente import CLAVE, WEB, Sesion, codigo_del_buzon, correo_unico, guardar_csv, guardar_json  # noqa: E402
from validador import Validador  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
API = "http://127.0.0.1:8020"
CONTRATO = json.loads((RAIZ / "contracts" / "openapi" / "dataflow.json").read_text(encoding="utf-8"))
VAL = Validador(CONTRATO)
OPERACIONES = {o["operationId"]: (m.upper(), p, o) for p, ops in CONTRATO["paths"].items()
               for m, o in ops.items() if isinstance(o, dict) and "operationId" in o}
filas: list[dict[str, Any]] = []


def autoprueba() -> list[dict[str, Any]]:
    """El validador debe aceptar un ejemplo válido y rechazar violaciones conocidas de un esquema real
    del contrato (AnnotationRequest: uuid obligatorio, enum, booleano y sin propiedades extra)."""
    esquema = {"$ref": "#/components/schemas/AnnotationRequest"}
    valido = {"column_id": str(uuid.uuid4()), "nature": "nominal", "confirmed": True}
    casos = [("válido", valido, True), ("mínimo válido", {"column_id": str(uuid.uuid4())}, True),
             ("falta «column_id»", {"nature": "nominal"}, False),
             ("uuid inválido", {**valido, "column_id": "no-es-uuid"}, False),
             ("valor fuera del enum", {**valido, "nature": "rara"}, False),
             ("tipo erróneo", {**valido, "confirmed": "sí"}, False),
             ("propiedad no documentada", {**valido, "extra": 1}, False)]
    salida = []
    for nombre, dato, esperado in casos:
        errores = VAL.validar(dato, esquema)
        salida.append({"caso": nombre, "esperado": "acepta" if esperado else "rechaza",
                       "obtenido": "acepta" if not errores else f"rechaza: {errores[0]}",
                       "resultado": "PASA" if (not errores) == esperado else "FALLA"})
    return salida


def comprobar(op: str, r: httpx.Response, nota: str = "") -> None:
    metodo, ruta, operacion = OPERACIONES[op]
    documentadas = operacion["responses"]
    codigo = str(r.status_code)
    problemas: list[str] = []
    if codigo not in documentadas:
        problemas.append(f"código {codigo} no documentado")
    else:
        contenido = documentadas[codigo].get("content", {})
        tipo = r.headers.get("content-type", "").split(";")[0].strip()
        if contenido and tipo not in contenido:
            problemas.append(f"tipo {tipo} no documentado ({list(contenido)})")
        elif tipo == "application/json" and "schema" in contenido.get(tipo, {}):
            problemas += VAL.validar(r.json(), contenido[tipo]["schema"])
    ok = not problemas
    filas.append({"operacion": op, "metodo": metodo, "ruta": ruta, "nota": nota, "http": codigo,
                  "tipo": r.headers.get("content-type", "").split(";")[0], "errores": len(problemas),
                  "detalle": " | ".join(problemas[:3]), "resultado": "PASA" if ok else "FALLA"})
    print(f"{op:36} {nota:22} {codigo} {'PASA' if ok else 'FALLA ' + ' | '.join(problemas[:2])[:150]}", flush=True)


def libro() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Datos"
    ws.append(["id", "valor"])
    for i in range(1, 11):
        ws.append([i, i * 3])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def main() -> None:
    ev = Path(sys.argv[1])
    auto = autoprueba()
    guardar_csv(ev / "autoprueba-validador.csv", auto)
    print("autoprueba del validador:", [a["resultado"] for a in auto], flush=True)

    s = Sesion()
    s.registrar(correo_unico("contrato"))
    comprobar("getSession", s.get("/auth/me"))
    r = s.post("/projects", json={"name": "Contrato OpenAPI"}, headers={"Idempotency-Key": str(uuid.uuid4())})
    comprobar("createProject", r)
    p = r.json()["id"]
    csv = ("pedido,fecha,region,producto,importe,unidades\n" + "".join(
        f"{i},2026-{1 + i % 12:02d}-{1 + i % 28:02d},{['Norte', 'Sur', 'Este', 'Oeste'][i % 4]},P{i % 7},"
        f"{10 + (i * 37) % 400}.{i % 100:02d},{1 + i % 9}\n" for i in range(1, 301))).encode()
    r = s.subir_csv(p, "ventas.csv", csv)
    comprobar("uploadCsv", r)
    v = r.json()["id"]
    progreso = s.esperar_version(v, segundos=900)
    print("etapas:", [(e["id"], e["state"]) for e in progreso.get("stages", [])], flush=True)
    version = s.get(f"/versions/{v}").json()
    e = version["execution_id"]

    simples = {
        "listProjects": "/projects", "getProject": f"/projects/{p}", "listVersions": f"/projects/{p}/versions",
        "getIngestionSummary": "/datasets/summary", "getDatabaseAccess": "/database-access",
        "getVersion": f"/versions/{v}", "getVersionProgress": f"/versions/{v}/progress",
        "getSourceReview": f"/versions/{v}/reading", "getInspection": f"/versions/{v}/inspection",
        "previewVersion": f"/versions/{v}/preview", "getComprehension": f"/versions/{v}/comprehension",
        "getExploration": f"/versions/{v}/exploration", "getInvestigationHistory": f"/versions/{v}/exploration/history",
        "getInvestigation": f"/versions/{v}/investigation", "getDashboard": f"/versions/{v}/dashboard",
        "getReport": f"/versions/{v}/report", "getReportHistory": f"/versions/{v}/report/history",
        "getReportReview": f"/versions/{v}/report/review", "getDiagnostic": f"/versions/{v}/diagnostic",
        "getAutomaticAnalysis": f"/versions/{v}/automatic-analysis", "getOverviewAudit": f"/versions/{v}/overview-audit",
        "getVersionLineage": f"/versions/{v}/lineage", "listVersionExecutions": f"/versions/{v}/executions",
        "listVersionRepresentations": f"/versions/{v}/representations", "exportVersionCsv": f"/versions/{v}/export.csv",
        "downloadOriginal": f"/versions/{v}/original", "downloadReport": f"/versions/{v}/report.pdf",
        "getExecution": f"/executions/{e}", "getExecutionAnalysis": f"/executions/{e}/analysis",
        "exportAnalysisCsv": f"/executions/{e}/analysis.csv", "listExecutionArtifacts": f"/executions/{e}/artifacts",
        "getExecutionProfile": f"/executions/{e}/profile", "getExecutionQuality": f"/executions/{e}/quality",
    }
    respuestas: dict[str, Any] = {}
    for op, ruta in simples.items():
        r = s.get(ruta)
        comprobar(op, r)
        if r.headers.get("content-type", "").startswith("application/json"):
            respuestas[op] = r.json()
    for op in ("liveness", "readiness"):
        comprobar(op, httpx.get(API + OPERACIONES[op][1], timeout=30), "API directa")

    # Evidencias: el primer identificador publicado por la investigación y por el informe.
    texto = json.dumps(respuestas.get("getExploration", {}))
    if '"evidence_id": "' in texto:
        evid = texto.split('"evidence_id": "')[1].split('"')[0]
        comprobar("getInvestigationEvidence", s.get(f"/versions/{v}/investigation/evidence/{evid}"), "evidencia real")

    # Operaciones POST que no cambian datos o crean recursos propios de la prueba
    tipo_xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    comprobar("inspectXlsx", s.post(f"/projects/{p}/imports/xlsx/inspect", params={"file_name": "l.xlsx"},
                                    content=libro(), headers={"Content-Type": tipo_xlsx}))
    rel = {"files": [{"name": "a.csv", "content_base64": base64.b64encode(b"cliente_id,n\n1,a\n2,b\n").decode()},
                     {"name": "b.csv", "content_base64": base64.b64encode(b"pedido,cliente_id\n1,1\n2,2\n3,1\n").decode()}]}
    comprobar("inspectRelatedFiles", s.post(f"/projects/{p}/imports/related/inspect", json=rel))
    comprobar("inspectRelatedFilesWithoutProject", s.post("/imports/related/inspect", json=rel))
    proyecto = s.get(f"/projects/{p}").json()
    comprobar("updateProject", s.http.patch(f"/api/v1/projects/{p}", headers=s.cabeceras(),
                                            json={"name": "Contrato OpenAPI (renombrado)",
                                                  "expected_revision": proyecto.get("revision", 1)}))

    # Errores documentados
    comprobar("listProjects", httpx.get(f"{WEB}/api/v1/projects", timeout=30), "401 sin sesión")
    comprobar("createProject", s.http.post("/api/v1/projects", json={"name": "x"},
                                           headers={"Origin": WEB}), "403 sin CSRF")
    comprobar("getProject", s.get(f"/projects/{uuid.uuid4()}"), "404 inexistente")
    comprobar("updateProject", s.http.patch(f"/api/v1/projects/{p}", headers=s.cabeceras(),
                                            json={"name": "Otro nombre", "expected_revision": 1}), "409 revisión vieja")
    comprobar("uploadCsv", s.post(f"/projects/{p}/imports", params={"file_name": "a.csv"}, content=b"a\n1\n",
                                  headers={"Content-Type": "text/plain", "Idempotency-Key": str(uuid.uuid4())}),
              "415 tipo incorrecto")
    comprobar("createProject", s.post("/projects", json={}, headers={"Idempotency-Key": str(uuid.uuid4())}),
              "422 cuerpo inválido")

    # ------------------------------------------------------------ fase 2: el resto de operaciones
    # Donde no se puede preparar un dato válido desde fuera, se provoca el error documentado y se
    # valida el ErrorResponse (la conformidad del contrato incluye los errores).
    otra, correo = Sesion(), correo_unico("contrato2")
    desde = time.time()
    r = otra.post("/auth/register", json={"name": "Contrato Dos", "email": correo, "password": CLAVE})
    comprobar("register", r)
    otra.refrescar_csrf()
    comprobar("resendEmailVerification", otra.post("/auth/email-verification/resend"), "antes de 60 s")
    comprobar("verifyEmail", otra.post("/auth/email-verification", json={"code": codigo_del_buzon(correo, desde)}))
    otra.refrescar_csrf()
    comprobar("logout", otra.post("/auth/logout"))
    comprobar("login", otra.post("/auth/login", json={"email": correo, "password": CLAVE}))
    desde = time.time()
    comprobar("requestPasswordReset", Sesion().post("/auth/password-reset", json={"email": correo}))
    comprobar("confirmPasswordReset", Sesion().post("/auth/password-reset/confirm", json={
        "email": correo, "code": codigo_del_buzon(correo, desde), "password": CLAVE + "x"}))

    comprobar("uploadXlsx", s.subir_xlsx(p, "libro.xlsx", libro()))
    comprobar("uploadRelatedFiles", s.post(f"/projects/{p}/imports/related", json=rel,
                                           headers={"Idempotency-Key": str(uuid.uuid4())}))
    comprobar("uploadPdf", s.post(f"/projects/{p}/imports/pdf", params={"file_name": "x.pdf"}, content=b"no es un pdf",
                                  headers={"Content-Type": "application/pdf", "Idempotency-Key": str(uuid.uuid4())}),
              "PDF inválido")
    r = s.post("/projects", json={"name": "Para archivar"}, headers={"Idempotency-Key": str(uuid.uuid4())})
    comprobar("archiveProject", s.post(f"/projects/{r.json()['id']}/archive", json={"expected_revision": 1}))
    comprobar("cancelImport", s.post(f"/executions/{e}/cancel"), "ya terminada")
    columnas = respuestas.get("previewVersion", {}).get("column_ids", [])
    comprobar("annotateColumn", s.post(f"/versions/{v}/dictionary", json={
        "column_id": columnas[2] if len(columnas) > 2 else str(uuid.uuid4()), "notes": "Zona comercial"}))
    comprobar("describeColumn", s.post(f"/versions/{v}/comprehension/meanings", json={
        "column": "region", "meaning": "Zona comercial del pedido", "confirmed": True}))
    comprobar("chooseTarget", s.post(f"/versions/{v}/comprehension/target", json={"column": None, "value": None}))
    comprobar("judgeRelationship", s.post(f"/versions/{v}/comprehension/feedback", json={
        "relationship_key": "no-existe", "verdict": "relevant"}), "clave inexistente")
    comprobar("judgeFinding", s.post(f"/versions/{v}/dashboard/feedback", json={"item": "no-existe", "verdict": "keep"}),
              "elemento inexistente")
    comprobar("reviewReportFinding", s.post(f"/versions/{v}/report/review", json={"item": "no-existe",
                                                                                   "status": "approved"}),
              "elemento inexistente")
    comprobar("filterDashboard", s.post(f"/versions/{v}/dashboard/filter", json={}))
    comprobar("saveDashboardCustomization", s.post(f"/versions/{v}/dashboard/custom", json={
        "expected_revision": 0, "sections": []}))
    comprobar("controlInvestigation", s.post(f"/versions/{v}/exploration/control", json={"action": "pause"}),
              "ya terminada")
    comprobar("generateReportVersion", s.post(f"/versions/{v}/report/versions"))
    historia = respuestas.get("getReportHistory", {})
    texto_h = json.dumps(historia)
    ejec = texto_h.split('"execution_id": "')[1].split('"')[0] if '"execution_id": "' in texto_h else str(uuid.uuid4())
    comprobar("getReportVersion", s.get(f"/versions/{v}/report/versions/{ejec}"))
    falso = "0" * 64
    comprobar("getAutomaticEvidence", s.get(f"/versions/{v}/automatic-analysis/evidence/{falso}"), "evidencia inexistente")
    comprobar("getOverviewAuditEvidence", s.get(f"/versions/{v}/overview-audit/evidence/{falso}"), "evidencia inexistente")
    comprobar("getEvidence", s.get(f"/executions/{e}/evidence/{falso}"), "evidencia inexistente")
    comprobar("getDatabaseCopy", s.get(f"/database-copies/{uuid.uuid4()}"), "copia inexistente")
    base = {"server": "127.0.0.1", "database": "x", "user": "lector", "password": "no-se-guarda"}
    for op, ruta in (("inspectPostgresql", "postgresql/inspect"), ("importPostgresql", "postgresql"),
                     ("inspectSqlServer", "sqlserver/inspect"), ("importSqlServer", "sqlserver")):
        comprobar(op, s.post(f"/projects/{p}/imports/{ruta}", json=base,
                             headers={"Idempotency-Key": str(uuid.uuid4())}), "servidor privado")

    guardar_json(ev / "respuestas.json", respuestas)
    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    ejercitadas = {f["operacion"] for f in filas}
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-05", "version_api": CONTRATO["info"]["version"],
        "autoprueba_validador": f"{sum(a['resultado'] == 'PASA' for a in auto)}/{len(auto)}",
        "operaciones_del_contrato": len(OPERACIONES), "operaciones_ejercitadas": len(ejercitadas),
        "cobertura_de_operaciones_%": round(100 * len(ejercitadas) / len(OPERACIONES), 1),
        "respuestas_validadas": len(filas), "respuestas_conformes": pasan,
        "conformidad_%": round(100 * pasan / len(filas), 1),
        "no_ejercitadas": sorted(set(OPERACIONES) - ejercitadas),
        "veredicto": "PASA" if pasan == len(filas) and all(a["resultado"] == "PASA" for a in auto) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
