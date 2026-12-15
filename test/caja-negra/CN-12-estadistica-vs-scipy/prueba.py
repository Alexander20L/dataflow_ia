"""CN-12 — Estadística publicada contra SciPy (caja negra).

Se sube un CSV determinista (semilla fija) con un objetivo binario («baja») y otro numérico
(«gasto_mensual»), y se comparan las cifras que publica la pestaña Investigación
(GET /versions/{id}/exploration) con las que calcula SciPy a partir de los mismos datos:
  1. recuentos por grupo (sólo dimensiones que son columnas del archivo);
  2. chi-cuadrado de independencia (sin corrección de Yates), gl, p y V de Cramér;
  3. intervalos de Wilson al 95 % de cada tasa;
  4. Kruskal-Wallis con corrección por empates, gl, p y épsilon² = H / (n − 1), tras elegir el
     objetivo numérico con POST /versions/{id}/comprehension/target (la elección del usuario manda);
  5. intervalos t al 95 % de cada promedio;
  6. valores q de Benjamini-Hochberg sobre todas las pruebas de la investigación.
Tolerancia: media unidad del último decimal publicado (cálculos sin redondear, ADR-042) más una
holgura relativa de 1e-9. Uso: python prueba.py <evidencias>
"""

import math
import random
import sys
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

SEMILLA, FILAS = 7, 800
COLUMNAS = ["cliente", "segmento", "canal", "antiguedad_meses", "gasto_mensual", "baja"]
comparaciones: list[dict[str, Any]] = []


def generar() -> tuple[bytes, list[dict[str, Any]]]:
    rnd = random.Random(SEMILLA)
    filas = []
    for i in range(1, FILAS + 1):
        seg, canal = rnd.choice("ABCD"), rnd.choice(["Web", "Tienda", "Teléfono"])
        gasto = round(rnd.gauss({"A": 120, "B": 100, "C": 90, "D": 60}[seg], 25), 2)
        p = {"Web": 0.35, "Tienda": 0.15, "Teléfono": 0.25}[canal]
        filas.append({"cliente": i, "segmento": seg, "canal": canal, "antiguedad_meses": rnd.randint(1, 72),
                      "gasto_mensual": gasto, "baja": "Sí" if rnd.random() < p else "No"})
    texto = ",".join(COLUMNAS) + "\n" + "".join(",".join(str(f[c]) for c in COLUMNAS) + "\n" for f in filas)
    return texto.encode(), filas


def tol(publicado: str) -> float:
    exp = Decimal(publicado).as_tuple().exponent
    return 0.5 * 10 ** (exp if isinstance(exp, int) and exp < 0 else 0)


def comparar(prueba: str, metrica: str, publicado: Any, oraculo: Any, numerica: bool = True) -> None:
    if numerica:
        dif = abs(float(publicado) - float(oraculo))
        ok = dif <= tol(str(publicado)) + 1e-9 * max(1.0, abs(float(oraculo)))
        detalle = f"dif={dif:.3g}"
    else:
        ok, detalle = publicado == oraculo, ""
    comparaciones.append({"prueba": prueba, "metrica": metrica, "publicado": publicado,
                          "scipy": oraculo if not numerica else f"{float(oraculo):.10g}", "detalle": detalle,
                          "resultado": "PASA" if ok else "FALLA"})
    print(f"{prueba[:38]:38} {metrica:26} api={str(publicado)[:14]:14} scipy={float(oraculo) if numerica else oraculo!s:.14} "
          f"{'PASA' if ok else 'FALLA'}", flush=True)


def figura(fila: dict[str, Any], etiqueta: str) -> str:
    return next(f["value"] for f in fila["figures"] if f["label"].startswith(etiqueta))


def esperar_exploracion(s: Sesion, version: str, distinta_de: str | None = None, segundos: int = 900) -> dict[str, Any]:
    limite = time.time() + segundos
    while time.time() < limite:
        r = s.get(f"/versions/{version}/exploration").json()
        if r.get("state") == "ready" and r.get("execution_id") != distinta_de and r.get("exploration"):
            control = r.get("control") or {}
            if not control or control.get("state") in (None, "finished", "completed", "done", "stopped"):
                return dict(r)
        time.sleep(5)
    raise TimeoutError("la investigación no terminó a tiempo")


def main() -> None:
    ev = Path(sys.argv[1])
    contenido, filas = generar()
    (ev / "entradas").mkdir(parents=True, exist_ok=True)
    (ev / "entradas" / "clientes-semilla.csv").write_bytes(contenido)
    s = Sesion()
    s.registrar(correo_unico("scipy"))
    proyecto = s.proyecto("Estadística contra SciPy")
    version = s.subir_csv(proyecto, "clientes.csv", contenido).json()["id"]
    s.esperar_version(version, segundos=900)
    primera = esperar_exploracion(s, version)
    guardar_json(ev / "investigacion-objetivo-baja.json", primera)

    # ------------------------------------------------------------ tasas: chi-cuadrado y Wilson
    familias: list[tuple[str, list[dict[str, Any]]]] = [("objetivo baja", primera["exploration"]["results"])]
    for res in primera["exploration"]["results"]:
        prueba = res.get("test")
        if not prueba or prueba["name"] != "chi_square":
            continue
        dim = res["query"]["dimensions"][0]
        nombre = f"chi² baja × {dim}"
        grupos = [(f["groups"][0], f["rows"], int(figura(f, "Casos"))) for f in res["rows"] if f["rows"] >= 10]
        if dim in COLUMNAS:  # recuentos desde los datos propios
            reales: dict[str, list[int]] = defaultdict(lambda: [0, 0])
            for f in filas:
                reales[str(f[dim])][0] += 1
                reales[str(f[dim])][1] += f["baja"] == "Sí"
            for g, n, k in grupos:
                comparar(nombre, f"filas[{g}]", n, reales[g][0], numerica=False)
                comparar(nombre, f"casos Sí[{g}]", k, reales[g][1], numerica=False)
        tabla = [[k, n - k] for _, n, k in grupos]
        chi2, p, gl, _ = stats.chi2_contingency(tabla, correction=False)
        v = stats.contingency.association(tabla, method="cramer", correction=False)
        comparar(nombre, "estadístico", prueba["statistic"], chi2)
        comparar(nombre, "gl", prueba["df"], gl, numerica=False)
        comparar(nombre, "p", prueba["p_value"], p)
        comparar(nombre, "V de Cramér", prueba["effect"], v)
        for f in res["rows"]:
            g, n, k = f["groups"][0], f["rows"], int(figura(f, "Casos"))
            ic = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
            comparar(nombre, f"Wilson inf[{g}] %", figura(f, "IC 95 % inferior"), 100 * ic.low)
            comparar(nombre, f"Wilson sup[{g}] %", figura(f, "IC 95 % superior"), 100 * ic.high)

    # ------------------------------------------------------------ medida: Kruskal-Wallis y t
    anterior = primera["execution_id"]
    r = s.post(f"/versions/{version}/comprehension/target", json={"column": "gasto_mensual", "value": None})
    print("objetivo elegido:", r.status_code, flush=True)
    segunda = esperar_exploracion(s, version, distinta_de=anterior)
    guardar_json(ev / "investigacion-objetivo-gasto.json", segunda)
    familias.append(("objetivo gasto_mensual", segunda["exploration"]["results"]))
    kw = 0
    for res in segunda["exploration"]["results"]:
        prueba = res.get("test")
        if not prueba or prueba["name"] != "kruskal_wallis":
            continue
        dim = res["query"]["dimensions"][0]
        if dim not in COLUMNAS:
            comparaciones.append({"prueba": f"KW gasto × {dim}", "metrica": "todas", "publicado": prueba["p_value"],
                                  "scipy": "", "detalle": "variable derivada: sus grupos no se reconstruyen desde fuera",
                                  "resultado": "INFORMATIVO"})
            continue
        kw += 1
        nombre = f"KW gasto × {dim}"
        valores: dict[str, list[float]] = defaultdict(list)
        for f in filas:
            valores[str(f[dim])].append(float(f["gasto_mensual"]))
        probados = [v for v in valores.values() if len(v) >= 10]
        h, p = stats.kruskal(*probados)
        n = sum(len(v) for v in probados)
        comparar(nombre, "grupos", prueba["groups"], len(probados), numerica=False)
        comparar(nombre, "estadístico H", prueba["statistic"], h)
        comparar(nombre, "gl", prueba["df"], len(probados) - 1, numerica=False)
        comparar(nombre, "p", prueba["p_value"], p)
        comparar(nombre, "épsilon²", prueba["effect"], h / (n - 1))
        for f in res["rows"]:
            g = f["groups"][0]
            datos = valores[g]
            media = sum(datos) / len(datos)
            sem = stats.sem(datos)
            lo, hi = stats.t.interval(0.95, len(datos) - 1, loc=media, scale=sem)
            comparar(nombre, f"filas[{g}]", f["rows"], len(datos), numerica=False)
            comparar(nombre, f"promedio[{g}]", figura(f, "Promedio"), media)
            comparar(nombre, f"t inf[{g}]", figura(f, "IC 95 % inferior"), lo)
            comparar(nombre, f"t sup[{g}]", figura(f, "IC 95 % superior"), hi)

    # ------------------------------------------------------------ Benjamini-Hochberg
    for familia, resultados in familias:
        pruebas = [r["test"] for r in resultados if r.get("test")]
        if not pruebas:
            continue
        q = stats.false_discovery_control([float(t["p_value"]) for t in pruebas], method="bh")
        for t, qq in zip(pruebas, q):
            if t.get("q_value") is not None:
                comparar(f"BH {familia}", f"q ({t['name']}, p={t['p_value']})", t["q_value"], qq)

    guardar_csv(ev.parent / "resultados.csv", comparaciones)
    evaluadas = [c for c in comparaciones if c["resultado"] != "INFORMATIVO"]
    pasan = sum(c["resultado"] == "PASA" for c in evaluadas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-12", "semilla": SEMILLA, "filas": FILAS,
        "pruebas_chi2": sum(1 for r in primera["exploration"]["results"] if (r.get("test") or {}).get("name") == "chi_square"),
        "pruebas_kruskal_verificadas": kw, "cifras_comparadas": len(evaluadas), "coinciden": pasan,
        "porcentaje": round(100 * pasan / len(evaluadas), 1) if evaluadas else 0,
        "no_verificables": sum(c["resultado"] == "INFORMATIVO" for c in comparaciones),
        "veredicto": "PASA" if evaluadas and pasan == len(evaluadas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
