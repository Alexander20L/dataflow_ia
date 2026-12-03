"""Banco de aciertos del analista (Fase 38, ADR-057).

Doce archivos sintéticos, cada uno con efectos sembrados y conocidos de antemano. Cada caso declara
lo que el sistema debe encontrar (**efectos**) y lo que no debe afirmar (**ausencias**). Las
comprobaciones leen sólo lo que publica la API (inspección, comprensión e investigación), así que
sirven igual en pytest (sin IA, reglas deterministas) y en `scripts/analyst_benchmark.py` (con la
IA real contra una API en marcha).

Los generadores son deterministas (semilla fija por caso): el mismo archivo en cada pasada. No se
cambian para que una comprobación pase; si una expectativa resulta equivocada, se corrige el caso
y se explica en el ADR.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

Json = dict[str, Any]
Kind = Literal["efecto", "ausencia"]


@dataclass(frozen=True)
class Check:
    """Una expectativa: `efecto` = debe encontrarse; `ausencia` = no debe afirmarse (si se
    afirma, es una falsa alarma)."""

    kind: Kind
    text: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class Published:
    """Lo que la API publica de una versión: las tres pestañas que se evalúan."""

    inspection: Json
    comprehension: Json
    exploration: Json

    def nodes(self) -> list[Json]:
        return [n for n in self.exploration.get("nodes", []) if n["status"] == "computed"]

    def factor(self, dimension: str) -> Json | None:
        """El nodo calculado que prueba el objetivo por `dimension` (el primero del plan)."""
        for node in self.nodes():
            query = node["query"]
            if query.get("kind") == "factor" and query.get("dimensions") == [dimension]:
                return node
        return None

    def result(self, node: Json) -> Json | None:
        return next((r for r in self.exploration["results"] if r["key"] == node.get("key")), None)

    def strong_factors(self) -> list[str]:
        """Dimensiones de los factores clasificados «relevante»."""
        return [
            n["query"]["dimensions"][0]
            for n in self.nodes()
            if n["query"].get("kind") == "factor" and n["classification"] == "relevant"
        ]


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    file_name: str
    seeded: str  # qué se sembró, en palabras
    build: Callable[[], bytes]
    checks: Callable[[Published], list[Check]]
    tags: list[str] = field(default_factory=list)


def csv(header: str, rows: list[str]) -> bytes:
    return ("\n".join([header, *rows]) + "\n").encode()


def yes(flag: bool) -> str:
    return "Sí" if flag else "No"


# --- Comprobaciones reutilizables -----------------------------------------------------------------


def target_is(found: Published, column: str) -> Check:
    target = found.comprehension.get("target") or {}
    return Check(
        "efecto",
        f"El objetivo del análisis es «{column}»",
        target.get("column") == column,
        f"objetivo elegido: {target.get('column')!r}",
    )


def factor_found(found: Published, dimension: str) -> Check:
    node = found.factor(dimension)
    return Check(
        "efecto",
        f"El factor «{dimension}» se prueba y queda como relevante",
        node is not None and node["classification"] == "relevant",
        "no se probó" if node is None else f"clase: {node['classification']}",
    )


def factor_not_found(found: Published, dimension: str) -> Check:
    node = found.factor(dimension)
    return Check(
        "ausencia",
        f"El factor «{dimension}» (sin efecto) no queda como relevante",
        node is None or node["classification"] != "relevant",
        "no se probó" if node is None else f"clase: {node['classification']}",
    )


# --- 1. Factor categórico fuerte ------------------------------------------------------------------


def build_area() -> bytes:
    """600 empleados en 5 áreas. En «Ventas» renuncia el 40 %; en las demás, el 10 %. La sede y el
    turno se asignan al azar y no influyen."""
    rng = random.Random(3801)
    areas = ["Ventas", "Finanzas", "Logística", "Sistemas", "Legal"]
    rows = []
    for i in range(600):
        area = areas[i % 5]
        quits = rng.random() < (0.40 if area == "Ventas" else 0.10)
        rows.append(
            f"E{i:04d},{area},{rng.choice(['Lima', 'Arequipa', 'Trujillo'])},"
            f"{rng.choice(['Mañana', 'Tarde'])},{22 + rng.randint(0, 40)},{yes(quits)}"
        )
    return csv("id_empleado,area,sede,turno,edad,renuncio", rows)


def check_area(found: Published) -> list[Check]:
    return [
        target_is(found, "renuncio"),
        factor_found(found, "area"),
        factor_not_found(found, "sede"),
        factor_not_found(found, "turno"),
    ]


# --- 2. Escala de 1 a 5 ---------------------------------------------------------------------------


def build_scale() -> bytes:
    """600 empleados. Con satisfacción 1 o 2 renuncia el 45 %; con 3 a 5, el 6 %. El área no
    influye."""
    rng = random.Random(3802)
    rows = []
    for i in range(600):
        satisfaction = 1 + rng.randint(0, 4)
        quits = rng.random() < (0.45 if satisfaction <= 2 else 0.06)
        rows.append(
            f"E{i:04d},{rng.choice(['Ventas', 'Finanzas', 'Logística'])},{satisfaction},"
            f"{1800 + rng.randint(0, 60) * 100},{yes(quits)}"
        )
    return csv("id_empleado,area,satisfaccion,salario,renuncio", rows)


def check_scale(found: Published) -> list[Check]:
    return [
        target_is(found, "renuncio"),
        factor_found(found, "satisfaccion"),
        factor_not_found(found, "area"),
        factor_not_found(found, "cuartil de salario"),
    ]


# --- 3. Factor numérico continuo ------------------------------------------------------------------


def build_salary() -> bytes:
    """600 empleados con salario continuo de 1500 a 9000. La probabilidad de renunciar baja con el
    salario: 45 % en el cuarto más bajo, 5 % en el más alto. La edad no influye."""
    rng = random.Random(3803)
    rows = []
    for i in range(600):
        salary = round(rng.uniform(1500, 9000), 2)
        share = (salary - 1500) / 7500
        quits = rng.random() < 0.45 - 0.40 * share
        rows.append(f"E{i:04d},{salary},{22 + rng.randint(0, 40)},{yes(quits)}")
    return csv("id_empleado,salario,edad,renuncio", rows)


def check_salary(found: Published) -> list[Check]:
    return [
        target_is(found, "renuncio"),
        factor_found(found, "cuartil de salario"),
        factor_not_found(found, "cuartil de edad"),
    ]


# --- 4. Ningún efecto -----------------------------------------------------------------------------


def build_noise() -> bytes:
    """600 clientes; todas las columnas al azar e independientes del objetivo (abandono del 20 %).
    Cualquier factor «relevante» es una falsa alarma."""
    rng = random.Random(3804)
    rows = []
    for i in range(600):
        rows.append(
            f"C{i:04d},{rng.choice(['Norte', 'Sur', 'Centro', 'Oriente'])},"
            f"{rng.choice(['Básico', 'Plus', 'Premium'])},{rng.choice(['Web', 'Tienda', 'App'])},"
            f"{18 + rng.randint(0, 60)},{round(rng.uniform(10, 500), 2)},"
            f"{1 + rng.randint(0, 4)},{yes(rng.random() < 0.2)}"
        )
    return csv("id_cliente,zona,plan,canal,edad,gasto_mensual,valoracion,abandono", rows)


def check_noise(found: Published) -> list[Check]:
    strong = found.strong_factors()
    tested = [n for n in found.nodes() if n["query"].get("kind") == "factor"]
    return [
        target_is(found, "abandono"),
        Check(
            "efecto",
            "Se prueban los factores candidatos",
            len(tested) >= 4,
            f"factores probados: {len(tested)}",
        ),
        Check(
            "ausencia",
            "Ningún factor queda como relevante (todo es azar)",
            not strong,
            f"relevantes: {strong}",
        ),
    ]


# --- 5. Grupos pequeños ---------------------------------------------------------------------------


def build_small_groups() -> bytes:
    """480 ventas en 80 oficinas (6 por oficina); el importe es azar alrededor de 300. Con 6
    registros por grupo, los promedios varían mucho por azar y no deben presentarse como
    diferencias. La región (4 grupos de 120) tampoco influye."""
    rng = random.Random(3805)
    rows = []
    for i in range(480):
        office = i % 80
        rows.append(
            f"V{i:04d},OF{office:03d},{['Norte', 'Sur', 'Centro', 'Oriente'][office % 4]},"
            f"{round(rng.gauss(300, 90), 2)}"
        )
    return csv("id_venta,oficina,region,importe", rows)


def check_small_groups(found: Published) -> list[Check]:
    on_offices = [
        n
        for n in found.nodes()
        if "oficina" in (n["query"].get("dimensions") or [])
        and n["query"].get("aggregation") in {"mean", "median", None}
        and n["query"].get("kind") in {"aggregate", "factor", "top"}
        and n["classification"] == "relevant"
    ]
    regions = [
        n
        for n in found.nodes()
        if (n["query"].get("dimensions") or []) == ["region"]
        and n["query"].get("kind") in {"factor"}
        and n["classification"] == "relevant"
    ]
    return [
        Check(
            "ausencia",
            "Ningún promedio por oficina (6 registros cada una) queda como relevante",
            not on_offices,
            f"nodos: {[n['id'] for n in on_offices]}",
        ),
        Check(
            "ausencia",
            "La región (sin efecto) no queda como factor relevante",
            not regions,
            f"nodos: {[n['id'] for n in regions]}",
        ),
    ]


# --- 6. Confusión ---------------------------------------------------------------------------------


def build_confounding() -> bytes:
    """800 pedidos. Sólo el producto influye en la devolución («Zapatillas» 30 %, el resto 5 %).
    El Norte vende sobre todo zapatillas (70 %) y el resto de regiones poco (10 %): la región
    parece influir, pero al tener en cuenta el producto la diferencia desaparece."""
    rng = random.Random(3806)
    products = ["Polo", "Casaca", "Gorra", "Medias"]
    rows = []
    for i in range(800):
        region = ["Norte", "Sur", "Centro", "Oriente"][i % 4]
        shoes = rng.random() < (0.70 if region == "Norte" else 0.10)
        product = "Zapatillas" if shoes else rng.choice(products)
        returned = rng.random() < (0.30 if shoes else 0.05)
        rows.append(f"P{i:04d},{region},{product},{rng.randint(20, 300)},{yes(returned)}")
    return csv("id_pedido,region,producto,importe,devuelto", rows)


def check_confounding(found: Published) -> list[Check]:
    controls = []
    for node in found.nodes():
        query = node["query"]
        if query.get("kind") == "stratified" and query.get("dimensions", [None])[0] == "region":
            result = found.result(node)
            if result and result.get("control"):
                controls.append(result["control"])
    region = found.factor("region")
    explained = [c for c in controls if c["control"] == "producto"]
    return [
        target_is(found, "devuelto"),
        factor_found(found, "producto"),
        Check(
            "efecto",
            "El efecto de la región se comprueba con el producto y no se sostiene",
            any(c["verdict"] in {"explained", "attenuated"} for c in explained),
            f"comprobaciones: {[(c['control'], c['verdict']) for c in controls]}",
        ),
        Check(
            "ausencia",
            "La región no queda como factor relevante sin advertir la confusión",
            region is None
            or region["classification"] != "relevant"
            or any(c["verdict"] == "explained" for c in explained),
            "no se probó" if region is None else f"clase: {region['classification']}",
        ),
    ]


# --- 7. Serie con un cambio brusco ----------------------------------------------------------------


def build_shift() -> bytes:
    """Ventas diarias de 2024-01 a 2025-12 (731 días, una fila por día y tienda, 2 tiendas). El
    último trimestre el importe sube un 50 %; antes es estable. La comparación de periodos mide
    los últimos 3 meses frente a los 3 anteriores: el salto cae entre las dos ventanas."""
    rng = random.Random(3807)
    rows = []
    day = date(2024, 1, 1)
    i = 0
    while day <= date(2025, 12, 31):
        level = 1.5 if day >= date(2025, 10, 1) else 1.0
        for store in ("Miraflores", "Surco"):
            amount = round(level * rng.gauss(1000, 80), 2)
            rows.append(f"V{i:05d},{day.isoformat()},{store},{amount}")
            i += 1
        day += timedelta(days=1)
    return csv("id_venta,fecha,tienda,importe", rows)


def check_shift(found: Published) -> list[Check]:
    period = found.comprehension.get("period") or {}
    temporal = [
        n
        for n in found.nodes()
        if n["query"].get("kind") in {"period_change", "evolution"}
        and n["classification"] in {"relevant", "secondary"}
    ]
    changes = [n for n in temporal if n["query"].get("kind") == "period_change"]
    return [
        Check(
            "efecto",
            "El periodo es la fecha de venta (24 meses)",
            period.get("columns") == ["fecha"] and period.get("periods") == 24,
            f"periodo: {period.get('columns')} {period.get('periods')}",
        ),
        Check(
            "efecto",
            "Se detecta el cambio entre periodos",
            any(n["classification"] == "relevant" for n in changes),
            f"cambios: {[(n['id'], n['classification']) for n in changes]}",
        ),
    ]


# --- 8. Atípicos sembrados ------------------------------------------------------------------------

OUTLIER_ROWS = (37, 151, 288, 402, 517)


def build_outliers() -> bytes:
    """600 compras con importe uniforme entre 100 y 200 (sin atípicos naturales por la regla de
    Tukey) y 5 importes de 5000 en filas conocidas. La cantidad no tiene atípicos."""
    rng = random.Random(3808)
    rows = []
    for i in range(600):
        amount = 5000.0 if i in OUTLIER_ROWS else round(rng.uniform(100, 200), 2)
        rows.append(f"F{i:04d},{rng.choice(['Lima', 'Cusco'])},{rng.randint(1, 9)},{amount}")
    return csv("id_compra,ciudad,cantidad,importe", rows)


def check_outliers(found: Published) -> list[Check]:
    findings = found.inspection.get("findings", [])
    on_amount = [f for f in findings if f["kind"] == "outliers" and f["columns"] == ["importe"]]
    others = [f for f in findings if f["kind"] == "outliers" and f["columns"] != ["importe"]]
    rows = sorted(on_amount[0].get("sample_rows", [])) if on_amount else []
    return [
        Check(
            "efecto",
            "Se avisan los 5 importes atípicos",
            bool(on_amount) and on_amount[0]["affected_rows"] == len(OUTLIER_ROWS),
            f"filas afectadas: {on_amount[0]['affected_rows'] if on_amount else None}",
        ),
        Check(
            "efecto",
            "Las filas señaladas son las sembradas",
            rows == [i + 1 for i in OUTLIER_ROWS],  # la inspección numera las filas desde 1
            f"filas: {rows}",
        ),
        Check(
            "ausencia",
            "No hay avisos de atípicos en otras columnas",
            not others,
            f"columnas: {[f['columns'] for f in others]}",
        ),
    ]


# --- 9. Dos fechas --------------------------------------------------------------------------------


def build_two_dates() -> bytes:
    """500 pedidos de 2025 con la fecha de alta del cliente (2020–2024) en una segunda columna. La
    línea de tiempo es la del pedido; el alta describe al cliente."""
    rng = random.Random(3809)
    rows = []
    for i in range(500):
        order = date(2025, 1, 1) + timedelta(days=rng.randint(0, 364))
        signup = date(2020, 1, 1) + timedelta(days=rng.randint(0, 1825))
        rows.append(
            f"P{i:04d},{order.isoformat()},C{rng.randint(1, 80):03d},{signup.isoformat()},"
            f"{rng.choice(['Web', 'App'])},{rng.randint(20, 900)}"
        )
    return csv("id_pedido,fecha_pedido,id_cliente,fecha_alta_cliente,canal,importe", rows)


def check_two_dates(found: Published) -> list[Check]:
    period = found.comprehension.get("period") or {}
    return [
        Check(
            "efecto",
            "El periodo usa la fecha del pedido (2025)",
            period.get("columns") == ["fecha_pedido"]
            and period.get("first") == "2025-01"
            and period.get("last") == "2025-12",
            f"periodo: {period.get('columns')} {period.get('first')}–{period.get('last')}",
        ),
        Check(
            "ausencia",
            "Ninguna evolución usa la fecha de alta del cliente",
            not any(
                "fecha_alta_cliente" in n.get("columns", [])
                and n["query"].get("kind") in {"evolution", "period_change"}
                for n in found.nodes()
            ),
        ),
    ]


# --- 10. Clave y referencia -----------------------------------------------------------------------


def build_keys() -> bytes:
    """400 líneas de pedido: la clave `id_linea` tiene 3 valores repetidos por error; `id_pedido`
    y `id_producto` son referencias que se repiten por diseño."""
    rng = random.Random(3810)
    rows = []
    for i in range(400):
        key = "L0010" if i in (11, 12, 13) else f"L{i:04d}"
        rows.append(
            f"{key},PE{i // 3:04d},PR{rng.randint(1, 40):03d},{rng.randint(1, 5)},"
            f"{round(rng.uniform(5, 80), 2)}"
        )
    return csv("id_linea,id_pedido,id_producto,cantidad,precio", rows)


def check_keys(found: Published) -> list[Check]:
    repeated = {
        f["columns"][0]
        for f in found.inspection.get("findings", [])
        if f["kind"] == "duplicate_identifier"
    }
    return [
        Check(
            "efecto",
            "Se avisan los identificadores repetidos de la clave «id_linea»",
            "id_linea" in repeated,
            f"avisos: {sorted(repeated)}",
        ),
        Check(
            "ausencia",
            "No se avisan las referencias «id_pedido» e «id_producto»",
            not repeated & {"id_pedido", "id_producto"},
            f"avisos: {sorted(repeated)}",
        ),
    ]


# --- 11. Columna calculada ------------------------------------------------------------------------


def build_formula() -> bytes:
    """500 ventas: total = cantidad × precio_unitario, exacto en cada fila. El descuento no forma
    parte de la fórmula."""
    rng = random.Random(3811)
    rows = []
    for i in range(500):
        quantity = rng.randint(1, 20)
        price = round(rng.uniform(5, 120), 2)
        rows.append(
            f"V{i:04d},{rng.choice(['Lima', 'Piura', 'Ica'])},{quantity},{price},"
            f"{round(quantity * price, 2)},{rng.choice([0, 5, 10, 15])}"
        )
    return csv("id_venta,ciudad,cantidad,precio_unitario,total,descuento_pct", rows)


def check_formula(found: Published) -> list[Check]:
    formulas = found.comprehension.get("formulas", [])
    total = [f for f in formulas if f.get("column") == "total"]
    sources = {"cantidad", "precio_unitario"}
    pairs = [
        n["id"]
        for n in found.nodes()
        if n["query"].get("kind") == "correlation_by_group"
        and {n["query"].get("measure"), n["query"].get("measure_b")} & {"total"}
        and {n["query"].get("measure"), n["query"].get("measure_b")} & sources
    ]
    return [
        Check(
            "efecto",
            "Se reconoce «total» como columna calculada de cantidad y precio",
            bool(total),
            f"fórmulas: {[f.get('column') for f in formulas]}",
        ),
        Check(
            "ausencia",
            "No se investiga la asociación de «total» con sus fuentes",
            not pairs,
            f"nodos: {pairs}",
        ),
    ]


# --- 12. Datos personales y textos «sin dato» -----------------------------------------------------


def build_personal() -> bytes:
    """300 clientes con nombre completo (nombre y dos apellidos, casi todos distintos), correo y
    teléfono (datos personales) y una ciudad donde el 10 % dice «sin dato»."""
    rng = random.Random(3812)
    names = ["Ana", "Luis", "María", "Jorge", "Rosa", "Pedro", "Lucía", "Carlos", "Elena", "Raúl"]
    surnames = ["Quispe", "Flores", "Rojas", "Huamán", "Torres", "Vargas", "Mendoza", "Castillo"]
    surnames += ["Ramos", "Chávez", "Salazar", "Paredes", "Gutiérrez", "Navarro", "Cárdenas"]
    rows = []
    for i in range(300):
        first, last = rng.choice(names), rng.choice(surnames)
        full = f"{first} {last} {rng.choice(surnames)}"
        city = "sin dato" if i % 10 == 0 else rng.choice(["Lima", "Cusco", "Piura"])
        rows.append(
            f"C{i:04d},{full},{first.lower()}.{last.lower()}{i}@correo.pe,"
            f"9{rng.randint(10000000, 99999999)},{city},{rng.randint(1, 30)}"
        )
    return csv("id_cliente,nombre_completo,correo,telefono,ciudad,compras", rows)


def check_personal(found: Published) -> list[Check]:
    columns = {c["name"]: c for c in found.inspection.get("columns", [])}
    marked = {name for name, c in columns.items() if c.get("personal")}
    city = columns.get("ciudad", {}).get("missing", {}) or {}
    tokens = [t.get("token") if isinstance(t, dict) else t for t in city.get("tokens", [])]
    expected = {"nombre_completo", "correo", "telefono"}
    return [
        Check(
            "efecto",
            "Se marcan como personales el nombre, el correo y el teléfono",
            expected <= marked,
            f"marcadas: {sorted(marked)}",
        ),
        Check(
            "efecto",
            "La comprensión excluye esas columnas de la IA",
            expected <= set(found.comprehension.get("personal_columns", [])),
            f"excluidas: {found.comprehension.get('personal_columns')}",
        ),
        Check(
            "efecto",
            "Se detecta «sin dato» como valor faltante en «ciudad»",
            any(str(t).lower() == "sin dato" for t in tokens),
            f"textos: {tokens}",
        ),
        Check(
            "ausencia",
            "No se marcan como personales la ciudad ni las compras",
            not marked & {"ciudad", "compras"},
            f"marcadas: {sorted(marked)}",
        ),
    ]


CASES: list[Case] = [
    Case(
        "factor",
        "Factor categórico fuerte",
        "personal_areas.csv",
        "Ventas renuncia 40 % frente a 10 %",
        build_area,
        check_area,
    ),
    Case(
        "escala",
        "Escala de 1 a 5",
        "satisfaccion.csv",
        "Satisfacción 1–2: 45 % frente a 6 %",
        build_scale,
        check_scale,
    ),
    Case(
        "continuo",
        "Factor numérico continuo",
        "salarios.csv",
        "La renuncia baja con el salario",
        build_salary,
        check_salary,
    ),
    Case(
        "azar",
        "Ningún efecto",
        "clientes_azar.csv",
        "Todo independiente del abandono",
        build_noise,
        check_noise,
    ),
    Case(
        "pequenos",
        "Grupos pequeños",
        "oficinas.csv",
        "80 oficinas de 6 ventas, sin efecto",
        build_small_groups,
        check_small_groups,
    ),
    Case(
        "confusion",
        "Confusión",
        "devoluciones.csv",
        "La región sólo refleja el producto",
        build_confounding,
        check_confounding,
    ),
    Case(
        "cambio",
        "Serie con un cambio brusco",
        "ventas_diarias.csv",
        "+50 % en el último trimestre",
        build_shift,
        check_shift,
    ),
    Case(
        "atipicos",
        "Atípicos sembrados",
        "compras.csv",
        "5 importes de 5000 en filas conocidas",
        build_outliers,
        check_outliers,
    ),
    Case(
        "fechas",
        "Dos fechas",
        "pedidos.csv",
        "Pedido 2025, alta del cliente 2020–2024",
        build_two_dates,
        check_two_dates,
    ),
    Case(
        "claves",
        "Clave y referencia",
        "lineas_pedido.csv",
        "Clave con 3 repetidos; referencias",
        build_keys,
        check_keys,
    ),
    Case(
        "formula",
        "Columna calculada",
        "ventas_total.csv",
        "total = cantidad × precio",
        build_formula,
        check_formula,
    ),
    Case(
        "personales",
        "Datos personales y «sin dato»",
        "clientes.csv",
        "Nombre, correo, teléfono; 10 % «sin dato»",
        build_personal,
        check_personal,
    ),
]


@dataclass(frozen=True)
class Score:
    effects: int
    found: int
    absences: int
    false_alarms: int

    @property
    def recall(self) -> float:
        return self.found / self.effects if self.effects else 1.0


def score(results: dict[str, list[Check]]) -> Score:
    checks = [c for found in results.values() for c in found]
    effects = [c for c in checks if c.kind == "efecto"]
    absences = [c for c in checks if c.kind == "ausencia"]
    return Score(
        effects=len(effects),
        found=sum(c.passed for c in effects),
        absences=len(absences),
        false_alarms=sum(not c.passed for c in absences),
    )
