"""CB-08 — Pruebas basadas en propiedades (Hypothesis).

Cada prueba enuncia una propiedad que debe cumplirse para TODA entrada válida; Hypothesis genera
cientos de entradas (incluidos casos extremos) y, si encuentra un contraejemplo, lo reduce al mínimo.
Semilla fija (derandomize) para que la ejecución sea reproducible.
"""

import json
import math
from decimal import Decimal

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from dataflow.modules.copilot.domain import format_number
from dataflow.modules.exploration.statistics import benjamini_hochberg, chi_square, kruskal_wallis
from dataflow.modules.ingestion.relations import Table, relate
from dataflow.platform.canonical import canonical, digest
from dataflow.platform.tabular import canonical_decimal

settings.register_profile(
    "calidad", max_examples=300, derandomize=True, deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("calidad")

ENTERO_SEGURO = st.integers(min_value=-(2**53 - 1), max_value=2**53 - 1)
TEXTO = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20)
CLAVE = st.from_regex(r"[a-z][a-z0-9_]{0,8}", fullmatch=True)
VALOR_JSON = st.recursive(
    st.none() | st.booleans() | ENTERO_SEGURO | TEXTO,
    lambda hijos: st.lists(hijos, max_size=4) | st.dictionaries(CLAVE, hijos, max_size=4),
    max_leaves=15,
)


# ------------------------------------------------------------------ hash canónico


@given(VALOR_JSON)
def test_P01_canonical_es_json_valido_e_ida_y_vuelta(valor: object) -> None:
    assert json.loads(canonical(valor)) == valor


@given(st.dictionaries(CLAVE, ENTERO_SEGURO, min_size=2, max_size=6), st.randoms())
def test_P02_canonical_no_depende_del_orden_de_las_claves(d: dict[str, int], azar) -> None:  # type: ignore[no-untyped-def]
    claves = list(d)
    azar.shuffle(claves)
    assert canonical({k: d[k] for k in claves}) == canonical(d)


@given(VALOR_JSON, VALOR_JSON)
def test_P03_digest_distingue_valores_distintos(a: object, b: object) -> None:
    assert (digest("prueba", a) == digest("prueba", b)) == (canonical(a) == canonical(b))
    assert digest("dominio_a", a) != digest("dominio_b", a)


# ------------------------------------------------------------------ números


@given(st.decimals(allow_nan=False, allow_infinity=False, places=6,
                   min_value=Decimal("-1e15"), max_value=Decimal("1e15")),
       st.integers(min_value=0, max_value=8))
def test_P04_canonical_decimal_conserva_el_valor_y_la_escala(valor: Decimal, escala: int) -> None:
    texto = canonical_decimal(valor, escala)
    assert Decimal(texto) == valor.quantize(Decimal(1).scaleb(-escala), rounding="ROUND_HALF_EVEN")
    assert not texto.startswith("-0") or Decimal(texto) != 0  # nunca «-0»
    assert len(texto.split(".")[1]) == escala if escala else "." not in texto


@given(st.decimals(allow_nan=False, allow_infinity=False, places=4,
                   min_value=Decimal("-1e12"), max_value=Decimal("1e12")))
def test_P05_format_number_se_puede_leer_de_vuelta(valor: Decimal) -> None:
    canonica = format(valor, "f")
    leido = format_number(canonica).replace(".", "").replace(",", ".")
    assert Decimal(leido) == Decimal(canonica)


# ------------------------------------------------------------------ estadística

P = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


@given(st.lists(P, max_size=40))
def test_P06_benjamini_hochberg_acota_y_conserva_el_orden(p: list[float]) -> None:
    q = benjamini_hochberg(p)
    assert len(q) == len(p)
    assert all(pi <= qi + 1e-12 and 0.0 <= qi <= 1.0 for pi, qi in zip(p, q, strict=True))
    for i in range(len(p)):
        for j in range(len(p)):
            if p[i] <= p[j]:
                assert q[i] <= q[j] + 1e-12  # monotonía


@given(st.lists(P, min_size=1, max_size=30), st.randoms())
def test_P07_benjamini_hochberg_es_equivariante_a_permutaciones(p: list[float], azar) -> None:  # type: ignore[no-untyped-def]
    orden = list(range(len(p)))
    azar.shuffle(orden)
    q = benjamini_hochberg(p)
    q_perm = benjamini_hochberg([p[i] for i in orden])
    assert all(math.isclose(q_perm[k], q[i], abs_tol=1e-12) for k, i in enumerate(orden))


GRUPO = st.lists(st.integers(min_value=0, max_value=20).map(float), min_size=1, max_size=12)


@given(st.lists(GRUPO, min_size=2, max_size=5), st.randoms())
def test_P08_kruskal_wallis_no_depende_del_orden_de_los_grupos(grupos, azar) -> None:  # type: ignore[no-untyped-def]
    otro = grupos[:]
    azar.shuffle(otro)
    a, b = kruskal_wallis(grupos), kruskal_wallis(otro)
    assert (a is None) == (b is None)
    if a and b:
        assert math.isclose(a[0], b[0], rel_tol=1e-9, abs_tol=1e-9) and a[1] == b[1]


@given(st.lists(GRUPO, min_size=2, max_size=5))
def test_P09_kruskal_wallis_es_invariante_a_transformaciones_monotonas(grupos) -> None:  # type: ignore[no-untyped-def]
    # Sólo usa rangos: x → 3x + 7 (estrictamente creciente) no cambia H.
    a = kruskal_wallis(grupos)
    b = kruskal_wallis([[3 * x + 7 for x in g] for g in grupos])
    assert (a is None) == (b is None)
    if a and b:
        assert math.isclose(a[0], b[0], rel_tol=1e-9, abs_tol=1e-9)
        assert a[0] >= -1e-9 and 0.0 <= a[2] <= 1.0


FILA = st.tuples(st.integers(0, 50), st.integers(0, 50))


@given(st.lists(FILA, min_size=2, max_size=6), st.randoms())
def test_P10_chi_cuadrado_simetrico_en_columnas_y_filas(tabla, azar) -> None:  # type: ignore[no-untyped-def]
    base = chi_square(tabla)
    cambiadas = chi_square([(b, a) for a, b in tabla])
    filas = tabla[:]
    azar.shuffle(filas)
    reordenada = chi_square(filas)
    assert (base is None) == (cambiadas is None) == (reordenada is None)
    if base and cambiadas and reordenada:
        assert math.isclose(base[0], cambiadas[0], rel_tol=1e-9, abs_tol=1e-9)
        assert math.isclose(base[0], reordenada[0], rel_tol=1e-9, abs_tol=1e-9)
        assert 0.0 <= base[2] <= 1.0 and 0.0 <= base[3] <= 1.0 + 1e-12


# ------------------------------------------------------------------ relaciones entre tablas


@st.composite
def esquema(draw):  # type: ignore[no-untyped-def]
    """clientes(id) ← pedidos(id_cliente) con valores existentes; productos sin relación."""
    n = draw(st.integers(2, 8))
    clientes = Table("clientes.csv", ["id", "nombre"], [[str(i), f"C{i}"] for i in range(1, n + 1)])
    refs = draw(st.lists(st.integers(1, n), min_size=2, max_size=15))
    if len(set(refs)) < 2:
        refs = [1, 2]
    pedidos = Table("pedidos.csv", ["pedido", "id_cliente"],
                    [[f"P{k}", str(r)] for k, r in enumerate(refs)])
    productos = Table("productos.csv", ["sku", "precio"], [["A", "1"], ["B", "2"]])
    return [clientes, pedidos, productos]


@given(esquema(), st.randoms())
def test_P11_relate_no_depende_del_orden_de_las_tablas(tablas, azar) -> None:  # type: ignore[no-untyped-def]
    otro = tablas[:]
    azar.shuffle(otro)

    def firma(r):  # type: ignore[no-untyped-def]
        return (
            sorted((x.table, x.column, x.references_table, x.references_column, x.status)
                   for x in r.relations),
            sorted((v.name, tuple(v.headers), len(v.rows)) for v in r.views),
            r.main,
        )

    assert firma(relate(tablas, [], 128)) == firma(relate(otro, [], 128))


@given(esquema())
def test_P12_la_vista_de_hechos_no_cambia_el_numero_de_registros(tablas) -> None:  # type: ignore[no-untyped-def]
    resultado = relate(tablas, [], 128)
    hechos = [v for v in resultado.views if v.kind == "fact"]
    assert hechos, "debe haber una vista de hechos (pedidos → clientes)"
    assert all(len(v.rows) == len(tablas[1].rows) for v in hechos)
