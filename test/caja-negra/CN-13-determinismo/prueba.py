"""CN-13 — Determinismo: mismo archivo, mismo resultado, en dos pasadas desde cero (caja negra).

Ejecuta test/determinismo y resume su veredicto. Uso: python prueba.py
"""

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))
sys.path.insert(0, str(CALIDAD / "determinismo"))

import json  # noqa: E402

import ejecutar  # noqa: E402
from aislado import Caso  # noqa: E402

ejecutar.EVIDENCIAS = EV  # la corrida completa publicada en test/determinismo/evidencias no se toca
sys.argv = [sys.argv[0]]
try:
    ejecutar.main()
except SystemExit as fin:
    print("salida:", fin.code)

r = json.loads((EV / "resumen.json").read_text(encoding="utf-8"))
print(json.dumps({k: v for k, v in r.items() if k != "analisis"}, ensure_ascii=False, indent=1))


def entero(clave: str) -> tuple[str, bool]:
    a, b = str(r[clave]).split(" de ")
    return f"{a}/{b}", a == b


caso = Caso("CN-13", AQUI)
caso("D01", "Análisis completos idénticos en las dos pasadas y a la referencia", "0 diferencias",
     f"{len(r['analisis'])} análisis, {len(r['diferencias'])} diferencias", not r["diferencias"])  # fmt: skip
for ident, clave, que in (
    ("D02", "efectos_encontrados", "Efectos sembrados que se encuentran"),
    ("D03", "caja_negra", "Condiciones de caja negra por la API"),
    ("D04", "caja_blanca", "Caminos de caja blanca"),
):
    valor, ok = entero(clave)
    caso(ident, que, "todos", valor, ok)
caso.cerrar(analisis=len(r["analisis"]), diferencias=len(r["diferencias"]), efectos=entero("efectos_encontrados")[0],
            condiciones=entero("caja_negra")[0], caminos=entero("caja_blanca")[0])  # fmt: skip
