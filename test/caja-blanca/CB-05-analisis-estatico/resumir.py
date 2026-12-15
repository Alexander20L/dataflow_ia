"""Resume las salidas de CB-05 en metricas.json y complejidad.csv."""

import csv
import json
import re
import statistics
import sys
from pathlib import Path

ev = Path(sys.argv[1])
carpeta = ev.parent


def leer(nombre: str) -> str:
    return (ev / nombre).read_text(encoding="utf-8", errors="replace")


def salida(nombre: str) -> int:
    m = re.search(r"exit=(-?\d+)\s*$", leer(nombre))
    return int(m.group(1)) if m else -1


ruff = leer("ruff-check.txt")
mypy = leer("mypy.txt")
fmt = leer("ruff-format.txt")
filas = []
for linea in leer("complejidad-ruff.txt").splitlines():
    m = re.match(r"(.+?):(\d+):\d+: C901 `(.+?)` is too complex \((\d+) > 1\)", linea)
    if m:
        modulo = m.group(1).replace("\\", "/").split("src/dataflow/")[-1]
        filas.append({"archivo": modulo, "linea": int(m.group(2)), "funcion": m.group(3),
                      "complejidad": int(m.group(4))})
filas.sort(key=lambda f: -f["complejidad"])
with (carpeta / "complejidad.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["archivo", "linea", "funcion", "complejidad", "riesgo"])
    w.writeheader()
    for f in filas:
        c = f["complejidad"]
        riesgo = "bajo" if c <= 10 else "moderado" if c <= 20 else "alto" if c <= 50 else "muy alto"
        w.writerow({**f, "riesgo": riesgo})

valores = [f["complejidad"] for f in filas]
mypy_ok = re.search(r"Success: no issues found in (\d+) source files", mypy)
fmt_ok = re.search(r"(\d+) files already formatted", fmt)
metricas = {
    "prueba": "CB-05",
    "ruff_check": {"exit": salida("ruff-check.txt"), "incidencias": 0 if "All checks passed" in ruff else len(re.findall(r"^\S+:\d+:\d+:", ruff, re.M))},
    "ruff_format": {"exit": salida("ruff-format.txt"), "archivos_formateados": int(fmt_ok.group(1)) if fmt_ok else None},
    "mypy_strict": {"exit": salida("mypy.txt"), "archivos": int(mypy_ok.group(1)) if mypy_ok else None,
                    "errores": 0 if mypy_ok else len(re.findall(r": error:", mypy))},
    "eslint": {"exit": salida("eslint.txt")},
    "tsc": {"exit": salida("tsc.txt")},
    "complejidad": {
        "funciones_con_decisiones": len(valores),
        "media": round(statistics.mean(valores), 2) if valores else 0,
        "mediana": statistics.median(valores) if valores else 0,
        "maxima": max(valores) if valores else 0,
        "funcion_maxima": filas[0]["funcion"] + " (" + filas[0]["archivo"] + ")" if filas else None,
        "riesgo_bajo_1_10": sum(1 for v in valores if v <= 10),
        "riesgo_moderado_11_20": sum(1 for v in valores if 11 <= v <= 20),
        "riesgo_alto_21_50": sum(1 for v in valores if 21 <= v <= 50),
        "riesgo_muy_alto_mas_50": sum(1 for v in valores if v > 50),
        "porcentaje_hasta_10": round(100 * sum(1 for v in valores if v <= 10) / len(valores), 1) if valores else 0,
    },
}
herramientas = ["ruff_check", "ruff_format", "mypy_strict", "eslint", "tsc"]
metricas["veredicto"] = "PASA" if all(metricas[h]["exit"] == 0 for h in herramientas) else "FALLA"
(carpeta / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(metricas, ensure_ascii=False, indent=2))
