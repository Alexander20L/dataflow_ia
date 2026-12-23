"""CN-15 — Hallazgos falsos y efectos reales con datos de respuesta conocida (caja negra).

80 archivos de 2 000 filas con semilla fija (los del experimento D de test/evaluacion): 20 sin ningún
efecto y 60 con un efecto de tamaño conocido en una de cuatro variables. Uso: python prueba.py
"""

import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CALIDAD = AQUI.parents[1]
EV = AQUI / "evidencias"
sys.path.insert(0, str(CALIDAD / "comun"))
os.environ.setdefault("DETERMINISMO_PUERTO", "8035")

import math  # noqa: E402
import random  # noqa: E402
from typing import Any  # noqa: E402

from aislado import Caso, Instancia  # noqa: E402
from cliente import guardar_json  # noqa: E402

N, POR_CONDICION = 2000, 20
CONDICIONES = {"nula": 0.0, "pequeño": 0.2, "mediano": 0.5, "grande": 0.8}
DIMENSIONES = {
    "region": ["Norte", "Sur", "Este", "Oeste"],
    "canal": ["Tienda", "Web", "App"],
    "segmento": ["Hogar", "Empresa", "Gobierno", "Educación", "Salud"],
    "turno": ["Mañana", "Tarde", "Noche", "Madrugada"],
}


def dataset(d: float, semilla: int) -> tuple[bytes, str | None]:
    """El generador de evaluacion/expD.py, sin cambios: el mismo archivo para la misma semilla."""
    rng = random.Random(semilla)
    efecto = rng.choice(list(DIMENSIONES)) if d > 0 else None
    lineas = ["id_operacion,fecha," + ",".join(DIMENSIONES) + ",ventas,unidades"]
    for i in range(1, N + 1):
        valores = {k: rng.choice(v) for k, v in DIMENSIONES.items()}
        ventas = rng.gauss(500, 100)
        if efecto and valores[efecto] == DIMENSIONES[efecto][0]:
            ventas += d * 100
        unidades = max(1, round(rng.gauss(20, 5)))
        lineas.append(f"{i},2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}," + ",".join(valores.values())
                      + f",{ventas:.2f},{unidades}")  # fmt: skip
    return ("\n".join(lineas) + "\n").encode(), efecto


def significativa(nodo: dict[str, Any]) -> bool:
    texto = next((c["assessment"] for c in nodo.get("criteria", []) if c["name"] == "significance"), "")
    if "no es estadísticamente significativa" in texto or "ya no es significativa" in texto:
        return False
    return "es estadísticamente significativa" in texto


def wilson(k: int, n: int) -> tuple[float, float]:
    z, p = 1.959964, k / n
    c, m = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / (1 + z * z / n), (c + m) / (1 + z * z / n)


with Instancia("cn15", workers=4) as s:
    subidas = []
    for n_cuenta, (nombre, d) in enumerate(CONDICIONES.items()):
        c = s.cuenta(f"cn15-{n_cuenta}@example.com")  # una cuenta por condición: 50 trabajos en cola como mucho
        for k in range(POR_CONDICION):
            datos, efecto = dataset(d, 7000 + 100 * k + int(d * 10))
            r = c.subir(c.proyecto(f"{nombre} {k + 1}"), f"operaciones_{nombre}_{k + 1}.csv", datos)
            assert r.status_code == 202, r.text
            subidas.append((c, nombre, efecto, str(r.json()["id"])))
    corridas = []
    for c, nombre, efecto, version in subidas:
        c.esperar(version, 900)
        pruebas = []
        for nodo in c.get(f"/versions/{version}/exploration").json()["exploration"]["nodes"]:
            q = nodo.get("query") or {}
            dims = [x for x in (q.get("dimensions") or []) if x in DIMENSIONES]
            if nodo.get("status") != "computed" or q.get("kind") not in {"factor", "stratified"} or not dims:
                continue
            pruebas.append({"medida": q.get("measure"), "dimensiones": dims, "significativa": significativa(nodo),
                            "clase": nodo.get("classification"),
                            "real": bool(efecto) and efecto in dims and q.get("measure") == "ventas"})  # fmt: skip
        corridas.append({"condicion": nombre, "efecto_en": efecto, "pruebas": pruebas})
guardar_json(EV / "corridas.json", corridas)

sig = [p for r in corridas for p in r["pruebas"] if p["significativa"]]
falsos = [p for p in sig if not p["real"]]
sin_efecto = [p for r in corridas for p in r["pruebas"] if not p["real"]]
nulas = sum(any(p["significativa"] for p in r["pruebas"]) for r in corridas if r["condicion"] == "nula")


def cuenta(condicion: str, visible: bool = False) -> int:
    return sum(any(p["real"] and p["significativa"] and (not visible or p["clase"] != "discarded") for p in r["pruebas"])
               for r in corridas if r["condicion"] == condicion)  # fmt: skip


ic = wilson(len(falsos), len(sig))
caso = Caso("CN-15", AQUI)
caso("H01", "Archivos sin efecto en los que se anuncia alguna diferencia", "como mucho 1 de 20 (5 %)", f"{nulas}/20", nulas <= 1)
caso("H02", "Proporción de hallazgos significativos que son falsos", "compatible con el 5 % (IC 95 %)",
     f"{len(falsos)}/{len(sig)} (IC {ic[0]:.3f} a {ic[1]:.3f})", ic[0] <= 0.05)  # fmt: skip
visibles = sum(p["clase"] != "discarded" for p in falsos)
caso("H03", "Hallazgos falsos que llegan a mostrarse a la persona", "0", visibles, visibles == 0)
caso("H04", "Efectos grandes (0,8 desviaciones) detectados y mostrados", "20/20", f"{cuenta('grande', True)}/20", cuenta("grande", True) == 20)
caso("H05", "Efectos medianos (0,5) detectados", "≥ 16/20", f"{cuenta('mediano')}/20", cuenta("mediano") >= 16)
caso("H06", "Efectos medianos que además se muestran", "≥ 16/20", f"{cuenta('mediano', True)}/20",
     "PASA" if cuenta("mediano", True) >= 16 else "OBSERVADO")  # fmt: skip
caso.cerrar(
    archivos=len(corridas), pruebas_sin_efecto=len(sin_efecto), falsos=f"{len(falsos)} de {len(sig)}",
    tasa_falsos_pct=f"{100 * len(falsos) / len(sig):.1f}".replace(".", ","), nulas=f"{nulas} de 20",
    grandes=f"{cuenta('grande', True)}/20", medianos=f"{cuenta('mediano')}/20",
    medianos_mostrados=f"{cuenta('mediano', True)}/20", pequenos=f"{cuenta('pequeño')}/20",
    pequenos_mostrados=f"{cuenta('pequeño', True)}/20",
)  # fmt: skip
