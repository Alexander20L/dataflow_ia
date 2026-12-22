"""Comprueba que la comparación detecta cambios reales y sólo perdona lo que debe.

    apps/api/.venv/Scripts/python.exe test/determinismo/prueba_del_detector.py

Sin servidor: parte de un análisis guardado en `referencia/` y lo altera de una en una.
"""

from __future__ import annotations

import copy
import json
import uuid
from pathlib import Path

from normalizar import diferencias, neutralizar

base = json.loads(
    (Path(__file__).parent / "referencia/analisis/reglas-factor.json").read_text(encoding="utf-8")
)


def cambia(texto: str, alterar) -> None:  # noqa: ANN001
    copia = copy.deepcopy(base)
    alterar(copia)
    assert len(diferencias(base, copia)) >= 1, f"No detectó: {texto}"
    print(f"DETECTA  {texto}")


def resultado(d: dict) -> dict:
    return next(r for r in d["exploration"]["exploration"]["results"] if r["rows"])


def una_cifra(d: dict) -> None:
    figura = resultado(d)["rows"][0]["figures"][0]
    figura["value"] = figura["value"] + "1"


def una_clase(d: dict) -> None:
    nodo = d["exploration"]["exploration"]["nodes"][0]
    nodo["classification"] = "relevant" if nodo["classification"] != "relevant" else "discarded"


def otro_orden(d: dict) -> None:
    d["exploration"]["exploration"]["nodes"].reverse()


cambia("una cifra distinta en un resultado", una_cifra)
cambia("una clase distinta en una investigación", una_clase)
cambia("los mismos nodos en otro orden", otro_orden)
cambia("una sección menos en el informe", lambda d: d["report"].popitem())
cambia("una palabra menos en el PDF", lambda d: d["pdf"].pop())

# Dos ejecuciones con identificadores, fechas y duraciones distintos son iguales…
a, b, c = (str(uuid.uuid4()) for _ in range(3))
uno = {"id": a, "ref": a, "fecha": "2026-01-01T10:00:00.5Z", "elapsed_ms": 10, "total": "5"}
dos = {"id": b, "ref": b, "fecha": "2026-02-02T11:00:00Z", "elapsed_ms": 99, "total": "5"}
assert neutralizar(uno) == neutralizar(dos)
print("PERDONA  identificadores, fecha de ejecución y duración")
# … pero no si una referencia apunta a otro elemento, ni si cambia una fecha de los datos.
assert neutralizar(uno) != neutralizar(dos | {"ref": c})
print("DETECTA  una referencia que apunta a otro elemento")
assert neutralizar({"desde": "2025-01-01"}) != neutralizar({"desde": "2025-01-02"})
print("DETECTA  una fecha distinta en los datos")
