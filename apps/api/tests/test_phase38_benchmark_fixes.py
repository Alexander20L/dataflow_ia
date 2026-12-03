"""Fase 38: fallos hallados con el banco de aciertos del analista (ADR-057).

- `investigation-v6`: una comparación de periodos sólo usa los registros de sus dos ventanas; los
  demás no rebajan la calidad (antes, con más de un año de datos, nunca quedaba como relevante).
- `business-comprehension-v8`: «devuelto», «devolución» o «reembolso» también son un resultado
  para el objetivo por reglas.
- `investigation-v6`: una propuesta validada que no se calculó (dependía de otra rechazada) ya no
  cuenta como explorada; con la IA real bloqueaba la comprobación de la confusión.
"""

from uuid import uuid4

from test_phase25_investigation import catalog, comprehension, table
from test_phase28_criteria import result
from test_phase29_target import dimension as dim

from dataflow.modules.comprehension.contracts import MeasureInfo
from dataflow.modules.comprehension.domain import (
    OUTCOME_WORDS,
    OUTCOME_WORDS_V8,
    analysis_target,
)
from dataflow.modules.exploration.contracts import (
    ExplorationLimits,
    ExploreQuery,
    InvestigationNode,
)
from dataflow.modules.exploration.engine import compute
from dataflow.modules.exploration.investigator import Investigator, plan_nodes
from dataflow.modules.exploration.plan import evaluate, rule_plan


def test_a_period_change_is_judged_on_its_two_windows() -> None:
    query = ExploreQuery(kind="period_change", measure="importe", aggregation="sum", limit=3)
    found = result(query, [("total", 360, "50.00")])
    # Dos años de datos: las dos ventanas tienen 360 de 1462 registros.
    before, criteria, limitations = evaluate(query, found, 1462)
    assert before == "secondary"  # `investigation-v5`: rebajada por «calidad»
    assert limitations
    after, criteria, limitations = evaluate(query, found, 1462, windows=True)
    assert after == "relevant"
    assert not limitations
    quality = next(c.assessment for c in criteria if c.name == "quality")
    assert "dos ventanas" in quality and "calidad" not in quality
    # Las demás consultas siguen rebajándose cuando faltan valores.
    mean = ExploreQuery(kind="aggregate", measure="importe", aggregation="sum", dimensions=["g"])
    sparse = result(mean, [("A", 300, "900"), ("B", 100, "100")])
    assert evaluate(mean, sparse, 400, windows=True)[0] == "secondary"
    assert evaluate(mean, sparse, 1462, windows=True)[0] == "descriptive"


def test_returns_are_an_outcome_from_v8() -> None:
    dimensions = [dim("region", 4), dim("devuelto", 2)]
    measures = [MeasureInfo(column="importe", additivity="additive", aggregation="sum", reason="r")]
    old = analysis_target(dimensions, measures, None, None)
    assert old is not None and old.column == "importe"
    new = analysis_target(dimensions, measures, None, None, OUTCOME_WORDS_V8)
    assert new is not None and (new.column, new.kind, new.origin) == ("devuelto", "rate", "rules")
    assert OUTCOME_WORDS < OUTCOME_WORDS_V8
    assert {"devolucion", "reembolso"} <= OUTCOME_WORDS_V8 - OUTCOME_WORDS


def run(version: int, nodes: list[InvestigationNode]) -> list[InvestigationNode]:
    found = catalog()
    content = table()
    return (
        Investigator(
            found,
            lambda query: compute(content, query, "x", found.period),
            48,
            ExplorationLimits(),
            lambda: 0.0,
            lambda: None,
            None,
            uuid4(),
            version=version,
        )
        .run(nodes, {})
        .nodes
    )


def test_a_proposal_rejected_before_computing_does_not_block_the_same_question() -> None:
    """Con la IA real, una comprobación propuesta al principio que dependía de otra rechazada no
    se calculaba, pero su clave contaba como explorada y la regla ya no la abría después."""
    found = catalog()
    planned, _ = plan_nodes(rule_plan(comprehension(), found), found, 20)
    child = next(
        n for n in run(6, planned) if n.depth == 1 and n.status == "computed" and n.origin == "rule"
    )
    blocked = child.model_copy(
        update={
            "id": str(len(planned) + 1),
            "parent": None,
            "depth": 0,
            "status": "rejected",
            "reason": "Depende de la investigación 99, que no se pudo calcular.",
            "execution_id": None,
            "classification": None,
            "criteria": [],
            "decision": "finish",
        }
    )
    same = [n for n in run(6, [*planned, blocked]) if n.key == child.key]
    assert any(n.status == "computed" and n.parent == child.parent for n in same)
    before = [n for n in run(5, [*planned, blocked]) if n.key == child.key]
    assert not any(n.status == "computed" for n in before)
