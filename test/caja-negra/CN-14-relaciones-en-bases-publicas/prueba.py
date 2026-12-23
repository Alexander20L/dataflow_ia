"""CN-14 — Relaciones entre tablas en cuatro bases públicas con sus claves reales (caja negra).

Uso: python prueba.py <carpeta con chinook.sqlite e instnwnd.sql>
"""

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))

import json  # noqa: E402
import subprocess  # noqa: E402

from aislado import Caso  # noqa: E402

ANT = CALIDAD / "antecedentes"
BASES = ("northwind", "chinook", "tpch", "tpcds")
procesos = [
    subprocess.Popen([sys.executable, "-B", str(ANT / "relaciones_publicas.py"), b, sys.argv[1]],
                     env=os.environ | {"PYTHONUTF8": "1"})
    for b in BASES
]  # fmt: skip
assert not any(p.wait() for p in procesos), "relaciones_publicas.py terminó con error"

caso = Caso("CN-14", AQUI)
cifras = {}
for i, b in enumerate(BASES, 1):
    d = json.loads((ANT / "resultados" / f"relaciones_{b}.json").read_text(encoding="utf-8"))
    s, dec = d["metodos"]["sistema"], d["metodos"]["declaradas"]
    total = d["relaciones_verdaderas"]
    cifras |= {f"{b}_f1": round(s["f1"], 3), f"{b}_vp": f"{s['vp']}/{total}", f"{b}_declaradas": f"{dec['vp']}/{total}"}
    caso(f"R{i}a", f"{b}: relaciones inventadas", "0", s["fp"], s["fp"] == 0)
    caso(f"R{i}b", f"{b}: relaciones detectadas sin claves declaradas", "recall ≥ 0,80",
         f"{s['vp']}/{total} (F1 {s['f1']:.3f})", "PASA" if s["recall"] >= 0.8 else "OBSERVADO")  # fmt: skip
    caso(f"R{i}c", f"{b}: relaciones aceptadas con claves declaradas", "recall ≥ 0,80 y 0 falsas",
         f"{dec['vp']}/{total}, {dec['fp']} falsas", dec["recall"] >= 0.8 and dec["fp"] == 0)  # fmt: skip
caso.cerrar(**cifras)
