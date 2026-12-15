"""Experimento B: tiempo del análisis completo (carga → informe) según el número de filas."""

import random
import statistics
from datetime import date, timedelta

from comun import Cuenta, etapas, guardar

TAMANOS = [(1_000, 5), (10_000, 5), (100_000, 3), (250_000, 3), (500_000, 3), (1_000_000, 3)]
REGIONES = ["Lima", "Arequipa", "Cusco", "Piura", "Trujillo", "Chiclayo"]
CATEGORIAS = ["Electrónica", "Hogar", "Ropa", "Alimentos", "Deportes"]


def csv(n: int, semilla: int) -> bytes:
    rng = random.Random(semilla)
    inicio = date(2023, 1, 1)
    lineas = ["id_venta,fecha,id_cliente,region,categoria,cantidad,precio_unitario,total"]
    for i in range(1, n + 1):
        cantidad = rng.randint(1, 6)
        precio = round(rng.uniform(5, 800), 2)
        lineas.append(
            f"{i},{inicio + timedelta(days=rng.randint(0, 1000))},{rng.randint(1, max(10, n // 10))},"
            f"{rng.choice(REGIONES)},{rng.choice(CATEGORIAS)},{cantidad},{precio},"
            f"{round(cantidad * precio, 2)}"
        )
    return ("\n".join(lineas) + "\n").encode()


cuenta = Cuenta("Escalabilidad")
corridas = []
for n, reps in TAMANOS:
    for rep in range(reps):
        data = csv(n, 1000 * rep + n)
        pid = cuenta.proyecto(f"B {n} filas rep {rep + 1}")
        vid = cuenta.subir(pid, f"ventas_{n}.csv", data)
        total = cuenta.esperar(vid)
        detalle = etapas(vid)
        corridas.append({"filas": n, "bytes": len(data), "rep": rep + 1, "total_s": total, "etapas": detalle})
        print(f"{n:>9} filas rep {rep + 1}: {total:6.1f} s  {len(data) / 1e6:.1f} MB  {detalle}", flush=True)
        guardar("expB_escalabilidad.json", corridas)

for n, _ in TAMANOS:
    t = [c["total_s"] for c in corridas if c["filas"] == n]
    print(n, f"{statistics.mean(t):.1f} ± {statistics.stdev(t):.1f} s")
