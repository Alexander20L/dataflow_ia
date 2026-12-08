"""Oráculo independiente de CB-06: reconstruye el grafo de dependencias entre módulos.

No reutiliza el código de tests/test_architecture.py: recorre los imports con `ast`, construye el
grafo módulo → módulo, busca ciclos (DFS) y lista las importaciones entre módulos que no pasan por
`public` o `contracts`. Escribe dependencias.csv, violaciones.csv y grafo.mmd (Mermaid).
"""

import ast
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
MODULOS = RAIZ / "apps/api/src/dataflow/modules"
salida = Path(sys.argv[1])

aristas: dict[tuple[str, str], int] = defaultdict(int)
violaciones: list[dict[str, str]] = []
archivos = 0
for archivo in sorted(MODULOS.rglob("*.py")):
    archivos += 1
    propio = archivo.relative_to(MODULOS).parts[0]
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    for nodo in ast.walk(arbol):
        nombres: list[str] = []
        if isinstance(nodo, ast.Import):
            nombres = [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.level == 0:
            nombres = [nodo.module]
        for nombre in nombres:
            partes = nombre.split(".")
            if partes[:2] != ["dataflow", "modules"] or len(partes) < 3:
                continue
            destino = partes[2]
            if destino == propio:
                continue
            aristas[(propio, destino)] += 1
            if len(partes) < 4 or partes[3] not in {"public", "contracts"}:
                violaciones.append({
                    "archivo": str(archivo.relative_to(RAIZ)).replace("\\", "/"),
                    "linea": str(nodo.lineno), "importa": nombre,
                })

grafo: dict[str, set[str]] = defaultdict(set)
for (a, b) in aristas:
    grafo[a].add(b)
modulos = sorted({p.name for p in MODULOS.iterdir() if p.is_dir() and not p.name.startswith("__")})

# Búsqueda de ciclos con DFS (blanco/gris/negro).
estado = {m: 0 for m in modulos}
ciclos: list[list[str]] = []


def dfs(m: str, pila: list[str]) -> None:
    estado[m] = 1
    pila.append(m)
    for n in sorted(grafo[m]):
        if estado.get(n, 0) == 1:
            ciclos.append(pila[pila.index(n):] + [n])
        elif estado.get(n, 0) == 0:
            dfs(n, pila)
    pila.pop()
    estado[m] = 2


for m in modulos:
    if estado[m] == 0:
        dfs(m, [])

with (salida / "dependencias.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["modulo", "depende_de", "imports"])
    for (a, b), n in sorted(aristas.items()):
        w.writerow([a, b, n])
with (salida / "violaciones.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["archivo", "linea", "importa"])
    w.writeheader()
    w.writerows(violaciones)
lineas = ["flowchart LR"] + [f"    {a} --> {b}" for (a, b) in sorted(aristas)]
(salida / "grafo.mmd").write_text("\n".join(lineas) + "\n", encoding="utf-8")

resultado = {
    "archivos_analizados": archivos,
    "modulos": len(modulos),
    "dependencias_entre_modulos": len(aristas),
    "imports_entre_modulos": sum(aristas.values()),
    "ciclos": ciclos,
    "imports_fuera_de_public_o_contracts": len(violaciones),
    "modulos_sin_dependencias": [m for m in modulos if not grafo[m]],
}
print(json.dumps(resultado, ensure_ascii=False, indent=2))
(salida / "oraculo.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
