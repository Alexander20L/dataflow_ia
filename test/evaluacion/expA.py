"""Experimento A: rendimiento de la API bajo carga concurrente (lecturas de un análisis)."""

import asyncio
import random
import statistics
import time

import httpx

from comun import API, ORIGIN, Cuenta, guardar

random.seed(5)
cuenta = Cuenta("Carga")
pid = cuenta.proyecto("Experimento A")
filas = ["id_venta,fecha,region,producto,unidades,importe"]
for i in range(5000):
    filas.append(
        f"{i + 1},2025-{(i % 12) + 1:02d}-{(i % 28) + 1:02d},"
        f"{random.choice(['Norte', 'Sur', 'Este', 'Oeste'])},P{random.randint(1, 40):02d},"
        f"{random.randint(1, 9)},{random.uniform(5, 500):.2f}"
    )
vid = cuenta.subir(pid, "ventas_carga.csv", ("\n".join(filas) + "\n").encode())
cuenta.esperar(vid)
cookies = dict(cuenta.c.cookies)
RUTAS = [
    "/auth/me",
    "/projects",
    f"/versions/{vid}",
    f"/versions/{vid}/progress",
    f"/versions/{vid}/inspection",
    f"/versions/{vid}/comprehension",
    f"/versions/{vid}/exploration",
    f"/versions/{vid}/dashboard",
    f"/versions/{vid}/preview?offset=0&limit=50",
]
POR_NIVEL = 600
NIVELES = [1, 5, 10, 25, 50]
REPETICIONES = 3


async def corrida(usuarios: int) -> dict:
    lat: list[float] = []
    errores = 0
    pendientes = POR_NIVEL
    lock = asyncio.Lock()
    async with httpx.AsyncClient(
        base_url=API, headers=ORIGIN, cookies=cookies, timeout=60,
        limits=httpx.Limits(max_connections=usuarios),
    ) as c:
        async def usuario() -> None:
            nonlocal pendientes, errores
            while True:
                async with lock:
                    if pendientes == 0:
                        return
                    pendientes -= 1
                ruta = random.choice(RUTAS)
                t = time.perf_counter()
                try:
                    r = await c.get(ruta)
                    ok = r.status_code == 200
                except httpx.HTTPError:
                    ok = False
                lat.append((time.perf_counter() - t) * 1000)
                if not ok:
                    errores += 1

        t0 = time.perf_counter()
        await asyncio.gather(*(usuario() for _ in range(usuarios)))
        total = time.perf_counter() - t0
    lat.sort()
    q = statistics.quantiles(lat, n=100)
    return {
        "usuarios": usuarios,
        "peticiones": len(lat),
        "p50_ms": q[49],
        "p90_ms": q[89],
        "p99_ms": q[98],
        "media_ms": statistics.mean(lat),
        "throughput_rps": len(lat) / total,
        "errores": errores,
    }


async def main() -> None:
    await corrida(5)  # calentamiento
    resultados = []
    for usuarios in NIVELES:
        for rep in range(REPETICIONES):
            r = await corrida(usuarios)
            r["repeticion"] = rep + 1
            resultados.append(r)
            print(
                f"{usuarios:>3} usuarios rep {rep + 1}: p50 {r['p50_ms']:.1f} ms, "
                f"p90 {r['p90_ms']:.1f}, p99 {r['p99_ms']:.1f}, "
                f"{r['throughput_rps']:.1f} req/s, errores {r['errores']}",
                flush=True,
            )
    guardar("expA_carga.json", {"rutas": RUTAS, "por_nivel": POR_NIVEL, "corridas": resultados})


asyncio.run(main())
