"""CN-06 — Rendimiento desde fuera (caja negra).

El proyecto no documenta requisitos de rendimiento; los criterios se toman de sus propios límites y de
umbrales habituales de interactividad (se explican en el README):
  R1  lecturas interactivas con 1 cliente: p95 ≤ 1 s;
  R2  las mismas lecturas con 10 clientes a la vez: p95 ≤ 2 s y 0 errores;
  R3  aceptar (202) un CSV de 50 MiB: ≤ 10 s;
  R4  leer un CSV de 1 000 000 de filas: dentro del plazo de proceso de la API (300 s);
  R5  escalabilidad de la lectura: el tiempo por fila no empeora más del doble de 100 000 a 1 000 000.
Se registran además los tiempos de cada etapa del recorrido completo (con el proveedor de IA falso).
Debe ejecutarse sin otra carga en el equipo. Uso: python prueba.py <evidencias>
"""

import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

REPETICIONES, CLIENTES = 40, 10


def ventas(filas: int, relleno: int = 0) -> bytes:
    cab = "pedido,fecha,region,producto,importe,unidades" + (",nota" if relleno else "") + "\n"
    extra = ("," + "x" * relleno) if relleno else ""
    return (cab + "".join(
        f"{i},2026-{1 + i % 12:02d}-{1 + i % 28:02d},{('Norte', 'Sur', 'Este', 'Oeste')[i % 4]},P{i % 50},"
        f"{5 + (i * 37) % 900}.{i % 100:02d},{1 + i % 9}{extra}\n" for i in range(1, filas + 1))).encode()


def percentil(valores: list[float], p: float) -> float:
    orden = sorted(valores)
    k = (len(orden) - 1) * p
    i = int(k)
    return orden[i] + (orden[min(i + 1, len(orden) - 1)] - orden[i]) * (k - i)


def medir(s: Sesion, ruta: str) -> tuple[float, int]:
    t0 = time.perf_counter()
    r = s.get(ruta)
    return time.perf_counter() - t0, r.status_code


def main() -> None:
    ev = Path(sys.argv[1])
    s = Sesion()
    s.registrar(correo_unico("rendimiento"))
    proyecto = s.proyecto("Rendimiento")
    filas: list[dict[str, Any]] = []
    metricas: dict[str, Any] = {"prueba": "CN-06"}

    # ----------------------------------------------- recorrido completo de un CSV de 10 000 filas
    t0 = time.perf_counter()
    r = s.subir_csv(proyecto, "ventas-10k.csv", ventas(10_000))
    v = r.json()["id"]
    progreso = s.esperar_version(v, segundos=1200)
    total = time.perf_counter() - t0
    creada = datetime.fromisoformat(s.get(f"/versions/{v}").json()["created_at"].replace("Z", "+00:00"))
    anterior, etapas = creada, []
    for e in progreso.get("stages", []):
        fin = datetime.fromisoformat(e["finished_at"].replace("Z", "+00:00")) if e.get("finished_at") else None
        etapas.append({"etapa": e["id"], "estado": e["state"],
                       "segundos": round((fin - anterior).total_seconds(), 2) if fin else None})
        anterior = fin or anterior
    guardar_csv(ev / "etapas-10k.csv", etapas)
    metricas["recorrido_completo_10k_s"] = round(total, 1)
    print("etapas:", etapas, flush=True)

    # ----------------------------------------------- R1 y R2: lecturas interactivas
    rutas = ["/auth/me", "/projects", f"/versions/{v}", f"/versions/{v}/progress", f"/versions/{v}/preview",
             f"/versions/{v}/inspection", f"/versions/{v}/comprehension", f"/versions/{v}/dashboard",
             f"/versions/{v}/report"]
    for ruta in rutas:
        medir(s, ruta)  # calentamiento
    lecturas: list[dict[str, Any]] = []
    for ruta in rutas:
        tiempos = [medir(s, ruta)[0] for _ in range(REPETICIONES)]
        lecturas.append({"ruta": ruta, "clientes": 1, "n": REPETICIONES,
                         "p50_ms": round(1000 * statistics.median(tiempos), 1),
                         "p95_ms": round(1000 * percentil(tiempos, 0.95), 1), "max_ms": round(1000 * max(tiempos), 1),
                         "errores": 0})
    sesiones = [s] + [Sesion() for _ in range(CLIENTES - 1)]
    for extra in sesiones[1:]:
        extra.http.cookies = s.http.cookies  # misma cuenta, conexiones distintas
        extra.csrf = s.csrf
    for ruta in rutas:
        with ThreadPoolExecutor(CLIENTES) as pool:
            res = list(pool.map(lambda i: medir(sesiones[i % CLIENTES], ruta), range(REPETICIONES)))
        tiempos = [t for t, _ in res]
        lecturas.append({"ruta": ruta, "clientes": CLIENTES, "n": REPETICIONES,
                         "p50_ms": round(1000 * statistics.median(tiempos), 1),
                         "p95_ms": round(1000 * percentil(tiempos, 0.95), 1), "max_ms": round(1000 * max(tiempos), 1),
                         "errores": sum(c >= 400 for _, c in res)})
    guardar_csv(ev / "lecturas.csv", lecturas)
    for fila in lecturas:
        print(f"{fila['ruta'][:40]:40} clientes={fila['clientes']:2} p50={fila['p50_ms']:7} p95={fila['p95_ms']:7} "
              f"errores={fila['errores']}", flush=True)
    p95_1 = max(f["p95_ms"] for f in lecturas if f["clientes"] == 1)
    p95_10 = max(f["p95_ms"] for f in lecturas if f["clientes"] == CLIENTES)
    errores_10 = sum(f["errores"] for f in lecturas if f["clientes"] == CLIENTES)
    filas.append({"requisito": "R1", "descripcion": "lecturas, 1 cliente: peor p95 ≤ 1000 ms",
                  "obtenido": f"{p95_1} ms", "resultado": "PASA" if p95_1 <= 1000 else "FALLA"})
    filas.append({"requisito": "R2", "descripcion": f"lecturas, {CLIENTES} clientes: peor p95 ≤ 2000 ms y 0 errores",
                  "obtenido": f"{p95_10} ms, {errores_10} errores",
                  "resultado": "PASA" if p95_10 <= 2000 and errores_10 == 0 else "FALLA"})

    # ----------------------------------------------- R3: aceptar 50 MiB
    grande = ventas(480_000, relleno=60)[: 50 * 1024 * 1024]
    grande = grande[: grande.rfind(b"\n") + 1]
    t0 = time.perf_counter()
    r = s.subir_csv(proyecto, "ventas-50mib.csv", grande)
    aceptar = time.perf_counter() - t0
    if r.status_code == 202:  # sólo se mide la aceptación: se cancela para no cargar el equipo
        s.post(f"/executions/{r.json()['execution_id']}/cancel")
        s.esperar_lectura(r.json()["id"], segundos=600)
    filas.append({"requisito": "R3", "descripcion": f"aceptar un CSV de {len(grande) / 2**20:.1f} MiB ≤ 10 s",
                  "obtenido": f"http {r.status_code} en {aceptar:.2f} s",
                  "resultado": "PASA" if r.status_code == 202 and aceptar <= 10 else "FALLA"})

    # ----------------------------------------------- R4 y R5: lectura según el tamaño
    escalas: list[dict[str, Any]] = []
    for n in (1_000, 10_000, 100_000, 1_000_000):
        datos = ventas(n)
        t0 = time.perf_counter()
        r = s.subir_csv(proyecto, f"ventas-{n}.csv", datos)
        version = s.esperar_lectura(r.json()["id"], segundos=900)
        segundos = time.perf_counter() - t0
        s.esperar_version(version["id"], segundos=1800)  # las etapas siguientes terminan antes de medir otra
        escalas.append({"filas": n, "mib": round(len(datos) / 2**20, 2), "estado": version["state"],
                        "segundos": round(segundos, 2), "us_por_fila": round(1e6 * segundos / n, 2)})
        print("lectura:", escalas[-1], flush=True)
    guardar_csv(ev / "lectura-por-tamano.csv", escalas)
    millon = escalas[-1]
    filas.append({"requisito": "R4", "descripcion": "leer 1 000 000 de filas dentro del plazo de proceso (300 s)",
                  "obtenido": f"{millon['estado']} en {millon['segundos']} s",
                  "resultado": "PASA" if millon["estado"] == "succeeded" and millon["segundos"] <= 300 else "FALLA"})
    razon = escalas[-1]["us_por_fila"] / escalas[-2]["us_por_fila"]
    filas.append({"requisito": "R5", "descripcion": "tiempo por fila de 100 000 a 1 000 000 ≤ ×2",
                  "obtenido": f"×{razon:.2f} ({escalas[-2]['us_por_fila']} → {escalas[-1]['us_por_fila']} µs/fila)",
                  "resultado": "PASA" if razon <= 2 else "FALLA"})

    for f in filas:
        print(f"{f['requisito']} {f['descripcion']:62} {f['obtenido']:40} {f['resultado']}", flush=True)
    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    metricas.update({
        "peor_p95_1_cliente_ms": p95_1, f"peor_p95_{CLIENTES}_clientes_ms": p95_10,
        "aceptar_50mib_s": round(aceptar, 2), "lectura_por_tamano": escalas, "etapas_10k": etapas,
        "requisitos": len(filas), "requisitos_que_pasan": pasan,
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })
    guardar_json(ev.parent / "metricas.json", metricas)


if __name__ == "__main__":
    main()
