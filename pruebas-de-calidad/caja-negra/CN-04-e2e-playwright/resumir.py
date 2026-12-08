"""CN-04 — Resume el informe JUnit de Playwright: casos por archivo, fallos y duración."""

import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import guardar_csv, guardar_json  # noqa: E402

ev = Path(sys.argv[1])
raiz = ET.parse(ev / "junit-e2e.xml").getroot()
casos = []
for caso in raiz.iter("testcase"):
    estado = "FALLA" if caso.find("failure") is not None or caso.find("error") is not None else \
        "OMITIDA" if caso.find("skipped") is not None else "PASA"
    fallo = caso.find("failure")
    casos.append({"archivo": (caso.get("classname") or "").split(" ")[0], "caso": caso.get("name"),
                  "segundos": round(float(caso.get("time") or 0), 2), "resultado": estado,
                  "motivo": (fallo.get("message") or "")[:200] if fallo is not None else ""})
guardar_csv(ev.parent / "resultados.csv", casos)
por_archivo: dict[str, list[int]] = defaultdict(lambda: [0, 0])
for c in casos:
    por_archivo[c["archivo"]][0] += 1
    por_archivo[c["archivo"]][1] += c["resultado"] == "PASA"
pasan = sum(c["resultado"] == "PASA" for c in casos)
fallan = [f"{c['archivo']} › {c['caso']}" for c in casos if c["resultado"] == "FALLA"]
metricas = {
    "prueba": "CN-04", "archivos_spec": len(por_archivo), "casos": len(casos), "pasan": pasan,
    "fallan": len(fallan), "omitidas": sum(c["resultado"] == "OMITIDA" for c in casos),
    "porcentaje": round(100 * pasan / len(casos), 1) if casos else 0,
    "duracion_total_s": round(sum(c["segundos"] for c in casos), 1),
    "por_archivo": {a: f"{p}/{n}" for a, (n, p) in sorted(por_archivo.items())},
    "casos_que_fallan": fallan,
    "veredicto": "PASA" if casos and not fallan else "OBSERVADO",
}
guardar_json(ev.parent / "metricas.json", metricas)
print(json.dumps(metricas, ensure_ascii=False, indent=2))
