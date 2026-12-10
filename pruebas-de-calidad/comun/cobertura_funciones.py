"""Cobertura de sentencias y ramas por función, a partir de un coverage.json (coverage.py ≥ 7.5).

Uso: python cobertura_funciones.py <coverage.json> <salida.csv> archivo.py:funcion [...]
Imprime y guarda, para cada función pedida, sentencias y ramas cubiertas.
"""

import csv
import json
import sys
from pathlib import Path

cov = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
salida = Path(sys.argv[2])
filas = []
for objetivo in sys.argv[3:]:
    archivo, funcion = objetivo.split(":")
    clave = next(k for k in cov["files"] if k.replace("\\", "/").endswith(archivo))
    datos = cov["files"][clave]["functions"][funcion]["summary"]
    filas.append({
        "funcion": f"{archivo}:{funcion}",
        "sentencias": datos["num_statements"],
        "sentencias_cubiertas": datos["covered_lines"],
        "ramas": datos.get("num_branches", 0),
        "ramas_cubiertas": datos.get("covered_branches", 0),
        "cobertura_%": round(datos["percent_covered"], 2),
    })
with salida.open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
for f in filas:
    print(f)
