"""Resume CB-11: hallazgos de bandit por severidad/confianza y vulnerabilidades de dependencias."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ev = Path(sys.argv[1])
carpeta = ev.parent

bandit = json.loads((ev / "bandit.json").read_text(encoding="utf-8"))
hallazgos = bandit.get("results", [])
with (carpeta / "hallazgos-bandit.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["regla", "nombre", "severidad", "confianza", "archivo", "linea", "texto"])
    for h in sorted(hallazgos, key=lambda h: (h["issue_severity"], h["test_id"], h["filename"])):
        archivo = h["filename"].replace("\\", "/").split("apps/api/src/")[-1]
        w.writerow([h["test_id"], h["test_name"], h["issue_severity"], h["issue_confidence"],
                    archivo, h["line_number"], h["issue_text"]])

pip_raw = (ev / "pip-audit.json").read_text(encoding="utf-8") if (ev / "pip-audit.json").exists() else "{}"
pip = json.loads(pip_raw or "{}")
pip_vulns = []
for dep in pip.get("dependencies", []):
    for v in dep.get("vulns", []):
        pip_vulns.append({"paquete": dep["name"], "version": dep.get("version"), "id": v["id"],
                          "corregida_en": ", ".join(v.get("fix_versions", []))})

npm_text = (ev / "npm-audit.json").read_text(encoding="utf-8", errors="replace")
npm = json.loads(npm_text[npm_text.index("{"):]) if "{" in npm_text else {}
npm_meta = npm.get("metadata", {}).get("vulnerabilities", {})
npm_vulns = [
    {"paquete": n, "severidad": v.get("severity"), "directa": v.get("isDirect"),
     "corregible": bool(v.get("fixAvailable"))}
    for n, v in npm.get("vulnerabilities", {}).items()
]
with (carpeta / "vulnerabilidades-dependencias.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["ecosistema", "paquete", "version_o_severidad", "id_o_directa", "corregida_en_o_corregible"])
    for v in pip_vulns:
        w.writerow(["PyPI", v["paquete"], v["version"], v["id"], v["corregida_en"]])
    for v in npm_vulns:
        w.writerow(["npm", v["paquete"], v["severidad"], v["directa"], v["corregible"]])

metricas = {
    "prueba": "CB-11",
    "bandit": {
        "lineas_analizadas": bandit.get("metrics", {}).get("_totals", {}).get("loc"),
        "hallazgos": len(hallazgos),
        "por_severidad": dict(Counter(h["issue_severity"] for h in hallazgos)),
        "por_regla": dict(Counter(h["test_id"] for h in hallazgos).most_common()),
    },
    "pip_audit": {"paquetes": len(pip.get("dependencies", [])), "vulnerabilidades": len(pip_vulns)},
    "npm_audit": {"por_severidad": npm_meta, "paquetes_afectados": len(npm_vulns)},
}
altos = metricas["bandit"]["por_severidad"].get("HIGH", 0)
npm_graves = npm_meta.get("high", 0) + npm_meta.get("critical", 0)
metricas["veredicto"] = "PASA" if altos == 0 and not pip_vulns and npm_graves == 0 else "OBSERVADO"
(carpeta / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(metricas, ensure_ascii=False, indent=2))
