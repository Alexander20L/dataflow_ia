"""CN-10 — Métricas del Dataset contra un oráculo independiente (caja negra).

Se genera un CSV determinista (semilla fija) con nulos, filas repetidas, una medida decimal, una
entera, una categoría y una fecha. Las cifras que publica la pestaña Dataset
(GET /versions/{id}/inspection) se comparan con las que calcula este script sólo con la biblioteca
estándar de Python (statistics, math, collections), siguiendo los métodos que la propia respuesta
declara: desviación estándar muestral (n − 1), cuartiles por interpolación lineal, histograma de
igual ancho con la regla de Sturges (máx. 20) y atípicos de Tukey (1,5 × RIC).
Tolerancia: media unidad del último decimal que publica la API (las cifras se muestran redondeadas,
nunca se redondea el cálculo: ADR-042). Uso: python prueba.py <evidencias>
"""

import math
import random
import statistics
import sys
import time
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

SEMILLA, FILAS, REPETIDAS = 20261207, 2000, 25
REGIONES = ["Norte", "Sur", "Este", "Oeste", "Centro"]
PESOS = [0.35, 0.25, 0.2, 0.15, 0.05]


def generar() -> tuple[bytes, list[dict[str, str]]]:
    rnd = random.Random(SEMILLA)
    filas: list[dict[str, str]] = []
    inicio = date(2025, 1, 1)
    for i in range(1, FILAS + 1):
        importe = "" if rnd.random() < 0.04 else f"{rnd.lognormvariate(4, 0.6):.2f}"
        unidades = "" if rnd.random() < 0.02 else str(rnd.randint(1, 60))
        region = "" if rnd.random() < 0.03 else rnd.choices(REGIONES, PESOS)[0]
        fecha = "" if rnd.random() < 0.01 else (inicio + timedelta(days=rnd.randint(0, 364))).isoformat()
        filas.append({"pedido": str(i), "importe": importe, "unidades": unidades, "region": region, "fecha": fecha})
    for _ in range(REPETIDAS):  # filas idénticas (incluido el identificador) al final
        filas.append(dict(rnd.choice(filas[:FILAS])))
    texto = "pedido,importe,unidades,region,fecha\n" + "".join(
        f"{f['pedido']},{f['importe']},{f['unidades']},{f['region']},{f['fecha']}\n" for f in filas)
    return texto.encode(), filas


def tolerancia(publicado: str) -> float:
    exp = Decimal(publicado).as_tuple().exponent
    return 0.5 * 10 ** (exp if isinstance(exp, int) and exp < 0 else 0) + 1e-9


comparaciones: list[dict[str, Any]] = []


def comparar(metrica: str, publicado: Any, oraculo: Any, numerica: bool = False) -> None:
    if numerica and publicado is not None:
        dif = abs(float(publicado) - float(oraculo))
        ok = dif <= tolerancia(str(publicado))
        detalle = f"dif={dif:.6g} tol={tolerancia(str(publicado)):.6g}"
    else:
        ok, detalle = publicado == oraculo, ""
    comparaciones.append({"metrica": metrica, "publicado": publicado, "oraculo": oraculo, "detalle": detalle,
                          "resultado": "PASA" if ok else "FALLA"})
    print(f"{metrica:42} api={str(publicado)[:40]:40} oráculo={str(oraculo)[:40]:40} {'PASA' if ok else 'FALLA'}",
          flush=True)


def numericas(nombre: str, valores: list[float], col: dict[str, Any]) -> None:
    n = col["numeric"]
    q1, _, q3 = statistics.quantiles(valores, n=4, method="inclusive")  # interpolación lineal (tipo 7)
    comparar(f"{nombre}.count", n["count"], len(valores))
    for clave, oraculo in (("minimum", min(valores)), ("maximum", max(valores)), ("mean", statistics.fmean(valores)),
                           ("median", statistics.median(valores)), ("std", statistics.stdev(valores)),
                           ("q1", q1), ("q3", q3)):
        comparar(f"{nombre}.{clave}", n[clave], oraculo, numerica=True)
    k = min(20, math.ceil(math.log2(len(valores)) + 1))
    lo, hi = min(valores), max(valores)
    ancho = (hi - lo) / k
    cuentas = [0] * k
    for v in valores:
        cuentas[min(k - 1, int((v - lo) / ancho))] += 1
    comparar(f"{nombre}.histograma.intervalos", len(n["histogram"]), k)
    comparar(f"{nombre}.histograma.cuentas", [b["count"] for b in n["histogram"]], cuentas)
    ric = q3 - q1
    atipicos = sum(v < q1 - 1.5 * ric or v > q3 + 1.5 * ric for v in valores)
    out = n.get("outliers")
    if isinstance(out, dict) and "count" in out:
        comparar(f"{nombre}.atipicos_tukey", out["count"], atipicos)
    else:
        comparaciones.append({"metrica": f"{nombre}.atipicos_tukey", "publicado": out, "oraculo": atipicos,
                              "detalle": "la API no publica el número de atípicos", "resultado": "INFORMATIVO"})


def main() -> None:
    ev = Path(sys.argv[1])
    contenido, filas = generar()
    (ev / "entradas").mkdir(parents=True, exist_ok=True)
    (ev / "entradas" / "ventas-semilla.csv").write_bytes(contenido)

    s = Sesion()
    s.registrar(correo_unico("oraculo"))
    proyecto = s.proyecto("Métricas contra oráculo")
    version = s.subir_csv(proyecto, "ventas-semilla.csv", contenido).json()["id"]
    assert s.esperar_lectura(version)["state"] == "succeeded"
    for _ in range(120):
        r = s.get(f"/versions/{version}/inspection").json()
        if r["state"] == "ready":
            break
        time.sleep(2)
    insp = r["inspection"]
    guardar_json(ev / "inspeccion.json", insp)
    resumen = insp["summary"]
    cols = {c["name"]: c for c in insp["columns"]}

    # ------------------------------------------------------------------ resumen
    total, nombres = len(filas), list(filas[0])
    vacias = sum(f[c] == "" for f in filas for c in nombres)
    tuplas = [tuple(f.values()) for f in filas]
    comparar("resumen.filas", resumen["rows"], total)
    comparar("resumen.columnas", resumen["columns"], len(nombres))
    comparar("resumen.celdas", resumen["cells"], total * len(nombres))
    comparar("resumen.celdas_vacias", resumen["missing_cells"], vacias)
    comparar("resumen.completitud_%", resumen["completeness_percent"], 100 * (1 - vacias / (total * len(nombres))),
             numerica=True)
    comparar("resumen.filas_repetidas", resumen["duplicate_rows"], len(tuplas) - len(set(tuplas)))

    # ------------------------------------------------------------------ por columna
    for nombre in nombres:
        valores = [f[nombre] for f in filas if f[nombre] != ""]
        comparar(f"{nombre}.nulos", cols[nombre]["nulls"], total - len(valores))
        comparar(f"{nombre}.distintos", cols[nombre]["distinct"], len(set(valores)))
    numericas("importe", [float(f["importe"]) for f in filas if f["importe"]], cols["importe"])
    if cols["unidades"].get("numeric"):
        numericas("unidades", [float(f["unidades"]) for f in filas if f["unidades"]], cols["unidades"])
    cat = cols["region"]["categorical"]
    conteo = Counter(f["region"] for f in filas if f["region"])
    for item in cat["top"]:
        comparar(f"region.top[{item['value']}].cuenta", item["count"], conteo[item["value"]])
        comparar(f"region.top[{item['value']}].%", item["percent"], 100 * conteo[item["value"]] / total, numerica=True)
    comparar("region.orden_del_top", [i["value"] for i in cat["top"]],
             [v for v, _ in sorted(conteo.items(), key=lambda x: (-x[1], x[0]))][: len(cat["top"])])
    fechas = sorted(date.fromisoformat(f["fecha"]) for f in filas if f["fecha"])
    tmp = cols["fecha"]["temporal"]
    comparar("fecha.minimo", tmp["minimum"], fechas[0].isoformat())
    comparar("fecha.maximo", tmp["maximum"], fechas[-1].isoformat())
    comparar("fecha.dias", tmp["span_days"], (fechas[-1] - fechas[0]).days)

    guardar_csv(ev.parent / "resultados.csv", comparaciones)
    evaluadas = [c for c in comparaciones if c["resultado"] != "INFORMATIVO"]
    pasan = sum(c["resultado"] == "PASA" for c in evaluadas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-10", "semilla": SEMILLA, "filas": total, "metricas_comparadas": len(evaluadas),
        "coinciden": pasan, "porcentaje": round(100 * pasan / len(evaluadas), 1),
        "veredicto": "PASA" if pasan == len(evaluadas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
