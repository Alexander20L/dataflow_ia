"""Experimento D (análisis): detección ESTADÍSTICA del motor, separada del juicio de la IA.

Detectado = prueba de factor de «ventas» × dimensión del efecto significativa tras corregir
por comparaciones múltiples (Benjamini-Hochberg). Falso positivo = prueba de factor sobre una
dimensión sin efecto que sale significativa tras la corrección.
"""

import json
import math
import re

import httpx

from comun import API, ORIGIN, OUT, guardar, sql

corridas = json.loads((OUT / "expD_hallazgos.json").read_text(encoding="utf-8"))
filas = sql(
    "select p.name, r.version_id, u.email from execution_runs r join projects p on p.id = r.project_id "
    "join identity_users u on u.id = r.owner_id where p.name like 'D %' and r.kind = 'exploration' "
    "and r.state = 'succeeded'"
)
por_nombre = {n: (v, e) for n, v, e in filas}
DIMS = {"region", "canal", "segmento", "turno"}


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = k / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centro - margen), min(1.0, centro + margen))


def significativa(nodo: dict) -> tuple[bool, float | None]:
    texto = next((c["assessment"] for c in nodo.get("criteria", []) if c["name"] == "significance"), "")
    efecto = re.search(r"(?:psilon cuadrado|V de Cram[eé]r) ([0-9.,]+)", texto)
    tam = float(efecto.group(1).replace(",", ".")) if efecto else None
    if "no es estadísticamente significativa" in texto or "ya no es significativa" in texto:
        return False, tam
    return ("es estadísticamente significativa" in texto), tam


sesiones: dict[str, httpx.Client] = {}
resultado = []
for c in corridas:
    nombre = f"D {c['condicion']} {c['rep']}"
    vid, email = por_nombre[nombre]
    if email not in sesiones:
        cli = httpx.Client(base_url=API, headers=ORIGIN, timeout=60)
        cli.post("/auth/login", json={"email": email, "password": "Evaluacion-segura-2026"}).raise_for_status()
        sesiones[email] = cli
    nodos = sesiones[email].get(f"/versions/{vid}/exploration").json()["exploration"]["nodes"]
    pruebas = []
    for n in nodos:
        q = n.get("query") or {}
        if n.get("status") != "computed" or q.get("kind") not in {"factor", "stratified"}:
            continue
        dims = [d for d in (q.get("dimensions") or []) if d in DIMS]
        if not dims:
            continue
        sig, tam = significativa(n)
        plantado = bool(c["efecto_en"]) and c["efecto_en"] in dims and q.get("measure") == "ventas"
        pruebas.append({"medida": q.get("measure"), "dims": dims, "tipo": q.get("kind"), "significativa": sig,
                        "tamano_efecto": tam, "plantado": plantado, "clase": n.get("classification")})
    resultado.append({"condicion": c["condicion"], "d": c["d"], "rep": c["rep"], "efecto_en": c["efecto_en"],
                      "pruebas": pruebas,
                      "evaluo": any(p["plantado"] for p in pruebas),
                      "detectado": any(p["plantado"] and p["significativa"] for p in pruebas),
                      "fp": sum(1 for p in pruebas if not p["plantado"] and p["significativa"]),
                      "sin_efecto": sum(1 for p in pruebas if not p["plantado"])})

resumen = {}
for cond in ("nula", "pequeño", "mediano", "grande"):
    sub = [r for r in resultado if r["condicion"] == cond]
    det = sum(r["detectado"] for r in sub)
    ev = sum(r["evaluo"] for r in sub)
    fp = sum(r["fp"] for r in sub)
    ne = sum(r["sin_efecto"] for r in sub)
    tam = [p["tamano_efecto"] for r in sub for p in r["pruebas"] if p["plantado"] and p["tamano_efecto"] is not None]
    resumen[cond] = {
        "datasets": len(sub), "evaluados": ev, "detectados": det,
        "sensibilidad": det / len(sub) if cond != "nula" else None,
        "sensibilidad_ic95": wilson(det, len(sub)) if cond != "nula" else None,
        "pruebas_sin_efecto": ne, "falsos_positivos": fp,
        "tasa_fp": fp / ne if ne else 0.0, "tasa_fp_ic95": wilson(fp, ne),
        "tamano_efecto_medio": sum(tam) / len(tam) if tam else None,
    }
    s = resumen[cond]
    sens = f"sensibilidad {det}/{len(sub)} = {s['sensibilidad']:.2f} IC95 [{s['sensibilidad_ic95'][0]:.2f}, {s['sensibilidad_ic95'][1]:.2f}]" if cond != "nula" else "—"
    print(f"{cond:<8} {sens} | FP {fp}/{ne} = {s['tasa_fp']:.3f} IC95 [{s['tasa_fp_ic95'][0]:.3f}, {s['tasa_fp_ic95'][1]:.3f}]"
          f" | épsilon² medio del efecto {s['tamano_efecto_medio']}")
fp_total = sum(r["fp"] for r in resultado)
ne_total = sum(r["sin_efecto"] for r in resultado)
print(f"Especificidad global {1 - fp_total / ne_total:.3f} ({ne_total - fp_total}/{ne_total})")
guardar("expD_analisis.json", {"corridas": resultado, "resumen": resumen,
                                "especificidad_global": 1 - fp_total / ne_total,
                                "fp_total": fp_total, "pruebas_sin_efecto_total": ne_total})
