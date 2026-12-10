"""Reglas puras de la investigación (`investigation-v2`, Fase 25, ADR-043): plan, árbol y
evaluación de cada resultado.

Sin Polars, SQL ni IA. El plan sale de la comprensión (medidas, dimensiones agrupables, periodo y
relaciones confirmadas); cada investigación nombra su pregunta, motivo, hipótesis, columnas,
método, resultado esperado, prioridad y dependencias. La clasificación (`relevance-v1`) usa sólo
las cifras del motor: magnitud del efecto, calidad (registros considerados), consistencia
(tamaño) y evidencia (método). La IA no clasifica: su juicio sólo puede rebajar un resultado.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from dataflow.modules.comprehension.contracts import Comprehension
from dataflow.modules.exploration.contracts import (
    Classification,
    Criterion,
    ExploreProposal,
    ExploreQuery,
    ExploreResult,
    InvestigationNode,
    RawQuery,
)
from dataflow.modules.exploration.domain import Catalog, clean_reason, rule_queries
from dataflow.modules.exploration.statistics import ALPHA, benjamini_hochberg, p_text

# Fase 29 (`relevance-v3`): además de la magnitud, un factor sólo es un hallazgo si la diferencia
# entre sus grupos es estadísticamente significativa tras corregir por comparaciones múltiples.
RELEVANCE = "relevance-v3"
# Fase 37 (`investigation-v5`): 10 factores (antes 6). Las escalas de valoración y las medidas con
# pocos valores también son factores, y los cuartiles ya no se limitan a las dos primeras medidas.
MAX_FACTORS = 10  # factores del objetivo en el plan
MAX_CONTROLS = 2  # comprobaciones de cada factor interesante
MIN_ROWS = 30  # por debajo, un resultado no es consistente
# Fase 28 (`relevance-v2`): en una estimación (promedio, mediana o tasa), un grupo o un mes con
# menos registros se muestra, pero no cuenta para clasificar: con 1 o 2 registros por grupo se
# comparan casos sueltos, no grupos. Una suma o un conteo es un total exacto y cuenta siempre.
MIN_GROUP_ROWS = 10


def minimum_for(query: ExploreQuery) -> int:
    estimate = query.kind in {"rate", "factor", "stratified"} or query.aggregation in {
        "mean",
        "median",
    }
    return MIN_GROUP_ROWS if estimate else 0


MIN_COVERAGE = Decimal("0.5")  # por debajo, la calidad de los datos rebaja el resultado
ORDER: list[Classification] = ["relevant", "secondary", "descriptive"]
CLASSES: dict[Classification, str] = {
    "relevant": "Hallazgo relevante",
    "secondary": "Hallazgo secundario",
    "descriptive": "Resultado descriptivo",
    "inconclusive": "Resultado no concluyente",
    "discarded": "Hipótesis descartada",
}
METHODS = {
    "aggregate": "Agregación por grupos",
    "crosstab": "Tabla cruzada",
    "ratio": "Cociente de sumas",
    "top": "Ranking de grupos",
    "correlation_by_group": "Correlación de Spearman por grupo",
    "evolution": "Serie temporal mensual",
    "period_change": "Comparación de periodos",
    "outliers": "Valores atípicos (regla de Tukey)",
    "rate": "Proporción de una categoría",
    "cohort": "Registros por año",
    "factor": "El objetivo por grupo, con intervalo y prueba estadística",
    "stratified": "Comprobación con una variable de control (estandarización indirecta)",
}
AGGREGATION_WORDS = {"sum": "suma", "mean": "promedio", "median": "mediana", "count": "conteo"}


@dataclass(frozen=True)
class Draft:
    """Una investigación propuesta (por reglas o por la IA), todavía sin validar."""

    raw: RawQuery
    origin: str
    question: str
    motive: str
    hypothesis: str
    expected: str
    priority: int = 2
    depends_on: list[int] = field(default_factory=list)  # posiciones en la lista del plan


def number(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        found = Decimal(value)
    except InvalidOperation:
        return None
    return found if found.is_finite() else None


def es(value: Decimal | int | str) -> str:
    """Fase 39: una cifra de los textos con coma decimal, como el resto de la interfaz (los
    cálculos no cambian)."""
    return str(value).replace(".", ",")


def percent(value: Decimal) -> str:
    return es(format((value * 100).quantize(Decimal("0.1")), "f"))


MEASURE_PHRASES = {"sum": "la suma de", "mean": "el promedio de", "median": "la mediana de"}


def measure_words(measure: str | None, aggregation: str | None) -> str:
    """«la suma de importe», «el promedio de importe» o «los registros»."""
    if not measure or aggregation == "count":
        return "los registros"
    return f"{MEASURE_PHRASES.get(aggregation or 'sum', 'la suma de')} {measure}"


def relabel(item: InvestigationNode, classification: Classification) -> dict[str, object]:
    """Fase 39: la clase nueva de una investigación ya decidida y su decisión con la misma
    etiqueta (antes podía decir «Hallazgo secundario» con la decisión «Hallazgo relevante: …»)."""
    update: dict[str, object] = {"classification": classification}
    old = CLASSES.get(item.classification) if item.classification else None
    if old and item.decision_reason and item.decision_reason.startswith(old):
        update["decision_reason"] = CLASSES[classification] + item.decision_reason[len(old) :]
    return update


def method_name(query: ExploreQuery) -> str:
    base = METHODS[query.kind]
    if query.aggregation and query.kind not in {"crosstab", "factor", "stratified"}:
        return f"{base} ({AGGREGATION_WORDS[query.aggregation]})"
    return base


def query_columns(query: ExploreQuery | RawQuery) -> list[str]:
    names = [*query.dimensions, query.measure, query.measure_b, query.filter_column, query.target]
    return list(dict.fromkeys(n for n in names if n))


def primary_measure(comprehension: Comprehension, catalog: Catalog) -> str | None:
    """La medida principal: aditiva y monetaria si la hay, si no aditiva, si no la primera."""
    info = {m.column: m for m in comprehension.measures}
    ranked = sorted(
        catalog.measures,
        key=lambda name: (
            name not in catalog.additive,
            not (info[name].monetary if name in info else False),
            info[name].derived if name in info else False,
        ),
    )
    return ranked[0] if ranked else None


def aggregation_for(measure: str, catalog: Catalog) -> str:
    return "sum" if measure in catalog.additive else "mean"


def dimensions_for(catalog: Catalog) -> list[str]:
    return [d for d in catalog.dimensions if d in catalog.groupable]


def rule_plan(comprehension: Comprehension, catalog: Catalog) -> list[Draft]:
    """El plan por reglas, en orden de prioridad. Sin periodo no hay investigaciones temporales;
    sin medidas, sólo repartos de registros."""
    drafts: list[Draft] = []
    measure = primary_measure(comprehension, catalog)
    dimensions = dimensions_for(catalog)
    aggregation = aggregation_for(measure, catalog) if measure else "count"
    what = f"{measure}" if measure else "los registros"
    if catalog.period is not None:
        columns = " y ".join(catalog.period[1])
        drafts.append(
            Draft(
                RawQuery(kind="evolution", measure=measure, aggregation=aggregation),
                "rule",
                f"¿Cómo evoluciona {what} mes a mes?",
                f"Hay un periodo ({columns}): conviene ver la tendencia antes que los repartos.",
                f"{what} cambia a lo largo del tiempo.",
                "Una serie mensual con su tendencia y sus picos.",
                1,
            )
        )
        if catalog.periods >= 6:
            drafts.append(
                Draft(
                    RawQuery(
                        kind="period_change", measure=measure, aggregation=aggregation, limit=3
                    ),
                    "rule",
                    f"¿Cambió {what} en los últimos tres meses frente a los tres anteriores?",
                    "Un cambio reciente es lo primero que conviene explicar.",
                    f"{what} de los últimos meses es distinto del de los anteriores.",
                    "Las dos ventanas comparadas, sus importes y la variación.",
                    2,
                    [0],
                )
            )
    # Fase 29: con objetivo, su valor y sus factores van justo después de la evolución (si hay
    # periodo, la tendencia se mira primero).
    drafts += target_drafts(catalog)
    for position, dimension in enumerate(dimensions[:2]):
        if measure:
            drafts.append(
                Draft(
                    RawQuery(
                        kind="top",
                        measure=measure,
                        dimensions=[dimension],
                        aggregation=aggregation,
                        limit=10,
                    ),
                    "rule",
                    f"¿Qué {dimension} concentra más {measure}?",
                    f"{dimension} es una dimensión agrupable y {measure} la medida principal.",
                    f"{measure} se concentra en pocos grupos de {dimension}.",
                    f"Un ranking de {dimension} por {measure} con el peso de cada grupo.",
                    1 if position == 0 else 2,
                )
            )
        else:
            drafts.append(
                Draft(
                    RawQuery(kind="aggregate", dimensions=[dimension], aggregation="count"),
                    "rule",
                    f"¿Cómo se reparten los registros por {dimension}?",
                    "No hay medidas numéricas: se describe el reparto de los registros.",
                    f"Los registros no se reparten por igual entre los grupos de {dimension}.",
                    f"El número de registros de cada {dimension}.",
                    2,
                )
            )
    for raw, motive in rule_queries(comprehension, catalog):
        names = query_columns(raw)
        drafts.append(
            Draft(
                raw,
                "rule",
                f"¿Cómo se relacionan {' y '.join(names)}?",
                motive,
                "La relación confirmada por los datos se aprecia al agrupar.",
                "Las cifras de cada grupo para comparar la relación.",
                2,
            )
        )
    # Fase 28 (`explore-v3`): la tasa de cada columna de dos valores (bajas, aprobados…), en
    # total y por la primera dimensión agrupable, y los registros por año de una fecha que
    # describe al registro.
    for target in catalog.dichotomous[:2]:
        drafts.append(
            Draft(
                RawQuery(kind="rate", target=target),
                "rule",
                f"¿Qué proporción de registros tiene cada valor de {target}?",
                f"{target} tiene dos valores: su proporción es un indicador en sí mismo.",
                f"Uno de los dos valores de {target} es minoritario.",
                f"El porcentaje de la categoría menos frecuente de {target}.",
                1,
            )
        )
        others = [d for d in dimensions if d != target]
        # Fase 29: con objetivo, su tasa por grupo la dan los factores (con su prueba).
        if others and not (catalog.target and catalog.target.column == target):
            drafts.append(
                Draft(
                    RawQuery(kind="rate", target=target, dimensions=[others[0]]),
                    "rule",
                    f"¿La proporción de {target} cambia según {others[0]}?",
                    f"Ver si la tasa de {target} se concentra en algunos grupos de {others[0]}.",
                    f"La tasa de {target} no es la misma en todos los grupos de {others[0]}.",
                    f"La tasa de cada {others[0]} con sus casos.",
                    1,
                )
            )
    for column in catalog.dated[:1]:
        drafts.append(
            Draft(
                RawQuery(kind="cohort", target=column),
                "rule",
                f"¿Cuántos registros hay por año de {column}?",
                f"{column} describe a cada registro: se cuentan por año, no se sigue mes a mes.",
                f"El número de registros cambia de un año a otro de {column}.",
                "Los registros de cada año.",
                2,
            )
        )
    if measure:
        drafts.append(
            Draft(
                RawQuery(kind="outliers", measure=measure),
                "rule",
                f"¿Hay valores inusuales de {measure}?",
                "Los valores extremos pueden distorsionar sumas y promedios.",
                f"Algunos registros de {measure} se apartan mucho del resto.",
                "Cuántos valores quedan fuera de la regla de Tukey.",
                3,
            )
        )
    return unique_drafts(drafts)


def target_words(catalog: Catalog) -> str:
    target = catalog.target
    assert target
    if target.kind == "rate":
        category = f"«{target.value}»" if target.value else "la categoría menos frecuente"
        return f"la tasa de {category} en {target.column}"
    return f"el promedio de {target.column}"


def target_drafts(catalog: Catalog) -> list[Draft]:
    """Fase 29 (`explore-v4`): con un objetivo, lo primero es su valor y los factores que lo
    explican (uno por dimensión o variable derivada, con su prueba estadística)."""
    target = catalog.target
    if target is None:
        return []
    what = target_words(catalog)
    drafts: list[Draft] = []
    if target.kind == "rate":
        drafts.append(
            Draft(
                RawQuery(kind="rate", target=target.column, target_value=target.value),
                "rule",
                f"¿Cuál es {what}?",
                f"{target.column} es el objetivo del análisis: primero, su valor total.",
                f"Uno de los dos valores de {target.column} es minoritario.",
                f"El porcentaje de {what.removeprefix('la tasa de ')}.",
                1,
            )
        )
    for position, dimension in enumerate(catalog.factors()[:MAX_FACTORS]):
        drafts.append(
            Draft(
                RawQuery(kind="factor", dimensions=[dimension]),
                "rule",
                f"¿{what[0].upper() + what[1:]} cambia según {dimension}?",
                f"{dimension} puede ayudar a explicar {what}.",
                f"{what[0].upper() + what[1:]} no es igual en todos los grupos de {dimension}.",
                f"{what[0].upper() + what[1:]} de cada {dimension}, con su intervalo de "
                "confianza y una prueba de si los grupos difieren.",
                1 if position < 3 else 2,
            )
        )
    return drafts


def signature(raw: RawQuery) -> tuple[object, ...]:
    """Lo que calcula una consulta: un ranking y una agregación por la misma dimensión, medida y
    agregación dan las mismas cifras (Fase 28: no se repiten como dos hallazgos)."""
    kind = "aggregate" if raw.kind in {"aggregate", "top"} else raw.kind
    aggregation = raw.aggregation or ("count" if raw.measure is None else "sum")
    return (
        kind,
        raw.measure,
        raw.measure_b,
        aggregation if kind != "outliers" else None,
        tuple(raw.dimensions),
        raw.filter_column,
        raw.filter_value,
        raw.target,
        raw.target_value,
    )


def unique_drafts(drafts: Sequence[Draft]) -> list[Draft]:
    """El plan sin consultas equivalentes (se conserva la primera, la de más prioridad)."""
    seen: set[tuple[object, ...]] = set()
    kept: list[Draft] = []
    for draft in drafts:
        key = signature(draft.raw)
        if key in seen:
            continue
        seen.add(key)
        kept.append(draft)
    return kept


def ai_draft(raw: RawQuery, columns: Sequence[str]) -> Draft:
    """Una propuesta de la IA como investigación. Los textos con cifras propias se retiran."""
    allowed = [*columns, *query_columns(raw)]

    def clean(text: str, fallback: str) -> str:
        return clean_reason(text, allowed) or fallback

    motive = clean(raw.motive, "Propuesta de la IA.")
    return Draft(
        raw,
        "ai",
        clean(raw.question, motive),
        motive,
        clean(raw.hypothesis, "Sin hipótesis declarada."),
        clean(raw.expected, "Sin resultado esperado declarado."),
        raw.priority if raw.priority in {1, 2, 3} else 2,
        list(raw.depends_on),
    )


def node(
    identifier: str,
    draft: Draft,
    query: ExploreQuery | None,
    reason: str | None,
    parent: str | None = None,
    depends_on: list[str] | None = None,
) -> InvestigationNode:
    used = query or draft.raw
    return InvestigationNode(
        id=identifier,
        parent=parent,
        depth=identifier.count("."),
        origin="ai" if draft.origin == "ai" else "rule",
        question=draft.question,
        motive=draft.motive,
        hypothesis=draft.hypothesis,
        expected=draft.expected,
        columns=query_columns(used),
        method=method_name(query) if query else METHODS.get(draft.raw.kind, draft.raw.kind),
        priority=draft.priority if draft.priority in {1, 2, 3} else 2,
        depends_on=depends_on or [],
        query=(query.model_dump(mode="json", exclude_none=True) if query else None)
        or draft.raw.model_dump(
            mode="json",
            exclude_none=True,
            include={
                "kind",
                "measure",
                "measure_b",
                "dimensions",
                "aggregation",
                "filter_column",
                "filter_value",
                "limit",
                "target",
                "target_value",
            },
        ),
        key=query.key if query else None,
        status="pending" if query else "rejected",
        reason=reason,
        filters=[f"{used.filter_column} = {used.filter_value}"] if used.filter_column else [],
        classification="discarded" if query is None else None,
        decision="finish" if query is None else None,
        decision_reason="Hipótesis descartada antes de calcular: " + (reason or "no es válida.")
        if query is None
        else None,
    )


# --- Evaluación (`relevance-v1`) -----------------------------------------------------------------


def main_values(
    result: ExploreResult, index: int = -1, minimum: int = 0
) -> list[tuple[str, Decimal]]:
    """Cifra principal de cada fila; con `minimum`, sólo las filas (grupos o meses) con al menos
    ese número de registros (Fase 28, `relevance-v2`)."""
    found = []
    for row in result.rows:
        if not row.figures or row.rows < minimum:
            continue
        value = number(row.figures[index].value)
        if value is not None:
            found.append((" · ".join(row.groups) or "Total", value))
    return found


def spread(values: list[tuple[str, Decimal]]) -> tuple[Decimal, str, str] | None:
    """Diferencia entre el grupo más alto y el más bajo respecto al promedio de los grupos."""
    if len(values) < 2:
        return None
    high = max(values, key=lambda item: item[1])
    low = min(values, key=lambda item: item[1])
    mean = sum((v for _, v in values), Decimal(0)) / len(values)
    if mean == 0:
        return None
    return (high[1] - low[1]) / abs(mean), high[0], low[0]


def few(result: ExploreResult) -> str:
    if not minimum_for(result.query):
        return ""
    small = sum(1 for row in result.rows if row.rows < MIN_GROUP_ROWS)
    return (
        f" {small} de {len(result.rows)} grupos o meses tienen menos de {MIN_GROUP_ROWS} registros "
        "y no cuentan para la clasificación."
        if small
        else ""
    )


def significance(result: ExploreResult) -> str | None:
    """La prueba de un factor en palabras (Fase 29)."""
    test = result.test
    if test is None:
        return None
    name = "chi-cuadrado" if test.name == "chi_square" else "de Kruskal-Wallis"
    effect = "V de Cramér" if test.effect_name == "cramers_v" else "épsilon cuadrado"
    p = float(test.p_value)
    said = (
        "la diferencia entre los grupos es estadísticamente significativa"
        if p < ALPHA
        else "la diferencia entre los grupos no es estadísticamente significativa: podría "
        "deberse al azar"
    )
    text = (
        f"Prueba {name} con {test.groups} grupos: {said} ({p_text(p)}; "
        f"{effect} {test.effect.replace('.', ',')})."
    )
    if test.q_value is not None:
        q = float(test.q_value)
        text += f" Tras corregir por las demás pruebas de la investigación, q = {q:.3f}".replace(
            ".", ","
        ) + (" (sigue siendo significativa)." if q < ALPHA else " (ya no es significativa).")
    return text


def factor_magnitude(query: ExploreQuery, result: ExploreResult) -> tuple[Classification, str]:
    """Fase 29 (`relevance-v3`): la magnitud entre los grupos con al menos `MIN_GROUP_ROWS`
    registros (puntos de diferencia en una tasa; diferencia relativa en un promedio) y, encima,
    la significancia: sin prueba o con p ≥ 0,05 no es un hallazgo."""
    values = main_values(result, 0, minimum=MIN_GROUP_ROWS)
    if len(values) < 2:
        return (
            "inconclusive",
            f"Menos de dos grupos tienen al menos {MIN_GROUP_ROWS} registros: no se puede "
            "comparar." + few(result),
        )
    high = max(values, key=lambda item: item[1])
    low = min(values, key=lambda item: item[1])
    classification: Classification
    if query.target:
        points = high[1] - low[1]
        text = (
            f"Va del {es(low[1])} % ({low[0]}) al {es(high[1])} % ({high[0]}): "
            f"{es(points)} puntos de diferencia." + few(result)
        )
        classification = "relevant" if points >= 10 else "secondary" if points >= 5 else "discarded"
    else:
        found = spread(values)
        if found is None:
            return "inconclusive", "Los grupos no tienen un promedio comparable." + few(result)
        gap, top, bottom = found
        text = (
            f"Entre el grupo más alto ({top}) y el más bajo ({bottom}) hay una diferencia del "
            f"{percent(gap)} % respecto al promedio de los grupos." + few(result)
        )
        classification = (
            "relevant"
            if gap >= Decimal("0.3")
            else "secondary"
            if gap >= Decimal("0.1")
            else "discarded"
        )
    test = result.test
    if classification in {"relevant", "secondary"}:
        if test is None:
            return "inconclusive", text + " No se pudo hacer la prueba estadística."
        if float(test.p_value) >= ALPHA:
            return (
                "inconclusive",
                text + f" La diferencia podría deberse al azar ({p_text(float(test.p_value))}).",
            )
    elif classification == "discarded":
        text += " Los grupos tienen valores parecidos."
    return classification, text


def magnitude(query: ExploreQuery, result: ExploreResult) -> tuple[Classification, str]:
    """Clase por la magnitud del efecto y el texto que la justifica (cifras del motor). Desde la
    Fase 28 (`relevance-v2`) los grupos y meses con menos de `MIN_GROUP_ROWS` registros no
    cuentan: si no quedan suficientes, el resultado no es concluyente."""
    kind = query.kind
    if kind == "factor":
        return factor_magnitude(query, result)
    if kind == "stratified":
        check = result.control
        if check is None:
            return "inconclusive", "No se pudo comprobar con la variable de control."
        verdicts: dict[str, Classification] = {
            "holds": "relevant",
            "attenuated": "secondary",
            "explained": "secondary",
        }
        return verdicts[check.verdict], check.text
    if kind == "cohort":
        values = main_values(result)
        if not values:
            return "inconclusive", "No hay años con registros."
        year, count = max(values, key=lambda item: item[1])
        return (
            "descriptive",
            f"{len(values)} años, de {values[0][0]} a {values[-1][0]}; el que más registros "
            f"tiene es {year} ({count}).",
        )
    if kind == "rate":
        position = len(query.dimensions)
        label = result.columns[position] if len(result.columns) > position else "proporción"
        if not query.dimensions:
            values = main_values(result, 0)
            if not values:
                return "inconclusive", "No hay registros con valor."
            return (
                "descriptive",
                f"{label}: {es(values[0][1])} % de {result.covered_rows} registros.",
            )
        values = main_values(result, 0, minimum=MIN_GROUP_ROWS)
        if len(values) < 2:
            return (
                "inconclusive",
                f"Menos de dos grupos tienen al menos {MIN_GROUP_ROWS} registros: no se puede "
                "comparar la tasa." + few(result),
            )
        most = max(values, key=lambda item: item[1])
        least = min(values, key=lambda item: item[1])
        points = most[1] - least[1]
        text = (
            f"La {label.lower()} va del {es(least[1])} % ({least[0]}) al {es(most[1])} % "
            f"({most[0]}): {es(points)} puntos de diferencia." + few(result)
        )
        if points >= 10:
            return "relevant", text
        if points >= 5:
            return "secondary", text
        return "discarded", text + " Las tasas son parecidas."
    if kind in {"aggregate", "top"} and query.aggregation in {"sum", "count"}:
        values = [(g, v) for g, v in main_values(result) if v > 0]
        total = sum((v for _, v in values), Decimal(0))
        groups = len(values)
        if groups < 2 or total == 0:
            return "inconclusive", "Hay menos de dos grupos con valor: no se puede comparar."
        leader, top = values[0]
        share = top / total
        even = Decimal(1) / groups
        ratio = share / even
        scope = f"entre los {groups} primeros" if kind == "top" else f"entre {groups} grupos"
        text = (
            f"{leader} reúne el {percent(share)} % del total {scope}; con un reparto parejo "
            f"sería el {percent(even)} %."
        )
        if ratio >= 2 and query.aggregation == "sum":
            return "relevant", text
        if ratio >= Decimal("1.3"):
            return "secondary", text
        return "descriptive", text + " El reparto es bastante parejo."
    if kind in {"aggregate", "top", "ratio"}:
        if not query.dimensions:
            return "descriptive", "Una sola cifra para el total: describe, no compara."
        found = spread(main_values(result, minimum=minimum_for(query)))
        if found is None:
            return (
                "inconclusive",
                f"No hay al menos dos grupos con {MIN_GROUP_ROWS} registros o más y un valor "
                "comparable." + few(result),
            )
        gap, high, low = found
        text = (
            f"Entre el grupo más alto ({high}) y el más bajo ({low}) hay una diferencia del "
            f"{percent(gap)} % respecto al promedio de los grupos." + few(result)
        )
        if gap >= Decimal("0.5"):
            return "relevant", text
        if gap >= Decimal("0.15"):
            return "secondary", text
        return "discarded", text + " Los grupos tienen valores parecidos."
    if kind == "crosstab":
        return "descriptive", f"Tabla cruzada de {result.total_groups} combinaciones."
    if kind == "correlation_by_group":
        values = main_values(result)
        if not values:
            return "inconclusive", "Ningún grupo tiene filas suficientes para la correlación."
        group, rho = max(values, key=lambda item: abs(item[1]))
        text = f"La correlación más fuerte es la de {group} (Spearman {es(rho)})."
        if abs(rho) >= Decimal("0.5"):
            return "relevant", text
        if abs(rho) >= Decimal("0.3"):
            return "secondary", text
        return "discarded", text + " La asociación es débil en todos los grupos."
    if kind == "evolution":
        series = main_values(result, minimum=minimum_for(query))
        if len(series) < 3:
            return (
                "inconclusive",
                f"Hacen falta al menos tres meses con {MIN_GROUP_ROWS} registros o más para una "
                "tendencia." + few(result),
            )
        (first_month, first), (last_month, last) = series[0], series[-1]
        if first == 0:
            return "descriptive", f"La serie empieza en cero ({first_month})."
        change = (last - first) / abs(first)
        text = (
            f"De {first_month} a {last_month} la serie cambia un {percent(change)} % "
            f"({len(series)} meses)."
        )
        if abs(change) >= Decimal("0.2"):
            return "relevant", text
        if abs(change) >= Decimal("0.05"):
            return "secondary", text
        return "descriptive", text + " La serie es estable."
    if kind == "period_change":
        values = main_values(result, minimum=minimum_for(query))  # «Variación %»
        if not values:
            return "inconclusive", "No hay una variación comparable entre las dos ventanas."
        group, change = (
            values[0] if not query.dimensions else max(values, key=lambda item: abs(item[1]))
        )
        where = "" if not query.dimensions else f" (mayor en {group})"
        text = f"La variación entre las dos ventanas es del {es(change)} %{where}."
        if abs(change) >= 10:
            return "relevant", text
        if abs(change) >= 3:
            return "secondary", text
        return "discarded", text + " No hay un cambio apreciable."
    if kind == "outliers":
        counted = [
            (number(row.figures[4].value), row.rows)
            for row in result.rows
            if len(row.figures) >= 6 and row.figures[4].value is not None
        ]
        if not counted:
            return "inconclusive", "Ningún grupo tiene al menos cuatro valores."
        atypical = sum((c or Decimal(0) for c, _ in counted), Decimal(0))
        rows = sum(r for _, r in counted)
        share = atypical / rows if rows else Decimal(0)
        text = f"{es(atypical)} de {rows} valores ({percent(share)} %) quedan fuera de la regla."
        if share >= Decimal("0.05"):
            return "relevant", text
        if atypical > 0:
            return "secondary", text
        return "discarded", text + " No hay valores atípicos."
    return "descriptive", "Resultado descriptivo."


def lower(classification: Classification) -> Classification:
    if classification in ORDER and classification != "descriptive":
        return ORDER[ORDER.index(classification) + 1]
    return classification


def evaluate(
    query: ExploreQuery, result: ExploreResult, total_rows: int, windows: bool = False
) -> tuple[Classification, list[Criterion], list[str]]:
    """Clase, criterios y limitaciones de un resultado calculado.

    `windows` (Fase 38, `investigation-v6`): una comparación de periodos sólo usa por diseño los
    registros de sus dos ventanas; los demás no faltan y no rebajan la calidad (antes, con más de
    un año de datos, la comparación nunca podía quedar como relevante)."""
    classification, text = magnitude(query, result)
    criteria = [Criterion(name="magnitude", assessment=text)]
    limitations: list[str] = []
    considered = result.covered_rows
    if windows and query.kind == "period_change":
        quality = (
            f"Se consideraron los {considered} registros de las dos ventanas comparadas, de "
            f"{total_rows} en total: el resto queda fuera de las ventanas por diseño."
        )
    elif query.filter_column:
        quality = (
            f"Se consideraron {considered} registros con {query.filter_column} = "
            f"{query.filter_value} y valor en las columnas usadas."
        )
    else:
        quality = f"Se consideraron {considered} de {total_rows} registros."
        missing = total_rows - considered
        if missing > 0:
            limitations.append(
                f"Se excluyeron {missing} registros sin valor en las columnas usadas "
                "(o sin periodo reconocible)."
            )
            if total_rows and Decimal(considered) / total_rows < MIN_COVERAGE:
                classification = lower(classification)
                quality += " Menos de la mitad: la calidad de los datos rebaja el resultado."
    criteria.append(Criterion(name="quality", assessment=quality))
    if considered < MIN_ROWS and classification in {"relevant", "secondary"}:
        criteria.append(
            Criterion(
                name="consistency",
                assessment=f"Pocos registros ({considered}): el resultado puede no ser estable.",
            )
        )
        classification = lower(classification)
    else:
        criteria.append(
            Criterion(
                name="consistency",
                assessment=f"{result.total_groups} grupos o puntos con {considered} registros.",
            )
        )
    found = significance(result)
    if found:
        criteria.append(Criterion(name="significance", assessment=found))
    criteria.append(Criterion(name="evidence", assessment=result.method))
    if result.truncated:
        limitations.append(f"Se guardan {len(result.rows)} de {result.total_groups} grupos.")
    if query.kind in {
        "aggregate",
        "top",
        "ratio",
        "crosstab",
        "correlation_by_group",
        "factor",
        "stratified",
    }:
        limitations.append("Una diferencia entre grupos o una correlación no es una causa.")
    return classification, criteria, limitations


def unanswerable(reason: str) -> tuple[Classification, list[Criterion]]:
    return "inconclusive", [Criterion(name="evidence", assessment=reason)]


# --- Investigaciones secundarias (árbol) --------------------------------------------------------


def rule_children(
    item: InvestigationNode, query: ExploreQuery, result: ExploreResult, catalog: Catalog
) -> list[Draft]:
    """Preguntas secundarias de un resultado interesante, en orden de prioridad."""
    if not result.rows or not result.rows[0].groups:
        leader = None
    else:
        leader = result.rows[0].groups[0]
    dimensions = dimensions_for(catalog)
    drafts: list[Draft] = []
    measure, aggregation = query.measure, query.aggregation
    if query.kind == "factor" and catalog.target is not None:
        return control_drafts(query, catalog)
    if query.kind in {"aggregate", "top"} and len(query.dimensions) == 1 and leader:
        dimension = query.dimensions[0]
        if measure and aggregation in {"sum", "mean", "median"}:
            others = [
                m
                for m in catalog.measures
                if m != measure and (aggregation != "sum" or m in catalog.additive)
            ]
            if others:
                other = others[0]
                drafts.append(
                    Draft(
                        RawQuery(
                            kind="aggregate",
                            measure=other,
                            dimensions=[dimension],
                            aggregation=aggregation_for(other, catalog),
                        ),
                        "rule",
                        f"¿{leader} también destaca en {other}?",
                        f"{leader} lidera en {measure}: ver si es por volumen o por valor.",
                        f"El grupo con más {measure} también lidera en {other}.",
                        f"{other} de cada {dimension}.",
                        2,
                    )
                )
        if catalog.period is not None:
            drafts.append(
                Draft(
                    RawQuery(
                        kind="evolution",
                        measure=measure,
                        aggregation=aggregation or "count",
                        filter_column=dimension,
                        filter_value=leader,
                    ),
                    "rule",
                    f"¿Cómo evolucionó {measure or 'el número de registros'} en {leader}?",
                    f"{leader} es el grupo principal de {dimension}.",
                    f"El peso de {leader} cambia con el tiempo.",
                    f"La serie mensual de {leader}.",
                    2,
                )
            )
        for other in dimensions:
            if other in {dimension, query.filter_column}:
                continue
            drafts.append(
                Draft(
                    RawQuery(
                        kind="aggregate",
                        measure=measure,
                        dimensions=[other],
                        aggregation=aggregation or "count",
                        filter_column=dimension,
                        filter_value=leader,
                    ),
                    "rule",
                    f"¿Cómo se reparte {measure or 'el número de registros'} de {leader} "
                    f"según {other}?",
                    f"Ver si la concentración en {leader} afecta a todas las {other}.",
                    f"Dentro de {leader}, {other} no se reparte por igual.",
                    f"{measure or 'Registros'} de {leader} por {other}.",
                    3,
                )
            )
            break
    elif query.kind == "evolution" and not query.dimensions:
        for dimension in dimensions:
            if dimension == query.filter_column or catalog.periods < 6:
                continue
            drafts.append(
                Draft(
                    RawQuery(
                        kind="period_change",
                        measure=measure,
                        dimensions=[dimension],
                        aggregation=aggregation,
                        filter_column=query.filter_column,
                        filter_value=query.filter_value,
                        limit=3,
                    ),
                    "rule",
                    f"¿Qué {dimension} explica el cambio reciente de "
                    f"{measure_words(measure, aggregation)}?",
                    "La serie cambia: ver qué grupos lo explican.",
                    f"El cambio se concentra en algunos grupos de {dimension}.",
                    f"La variación de cada {dimension} entre las dos ventanas.",
                    2,
                )
            )
            break
    elif query.kind == "period_change":
        if not query.dimensions:
            for dimension in dimensions:
                if dimension == query.filter_column:
                    continue
                drafts.append(
                    Draft(
                        RawQuery(
                            kind="period_change",
                            measure=measure,
                            dimensions=[dimension],
                            aggregation=aggregation,
                            limit=query.limit,
                        ),
                        "rule",
                        f"¿El cambio afecta a todos los grupos de {dimension}?",
                        "Hay un cambio entre las dos ventanas.",
                        f"El cambio se concentra en algunos grupos de {dimension}.",
                        f"La variación de cada {dimension}.",
                        2,
                    )
                )
                break
        elif leader:
            drafts.append(
                Draft(
                    RawQuery(
                        kind="evolution",
                        measure=measure,
                        aggregation=aggregation,
                        filter_column=query.dimensions[0],
                        filter_value=leader,
                    ),
                    "rule",
                    f"¿En qué meses se concentra el cambio de {leader}?",
                    f"{leader} es el grupo con mayor variación.",
                    "El cambio se concentra en determinados meses.",
                    f"La serie mensual de {leader}.",
                    2,
                )
            )
    elif query.kind == "outliers" and not query.dimensions and measure:
        for dimension in dimensions:
            drafts.append(
                Draft(
                    RawQuery(kind="outliers", measure=measure, dimensions=[dimension]),
                    "rule",
                    f"¿Se concentran los valores atípicos de {measure} en algún {dimension}?",
                    "Hay valores atípicos: ver dónde aparecen.",
                    f"Los valores atípicos se concentran en algunos grupos de {dimension}.",
                    f"Los valores atípicos de cada {dimension}.",
                    3,
                )
            )
            break
    return drafts


def control_drafts(query: ExploreQuery, catalog: Catalog) -> list[Draft]:
    """Fase 29: un factor interesante se comprueba con otras variables (primero las derivadas,
    como la antigüedad, que suelen confundir; después las demás dimensiones)."""
    factor = query.dimensions[0]
    what = target_words(catalog)
    candidates = [d for d in catalog.factors() if d != factor]
    candidates.sort(key=lambda d: (d not in catalog.derived, catalog.factors().index(d)))
    return [
        Draft(
            RawQuery(kind="stratified", dimensions=[factor, control]),
            "rule",
            f"¿La diferencia de {what} entre los grupos de {factor} se mantiene al tener en "
            f"cuenta {control}?",
            f"Los grupos de {factor} pueden diferir en {control}, y eso explicaría parte de la "
            "diferencia (variable de confusión).",
            f"La diferencia entre los grupos de {factor} se mantiene al tener en cuenta {control}.",
            f"Para cada {factor}, lo observado frente a lo esperado sólo por su composición en "
            f"{control}.",
            2,
        )
        for control in candidates[:MAX_CONTROLS]
    ]


def adjust(
    nodes: Sequence[InvestigationNode], results: dict[str, ExploreResult]
) -> list[InvestigationNode]:
    """Fase 29 (`relevance-v3`): corrige los valores p de todas las pruebas de la investigación
    (Benjamini-Hochberg) y rebaja a «no concluyente» lo que deja de ser significativo. Escribe el
    valor q en cada resultado. Se puede repetir (al reanudar) sin duplicar textos."""
    tested = [
        n
        for n in nodes
        if n.status == "computed" and n.key in results and results[n.key].test is not None
    ]
    if not tested:
        return list(nodes)
    values = []
    for item in tested:
        test = results[item.key or ""].test
        assert test is not None
        values.append(float(test.p_value))
    qs = benjamini_hochberg(values)
    updated = {n.id: n for n in nodes}
    for item, q in zip(tested, qs, strict=True):
        result = results[item.key or ""]
        assert result.test is not None
        result = result.model_copy(
            update={"test": result.test.model_copy(update={"q_value": format(q, ".6f")})}
        )
        results[item.key or ""] = result
        criteria = [c for c in item.criteria if c.name != "significance"]
        found = significance(result)
        if found:
            criteria.append(Criterion(name="significance", assessment=found))
        update: dict[str, object] = {"criteria": criteria}
        if q >= ALPHA and item.classification in {"relevant", "secondary"}:
            update |= relabel(item, "inconclusive")
        updated[item.id] = item.model_copy(update=update)
    # Una comprobación sólo cuenta como hallazgo mientras su factor lo sea.
    for item in list(updated.values()):
        parent = updated.get(item.parent or "")
        if (
            item.query.get("kind") == "stratified"
            and parent is not None
            and parent.classification not in {"relevant", "secondary"}
            and item.classification in {"relevant", "secondary"}
        ):
            updated[item.id] = item.model_copy(
                update={
                    "classification": "descriptive",
                    "decision_reason": "Comprobación de un factor que no resultó significativo: "
                    "se muestra como descripción.",
                }
            )
    return [updated[n.id] for n in nodes]


def proposals(nodes: Sequence[InvestigationNode]) -> list[ExploreProposal]:
    """Las investigaciones como propuestas de `explore-v1` (lo que leen el dashboard y el
    informe)."""
    return [
        ExploreProposal(
            origin=item.origin,
            query=dict(item.query),
            motive=item.question,
            status="rejected" if item.status == "rejected" else "accepted",
            reason=item.reason if item.status == "rejected" else None,
            key=item.key if item.status != "rejected" else None,
        )
        for item in nodes
    ]


def projected(item: InvestigationNode, result: ExploreResult) -> ExploreResult:
    """El resultado con su relevancia para el dashboard y el informe: relevantes y secundarios
    se muestran; descriptivos sin juicio; no concluyentes y descartados, no."""
    classification = item.classification
    relevant = (
        True
        if classification in {"relevant", "secondary"}
        else None
        if classification == "descriptive"
        else False
    )
    reason = item.interpretation or (item.criteria[0].assessment if item.criteria else None)
    label = CLASSES[classification] if classification else None
    return result.model_copy(
        update={
            "relevant": relevant,
            "judged_by": "ai" if item.interpretation else "rules",
            "reason": f"{label}. {reason}" if label and reason else reason,
        }
    )
