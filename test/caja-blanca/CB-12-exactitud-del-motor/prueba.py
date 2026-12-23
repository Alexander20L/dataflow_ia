"""CB-12 — Exactitud del motor de consultas frente a un cálculo independiente (caja blanca).

Ejecuta test/antecedentes/calculo_motor.py (12 consultas × 3 tamaños). Uso: python prueba.py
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
subprocess.run([sys.executable, "-B", str(ANT / "calculo_motor.py")], check=True, env=os.environ | {"PYTHONUTF8": "1"})
d = json.loads((ANT / "resultados/calculo.json").read_text(encoding="utf-8"))
caso = Caso("CB-12", AQUI)
for f in d["filas"]:
    caso(f"{f['pregunta']}-{f['filas']}", f"{f['texto']} ({f['filas']} filas)", str(f["verdad"]), f["valor"], f["correcta"])
caso.cerrar(por_tamano=d["resumen"])
