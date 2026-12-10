"""CB-04 — Pruebas de bucles y de flujo de datos en la estadística del motor.

Bucles (Beizer): cada bucle se ejecuta 0, 1, 2 y n veces, y el bucle anidado de empates en sus casos
límite. Flujo de datos: cada par definición-uso (DU) de las variables que cruzan iteraciones se
recorre al menos una vez. Los valores esperados vienen de SciPy (implementación independiente) o de un
cálculo a mano indicado en el comentario.
"""

import math

import pytest
from scipy import stats

from dataflow.modules.exploration.statistics import benjamini_hochberg, chi_square, kruskal_wallis

TOL = 1e-9


def cerca(a: float, b: float, tol: float = TOL) -> bool:
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


# ============================ benjamini_hochberg ============================================
# Bucle `for position in range(m-1, -1, -1)`; DU de `previous`: def inicial (1.0) → uso en la
# primera vuelta; def en la vuelta i → uso en la vuelta i+1 (monotonía).


def test_BH_L0_bucle_cero_vueltas() -> None:
    assert benjamini_hochberg([]) == []


def test_BH_L1_bucle_una_vuelta() -> None:
    assert benjamini_hochberg([0.03]) == [0.03]  # m=1: q = p


def test_BH_L2_bucle_dos_vueltas() -> None:
    # A mano: orden 0.01, 0.04 → q(2)=0.04·2/2=0.04; q(1)=min(0.04, 0.01·2/1)=0.02.
    assert benjamini_hochberg([0.04, 0.01]) == pytest.approx([0.04, 0.02])


def test_BH_Ln_tipico_contra_scipy() -> None:
    p = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216]
    esperado = stats.false_discovery_control(p, method="bh")
    assert benjamini_hochberg(p) == pytest.approx(list(esperado), abs=TOL)


def test_BH_DU_previous_impone_monotonia() -> None:
    # p desordenados: el q de la segunda vuelta usa el `previous` definido en la primera.
    p = [0.05, 0.049, 0.048]
    q = benjamini_hochberg(p)
    assert q == pytest.approx([0.05, 0.05, 0.05])  # todos limitados por el mayor
    assert q == pytest.approx(list(stats.false_discovery_control(p, method="bh")))


def test_BH_DU_tope_en_uno() -> None:
    # p·m/rango > 1 → se recorta a 1 (rama `min(1.0, value)`).
    assert benjamini_hochberg([0.9, 0.95]) == pytest.approx([0.95, 0.95])
    assert benjamini_hochberg([1.0, 1.0, 1.0]) == [1.0, 1.0, 1.0]


# ============================ chi_square ====================================================
# Bucle de filtrado de filas, bucle externo por fila y bucle interno (casos, no casos).


def test_CHI_L0_menos_de_dos_filas_utiles() -> None:
    assert chi_square([]) is None  # bucle externo 0 vueltas
    assert chi_square([(3, 2), (0, 0)]) is None  # la fila vacía se filtra → 1 fila


def test_CHI_sin_variacion() -> None:
    assert chi_square([(0, 5), (0, 7)]) is None  # ningún caso
    assert chi_square([(5, 0), (7, 0)]) is None  # todos son casos


def test_CHI_L2_tabla_2x2_contra_scipy() -> None:
    tabla = [(10, 20), (30, 40)]
    estadistico, gl, p, v = chi_square(tabla)  # type: ignore[misc]
    ref = stats.chi2_contingency(tabla, correction=False)
    assert gl == 1
    assert cerca(estadistico, ref.statistic) and cerca(p, ref.pvalue, 1e-7)
    assert cerca(v, math.sqrt(ref.statistic / 100))


def test_CHI_Ln_tabla_kx2_contra_scipy() -> None:
    tabla = [(12, 88), (25, 75), (9, 91), (30, 70), (18, 82)]
    estadistico, gl, p, _ = chi_square(tabla)  # type: ignore[misc]
    ref = stats.chi2_contingency(tabla, correction=False)
    assert gl == 4 and cerca(estadistico, ref.statistic) and cerca(p, ref.pvalue, 1e-7)


def test_CHI_filas_de_una_sola_observacion_cuentan() -> None:
    # Añadido tras CB-07 (mutante statistics-015): el filtro es `a + b > 0`, así que una fila con
    # un único registro sigue en la tabla. 2 × 2 con un caso y un no caso: χ² = 2 (a mano).
    estadistico, gl, p, _ = chi_square([(1, 0), (0, 1)])  # type: ignore[misc]
    ref = stats.chi2_contingency([[1, 0], [0, 1]], correction=False)
    assert gl == 1 and cerca(estadistico, 2.0) and cerca(estadistico, ref.statistic)
    assert cerca(p, ref.pvalue, 1e-7)


def test_CHI_fila_vacia_en_medio_no_cuenta() -> None:
    con = chi_square([(10, 20), (0, 0), (30, 40)])
    sin = chi_square([(10, 20), (30, 40)])
    assert con == sin


# ============================ kruskal_wallis ================================================
# Bucle externo `while start < n` (grupos de empates), bucle interno `while … == …` (alarga el
# empate) y `for position` (asigna el rango medio). DU de `ties` (acumulado en cada vuelta) →
# uso en `correction`; `correction` → uso en la guarda `<= 0` y en H.


def test_KW_menos_de_dos_grupos() -> None:
    assert kruskal_wallis([]) is None
    assert kruskal_wallis([[1.0, 2.0]]) is None
    assert kruskal_wallis([[], [1.0, 2.0]]) is None  # el vacío se descarta


def test_KW_interno_cero_vueltas_sin_empates() -> None:
    g = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
    h, gl, p, _ = kruskal_wallis(g)  # type: ignore[misc]
    ref = stats.kruskal(*g)
    assert gl == 1 and cerca(h, ref.statistic) and cerca(p, ref.pvalue, 1e-7)
    # A mano: rangos 1..6; R1=6, R2=15 → H = 12/42·(36/3+225/3) − 21 = 3,857142…
    assert cerca(h, 27 / 7)


def test_KW_interno_una_vuelta_un_empate_doble() -> None:
    g = [[1.0, 2.0, 2.0], [3.0, 4.0, 5.0]]
    h, _, p, _ = kruskal_wallis(g)  # type: ignore[misc]
    ref = stats.kruskal(*g)
    assert cerca(h, ref.statistic) and cerca(p, ref.pvalue, 1e-7)


def test_KW_interno_varias_vueltas_empates_largos() -> None:
    g = [[1.0, 1.0, 1.0, 2.0], [2.0, 2.0, 3.0, 3.0], [3.0, 4.0, 4.0, 4.0]]
    h, gl, p, _ = kruskal_wallis(g)  # type: ignore[misc]
    ref = stats.kruskal(*g)
    assert gl == 2 and cerca(h, ref.statistic) and cerca(p, ref.pvalue, 1e-7)


def test_KW_DU_correction_cero_todos_iguales() -> None:
    # Un único bloque de empates: ties = n³ − n → correction = 0 → None (guarda `<= 0`).
    assert kruskal_wallis([[5.0, 5.0], [5.0, 5.0, 5.0]]) is None


def test_KW_Ln_tipico_contra_scipy() -> None:
    g = [
        [2.9, 3.0, 2.5, 2.6, 3.2, 2.5],
        [3.8, 2.7, 4.0, 2.4, 3.0],
        [2.8, 3.4, 3.7, 2.2, 2.0, 3.0, 3.7],
    ]
    h, gl, p, e2 = kruskal_wallis(g)  # type: ignore[misc]
    ref = stats.kruskal(*g)
    assert gl == 2 and cerca(h, ref.statistic) and cerca(p, ref.pvalue, 1e-7)
    assert cerca(e2, max(0.0, ref.statistic / (18 - 1)))
