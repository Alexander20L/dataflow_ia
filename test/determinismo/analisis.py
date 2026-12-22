"""Análisis completos de punta a punta: archivos fijos → siete resultados publicados y el PDF.

- `con_reglas` (sin IA): doce archivos con efectos sembrados y semilla fija
  (`apps/api/tests/analyst_benchmark.py`, Fase 38). Además de comparar, comprueba que se encuentra lo
  sembrado y que no hay falsas alarmas.
- `con_ia_simulada`: los tres archivos del anexo de caja negra (CSV, Excel y PDF) y los dos casos que
  usan sus condiciones.

Cada archivo recorre la carga, la inspección, la comprensión, la investigación, el dashboard y el
informe.
"""

from __future__ import annotations

import io
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber
from entorno import API_DIR, AQUI, Cliente
from normalizar import HUELLA, UUID, canonico, neutralizar

sys.path.insert(0, str(API_DIR / "tests"))
from analyst_benchmark import CASES, Published  # noqa: E402

DATOS = AQUI / "datos"
ARCHIVOS = ["ventas_tiendas_2025.csv", "personal_rotacion.xlsx", "inventario_almacenes.pdf"]
PAGINA = re.compile(r"\bpág\. \d+")
RESULTADOS = [
    "reading",
    "diagnostic",
    "automatic-analysis",
    "inspection",
    "comprehension",
    "exploration",
    "dashboard",
    "report",
]


@dataclass
class Analisis:
    proyecto: str
    version: str
    publicado: dict[str, Any]  # resultados ya neutralizados, listos para comparar
    comprobaciones: list[dict[str, Any]] = field(default_factory=list)


def texto_pdf(contenido: bytes, crudo: dict[str, Any]) -> str:
    """Texto del PDF con los identificadores que se partieron entre dos líneas vueltos a unir."""
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        texto = "\n".join(pagina.extract_text() or "" for pagina in pdf.pages)
    todo = canonico(crudo)
    propios = set(UUID.findall(todo)) | {h[:12] for h in HUELLA.findall(todo)}
    for valor in sorted(propios):
        texto = re.sub(r"\s*".join(map(re.escape, valor)), f" {valor} ", texto)
    return " ".join(PAGINA.sub(" ", texto).split())


def analizar(cliente: Cliente, nombre: str, archivo: str, contenido: bytes) -> Analisis:
    proyecto = cliente.proyecto(nombre)
    r = cliente.subir(proyecto, archivo, contenido)
    assert r.status_code == 202, r.text
    version = str(r.json()["id"])
    progreso = cliente.esperar(version)
    crudo: dict[str, Any] = {
        "etapas": [{"id": e["id"], "state": e["state"]} for e in progreso["stages"]]
    }
    for parte in RESULTADOS:
        respuesta = cliente.get(f"/versions/{version}/{parte}")
        assert respuesta.status_code == 200, f"{parte}: {respuesta.text}"
        crudo[parte] = respuesta.json()
    crudo["pdf"] = texto_pdf(cliente.get(f"/versions/{version}/report.pdf").content, crudo)
    # Todo el análisis junto: así también se comprueban las referencias de una parte a otra.
    publicado = neutralizar(crudo)
    # Del PDF, sus palabras y cifras: el código corto de cada evidencia cambia en cada ejecución y,
    # según el ancho de sus letras, mueve los saltos de línea y de página. El orden y el contenido
    # exacto se comparan en `report`, el documento del que se dibuja.
    publicado["pdf"] = sorted(set(publicado["pdf"].split()))
    return Analisis(proyecto, version, publicado)


def con_reglas(cliente: Cliente, avisar: Any) -> dict[str, Analisis]:
    hechos: dict[str, Analisis] = {}
    for caso in CASES:
        hecho = analizar(cliente, caso.title, caso.file_name, caso.build())
        partes = {
            p: hecho.publicado[p][p] or {} for p in ("inspection", "comprehension", "exploration")
        }
        hecho.comprobaciones = [
            {"tipo": c.kind, "que": c.text, "cumple": c.passed, "detalle": c.detail}
            for c in caso.checks(Published(**partes))
        ]
        hechos[caso.id] = hecho
        bien = sum(c["cumple"] for c in hecho.comprobaciones)
        avisar(f"  sin IA, {caso.id}: {bien}/{len(hecho.comprobaciones)} comprobaciones")
    return hechos


def con_ia_simulada(cliente: Cliente, avisar: Any) -> dict[str, Analisis]:
    hechos: dict[str, Analisis] = {}
    for caso in CASES:
        if caso.id in {"confusion", "cambio"}:
            hechos[caso.id] = analizar(cliente, caso.title, caso.file_name, caso.build())
            avisar(f"  IA simulada, {caso.id}")
    for archivo in ARCHIVOS:
        hechos[archivo] = analizar(
            cliente, Path(archivo).stem, archivo, (DATOS / archivo).read_bytes()
        )
        avisar(f"  IA simulada, {archivo}")
    return hechos
