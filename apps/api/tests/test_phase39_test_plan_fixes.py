"""Fase 39: correcciones del plan de pruebas de la web (ADR-058).

- `POST /versions/{id}/dashboard/records`: los registros de una cifra filtrada.
- La lista de proyectos lleva la última versión (archivo, registros y cuántas versiones).
- Textos de la investigación: coma decimal, decisión con la clase final y preguntas que nombran
  la agregación.
- `automatic-report-v3`: estacionalidad relevante sólo con tres ciclos y etiquetas en español.
"""

import csv
import io
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from reference_sales import reference_csv
from sqlalchemy.orm import Session
from test_csv_ingestion import account, project, upload
from test_phase26_dashboard import run_all

from dataflow.modules.analytics.contracts import AutomaticInsight
from dataflow.modules.datasets.objects import LocalObjects
from dataflow.modules.delivery.report import SEASONAL_MIN_MONTHS, insight_class
from dataflow.modules.exploration.contracts import InvestigationNode
from dataflow.modules.exploration.engine import quartile_bands
from dataflow.modules.exploration.plan import es, measure_words, percent, relabel
from dataflow.platform.config import get_settings

# --- Reglas puras -------------------------------------------------------------------------------


def test_numbers_in_texts_use_a_decimal_comma() -> None:
    assert es(Decimal("48.8")) == "48,8" and es("50.33") == "50,33" and es(12) == "12"
    assert percent(Decimal("0.478")) == "47,8"


def test_quartile_labels_use_a_decimal_comma() -> None:
    labels = quartile_bands(["1.5", "2.25", "3.75", "4.5", "10", None])
    assert str(labels[0]).startswith("Q1 (hasta 2,25") and labels[-1] is None
    assert str(labels[-2]).startswith("Q4 (más de 4,5")
    assert not any("." in str(label) for label in labels)


def test_questions_name_the_aggregation() -> None:
    assert measure_words("importe", "sum") == "la suma de importe"
    assert measure_words("importe", "mean") == "el promedio de importe"
    assert measure_words("importe", "median") == "la mediana de importe"
    assert measure_words(None, None) == measure_words("importe", "count") == "los registros"


def node(classification: str, reason: str) -> InvestigationNode:
    return InvestigationNode(
        id="2",
        origin="rule",
        question="¿El % de devuelto cambia según region?",
        motive="m",
        hypothesis="h",
        expected="e",
        columns=["region"],
        method="m",
        priority=1,
        query={"kind": "factor"},
        status="computed",
        classification=classification,  # type: ignore[arg-type]
        decision="deepen",
        decision_reason=reason,
    )


def test_a_lowered_class_rewrites_its_decision() -> None:
    item = node("relevant", "Hallazgo relevante: se abren 2 investigaciones secundarias.")
    assert relabel(item, "secondary") == {
        "classification": "secondary",
        "decision_reason": "Hallazgo secundario: se abren 2 investigaciones secundarias.",
    }
    # Una decisión que no empieza por la etiqueta no se toca.
    assert relabel(node("relevant", "Otra cosa."), "secondary") == {"classification": "secondary"}


def insight(kind: str, coverage: str, importance: int = 50) -> AutomaticInsight:
    return AutomaticInsight(
        id=f"{kind}:summary",
        analysis_id=kind,
        kind=kind,
        title="Estacionalidad de importe",
        statement="s",
        importance=importance,
        figures=[],
        coverage=coverage,
    )


def test_seasonality_needs_three_cycles_to_be_relevant() -> None:
    assert SEASONAL_MIN_MONTHS == 36
    assert insight_class(insight("seasonality", "24 meses seguidos")) == "descriptive"
    assert insight_class(insight("seasonality", "35 meses seguidos")) == "descriptive"
    assert insight_class(insight("seasonality", "36 meses seguidos")) == "relevant"
    assert insight_class(insight("seasonality", "")) == "descriptive"
    assert insight_class(insight("trend", "24 meses")) == "relevant"
    assert insight_class(insight("trend", "24 meses", importance=10)) is None


# --- Por la API ---------------------------------------------------------------------------------


def test_a_filtered_figure_opens_its_own_records(
    client: TestClient, db: Session, objects: LocalObjects, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_provider", "fake")
    headers = account(client)
    pid = project(client, headers)
    version = upload(client, headers, pid, reference_csv(), name="ventas_mensuales.csv").json()
    base = f"/api/v1/versions/{version['id']}"
    run_all(db, objects)
    options = client.get(f"{base}/dashboard").json()["dashboard"]["filters"]
    dimension = options["dimensions"][0]
    value = dimension["values"][0]
    request = {"categories": [{"column": dimension["column"], "values": [value]}]}
    filtered = client.post(f"{base}/dashboard/filter", json=request, headers=headers).json()
    page = client.post(f"{base}/dashboard/records", json={**request, "limit": 5}, headers=headers)
    assert page.status_code == 200, page.json()
    body = page.json()
    assert body["total"] == filtered["rows"] < filtered["total_rows"]
    assert len(body["rows"]) == 5 and body["limit"] == 5
    assert all(row["values"][dimension["column"]] == value for row in body["rows"])
    # Fase 39.1: cada registro conserva su número de fila del archivo, sin columnas internas.
    original = list(csv.DictReader(io.StringIO(reference_csv().decode("utf-8-sig"))))
    for row in body["rows"]:
        assert original[row["row_number"] - 1][dimension["column"]] == value
    numbers = [row["row_number"] for row in body["rows"]]
    assert numbers == sorted(numbers) and numbers != list(range(1, 6))
    assert not any(name.startswith("__") for name in body["columns"])
    assert len(body["column_ids"]) == len(body["columns"]) and all(body["column_ids"])
    # Sin filtros, la tabla entera; con un filtro inválido, 422 como en `filter`.
    everything = client.post(f"{base}/dashboard/records", json={}, headers=headers).json()
    assert everything["total"] == filtered["total_rows"]
    invalid = client.post(
        f"{base}/dashboard/records",
        json={"categories": [{"column": "No existe", "values": ["x"]}]},
        headers=headers,
    )
    assert invalid.status_code == 422


def test_the_project_list_shows_the_latest_version(
    client: TestClient, db: Session, objects: LocalObjects
) -> None:
    headers = account(client)
    pid = project(client, headers)  # creado sin archivo, como «Crear proyecto vacío»
    listed = client.get("/api/v1/projects").json()["items"][0]
    assert listed["file_name"] is None and listed["latest_version"] is None
    upload(client, headers, pid, reference_csv(), name="ventas_mensuales.csv")
    run_all(db, objects)
    upload(client, headers, pid, reference_csv(), name="ventas_2.csv")
    run_all(db, objects)
    rows = len(list(csv.DictReader(io.StringIO(reference_csv().decode("utf-8-sig")))))
    latest = client.get("/api/v1/projects").json()["items"][0]["latest_version"]
    assert latest["file_name"] == "ventas_2.csv"
    assert latest["versions"] == 2 and latest["row_count"] == rows and latest["column_count"]
    assert latest["state"] == "succeeded"
    assert client.get(f"/api/v1/projects/{pid}").json()["latest_version"] == latest
