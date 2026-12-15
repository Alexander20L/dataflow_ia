"""Experimento E: tiempo de perfil + calidad + hallazgos antes (923a94a, Fase 33) y después
(Fase 34) de la optimización, sobre el mismo Parquet de 100 000 filas × 11 columnas, en
pares alternados (orden ABBA) para repartir el efecto de la temperatura de la máquina."""

import itertools
import json
import math
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

from comun import guardar

PY = r"C:\Users\alex_\Projects\dataflow-ai\apps\api\.venv\Scripts\python.exe"
AQUI = Path(__file__).resolve().parent
ANTES = str(AQUI / "antes" / "apps" / "api" / "src")
DESPUES = r"C:\Users\alex_\Projects\dataflow-ai\apps\api\src"
PARES = int(sys.argv[1]) if len(sys.argv) > 1 else 10

# Parquet de entrada: las primeras 100 000 filas del CSV de 50 MB, leídas con el código actual.
csv = AQUI.parent / "grande" / "ventas_50mb.csv"
recorte = AQUI / "resultados" / "ventas_100k.csv"
with csv.open(encoding="utf-8") as f:
    recorte.write_text("".join(itertools.islice(f, 100_001)), encoding="utf-8")
salida = Path(tempfile.mkdtemp())
subprocess.run([PY, "-c", f"import sys; sys.path.insert(0, r'{DESPUES}');"
                "from pathlib import Path; from dataflow.modules.ingestion import processor as p;"
                f"p.read(Path(r'{recorte}'), Path(r'{salida}'), ',', 1_000_000, 128)"], check=True)
parquet = salida / "data.parquet"


def paso(src: str) -> dict:
    r = subprocess.run([PY, "-u", str(AQUI / "expE_paso.py"), src, str(parquet)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


paso(DESPUES)  # calentamiento
pares = []
for k in range(PARES):
    orden = [("antes", ANTES), ("despues", DESPUES)] if k % 2 == 0 else [("despues", DESPUES), ("antes", ANTES)]
    par = {}
    for nombre, src in orden:
        par[nombre] = paso(src)
    pares.append(par)
    a = sum(par["antes"][x] for x in ("profile", "quality", "automatic"))
    d = sum(par["despues"][x] for x in ("profile", "quality", "automatic"))
    print(f"par {k + 1}: antes {a:.1f} s  después {d:.1f} s  huellas iguales="
          f"{par['antes']['huellas'] == par['despues']['huellas']}", flush=True)


def wilcoxon_exacto(dif: list[float]) -> tuple[float, float]:
    """Prueba de rangos con signo de Wilcoxon, exacta (bilateral), sin empates en cero."""
    dif = [x for x in dif if x != 0]
    n = len(dif)
    orden = sorted(range(n), key=lambda i: abs(dif[i]))
    rangos = [0.0] * n
    for r, i in enumerate(orden, 1):
        rangos[i] = r
    w_mas = sum(r for r, x in zip(rangos, dif) if x > 0)
    total = n * (n + 1) / 2
    w = min(w_mas, total - w_mas)
    cuenta = sum(1 for signos in itertools.product((0, 1), repeat=n)
                 if sum(r for r, s in zip(range(1, n + 1), signos) if s) <= w)
    return w, min(1.0, 2 * cuenta / 2 ** n)


resumen = {}
for medida in ("profile", "quality", "automatic", "total"):
    ant = [p["antes"][medida] if medida != "total" else sum(p["antes"][x] for x in ("profile", "quality", "automatic")) for p in pares]
    des = [p["despues"][medida] if medida != "total" else sum(p["despues"][x] for x in ("profile", "quality", "automatic")) for p in pares]
    dif = [a - d for a, d in zip(ant, des)]
    w, pval = wilcoxon_exacto(dif)
    # Tamaño del efecto: correlación biserial de rangos (todas las diferencias del mismo signo → 1).
    n = len(dif)
    r_rb = 1 - 2 * w / (n * (n + 1) / 2)
    media, de = statistics.mean(dif), statistics.stdev(dif)
    t = 2.262 if n == 10 else 2.0  # t de Student (0,975; gl = 9)
    resumen[medida] = {
        "antes_media": statistics.mean(ant), "antes_de": statistics.stdev(ant),
        "despues_media": statistics.mean(des), "despues_de": statistics.stdev(des),
        "reduccion_pct": 100 * (1 - statistics.mean(des) / statistics.mean(ant)),
        "dif_media": media, "ic95": [media - t * de / math.sqrt(n), media + t * de / math.sqrt(n)],
        "wilcoxon_W": w, "p_valor": pval, "r_biserial": r_rb, "n": n,
    }
    print(f"{medida:<10} antes {resumen[medida]['antes_media']:.2f}±{resumen[medida]['antes_de']:.2f}  "
          f"después {resumen[medida]['despues_media']:.2f}±{resumen[medida]['despues_de']:.2f}  "
          f"-{resumen[medida]['reduccion_pct']:.1f}%  W={w} p={pval:.4f} r={r_rb:.2f}")
guardar("expE_optimizacion.json", {"pares": pares, "resumen": resumen,
                                    "resultados_identicos": all(p["antes"]["huellas"] == p["despues"]["huellas"] for p in pares)})
