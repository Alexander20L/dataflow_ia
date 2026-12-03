"""Fase 37: correcciones del análisis halladas al probar archivos de ejemplo (ADR-056).

- `business-comprehension-v7`: la fecha del periodo es la primera que forma una línea de tiempo (no
  la última columna de fecha); las medidas con pocos valores enteros (escalas de 1 a 5) también
  agrupan, y hay cuartiles de hasta cuatro medidas (antes las dos primeras).
- `investigation-v5`: esas escalas son factores del objetivo (hasta 10, en 30 nodos) y, si la IA
  considera relevante lo que las reglas no, se muestra el texto de las reglas.
- `dataset-inspection-v4`: «identificadores repetidos» sólo en la clave de la tabla, no en una
  referencia a otra tabla que se repite por diseño.
"""

import io
import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import polars as pl
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_csv_ingestion import account, project, upload
from test_phase25_investigation import catalog, comprehension, investigator
from test_phase28_criteria import get, run_all

from dataflow.modules.comprehension.contracts import MeasureInfo
from dataflow.modules.comprehension.domain import (
    MAX_QUARTILES_V7,
    derived_variables,
    level_infos,
    month_span,
)
from dataflow.modules.comprehension.measures import integer_levels
from dataflow.modules.datasets.objects import LocalObjects
from dataflow.modules.exploration.contracts import ExploreResult, InvestigationNode, RawQuery
from dataflow.modules.exploration.domain import validate
from dataflow.modules.exploration.investigator import JudgeReply, Verdict, plan_nodes
from dataflow.modules.exploration.plan import rule_plan

# --- Reglas puras -------------------------------------------------------------------------------


def parquet(columns: dict[str, list[Any]]) -> bytes:
    buffer = io.BytesIO()
    pl.DataFrame(columns).write_parquet(buffer)
    return buffer.getvalue()


def test_measures_with_few_integer_values_are_levels() -> None:
    content = parquet(
        {
            "satisfaccion": [1, 2, 3, 4, 5, 3, 2, None],
            "capacitaciones": [0, 1, 2, 3, 4, 0, 1, 2],
            "salario": [1800, 2100, 2500, 3100, 3300, 4200, 5100, 7500],
            "nota": [1.5, 2.5, 1.5, 2.5, 1.5, 2.5, 1.5, 2.5],
            "constante": [3, 3, 3, 3, 3, 3, 3, 3],
        }
    )
    names = ["satisfaccion", "capacitaciones", "salario", "nota", "constante"]
    assert integer_levels(content, names, 7) == {"satisfaccion": 5, "capacitaciones": 5}
    infos = level_infos({"satisfaccion": 5, "area": 4}, ["area"])
    assert [(i.column, i.distinct, i.groupable) for i in infos] == [("satisfaccion", 5, True)]


def test_month_span_counts_empty_months() -> None:
    assert month_span({"2025-01": 3, "2025-03": 2, "2024-12": 1}) == ("2024-12", "2025-03", 3, 1)
    assert month_span({}) == (None, None, 0, 0)


def test_quartiles_skip_levels_and_reach_four_measures() -> None:
    measures = [
        MeasureInfo(column=c, additivity="additive", aggregation="sum", reason="r")
        for c in ("edad", "salario", "horas", "satisfaccion", "bono", "comision")
    ]
    found = derived_variables(
        [], measures, None, [("cuartiles", "satisfaccion")], levels=["satisfaccion"], limit=4
    )
    assert [d.name for d in found] == [
        "cuartil de edad",
        "cuartil de salario",
        "cuartil de horas",
        "cuartil de bono",
    ]
    assert MAX_QUARTILES_V7 == 4
    # Sin el límite nuevo, como antes: las dos primeras medidas.
    assert [d.name for d in derived_variables([], measures, None, [])] == [
        "cuartil de edad",
        "cuartil de salario",
    ]


def test_a_measure_is_not_grouped_by_itself() -> None:
    found = catalog()
    query, reason = validate(
        RawQuery(kind="aggregate", measure="Revenue", dimensions=["Revenue"]), found, set()
    )
    assert query is None and reason is not None


def test_the_ai_text_is_dropped_when_the_rules_do_not_agree() -> None:
    found = catalog()
    nodes, _ = plan_nodes(rule_plan(comprehension(), found), found, 20)

    def judge(items: list[tuple[InvestigationNode, ExploreResult]]) -> JudgeReply:
        return JudgeReply(
            {item.id: Verdict(True, "Muy importante para el negocio.", []) for item, _ in items},
            Decimal("0.001"),
            True,
        )

    outcome = investigator(found, judge=judge).run(nodes, {})
    judged = [n for n in outcome.nodes if n.status == "computed"]
    weak = [n for n in judged if n.classification in {"descriptive", "discarded"}]
    strong = [n for n in judged if n.classification in {"relevant", "secondary"}]
    assert weak and strong
    for item in weak:
        assert item.interpretation is None
        assert any("no cumple las reglas" in c.assessment for c in item.criteria)
    assert all(n.interpretation == "Muy importante para el negocio." for n in strong)


# --- De extremo a extremo -----------------------------------------------------------------------


def staff() -> bytes:
    """300 empleados. Las primeras medidas (edad, salario) no explican nada; la satisfacción de 1
    a 5 (quinta medida) sí: con 1 o 2 renuncia la mitad, con 3 a 5 casi nadie."""
    rng = random.Random(37)
    lines = ["id_empleado,area,edad,salario,horas_extra,satisfaccion,evaluacion,renuncio"]
    for i in range(300):
        satisfaccion = 1 + i % 5
        quits = rng.random() < (0.5 if satisfaccion <= 2 else 0.04)
        lines.append(
            f"E{i:04d},{'ABC'[i % 3]},{22 + rng.randint(0, 38)},{1800 + rng.randint(0, 50) * 100},"
            f"{rng.randint(0, 25)},{satisfaccion},{1 + rng.randint(0, 4)},{'Sí' if quits else 'No'}"
        )
    return ("\n".join(lines) + "\n").encode()


def test_a_rating_scale_is_tested_as_a_factor(
    client: TestClient, db: Session, objects: LocalObjects
) -> None:
    headers = account(client)
    pid = project(client, headers)
    version = upload(client, headers, pid, staff(), name="personal.csv").json()["id"]
    run_all(db, objects)
    base = f"/api/v1/versions/{version}"
    understood = get(client, f"{base}/comprehension")["comprehension"]
    assert understood["rules_version"] == "business-comprehension-v7"
    assert understood["target"]["column"] == "renuncio"
    levels = {d["column"]: d for d in understood["dimensions"]}
    assert levels["satisfaccion"]["groupable"] and levels["satisfaccion"]["distinct"] == 5
    assert "satisfaccion" in [m["column"] for m in understood["measures"]]
    derived = [d["name"] for d in understood["derived"]]
    assert "cuartil de satisfaccion" not in derived
    assert {"cuartil de edad", "cuartil de salario", "cuartil de horas_extra"} <= set(derived)
    explored = get(client, f"{base}/exploration")["exploration"]
    assert explored["rules_version"] == "investigation-v5"
    factor = next(
        n
        for n in explored["nodes"]
        if n["query"].get("kind") == "factor" and n["query"].get("dimensions") == ["satisfaccion"]
    )
    assert factor["classification"] == "relevant"


def orders() -> bytes:
    """Pedidos de 2025 (fecha del pedido, primera) con la fecha de alta del cliente (2020–2024,
    segunda): el periodo es el de los pedidos. Una clave con dos repeticiones y una referencia
    a clientes que se repite por diseño."""
    rng = random.Random(7)
    lines = ["id_pedido,fecha_pedido,id_cliente,fecha_alta_cliente,canal,importe"]
    for i in range(400):
        pedido = date(2025, 1, 1) + timedelta(days=rng.randint(0, 364))
        alta = date(2020, 1, 1) + timedelta(days=rng.randint(0, 1825))
        key = "P0005" if i in (6, 7) else f"P{i:04d}"
        lines.append(
            f"{key},{pedido.isoformat()},C{rng.randint(1, 60):03d},{alta.isoformat()},"
            f"{rng.choice(['Web', 'App'])},{rng.randint(20, 900)}"
        )
    return ("\n".join(lines) + "\n").encode()


def test_the_period_is_the_first_time_line_and_references_may_repeat(
    client: TestClient, db: Session, objects: LocalObjects
) -> None:
    headers = account(client)
    pid = project(client, headers)
    version = upload(client, headers, pid, orders(), name="pedidos.csv").json()["id"]
    run_all(db, objects)
    base = f"/api/v1/versions/{version}"
    understood = get(client, f"{base}/comprehension")["comprehension"]
    assert understood["period"]["columns"] == ["fecha_pedido"]
    assert understood["period"]["first"] == "2025-01" and understood["period"]["last"] == "2025-12"
    inspection = get(client, f"{base}/inspection")["inspection"]
    assert inspection["scope"]["rules"] == "dataset-inspection-v4"
    repeated = {
        f["columns"][0] for f in inspection["findings"] if f["kind"] == "duplicate_identifier"
    }
    assert repeated == {"id_pedido"}
