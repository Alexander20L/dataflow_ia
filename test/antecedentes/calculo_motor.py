"""¿Calcula bien el motor de DataFlow AI?

Doce preguntas de cálculo sobre muestras de 50, 200 y 1 000 filas (semilla fija) del archivo de ventas
de las pruebas. Responde el motor real de la exploración (`exploration.engine.compute`) y la respuesta
correcta la calcula un programa independiente (fracciones exactas de Python, sin Polars). Cuenta como
correcta una cifra a 0,01 o menos de la verdadera.

    python calculo_motor.py
"""

from __future__ import annotations

import csv
import io
import json
import random
import sys
from fractions import Fraction
from pathlib import Path
from statistics import median
from typing import Any

import polars as pl

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "apps/api/src"))

from dataflow.modules.exploration.contracts import ExploreQuery
from dataflow.modules.exploration.engine import compute

DATOS = RAIZ / "test/determinismo/datos/ventas_tiendas_2025.csv"
SALIDA = AQUI / "resultados" / "calculo.json"
TAMANOS = (50, 200, 1000)
TOLERANCIA = Fraction(1, 100)

Fila = dict[str, str]


def F(x: str) -> Fraction:
    return Fraction(x)


def suma(filas: list[Fila], c: str) -> Fraction:
    return sum((F(f[c]) for f in filas), Fraction(0))


def donde(filas: list[Fila], **k: str) -> list[Fila]:
    return [f for f in filas if all(f[c] == v for c, v in k.items())]


def por_producto(filas: list[Fila]) -> Fraction:
    return max(
        suma(donde(filas, producto=p), "cantidad")
        for p in {f["producto"] for f in filas}
    )


Q = ExploreQuery
# (id, pregunta, verdad independiente, consulta del motor)
PREGUNTAS: list[tuple[str, str, Any, ExploreQuery]] = [
    ("p01", "¿Cuántas ventas (filas) hay?", lambda f: Fraction(len(f)), Q(kind="aggregate", aggregation="count")),
    ("p02", "¿Cuál es la suma de total?", lambda f: suma(f, "total"), Q(kind="aggregate", measure="total", aggregation="sum")),
    ("p03", "¿Cuál es el promedio de total?", lambda f: suma(f, "total") / len(f), Q(kind="aggregate", measure="total", aggregation="mean")),
    ("p04", "¿Cuál es la mediana de total?", lambda f: median(F(x["total"]) for x in f), Q(kind="aggregate", measure="total", aggregation="median")),
    ("p05", "¿Cuál es la suma de total de la región Arequipa?", lambda f: suma(donde(f, region="Arequipa"), "total"),
     Q(kind="aggregate", measure="total", aggregation="sum", filter_column="region", filter_value="Arequipa")),
    ("p06", "¿Cuál es el promedio de total del canal Web?", lambda f: suma(donde(f, canal="Web"), "total") / len(donde(f, canal="Web")),
     Q(kind="aggregate", measure="total", aggregation="mean", filter_column="canal", filter_value="Web")),
    ("p07", "¿Cuántas ventas hay de la categoría Hogar?", lambda f: Fraction(len(donde(f, categoria="Hogar"))),
     Q(kind="aggregate", aggregation="count", filter_column="categoria", filter_value="Hogar")),
    ("p08", "¿Cuántas unidades (suma de cantidad) vendió el producto con más unidades?", por_producto,
     Q(kind="top", measure="cantidad", aggregation="sum", dimensions=["producto"], limit=1)),
    ("p09", "¿Cuál es la suma de total de marzo de 2025?", lambda f: suma([x for x in f if x["fecha"][:7] == "2025-03"], "total"),
     Q(kind="evolution", measure="total", aggregation="sum")),
    ("p10", "¿Cuál es la mediana de total de la categoría Hogar?", lambda f: median(F(x["total"]) for x in donde(f, categoria="Hogar")),
     Q(kind="aggregate", measure="total", aggregation="median", filter_column="categoria", filter_value="Hogar")),
    ("p11", "¿Cuál es la suma de total de la región Arequipa en el canal Tienda?", lambda f: suma(donde(f, region="Arequipa", canal="Tienda"), "total"),
     Q(kind="aggregate", measure="total", aggregation="sum", dimensions=["canal"], filter_column="region", filter_value="Arequipa")),
    ("p12", "¿Cuál es la suma de total dividida entre la suma de cantidad?", lambda f: suma(f, "total") / suma(f, "cantidad"),
     Q(kind="ratio", measure="total", measure_b="cantidad")),
]  # fmt: skip
GRUPO = {"p09": "2025-03", "p11": "Tienda"}


def muestra(n: int) -> list[Fila]:
    with DATOS.open(encoding="utf-8", newline="") as a:
        filas = list(csv.DictReader(a))
    return [filas[i] for i in sorted(random.Random(2026).sample(range(len(filas)), n))]


def motor(filas: list[Fila], pid: str, consulta: ExploreQuery) -> str | None:
    b = io.BytesIO()
    pl.DataFrame({c: [f[c] or None for f in filas] for c in filas[0]}).write_parquet(b)
    r = compute(b.getvalue(), consulta, "experimento", ("date", ["fecha"]))
    if isinstance(r, str):
        return None
    if pid in GRUPO:
        fila = next((x for x in r.rows if GRUPO[pid] in x.groups), None)
    else:
        fila = r.rows[0]
    # Un cociente publica numerador, denominador y cociente: la respuesta es la última cifra.
    return fila.figures[-1].value if fila else None


def correcta(valor: Any, verdad: Fraction) -> bool:
    try:
        return abs(Fraction(str(valor)) - verdad) <= TOLERANCIA
    except (ValueError, ZeroDivisionError):
        return False


def main() -> None:
    filas: list[dict[str, Any]] = []
    resumen = {}
    for n in TAMANOS:
        datos = muestra(n)
        for i, pregunta, oraculo, consulta in PREGUNTAS:
            verdad, valor = oraculo(datos), motor(datos, i, consulta)
            filas.append(
                {"filas": n, "pregunta": i, "texto": pregunta, "valor": valor,
                 "verdad": float(verdad), "correcta": correcta(valor, verdad)}
            )  # fmt: skip
        aciertos = [f["correcta"] for f in filas if f["filas"] == n]
        resumen[str(n)] = f"{sum(aciertos)}/{len(aciertos)}"
    print(resumen)
    SALIDA.write_text(
        json.dumps({"resumen": resumen, "filas": filas}, ensure_ascii=False, indent=1)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
