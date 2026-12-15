"""Generador del esquema de ventas de 8 columnas del experimento B."""

import random
from datetime import date, timedelta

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


