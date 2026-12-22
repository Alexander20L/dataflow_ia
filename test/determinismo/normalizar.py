"""Neutraliza sólo lo que cambia por diseño en cada ejecución. Nada más.

Se sustituyen por una etiqueta estable:

- identificadores UUID y huellas SHA-256 calculadas a partir de ellos (evidencias, artefactos), por
  orden de aparición: `<id 1>`, `<huella 3>`. Una referencia que apunte a otro sitio se detecta;
- la forma corta de una huella (sus 12 primeros caracteres), con la misma etiqueta que la larga;
- la fecha y hora de la ejecución, las duraciones en milisegundos y `max_seconds` (el tiempo que le
  quedaba al trabajo al empezar la investigación: 294 o 295 s según tarde en arrancar).

Cifras, textos, clases, orden de las listas y claves se comparan tal cual, carácter por carácter.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
HUELLA = re.compile(r"\b[0-9a-f]{64}\b")
CORTA = re.compile(r"\b[0-9a-f]{12}\b")
# Sólo marcas con hora: las fechas de los datos (2025-01-31) nunca se tocan.
MARCA = re.compile(
    r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)|\b\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC"
)
DURACIONES = {"elapsed_ms", "latency_ms", "duration_ms", "max_seconds"}


def neutralizar(datos: Any) -> Any:
    """Copia de `datos` (JSON) con los valores propios de la ejecución sustituidos."""
    ids: dict[str, str] = {}
    huellas: dict[str, str] = {}
    cortas: dict[str, str] = {}

    def buscar(valor: Any) -> None:
        if isinstance(valor, dict):
            for v in valor.values():
                buscar(v)
        elif isinstance(valor, list):
            for v in valor:
                buscar(v)
        elif isinstance(valor, str):
            for u in UUID.findall(valor):
                ids.setdefault(u, f"<id {len(ids) + 1}>")
            for h in HUELLA.findall(valor):
                huellas.setdefault(h, f"<huella {len(huellas) + 1}>")
                cortas.setdefault(h[:12], huellas[h])

    def texto(valor: str) -> str:
        valor = UUID.sub(lambda m: ids[m[0]], valor)
        valor = HUELLA.sub(lambda m: huellas[m[0]], valor)
        valor = CORTA.sub(lambda m: cortas.get(m[0], m[0]), valor)
        return MARCA.sub("<fecha de ejecución>", valor)

    def copiar(valor: Any, clave: str = "") -> Any:
        if isinstance(valor, dict):
            return {texto(k): copiar(v, k) for k, v in valor.items()}
        if isinstance(valor, list):
            return [copiar(v) for v in valor]
        if isinstance(valor, str):
            return texto(valor)
        if clave in DURACIONES and isinstance(valor, int | float):
            return "<duración>"
        return valor

    buscar(datos)
    return copiar(datos)


def canonico(datos: Any) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True)


def sha256(datos: Any) -> str:
    contenido = datos if isinstance(datos, bytes) else canonico(datos).encode()
    return hashlib.sha256(contenido).hexdigest()


def diferencias(a: Any, b: Any, ruta: str = "") -> list[str]:
    """Rutas JSON en las que `a` y `b` no coinciden, con los dos valores."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [
            d
            for k in sorted(a.keys() | b.keys())
            for d in diferencias(a.get(k, "<falta>"), b.get(k, "<falta>"), f"{ruta}/{k}")
        ]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [
            d
            for i, (x, y) in enumerate(zip(a, b, strict=True))
            for d in diferencias(x, y, f"{ruta}[{i}]")
        ]
    return [] if a == b else [f"{ruta}: {str(a)[:120]!r} ≠ {str(b)[:120]!r}"]
