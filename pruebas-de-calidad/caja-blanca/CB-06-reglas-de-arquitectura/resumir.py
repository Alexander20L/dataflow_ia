"""Resume CB-06: resultado de cada regla AST (junit) y del oráculo independiente."""

import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ev = Path(sys.argv[1])
carpeta = ev.parent
casos = []
for caso in ET.parse(ev / "junit-arquitectura.xml").getroot().iter("testcase"):
    fallo = caso.find("failure") is not None or caso.find("error") is not None
    casos.append({"regla": caso.get("name"), "tiempo_s": caso.get("time"),
                  "resultado": "FALLA" if fallo else "PASA"})
with (carpeta / "resultados.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["regla", "resultado", "tiempo_s"])
    w.writeheader()
    w.writerows(casos)
oraculo = json.loads((ev / "oraculo.json").read_text(encoding="utf-8"))
metricas = {
    "prueba": "CB-06",
    "reglas_ast": len(casos),
    "reglas_que_pasan": sum(c["resultado"] == "PASA" for c in casos),
    "oraculo": oraculo,
}
metricas["veredicto"] = (
    "PASA"
    if metricas["reglas_que_pasan"] == len(casos)
    and not oraculo["ciclos"]
    and oraculo["imports_fuera_de_public_o_contracts"] == 0
    else "FALLA"
)
(carpeta / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in metricas.items() if k != "oraculo"}, ensure_ascii=False))
print(json.dumps(oraculo, ensure_ascii=False))
