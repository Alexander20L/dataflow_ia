"""CB-09 — Cobertura de los códigos de error estables del backend.

1. Inventario (estático): recorre el AST de apps/api/src y anota cada lugar donde se crea un error con
   código estable (`ApplicationError("CODIGO", …)` y sus fábricas `fail`, `problem`, `failure`,
   `refusal`, `AIProviderError`).
2. Verificado (estático): el código aparece literalmente en alguna prueba (pytest o E2E), es decir,
   alguna prueba comprueba ese error.
3. Ejercitado (dinámico): la línea que crea el error se ejecutó durante la batería completa, según el
   coverage.json de CB-01.
4. Observado desde fuera: el código aparece en los resultados o evidencias de las pruebas de caja negra
   (pruebas-de-calidad/caja-negra/*/resultados.csv y evidencias/*.txt), si ya se ejecutaron.

Uso: python codigos.py <evidencias> <coverage.json de CB-01>
"""

import ast
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
SRC = RAIZ / "apps/api/src/dataflow"
CODIGO = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$")
FABRICAS = {"ApplicationError", "fail", "problem", "failure", "refusal", "AIProviderError"}

ev = Path(sys.argv[1])
cobertura = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
ejecutadas: dict[str, set[int]] = {}
for nombre, datos in cobertura["files"].items():
    rel = nombre.replace("\\", "/").split("src/dataflow/")[-1]
    ejecutadas[rel] = set(datos["executed_lines"])

sitios: dict[str, list[tuple[str, int, bool]]] = defaultdict(list)
for archivo in sorted(SRC.rglob("*.py")):
    rel = str(archivo.relative_to(SRC)).replace("\\", "/")
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if not (isinstance(nodo, ast.Call) and nodo.args):
            continue
        nombre = nodo.func.id if isinstance(nodo.func, ast.Name) else getattr(nodo.func, "attr", "")
        primero = nodo.args[0]
        if (nombre in FABRICAS and isinstance(primero, ast.Constant)
                and isinstance(primero.value, str) and CODIGO.match(primero.value)):
            lineas = set(range(nodo.lineno, (nodo.end_lineno or nodo.lineno) + 1))
            ejecutada = bool(lineas & ejecutadas.get(rel, set()))
            sitios[primero.value].append((rel, nodo.lineno, ejecutada))

textos_pruebas = "\n".join(
    p.read_text(encoding="utf-8", errors="replace")
    for p in [*(RAIZ / "apps/api/tests").rglob("*.py"), *(RAIZ / "apps/web/tests").rglob("*.ts")]
)
CAJA_NEGRA = RAIZ / "pruebas-de-calidad/caja-negra"
textos_caja_negra = "\n".join(
    p.read_text(encoding="utf-8", errors="replace")
    for p in [*CAJA_NEGRA.glob("*/resultados.csv"), *CAJA_NEGRA.glob("*/evidencias/*.txt")]
)


def modulo(ruta: str) -> str:
    partes = ruta.split("/")
    return partes[1] if partes[0] == "modules" else partes[0].removesuffix(".py")


filas = []
for codigo, lugares in sorted(sitios.items()):
    verificado = re.search(rf"\b{codigo}\b", textos_pruebas) is not None
    ejercitado = any(e for _, _, e in lugares)
    filas.append({
        "codigo": codigo, "modulo": modulo(lugares[0][0]), "lugares": len(lugares),
        "verificado_por_una_prueba": "sí" if verificado else "no",
        "ejercitado_en_la_bateria": "sí" if ejercitado else "no",
        "observado_en_caja_negra": "sí" if re.search(rf"\b{codigo}\b", textos_caja_negra) else "no",
        "archivos": "; ".join(sorted({f"{a}:{l}" for a, l, _ in lugares})),
    })
with (ev.parent / "codigos-de-error.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)

total = len(filas)
verificados = sum(f["verificado_por_una_prueba"] == "sí" for f in filas)
ejercitados = sum(f["ejercitado_en_la_bateria"] == "sí" for f in filas)
ninguno = [f["codigo"] for f in filas
           if f["verificado_por_una_prueba"] == "no" and f["ejercitado_en_la_bateria"] == "no"]
sin_bateria_pero_caja_negra = [f["codigo"] for f in filas if f["codigo"] in ninguno
                               and f["observado_en_caja_negra"] == "sí"]
por_modulo: dict[str, list[int]] = defaultdict(lambda: [0, 0])
for f in filas:
    por_modulo[f["modulo"]][0] += 1
    por_modulo[f["modulo"]][1] += f["verificado_por_una_prueba"] == "sí" or f["ejercitado_en_la_bateria"] == "sí"
metricas = {
    "prueba": "CB-09",
    "codigos_distintos": total,
    "lugares_que_crean_errores": sum(f["lugares"] for f in filas),
    "verificados_por_una_prueba": verificados,
    "verificados_%": round(100 * verificados / total, 1),
    "ejercitados_en_la_bateria": ejercitados,
    "ejercitados_%": round(100 * ejercitados / total, 1),
    "sin_ninguna_prueba": len(ninguno),
    "observados_en_caja_negra": sum(f["observado_en_caja_negra"] == "sí" for f in filas),
    "sin_bateria_pero_cubiertos_por_caja_negra": sin_bateria_pero_caja_negra,
    "con_alguna_prueba_por_modulo": {m: f"{c}/{n}" for m, (n, c) in sorted(por_modulo.items())},
    "codigos_sin_ninguna_prueba": ninguno,
    "umbral_%": 80,
}
metricas["veredicto"] = "PASA" if metricas["verificados_%"] >= 80 and metricas["ejercitados_%"] >= 80 else "OBSERVADO"
(ev.parent / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(metricas, ensure_ascii=False, indent=2))
