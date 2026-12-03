"""Fase 38: banco de aciertos del analista (ADR-057).

Cada caso de `analyst_benchmark.py` se carga entero (inspección, comprensión e investigación) sin
IA, así que deciden las reglas deterministas y el resultado es reproducible. Cada efecto sembrado
debe encontrarse y ninguna ausencia puede convertirse en falsa alarma. La misma comprobación con la
IA real la hace `scripts/analyst_benchmark.py`.
"""

import pytest
from analyst_benchmark import CASES, Case, Check, Published, score
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_csv_ingestion import account, project, upload
from test_phase28_criteria import get, run_all

from dataflow.modules.datasets.objects import LocalObjects


def published(client: TestClient, version: str) -> Published:
    base = f"/api/v1/versions/{version}"
    parts = {
        name: get(client, f"{base}/{name}")[name] or {}
        for name in ("inspection", "comprehension", "exploration")
    }
    return Published(**parts)


@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_the_analyst_finds_what_was_seeded(
    case: Case, client: TestClient, db: Session, objects: LocalObjects
) -> None:
    headers = account(client)
    pid = project(client, headers)
    response = upload(client, headers, pid, case.build(), name=case.file_name)
    assert response.status_code == 202, response.text
    run_all(db, objects)
    found = published(client, response.json()["id"])
    assert found.comprehension["rules_version"] == "business-comprehension-v8"
    assert found.exploration["rules_version"] == "investigation-v6"
    checks = case.checks(found)
    assert checks
    failed = [f"[{c.kind}] {c.text} ({c.detail})" for c in checks if not c.passed]
    assert not failed, f"{case.title}: " + "; ".join(failed)


def test_the_cases_are_deterministic_and_distinct() -> None:
    assert len({case.id for case in CASES}) == len(CASES) == 12
    assert len({case.file_name for case in CASES}) == len(CASES)
    for case in CASES:
        assert case.build() == case.build()
        assert case.build().decode().count("\n") >= 300


def test_the_score_counts_found_effects_and_false_alarms() -> None:
    found = score(
        {
            "a": [Check("efecto", "x", True), Check("efecto", "y", False)],
            "b": [Check("ausencia", "z", True), Check("ausencia", "w", False)],
        }
    )
    assert (found.effects, found.found, found.absences, found.false_alarms) == (2, 1, 2, 1)
    assert found.recall == 0.5
