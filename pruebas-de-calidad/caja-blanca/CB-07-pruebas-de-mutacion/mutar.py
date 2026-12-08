"""CB-07 — Herramienta de mutación propia (sin dependencias; mutmut no funciona en Windows).

Para cada módulo objetivo genera mutantes de un solo cambio sobre el AST (operador relacional,
lógico o aritmético, constante, negación o valor de retorno booleano), ejecuta las pruebas con el
módulo mutado inyectado en `sys.modules` (plugin `inyectar_mutante`) y anota si alguna prueba falla
(mutante «muerto») o si todas pasan («sobreviviente»). El código del repositorio no se modifica.

Uso: python mutar.py <evidencias> [--solo <modulo>]
"""

import ast
import copy
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
SRC = RAIZ / "apps/api/src"
CAJA_BLANCA = AQUI.parent

# Módulo → archivo de pruebas que lo ejerce (las pruebas de CB-02, CB-03 y CB-04).
OBJETIVOS = {
    "dataflow.platform.destinations": [CAJA_BLANCA / "CB-03-mcdc-destinos-de-bases/test_mcdc.py"],
    "dataflow.platform.canonical": [CAJA_BLANCA / "CB-02-caminos-basicos/test_caminos.py"],
    "dataflow.modules.exploration.statistics": [
        CAJA_BLANCA / "CB-04-bucles-y-flujo-de-datos/test_bucles.py"
    ],
}
# Funciones mutadas de cada módulo (las que esas pruebas tienen como objetivo).
FUNCIONES = {
    "dataflow.platform.destinations": {"decide", "is_public", "is_denied", "embedded_ipv4"},
    "dataflow.platform.canonical": {"canonical"},
    "dataflow.modules.exploration.statistics": {"benjamini_hochberg", "chi_square", "kruskal_wallis"},
}

CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE,
       ast.GtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult,
       ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult, ast.Pow: ast.Mult, ast.BitAnd: ast.BitOr}
BOOL = {ast.And: ast.Or, ast.Or: ast.And}
SIMBOLO = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=",
           ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not", ast.Add: "+",
           ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%",
           ast.Pow: "**", ast.BitAnd: "&", ast.BitOr: "|", ast.And: "and", ast.Or: "or"}


def puntos(arbol: ast.Module, funciones: set[str]) -> list[tuple[ast.AST, str, int, str]]:
    """(nodo, tipo, línea, descripción) de cada mutación posible dentro de las funciones."""
    encontrados = []
    for funcion in ast.walk(arbol):
        if not (isinstance(funcion, ast.FunctionDef) and funcion.name in funciones):
            continue
        for nodo in ast.walk(funcion):
            if isinstance(nodo, ast.Compare):
                for i, op in enumerate(nodo.ops):
                    if type(op) in CMP:
                        d = f"{SIMBOLO[type(op)]} → {SIMBOLO[CMP[type(op)]]}"
                        encontrados.append((nodo, f"cmp:{i}", nodo.lineno, f"{funcion.name}: {d}"))
            elif isinstance(nodo, ast.BinOp) and type(nodo.op) in BIN:
                d = f"{SIMBOLO[type(nodo.op)]} → {SIMBOLO[BIN[type(nodo.op)]]}"
                encontrados.append((nodo, "bin", nodo.lineno, f"{funcion.name}: {d}"))
            elif isinstance(nodo, ast.BoolOp):
                d = f"{SIMBOLO[type(nodo.op)]} → {SIMBOLO[BOOL[type(nodo.op)]]}"
                encontrados.append((nodo, "bool", nodo.lineno, f"{funcion.name}: {d}"))
            elif isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.Not):
                encontrados.append((nodo, "not", nodo.lineno, f"{funcion.name}: se quita `not`"))
            elif isinstance(nodo, ast.Constant) and type(nodo.value) in (int, float) and not isinstance(nodo.value, bool):
                d = f"constante {nodo.value!r} → {nodo.value + 1!r}"
                encontrados.append((nodo, "const", nodo.lineno, f"{funcion.name}: {d}"))
            elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, bool):
                d = f"{nodo.value} → {not nodo.value}"
                encontrados.append((nodo, "boolconst", nodo.lineno, f"{funcion.name}: {d}"))
    return encontrados


def aplicar(arbol: ast.Module, indice: int, funciones: set[str]) -> ast.Module:
    mutado = copy.deepcopy(arbol)
    nodo, tipo, _, _ = puntos(mutado, funciones)[indice]
    if tipo.startswith("cmp:"):
        i = int(tipo.split(":")[1])
        nodo.ops[i] = CMP[type(nodo.ops[i])]()  # type: ignore[attr-defined]
    elif tipo == "bin":
        nodo.op = BIN[type(nodo.op)]()  # type: ignore[attr-defined]
    elif tipo == "bool":
        nodo.op = BOOL[type(nodo.op)]()  # type: ignore[attr-defined]
    elif tipo == "not":
        reemplazo = nodo.operand  # type: ignore[attr-defined]

        class Quitar(ast.NodeTransformer):
            def visit_UnaryOp(self, n: ast.UnaryOp) -> ast.AST:
                return reemplazo if n is nodo else self.generic_visit(n)

        mutado = Quitar().visit(mutado)
    elif tipo == "const":
        nodo.value = nodo.value + 1  # type: ignore[attr-defined]
    elif tipo == "boolconst":
        nodo.value = not nodo.value  # type: ignore[attr-defined]
    return ast.fix_missing_locations(mutado)


def ejecutar(modulo: str, fuente: str, pruebas: list[Path]) -> tuple[str, float]:
    with tempfile.TemporaryDirectory() as tmp:
        archivo = Path(tmp) / "mutante.py"
        archivo.write_text(fuente, encoding="utf-8")
        env = {**os.environ, "MUTANTE_MODULO": modulo, "MUTANTE_ARCHIVO": str(archivo),
               "PYTHONPATH": str(AQUI) + os.pathsep + str(SRC)}
        inicio = time.perf_counter()
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", *map(str, pruebas), "-q", "-x",
                 "-p", "inyectar_mutante", "-p", "no:cacheprovider"],
                cwd=RAIZ, env=env, capture_output=True, text=True, timeout=120,
            )
        except subprocess.TimeoutExpired:
            return "muerto (tiempo)", time.perf_counter() - inicio
        segundos = time.perf_counter() - inicio
        if r.returncode == 0:
            return "sobrevive", segundos
        if r.returncode == 1:
            return "muerto", segundos
        return f"error ({r.returncode})", segundos


def main() -> None:
    evidencias = Path(sys.argv[1])
    evidencias.mkdir(parents=True, exist_ok=True)
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    filas = []
    for modulo, pruebas in OBJETIVOS.items():
        if solo and modulo != solo:
            continue
        ruta = SRC / (modulo.replace(".", "/") + ".py")
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        funciones = FUNCIONES[modulo]
        base, _ = ejecutar(modulo, ast.unparse(arbol), pruebas)
        if base != "sobrevive":
            raise SystemExit(f"Las pruebas no pasan con el módulo original de {modulo}: {base}")
        for indice, (_, _, linea, descripcion) in enumerate(puntos(arbol, funciones)):
            fuente = ast.unparse(aplicar(arbol, indice, funciones))
            resultado, segundos = ejecutar(modulo, fuente, pruebas)
            filas.append({"modulo": modulo, "id": f"{modulo.rsplit('.', 1)[-1]}-{indice + 1:03d}",
                          "linea": linea, "mutacion": descripcion, "resultado": resultado,
                          "segundos": round(segundos, 2)})
            print(f"{filas[-1]['id']:22} l.{linea:<4} {descripcion:55} {resultado}", flush=True)
    with (evidencias / "mutantes.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    resumen = {}
    for modulo in {f["modulo"] for f in filas}:
        de = [f for f in filas if f["modulo"] == modulo]
        muertos = sum(f["resultado"].startswith("muerto") for f in de)
        resumen[modulo] = {"mutantes": len(de), "muertos": muertos,
                           "sobrevivientes": len(de) - muertos,
                           "puntuacion_%": round(100 * muertos / len(de), 1)}
    (evidencias / "resumen-mutacion.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
