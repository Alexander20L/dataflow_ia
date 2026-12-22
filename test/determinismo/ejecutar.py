"""Pruebas deterministas de DataFlow AI: ejecuta todo dos veces desde cero y compara.

    apps/api/.venv/Scripts/python.exe test/determinismo/ejecutar.py            # análisis y casos
    apps/api/.venv/Scripts/python.exe test/determinismo/ejecutar.py --todo     # + pytest y E2E

Sale con 0 sólo si todos los casos pasan, las pasadas son idénticas entre sí e iguales a la
referencia guardada en `referencia/`. Ver README.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from importlib.metadata import version as paquete
from pathlib import Path
from typing import Any

import analisis
import caja_negra
from entorno import API_DIR, AQUI, RAIZ, TRABAJO, Cliente, Servidor
from normalizar import canonico, diferencias, sha256

REFERENCIA = AQUI / "referencia"
EVIDENCIAS = AQUI / "evidencias"
LINEAS: list[str] = []


def avisar(texto: str) -> None:
    print(texto, flush=True)
    LINEAS.append(texto)


def guardar(ruta: Path, datos: Any, compacto: bool = False) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    texto = (
        json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if compacto
        else canonico(datos)
    )
    ruta.write_text(texto + "\n", encoding="utf-8", newline="\n")


def sistema(pasada: int) -> dict[str, Any]:
    """Análisis completos (sin IA y con IA simulada) y caja negra, en bases recién creadas."""
    with Servidor(pasada, "disabled") as servidor:
        cliente = Cliente()
        cliente.cuenta_verificada(servidor, "analista@example.com")
        reglas = analisis.con_reglas(cliente, avisar)
    with Servidor(pasada, "fake") as servidor:
        cliente = Cliente()
        cliente.cuenta_verificada(servidor, "analista@example.com")
        simulada = analisis.con_ia_simulada(cliente, avisar)
        casos = caja_negra.ejecutar(servidor, cliente, simulada)
    avisar(f"  caja negra: {sum(f['resultado'] == 'PASA' for f in casos)}/{len(casos)} pasan")
    return {
        "analisis": {f"reglas-{k}": h.publicado for k, h in reglas.items()}
        | {f"simulada-{k}": h.publicado for k, h in simulada.items()},
        "comprobaciones": {k: h.comprobaciones for k, h in reglas.items()},
        "caja_negra": casos,
    }


def caja_blanca(pasada: int) -> list[dict[str, Any]]:
    """Los 59 casos en Python del anexo de caja blanca (se copian para no tocar su evidencia)."""
    carpeta = TRABAJO / f"blanca{pasada}"
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copy(RAIZ / "test/caja-blanca/caminos-0.48.2/casos.py", carpeta)
    subprocess.run(
        [sys.executable, "-X", "utf8", str(carpeta / "casos.py")],
        check=True,
        capture_output=True,
        cwd=carpeta,
    )
    casos: list[dict[str, Any]] = json.loads((carpeta / "casos.json").read_text(encoding="utf-8"))
    avisar(f"  caja blanca: {sum(bool(c['ok']) for c in casos)}/{len(casos)} pasan")
    return casos


def bateria(pasada: int) -> dict[str, str]:
    """La batería de pytest completa: resultado de cada prueba."""
    salida = TRABAJO / f"pytest{pasada}.xml"
    salida.unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("DATAFLOW_")}
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--junitxml={salida}",
        ],
        cwd=API_DIR,
        env=env,
        capture_output=True,
    )
    pruebas: dict[str, str] = {}
    for caso in ET.parse(salida).iter("testcase"):
        estados = {hijo.tag for hijo in caso} & {"failure", "error", "skipped"}
        pruebas[f"{caso.get('classname')}::{caso.get('name')}"] = (
            estados.pop() if estados else "passed"
        )
    avisar(f"  pytest: {contar(pruebas)}")
    return pruebas


def navegador(pasada: int) -> dict[str, str]:
    """Las pruebas de extremo a extremo (Playwright, web compilada, IA simulada)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("DATAFLOW_")}
    env |= {
        "DATAFLOW_PYTHON": sys.executable,
        "PLAYWRIGHT_JSON_OUTPUT_NAME": str(TRABAJO / f"e2e{pasada}.json"),
    }
    npx = shutil.which("npx") or "npx"
    (TRABAJO / f"e2e{pasada}.json").unlink(missing_ok=True)
    subprocess.run(
        [npx, "playwright", "test", "--reporter=json"],
        cwd=RAIZ / "apps/web",
        env=env,
        capture_output=True,
    )
    pruebas: dict[str, str] = {}

    def recorrer(suite: dict[str, Any], archivo: str) -> None:
        archivo = suite.get("file", archivo)
        for spec in suite.get("specs", []):
            pruebas[f"{archivo} › {spec['title']}"] = "passed" if spec["ok"] else "failed"
        for hija in suite.get("suites", []):
            recorrer(hija, archivo)

    for suite in json.loads((TRABAJO / f"e2e{pasada}.json").read_text(encoding="utf-8"))["suites"]:
        recorrer(suite, "")
    avisar(f"  E2E: {contar(pruebas)}")
    return pruebas


def contar(pruebas: dict[str, str]) -> str:
    estados = sorted(set(pruebas.values()))
    return ", ".join(f"{sum(v == e for v in pruebas.values())} {e}" for e in estados) or "ninguna"


def comparar(nombre: str, a: Any, b: Any, contra: str) -> list[str]:
    hallado = diferencias(a, b)
    avisar(f"  {nombre}: {'IDÉNTICO' if not hallado else f'{len(hallado)} DIFERENCIAS'} ({contra})")
    for d in hallado[:10]:
        avisar(f"    {d}")
    return hallado


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--pasadas", type=int, default=2, help="veces que se repite todo (mínimo 2)"
    )
    parser.add_argument("--todo", action="store_true", help="añade la batería de pytest y las E2E")
    parser.add_argument(
        "--actualizar-referencia",
        action="store_true",
        help="guarda la primera pasada como referencia (sólo tras un cambio querido)",
    )
    args = parser.parse_args()
    if args.pasadas < 2:
        parser.error("hacen falta al menos 2 pasadas para comparar")
    TRABAJO.mkdir(parents=True, exist_ok=True)
    inicio = time.monotonic()
    pasadas: list[dict[str, Any]] = []
    for n in range(1, args.pasadas + 1):
        avisar(f"Pasada {n}")
        datos = sistema(n) | {"caja_blanca": caja_blanca(n)}
        if args.todo:
            datos |= {"pytest": bateria(n), "e2e": navegador(n)}
        pasadas.append(datos)
        guardar(TRABAJO / f"pasada-{n}.json", datos)

    avisar("Comparación entre pasadas")
    distintas: list[str] = []
    for n, otra in enumerate(pasadas[1:], start=2):
        for parte in pasadas[0]:
            distintas += comparar(parte, pasadas[0][parte], otra[parte], f"pasada 1 y {n}")

    una = pasadas[0]
    propias = {k: una[k] for k in ("analisis", "comprobaciones", "caja_negra", "caja_blanca")}
    if args.actualizar_referencia:
        for nombre, publicado in una["analisis"].items():
            guardar(
                REFERENCIA / "analisis" / f"{re.sub(r'[^a-z0-9_]+', '-', nombre)}.json",
                publicado,
                True,
            )
        guardar(
            REFERENCIA / "resultados.json",
            propias | {"analisis": {k: sha256(v) for k, v in una["analisis"].items()}},
        )
        avisar("Referencia actualizada")
    avisar("Comparación con la referencia guardada")
    referencia = json.loads((REFERENCIA / "resultados.json").read_text(encoding="utf-8"))
    for nombre, publicado in una["analisis"].items():
        guardada = json.loads(
            (REFERENCIA / "analisis" / f"{re.sub(r'[^a-z0-9_]+', '-', nombre)}.json").read_text(
                encoding="utf-8"
            )
        )
        distintas += comparar(f"analisis {nombre}", guardada, publicado, "referencia")
    for parte in ("comprobaciones", "caja_negra", "caja_blanca"):
        distintas += comparar(parte, referencia[parte], una[parte], "referencia")

    checks = [c for lista in una["comprobaciones"].values() for c in lista]
    fallos = [c["que"] for c in checks if not c["cumple"]]
    fallos += [f"{c['id']} {c['condicion']}" for c in una["caja_negra"] if c["resultado"] != "PASA"]
    fallos += [f"caja blanca {c}" for c in una["caja_blanca"] if not c["ok"]]
    for parte in ("pytest", "e2e"):
        fallos += [k for k, v in una.get(parte, {}).items() if v in {"failure", "error", "failed"}]
    correcto = not distintas and not fallos
    avisar(f"Fallos: {len(fallos)}; diferencias: {len(distintas)}")
    for f in fallos[:20]:
        avisar(f"  FALLA {f}")
    avisar(f"VEREDICTO: {'PASA' if correcto else 'FALLA'} ({round(time.monotonic() - inicio)} s)")

    efectos = [c for c in checks if c["tipo"] == "efecto"]
    ausencias = [c for c in checks if c["tipo"] == "ausencia"]
    guardar(
        EVIDENCIAS / "resumen.json",
        {
            "veredicto": "PASA" if correcto else "FALLA",
            "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
            "commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True
            ).stdout.strip(),
            "entorno": {
                "python": platform.python_version(),
                "sistema": platform.platform(),
                "polars": paquete("polars"),
                "ia": "disabled y fake (nunca la real)",
            },
            "pasadas": args.pasadas,
            "diferencias": distintas,
            "fallos": fallos,
            "analisis": {k: sha256(v) for k, v in una["analisis"].items()},
            "efectos_encontrados": f"{sum(c['cumple'] for c in efectos)} de {len(efectos)}",
            "falsas_alarmas": f"{sum(not c['cumple'] for c in ausencias)} de {len(ausencias)}",
            "caja_negra": f"{sum(c['resultado'] == 'PASA' for c in una['caja_negra'])} de {len(una['caja_negra'])}",
            "caja_blanca": f"{sum(bool(c['ok']) for c in una['caja_blanca'])} de {len(una['caja_blanca'])}",
            **{p: contar(una[p]) for p in ("pytest", "e2e") if p in una},
        },
    )
    guardar(EVIDENCIAS / "caja-negra.json", una["caja_negra"])
    guardar(EVIDENCIAS / "comprobaciones.json", una["comprobaciones"])
    if args.todo:
        guardar(EVIDENCIAS / "pytest.json", una["pytest"])
        guardar(EVIDENCIAS / "e2e.json", una["e2e"])
    (EVIDENCIAS / "ejecucion.log").write_text(
        "\n".join(LINEAS) + "\n", encoding="utf-8", newline="\n"
    )
    return 0 if correcto else 1


if __name__ == "__main__":
    raise SystemExit(main())
