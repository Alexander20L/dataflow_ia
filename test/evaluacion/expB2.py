"""Experimento B (cierre): 900 000 filas del mismo esquema (≈ 50 MB, el máximo admitido) y
1 000 000 de filas de un esquema de 5 columnas."""
import json
import random
from datetime import date, timedelta

from comun import OUT, Cuenta, etapas, guardar
from expB_datos import csv

previas = json.loads((OUT / "expB_escalabilidad.json").read_text(encoding="utf-8"))
corridas = [c for c in previas if c["filas"] <= 500_000]


def estrecho(n: int, semilla: int) -> bytes:
    rng = random.Random(semilla)
    inicio = date(2023, 1, 1)
    lineas = ["fecha,region,categoria,cantidad,total"]
    for _ in range(n):
        lineas.append(f"{inicio + timedelta(days=rng.randint(0, 1000))},{rng.choice(['Lima', 'Cusco', 'Piura', 'Puno'])},"
                      f"{rng.choice(['A', 'B', 'C', 'D'])},{rng.randint(1, 6)},{rng.uniform(5, 900):.2f}")
    return ("\n".join(lineas) + "\n").encode()


cuenta = Cuenta("Escalabilidad 2")
for etiqueta, n, generador in [("8 columnas", 900_000, csv), ("5 columnas", 1_000_000, estrecho)]:
    for rep in range(3):
        data = generador(n, 1000 * rep + n)
        pid = cuenta.proyecto(f"B {n} filas {etiqueta} rep {rep + 1}")
        vid = cuenta.subir(pid, f"ventas_{n}.csv", data)
        total = cuenta.esperar(vid)
        corridas.append({"filas": n, "esquema": etiqueta, "bytes": len(data), "rep": rep + 1,
                         "total_s": total, "etapas": etapas(vid)})
        print(f"{n} {etiqueta} rep {rep + 1}: {total:.1f} s {len(data) / 1e6:.1f} MB", flush=True)
        guardar("expB_escalabilidad.json", corridas)
