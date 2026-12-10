"""CB-02 — Pruebas de caminos básicos (McCabe).

Un caso por cada camino independiente del grafo de flujo de cada función (ver README.md, donde están
los grafos, V(G) y la lista de caminos). El nombre de cada prueba lleva el camino que recorre: C1, C2…
"""

from uuid import uuid4

import pytest

from dataflow.modules.copilot.contracts import ResultCell
from dataflow.modules.copilot.domain import UNVERIFIED, verify_explanation
from dataflow.modules.ingestion.relations import Table, affinity, containment
from dataflow.platform.canonical import canonical

EXEC = uuid4()


def celda(evidence_id: str, value: str | None, group: dict[str, str | None] | None = None,
          period: str | None = None) -> ResultCell:
    return ResultCell(
        evidence_id=evidence_id, cell="value", metric_key="ventas", metric_label="Ventas",
        aggregation="sum", currency=None, unit=None, value=value, group=group or {}, period=period,
    )


CELDAS = {
    "e1": celda("e1", "1234.5"),
    "e2": celda("e2", "10", group={"region": "Norte"}, period="2026-01"),
}


def textos(segmentos):  # type: ignore[no-untyped-def]
    return [(s.kind, s.text) for s in segmentos]


# --------------------------------------------------------------------------------------------
# verify_explanation (copilot/domain.py) — V(G) = 6
# --------------------------------------------------------------------------------------------


def test_verify_explanation_C1_sin_referencias_retira_numeros_libres() -> None:
    # D1 (bucle de llaves) 0 vueltas · D3 falso · D4 (bucle de referencias) 0 vueltas.
    seg, retiradas, invalidas = verify_explanation("Las ventas suben 12 % en enero", CELDAS, EXEC)
    assert invalidas == []
    assert retiradas == 1
    assert textos(seg) == [
        ("text", "Las ventas suben "), ("unverified", UNVERIFIED), ("text", " en enero"),
    ]


def test_verify_explanation_C2_referencia_inexistente_descarta_la_respuesta() -> None:
    # D1 1 vuelta · D2 verdadero (id fuera de las celdas) · D3 verdadero → retorno temprano.
    seg, retiradas, invalidas = verify_explanation("Total {{evidence:zz}}", CELDAS, EXEC)
    assert (seg, retiradas, invalidas) == ([], 0, ["{{evidence:zz}}"])


def test_verify_explanation_C3_llaves_mal_formadas_descartan_la_respuesta() -> None:
    # D1 1 vuelta · D2 verdadero por la otra condición (no encaja con REFERENCE) · D3 verdadero.
    seg, retiradas, invalidas = verify_explanation("Total {{cifra: 5}}", CELDAS, EXEC)
    assert (seg, retiradas, invalidas) == ([], 0, ["{{cifra: 5}}"])


def test_verify_explanation_C4_evidencia_valida_se_sustituye_por_la_cifra() -> None:
    # D1 1 vuelta (D2 falso) · D3 falso · D4 1 vuelta · D5 falso (evidence).
    seg, retiradas, invalidas = verify_explanation("Total: {{evidence:e1}}.", CELDAS, EXEC)
    assert invalidas == [] and retiradas == 0
    assert textos(seg) == [("text", "Total: "), ("evidence", "1.234,5"), ("text", ".")]
    assert seg[1].evidence_id == "e1" and seg[1].execution_id == EXEC


def test_verify_explanation_C5_etiqueta_valida_se_sustituye_por_grupo_y_periodo() -> None:
    # D1 1 vuelta (D2 falso) · D3 falso · D4 1 vuelta · D5 verdadero (label).
    seg, retiradas, invalidas = verify_explanation("En {{label:e2}}", CELDAS, EXEC)
    assert invalidas == [] and retiradas == 0
    assert textos(seg) == [("text", "En Norte, 2026-01")]


def test_verify_explanation_C6_varias_referencias_y_numero_libre_entre_ellas() -> None:
    # D1 2 vueltas · D4 2 vueltas (evidence y label) · número libre entre ambas se retira.
    texto = "{{evidence:e1}} frente a 3 en {{label:e2}}"
    seg, retiradas, invalidas = verify_explanation(texto, CELDAS, EXEC)
    assert invalidas == [] and retiradas == 1
    assert textos(seg) == [
        ("evidence", "1.234,5"), ("text", " frente a "), ("unverified", UNVERIFIED),
        ("text", " en Norte, 2026-01"),
    ]


# --------------------------------------------------------------------------------------------
# canonical (platform/canonical.py) — V(G) = 6
# --------------------------------------------------------------------------------------------


def test_canonical_C1_none() -> None:
    assert canonical(None) == "null"  # D1 verdadero · D2 falso


def test_canonical_C2_texto_utf8_sin_escapar() -> None:
    assert canonical("año") == '"año"'  # D1 verdadero · D2 verdadero


def test_canonical_C2b_texto_no_codificable_falla() -> None:
    with pytest.raises(UnicodeEncodeError):  # D2 verdadero: sustituto suelto no es UTF-8
        canonical("\ud800")


def test_canonical_C3_booleano() -> None:
    assert canonical(True) == "true"  # D1 verdadero · D2 falso


def test_canonical_C4_entero_seguro_y_limite() -> None:
    assert canonical(2**53 - 1) == "9007199254740991"  # D3 verdadero (valor límite)
    with pytest.raises(ValueError, match="CANONICAL_UNSUPPORTED_VALUE"):
        canonical(2**53)  # D3 falso por el límite → cae hasta el final


def test_canonical_C5_lista_recursiva() -> None:
    assert canonical([1, "a", None]) == '[1,"a",null]'  # D4 verdadero


def test_canonical_C6_diccionario_con_claves_ordenadas() -> None:
    assert canonical({"b": 1, "a": [True]}) == '{"a":[true],"b":1}'  # D5 verdadero


def test_canonical_C7_tipos_no_admitidos() -> None:
    for valor in (1.5, {"Clave": 1}, {"a b": 1}):  # D5 falso → ValueError
        with pytest.raises(ValueError, match="CANONICAL_UNSUPPORTED_VALUE"):
            canonical(valor)


# --------------------------------------------------------------------------------------------
# affinity (ingestion/relations.py) — V(G) = 4
# --------------------------------------------------------------------------------------------

CLIENTES = Table("clientes.csv", ["id", "nombre"], [["1", "Ana"], ["2", "Luis"]])


def test_affinity_C1_nombre_vacio_tras_normalizar() -> None:
    assert affinity("__", CLIENTES, "id") is False  # D1 verdadero


def test_affinity_C2_mismo_nombre_que_la_clave() -> None:
    assert affinity("carrera_id", CLIENTES, "carrera_id") is True  # D2 verdadero, no genérica
    assert affinity("id", CLIENTES, "id") is False  # D2 verdadero, `id` contra `id` no cuenta


def test_affinity_C3_nombre_sin_clave_generica() -> None:
    assert affinity("comprador", CLIENTES, "id") is False  # D3 verdadero


def test_affinity_C4_clave_generica_con_raiz_de_la_tabla() -> None:
    assert affinity("id_cliente", CLIENTES, "id") is True  # D3 falso, coincide
    assert affinity("IdCliente", CLIENTES, "codigo") is False  # D3 falso, no coincide


# --------------------------------------------------------------------------------------------
# containment (ingestion/relations.py) — V(G) = 3
# --------------------------------------------------------------------------------------------

PEDIDOS = Table("pedidos.csv", ["id_cliente"], [["1"], ["2"], ["1"], [None]])


def test_containment_C1_menos_de_dos_valores() -> None:
    unico = Table("pedidos.csv", ["id_cliente"], [["1"], ["1"], [None]])
    motivo = containment(unico, 0, CLIENTES, 0)  # D1 verdadero
    assert motivo == "«id_cliente» tiene menos de dos valores distintos."


def test_containment_C2_valores_sin_pareja() -> None:
    huerfano = Table("pedidos.csv", ["id_cliente"], [["1"], ["9"], ["8"]])
    motivo = containment(huerfano, 0, CLIENTES, 0)  # D1 falso · D2 verdadero
    assert motivo is not None and motivo.startswith("2 valor(es) de «id_cliente» no están en")


def test_containment_C3_todos_los_valores_existen() -> None:
    assert containment(PEDIDOS, 0, CLIENTES, 0) is None  # D1 falso · D2 falso (ignora vacíos)
