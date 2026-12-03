"""Banco de aciertos del analista con la IA real (Fase 38, ADR-057).

Carga los doce casos de `tests/analyst_benchmark.py` en una API en marcha, espera a que termine el
recorrido completo (con la IA configurada en esa API) y aplica las mismas comprobaciones que la
prueba sin IA. Escribe un informe en Markdown y en JSON con los efectos encontrados, las falsas
alarmas, el tiempo y el coste de IA de cada caso.

Uso (desde la raíz, con la API y el worker en marcha):

    $env:DATAFLOW_BENCH_EMAIL = "<correo de una cuenta verificada>"
    $env:DATAFLOW_BENCH_PASSWORD = "<su contraseña>"
    apps/api/.venv/Scripts/python.exe apps/api/scripts/analyst_benchmark.py --out benchmark

La cuenta debe estar verificada. Cada caso cuesta como mucho el presupuesto de IA de una carga
(0,20 USD por defecto). Las credenciales sólo se leen del entorno (o se piden por consola).
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from analyst_benchmark import CASES, Case, Check, Published, score  # noqa: E402

TABS = ("inspection", "comprehension", "exploration")


def login(client: httpx.Client) -> dict[str, str]:
    email = os.environ.get("DATAFLOW_BENCH_EMAIL") or input("Correo: ")
    password = os.environ.get("DATAFLOW_BENCH_PASSWORD") or getpass.getpass("Contraseña: ")
    response = client.post("/auth/login", json={"email": email, "password": password})
    response.raise_for_status()
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def fetch(client: httpx.Client, path: str, attempts: int = 5) -> dict[str, Any]:
    """GET con reintentos: un corte pasajero de la API no debe perder la pasada entera."""
    for attempt in range(attempts):
        try:
            response = client.get(path)
            response.raise_for_status()
            body: dict[str, Any] = response.json()
            return body
        except (httpx.TransportError, httpx.HTTPStatusError):
            if attempt == attempts - 1:
                raise
            time.sleep(5 * (attempt + 1))
    raise AssertionError("inalcanzable")


def run_case(
    client: httpx.Client, headers: dict[str, str], case: Case, limit: float
) -> dict[str, Any]:
    project = client.post(
        "/projects",
        json={"name": f"Banco de aciertos - {case.title}"},
        headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
    )
    project.raise_for_status()
    upload = client.post(
        f"/projects/{project.json()['id']}/imports",
        params={"file_name": case.file_name},
        content=case.build(),
        headers={**headers, "Content-Type": "text/csv", "Idempotency-Key": str(uuid.uuid4())},
    )
    upload.raise_for_status()
    version = upload.json()["id"]
    started = time.monotonic()
    complete = False
    progress: dict[str, Any] = {}
    while time.monotonic() - started < limit:
        progress = fetch(client, f"/versions/{version}/progress")
        if progress.get("complete"):
            complete = True
            break
        time.sleep(3)
    seconds = round(time.monotonic() - started)
    tabs = {name: fetch(client, f"/versions/{version}/{name}").get(name) or {} for name in TABS}
    found = Published(**tabs)
    checks = case.checks(found) if complete else []
    consumption = found.exploration.get("consumption") or {}
    target = found.comprehension.get("target") or {}
    return {
        "case": case.id,
        "title": case.title,
        "seeded": case.seeded,
        "version_id": version,
        "complete": complete,
        "seconds": seconds,
        "comprehension_ai": found.comprehension.get("ai_state"),
        "exploration_ai": found.exploration.get("ai_state"),
        "target": target.get("column"),
        "target_origin": target.get("origin"),
        "investigation_cost_usd": consumption.get("cost_usd"),
        # Si no terminó, en qué etapa se quedó y por qué (cola, IA aplazada, fallo…).
        "stages": [
            {k: s.get(k) for k in ("id", "state", "detail")} for s in progress.get("stages", [])
        ],
        "checks": [asdict(c) for c in checks],
    }


def report(runs: list[dict[str, Any]], api: str) -> str:
    results = {r["case"]: [Check(**c) for c in r["checks"]] for r in runs}
    total = score(results)
    lines = [
        "# Banco de aciertos del analista (con IA)",
        "",
        f"- Fecha: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M')} UTC",
        f"- API: {api}",
        f"- Casos: {len(runs)} ({sum(r['complete'] for r in runs)} completos)",
        f"- Efectos encontrados: {total.found} de {total.effects} ({total.recall * 100:.1f} %)",
        f"- Falsas alarmas: {total.false_alarms} de {total.absences} ausencias",
        "",
        "| Caso | Sembrado | Objetivo | IA | Tiempo | Coste | Aciertos |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for run in runs:
        passed = sum(c["passed"] for c in run["checks"])
        lines.append(
            f"| {run['title']} | {run['seeded']} | {run['target']} ({run['target_origin']}) | "
            f"{run['comprehension_ai']} / {run['exploration_ai']} | {run['seconds']} s | "
            f"{run['investigation_cost_usd'] or '-'} USD | {passed}/{len(run['checks'])} |"
        )
    lines += ["", "## Comprobaciones que fallan", ""]
    failed = [
        f"- **{run['title']}** [{c['kind']}] {c['text']} — {c['detail']}"
        for run in runs
        for c in run["checks"]
        if not c["passed"]
    ]
    incomplete = [
        f"- **{run['title']}**: no terminó a tiempo ("
        + "; ".join(f"{s['id']}: {s['detail']}" for s in run["stages"] if s["state"] != "done")
        + ")."
        for run in runs
        if not run["complete"]
    ]
    lines += failed + incomplete or ["Ninguna."]
    return "\n".join(lines) + "\n"


def write(out: Path, runs: list[dict[str, Any]], api: str) -> str:
    (out / "banco.json").write_text(
        json.dumps(runs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    text = report(runs, api)
    (out / "banco.md").write_text(text, encoding="utf-8", newline="\n")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://127.0.0.1:8000/api/v1")
    parser.add_argument("--origin", default="http://localhost:3002")
    parser.add_argument("--out", default="benchmark", help="carpeta del informe")
    parser.add_argument("--cases", nargs="*", help="ids de los casos (por defecto, todos)")
    parser.add_argument("--limit", type=float, default=1200, help="segundos por caso")
    args = parser.parse_args()
    chosen = [c for c in CASES if not args.cases or c.id in args.cases]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url=args.api, timeout=120, headers={"Origin": args.origin}) as client:
        headers = login(client)
        runs: list[dict[str, Any]] = []
        for case in chosen:
            print(f"- {case.title}…", flush=True)
            run = run_case(client, headers, case, args.limit)
            passed = sum(c["passed"] for c in run["checks"])
            print(f"  {run['seconds']} s, {passed}/{len(run['checks'])} comprobaciones", flush=True)
            runs.append(run)
            write(out, runs, args.api)  # tras cada caso: un corte no pierde lo ya medido
    text = write(out, runs, args.api)
    print(text)
    failed = any(not c["passed"] for r in runs for c in r["checks"])
    return 1 if failed or not all(r["complete"] for r in runs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
