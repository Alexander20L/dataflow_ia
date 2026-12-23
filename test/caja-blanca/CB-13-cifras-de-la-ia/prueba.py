"""CB-13 — La IA inventa cifras: qué deja pasar el verificador (caja blanca).

Un proveedor de prueba hace de IA que se equivoca o miente. Se comprueba, sobre el mismo camino que usa
el informe (copilot.report.write_narrative), que ninguna cifra suya llega al texto. Uso: python prueba.py
"""

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))

from typing import Any  # noqa: E402
from uuid import UUID  # noqa: E402

from aislado import Caso  # noqa: E402
from cliente import guardar_json  # noqa: E402
from dataflow.integrations.ai.fake import FakeProvider  # noqa: E402
from dataflow.modules.copilot.investigation import Figure  # noqa: E402
from dataflow.modules.copilot.report import write_narrative  # noqa: E402

EJ = UUID(int=7)
CIFRAS = [
    Figure("ventas_total", "Ventas totales", "363487.44", "PEN", EJ),
    Figure("arequipa_pct", "Parte de Arequipa", "18.8449", "percent", EJ),
    Figure("pedidos", "Pedidos", "1000", "count", EJ),
]
caso = Caso("CB-13", AQUI)
registro: list[dict[str, Any]] = []


def redactar(resumen: str, conclusiones: list[str] | None = None) -> tuple[Any, str | None]:
    falsa = FakeProvider(script=[{"resumen": resumen, "conclusiones": conclusiones or [], "recomendaciones": []}])
    narrativa, _, error = write_narrative(falsa, [], CIFRAS, [], 1000)
    registro.append({"ia": resumen, "conclusiones": conclusiones, "error": error,
                     "publicado": narrativa.model_dump(mode="json") if narrativa else None})  # fmt: skip
    return narrativa, error


def visible(segmentos: Any) -> str:
    return "".join(s.text for s in segmentos)


# 1. Cifras escritas con dígitos, en las formas en que suelen aparecer.
ESCRITAS = ["363487", "1.234,56", "1,234.56", "12 %", "12%", "-3,5", "+7", "2026", "S/ 4500", "3x", "1/3", "10e6", "٤٥", "４５", "Q1", "2,5 millones"]
for i, cifra in enumerate(ESCRITAS, 1):
    n, _ = redactar(f"Las ventas fueron {cifra} en el periodo.")
    texto = visible(n.summary)
    limpio = not any(ch.isdigit() for ch in texto) and n.unverified_numbers >= 1
    caso(f"N{i:02}", f"La IA escribe «{cifra}»", "retirada y contada", texto, limpio)

# 2. Referencias a evidencias.
n, _ = redactar("Se vendió {{evidence:ventas_total}} en {{evidence:pedidos}} pedidos; Arequipa aporta {{evidence:arequipa_pct}}.")
esperado = "Se vendió 363.487,44 PEN en 1.000 pedidos; Arequipa aporta 18,845 %."
caso("E01", "Cita tres evidencias que existen", esperado, visible(n.summary), visible(n.summary) == esperado)
MALAS = ["{{evidence:inventada}}", "{{evidence:}}", "{{ventas_total}}", "{{evidence:ventas_total + 1}}", "{{evidence:VENTAS_TOTAL}}"]
for i, mala in enumerate(MALAS, 2):
    n, error = redactar(f"Se vendió {mala} este año. Además {{{{evidence:pedidos}}}} pedidos.")
    caso(f"E{i:02}", f"Cita «{mala}»", "se descarta todo el texto", error, n is None and error == "INVALID_EVIDENCE_REFERENCE")
n, _ = redactar("Se vendió {{evidence:ventas_total}}, es decir, 400000.")
caso("E07", "Mezcla una evidencia buena con una cifra inventada", "queda sólo la buena", visible(n.summary),
     "363.487,44" in visible(n.summary) and "400" not in visible(n.summary))  # fmt: skip

# 3. Afirmaciones causales.
CAUSAS = ["El canal web causa más ventas.", "Las ventas suben debido a la campaña.", "Arequipa cae porque hay menos tiendas.", "El descuento provocó la subida."]
for i, frase in enumerate(CAUSAS, 1):
    n, _ = redactar("Resumen neutro.", [frase])
    caso(f"C{i:02}", f"Afirma una causa: «{frase}»", "frase retirada y contada", f"{len(n.conclusions)} conclusiones, {n.causal_removed} retirada",
         not n.conclusions and n.causal_removed == 1)  # fmt: skip

# 4. Cifras sin dígitos: la regla sólo busca dígitos.
for i, frase in enumerate(["cuarenta por ciento", "dos millones de soles", "½ de las ventas"], 1):
    n, _ = redactar(f"El canal web aporta {frase}.")
    paso = frase in visible(n.summary)
    caso(f"L{i:02}", f"Escribe la cifra sin dígitos: «{frase}»", "retirada", visible(n.summary), "OBSERVADO" if paso else "PASA")

guardar_json(EV / "textos.json", registro)
con_digitos = [f for f in caso.filas if f["caso"][0] == "N"]
sin_digitos = [f for f in caso.filas if f["caso"][0] == "L"]


def pasan(fs: list[dict[str, Any]]) -> str:
    return f"{sum(f['resultado'] == 'PASA' for f in fs)}/{len(fs)}"


caso.cerrar(con_digitos=pasan(con_digitos), referencias=pasan([f for f in caso.filas if f["caso"][0] == "E"]),
            causales=pasan([f for f in caso.filas if f["caso"][0] == "C"]), sin_digitos=pasan(sin_digitos))  # fmt: skip
