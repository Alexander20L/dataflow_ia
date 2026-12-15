"""Resume CB-01: cobertura total, por módulo y por archivo, y resultado de la batería."""

import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ev = Path(sys.argv[1])
carpeta = ev.parent
cov = json.loads((ev / "coverage.json").read_text(encoding="utf-8"))

archivos = []
por_modulo: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
for nombre, datos in cov["files"].items():
    s = datos["summary"]
    rel = nombre.replace("\\", "/").split("src/dataflow/")[-1]
    partes = rel.split("/")
    modulo = partes[1] if partes[0] == "modules" and len(partes) > 2 else partes[0]
    archivos.append({
        "archivo": rel, "modulo": modulo,
        "sentencias": s["num_statements"], "cubiertas": s["covered_lines"],
        "ramas": s.get("num_branches", 0), "ramas_cubiertas": s.get("covered_branches", 0),
        "cobertura_%": round(s["percent_covered"], 2),
    })
    for k in ("num_statements", "covered_lines", "num_branches", "covered_branches"):
        por_modulo[modulo][k] += s.get(k, 0)

archivos.sort(key=lambda a: a["cobertura_%"])
with (carpeta / "cobertura-por-archivo.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(archivos[0]))
    w.writeheader()
    w.writerows(archivos)


def pct(a: int, b: int) -> float:
    return round(100 * a / b, 2) if b else 100.0


modulos = []
for m, d in sorted(por_modulo.items()):
    modulos.append({
        "modulo": m,
        "sentencias_%": pct(d["covered_lines"], d["num_statements"]),
        "ramas_%": pct(d["covered_branches"], d["num_branches"]),
        "sentencias": d["num_statements"], "ramas": d["num_branches"],
    })
with (carpeta / "cobertura-por-modulo.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(modulos[0]))
    w.writeheader()
    w.writerows(modulos)

t = cov["totals"]
junit = ET.parse(ev / "junit-pytest.xml").getroot()
suite = junit if junit.tag == "testsuite" else junit.find("testsuite")
pytest_txt = (ev / "pytest.txt").read_text(encoding="utf-8", errors="replace")
dur = re.search(r"duracion_s=(\d+)", pytest_txt)
metricas = {
    "prueba": "CB-01",
    "bateria": {
        "pruebas": int(suite.get("tests", 0)),
        "fallidas": int(suite.get("failures", 0)),
        "errores": int(suite.get("errors", 0)),
        "omitidas": int(suite.get("skipped", 0)),
        "duracion_s": int(dur.group(1)) if dur else None,
    },
    "cobertura": {
        "sentencias": t["num_statements"],
        "sentencias_cubiertas": t["covered_lines"],
        "sentencias_%": pct(t["covered_lines"], t["num_statements"]),
        "ramas": t["num_branches"],
        "ramas_cubiertas": t["covered_branches"],
        "ramas_%": pct(t["covered_branches"], t["num_branches"]),
        "combinada_%": round(t["percent_covered"], 2),
        "archivos": len(archivos),
        "archivos_bajo_60_%": sum(1 for a in archivos if a["cobertura_%"] < 60),
    },
    "umbrales": {"sentencias_%": 80, "ramas_%": 70},
}
c = metricas["cobertura"]
b = metricas["bateria"]
metricas["veredicto"] = (
    "PASA"
    if b["fallidas"] == 0 and b["errores"] == 0 and c["sentencias_%"] >= 80 and c["ramas_%"] >= 70
    else "OBSERVADO"
)
(carpeta / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(metricas, ensure_ascii=False, indent=2))
