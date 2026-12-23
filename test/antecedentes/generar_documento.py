"""Genera el documento «Antecedentes y comparación con el estado del arte» (Word).

Las cifras propias se leen de los JSON de resultados; las ajenas, de las fuentes citadas.
Requiere python-docx y matplotlib, en un entorno aparte del de la aplicación.
"""

from __future__ import annotations

import json
import math
import re
import tempfile
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

AQUI = Path(__file__).resolve().parent
RES = AQUI / "resultados"
EVAL = AQUI.parent / "evaluacion" / "resultados"
DESTINO = AQUI / "Antecedentes y comparación con el estado del arte - DataFlow AI.docx"
AZUL, GRIS = "1F3A5F", "E8EDF3"


def leer(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


REL = {
    b: leer(RES / f"relaciones_{b}.json")
    for b in ("tpch", "tpcds", "northwind", "chinook")
}
CAL = leer(RES / "calculo.json")
C1 = leer(EVAL / "expC1_roles.json")
D = leer(EVAL / "expD_analisis.json")
DET = leer(AQUI.parent / "determinismo" / "evidencias" / "resumen.json")


def es(x: float | None, n: int = 2) -> str:
    return "—" if x is None else f"{x:.{n}f}".replace(".", ",")


def wilson(k: int, n: int) -> tuple[float, float]:
    z, p = 1.959964, k / n
    c, m = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / (1 + z * z / n)), min(1.0, (c + m) / (1 + z * z / n))


pruebas = [p | {"cond": c["condicion"]} for c in D["corridas"] for p in c["pruebas"]]
SIG = [p for p in pruebas if p["significativa"]]
VERD = [p for p in SIG if p["plantado"]]
FALSOS = [p for p in SIG if not p["plantado"]]
MOSTRADOS = [p for p in SIG if p["clase"] != "discarded"]
IC = wilson(len(FALSOS), len(SIG))
NULAS = [c for c in D["corridas"] if c["condicion"] == "nula"]
NULAS_MAL = sum(any(p["significativa"] for p in c["pruebas"]) for c in NULAS)
SIN_CORR = sum(p["plantado"] and p["clase"] == "discarded" for p in SIG)

doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Cm(21), Cm(29.7)
s.left_margin = s.right_margin = Cm(2.3)
s.top_margin = s.bottom_margin = Cm(2.3)
base = doc.styles["Normal"]
base.font.name, base.font.size = "Arial", Pt(10.5)
base.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
base.paragraph_format.space_after = Pt(7)
base.paragraph_format.line_spacing = 1.12
for i, t in ((1, 15), (2, 12.5), (3, 11)):
    h = doc.styles[f"Heading {i}"]
    h.font.name, h.font.size, h.font.bold = "Arial", Pt(t), True
    h.font.color.rgb = RGBColor.from_string(AZUL)
    h.element.rPr.rFonts.set(qn("w:asciiTheme"), "Arial")
    for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        h.element.rPr.rFonts.attrib.pop(qn(f"w:{a}"), None)
    h.paragraph_format.space_before, h.paragraph_format.space_after = (
        Pt(15 if i == 1 else 11),
        Pt(5),
    )
    h.paragraph_format.keep_with_next = True


def trozos(p: Any, texto: str, tam: float | None = None) -> None:
    for t in re.split(r"(\*\*.+?\*\*|(?<!\w)_[^_]+?_(?!\w))", texto):
        if not t:
            continue
        neg, cur = (
            t.startswith("**"),
            t.startswith("_") and t.endswith("_") and len(t) > 2,
        )
        r = p.add_run(t[2:-2] if neg else t[1:-1] if cur else t)
        r.bold, r.italic = neg or None, cur or None
        if tam:
            r.font.size = Pt(tam)


def P(texto: str, estilo: str | None = None) -> None:
    trozos(doc.add_paragraph(style=estilo), texto)


def V(*items: str) -> None:
    for i in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        trozos(p, i)


def H(texto: str, n: int = 1) -> None:
    doc.add_heading(texto, n)


def pinta(celda: Any, color: str) -> None:
    e = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", color)):
        e.set(qn(f"w:{k}"), v)
    celda._tc.get_or_add_tcPr().append(e)


cuenta = {"Tabla": 0, "Figura": 0}


def leyenda(tipo: str, texto: str, sigue: bool) -> None:
    cuenta[tipo] += 1
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(6), Pt(3)
    p.paragraph_format.keep_with_next = sigue
    trozos(p, f"**{tipo} {cuenta[tipo]}.** {texto}", 9.5)


def T(
    titulo: str,
    cab: list[str],
    filas: list[list[str]],
    anchos: list[float],
    nota: str = "",
    propia: tuple[int, ...] = (),
) -> None:
    leyenda("Tabla", titulo, True)
    t = doc.add_table(rows=1, cols=len(cab))
    t.style, t.alignment, t.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
    for n, fila in enumerate([cab, *filas]):
        celdas = t.rows[0].cells if n == 0 else t.add_row().cells
        no = OxmlElement("w:cantSplit")
        t.rows[n]._tr.get_or_add_trPr().append(no)
        for c, (celda, texto) in enumerate(zip(celdas, fila, strict=True)):
            celda.width = Cm(anchos[c])
            p = celda.paragraphs[0]
            p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(1), 1.0
            if len(filas) < 13 and n < len(filas):
                p.paragraph_format.keep_with_next = True
            trozos(
                p,
                f"**{texto}**"
                if n == 0 or (n - 1 in propia and "**" not in texto)
                else texto,
                8.5,
            )
            if c and len(texto) < 16:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if n == 0:
                pinta(celda, AZUL)
                for r in p.runs:
                    r.font.color.rgb = RGBColor(255, 255, 255)
            elif n - 1 in propia:
                pinta(celda, GRIS)
    rep = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(rep)
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(3), Pt(10)
    trozos(p, nota, 8.5)


# ---------------------------------------------------------------- referencias
REF: dict[str, str] = {
    "autobi": "Y. Lin, Y. He, and S. Chaudhuri, “Auto-BI: Automatically build BI-models leveraging local join prediction and global schema graph,” _Proc. VLDB Endow._, vol. 16, no. 10, pp. 2578–2590, 2023, doi: 10.14778/3603581.3603596.",
    "hopf": "L. Jiang and F. Naumann, “Holistic primary key and foreign key detection,” _J. Intell. Inf. Syst._, vol. 54, no. 3, pp. 439–461, 2020, doi: 10.1007/s10844-019-00562-z.",
    "pbi": "Microsoft, “Create and manage relationships in Power BI Desktop,” Microsoft Learn. [En línea]. Disponible: https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-create-and-manage-relationships. Consulta: 22 dic. 2026.",
    "quick": "R. Ding, S. Han, Y. Xu, H. Zhang, and D. Zhang, “QuickInsights: Quick and automatic discovery of insights from multi-dimensional data,” in _Proc. ACM SIGMOD Int. Conf. Manage. Data_, 2019, pp. 317–332, doi: 10.1145/3299869.3314037.",
    "meta": "P. Ma, R. Ding, S. Han, and D. Zhang, “MetaInsight: Automatic discovery of structured knowledge for exploratory data analysis,” in _Proc. Int. Conf. Manage. Data (SIGMOD)_, 2021, pp. 1262–1274, doi: 10.1145/3448016.3457267.",
    "pilot": "P. Ma, R. Ding, S. Wang, S. Han, and D. Zhang, “InsightPilot: An LLM-empowered automated data exploration system,” in _Proc. EMNLP: System Demonstrations_, 2023, pp. 346–352, doi: 10.18653/v1/2023.emnlp-demo.31.",
    "pulse": "Tableau, “The Insights Platform and insight types in Tableau Pulse,” Tableau Help. [En línea]. Disponible: https://help.tableau.com/current/online/en-us/pulse_insights_platform_insight_types.htm. Consulta: 22 dic. 2026.",
    "pulse2": "Tableau, “Set up your site for Tableau Pulse,” Tableau Help. [En línea]. Disponible: https://help.tableau.com/current/online/en-us/pulse_set_up.htm. Consulta: 22 dic. 2026.",
    "cude": "Z. Zhao, L. De Stefani, E. Zgraggen, C. Binnig, E. Upfal, and T. Kraska, “Controlling false discoveries during interactive data exploration,” in _Proc. ACM SIGMOD Int. Conf. Manage. Data_, 2017, pp. 527–540, doi: 10.1145/3035918.3064019.",
    "zgr": "E. Zgraggen, Z. Zhao, R. Zeleznik, and T. Kraska, “Investigating the effect of the multiple comparisons problem in visual analysis,” in _Proc. CHI Conf. Human Factors Comput. Syst._, 2018, pp. 1–12, doi: 10.1145/3173574.3174053.",
    "mult": "P. S. Eldridge, M. Faltyn, and M. Nguyen, “Multiplicity amnesia and paralysis in LLM data agents,” arXiv:2612.15333, dic. 2026 (preprint sin revisión por pares).",
    "bh": "Y. Benjamini and Y. Hochberg, “Controlling the false discovery rate: A practical and powerful approach to multiple testing,” _J. Roy. Statist. Soc. Ser. B_, vol. 57, no. 1, pp. 289–300, 1995, doi: 10.1111/j.2517-6161.1995.tb02031.x.",
    "bird": "J. Li _et al._, “Can LLM already serve as a database interface? A BIg bench for large-scale database grounded text-to-SQLs,” in _Adv. Neural Inf. Process. Syst. (NeurIPS)_, vol. 36, 2023, pp. 42330–42357, doi: 10.52202/075280-1835.",
    "dab": "X. Hu _et al._, “InfiAgent-DABench: Evaluating agents on data analysis tasks,” in _Proc. 41st Int. Conf. Mach. Learn. (ICML)_, PMLR vol. 235, 2024, pp. 19544–19572.",
    "ib": "G. Sahu _et al._, “InsightBench: Evaluating business analytics agents through multi-step insight generation,” in _Proc. Int. Conf. Learn. Representations (ICLR)_, 2025.",
    "radar": "K. Gu _et al._, “RADAR: Benchmarking language models on imperfect tabular data,” in _Adv. Neural Inf. Process. Syst. (NeurIPS)_, vol. 38, 2025, pp. 122748–122813, doi: 10.52202/085713-3699.",
    "step": "A. Egg _et al._, “DABstep: Data agent benchmark for multi-step reasoning,” arXiv:2506.23719, jun. 2025 (preprint).",
    "ie": "Z. Zhu _et al._, “InsightEval: An expert-curated benchmark for assessing insight discovery in LLM-driven data agents,” in _Findings Assoc. Comput. Linguistics: ACL 2026_, 2026, pp. 34632–34656, doi: 10.18653/v1/2026.findings-acl.1729.",
    "sher": "M. Hulsebos _et al._, “Sherlock: A deep learning approach to semantic data type detection,” in _Proc. 25th ACM SIGKDD Int. Conf. Knowl. Discov. Data Mining_, 2019, pp. 1500–1508, doi: 10.1145/3292500.3330993.",
    "sato": "D. Zhang, M. Hulsebos, Y. Suhara, Ç. Demiralp, J. Li, and W.-C. Tan, “Sato: Contextual semantic type detection in tables,” _Proc. VLDB Endow._, vol. 13, no. 12, pp. 1835–1848, 2020, doi: 10.14778/3407790.3407793.",
    "dodo": "Y. Suhara _et al._, “Annotating columns with pre-trained language models,” in _Proc. Int. Conf. Manage. Data (SIGMOD)_, 2022, pp. 1493–1503, doi: 10.1145/3514221.3517906.",
    "call": "D. Shi, X. Xu, F. Sun, Y. Shi, and N. Cao, “Calliope: Automatic visual data story generation from a spreadsheet,” _IEEE Trans. Vis. Comput. Graphics_, vol. 27, no. 2, pp. 453–463, 2021, doi: 10.1109/TVCG.2020.3030403.",
    "narr": "M. S. Islam, M. T. R. Laskar, M. R. Parvez, E. Hoque, and S. Joty, “DataNarrative: Automated data-driven storytelling with visualizations and texts,” in _Proc. EMNLP_, 2024, pp. 19253–19286, doi: 10.18653/v1/2024.emnlp-main.1073.",
    "agg": "S. Jo _et al._, “Verifying text summaries of relational data sets,” in _Proc. ACM SIGMOD Int. Conf. Manage. Data_, 2019, pp. 299–316, doi: 10.1145/3299869.3300074.",
}  # fmt: skip


class Numeros(dict[str, str]):
    """Numera cada referencia la primera vez que se cita."""

    def __missing__(self, k: str) -> str:
        assert k in REF, k
        self[k] = f"[{len(self) + 1}]"
        return self[k]


N = Numeros()


def c(texto: str) -> str:
    """Sustituye {clave} por el número de la referencia."""
    return re.sub(r"\{(\w+)\}", lambda m: N[m[1]], texto)


# ---------------------------------------------------------------- portada
for texto, tam, color in (
    ("Antecedentes y comparación con el estado del arte", 21, AZUL),
    (
        "DataFlow AI: plataforma web de análisis de datos automático, determinista y trazable",
        12,
        "444444",
    ),
):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(texto)
    r.bold, r.font.size, r.font.color.rgb = (
        tam > 20,
        Pt(tam),
        RGBColor.from_string(color),
    )
P(
    "Alexander Sarmiento Montoya y Jose Donayre Alvarez · Taller Integrador 1 · Universidad Privada Antenor Orrego · Diciembre de 2026"
)

m = {b: REL[b]["metodos"] for b in REL}
H("1. Resumen")
P(
    "Este documento reúne los antecedentes de DataFlow AI y compara sus resultados con los del sistema. La comparación usa, cuando es posible, los mismos datos públicos que usaron los autores. Las conclusiones son cuatro:"
)
V(
    c(
        f"**Relaciones entre tablas: el resultado depende de los nombres de las columnas.** En Northwind, DataFlow AI obtiene un F1 de {es(m['northwind']['sistema']['f1'])} sin inventar ninguna relación. En TPC-H y TPC-DS no detecta ninguna, igual que el producto comercial evaluado por Auto-BI {{autobi}}. Auto-BI es superior en las tres bases."
    ),
    c(
        f"**Hallazgos falsos: la tasa de DataFlow AI es menor que las publicadas para personas y agentes de IA sin asistencia.** {len(FALSOS)} de sus {len(SIG)} hallazgos significativos son falsos ({es(100 * len(FALSOS) / len(SIG), 1)} %). La literatura informa de más del 60 % en personas {{zgr}} y del 39,9 % en agentes de IA {{mult}}. Las condiciones son distintas, así que indica un orden de magnitud, no una victoria."
    ),
    c(
        "**Separar el cálculo de la redacción no es una idea exclusiva.** InsightPilot {pilot} y Tableau Pulse {pulse} también dejan las cifras a un motor. La diferencia está en que DataFlow AI parte de archivos sin preparar, une varias tablas y corrige por comparaciones múltiples."
    ),
    f"**Los resultados se repiten exactamente.** {len(DET['analisis'])} análisis completos dieron el mismo resultado en dos computadoras distintas.",
)

H("2. Cómo se eligieron los antecedentes")
P(
    "Se buscaron trabajos que resuelvan alguna de las tareas que DataFlow AI hace solo: relacionar tablas, reconocer columnas, descubrir hallazgos, controlar los falsos, calcular cifras y redactar el informe. Se aplicaron tres criterios:"
)
V(
    "**Fuente:** artículos con revisión por pares, comprobados por su DOI o en la página de las actas. Se admiten dos preprints recientes, señalados como tales, y documentación oficial para los productos comerciales.",
    "**Fecha:** sobre todo de 2019 a 2026. Sólo se citan trabajos anteriores si son la base de un método usado.",
    "**Cifras:** se tomaron del artículo o de su resumen, no de terceros. Si la fuente no da una cifra comparable, se indica.",
)

H("3. Antecedentes")
H("3.1 Relaciones entre tablas", 2)
P(
    c(
        "**Auto-BI** {autobi} construye solo el modelo de datos a partir de varias tablas. Aprende de más de 100 000 modelos reales de inteligencia de negocios y elige el conjunto de uniones más probable con un algoritmo de grafos. Es el antecedente más cercano y el más útil, porque publica precisión, recall y F1 sobre bases públicas y mide otros métodos en ellas, entre ellos **HoPF** {hopf}, que detecta claves primarias y foráneas a la vez."
    )
)
P(
    c(
        "En los productos comerciales, **Power BI** {pbi} detecta relaciones al cargar los datos: mira los nombres de las columnas y, si no tiene una confianza alta, no crea la relación. Es el mismo criterio prudente de DataFlow AI, que además exige que todos los valores existan en la otra tabla."
    )
)
H("3.2 Descubrimiento automático de hallazgos", 2)
P(
    c(
        "**QuickInsights** {quick} y **MetaInsight** {meta} buscan y ordenan patrones en datos multidimensionales sin que el usuario pregunte. Sobre ellos se construye **InsightPilot** {pilot}: un modelo de lenguaje decide qué explorar y un motor de hallazgos calcula, lo que evita que el modelo invente cifras. Su diseño es muy parecido al nuestro, pero responde a una pregunta del usuario y se demostró con un estudio de usuarios y un caso, sin medir hallazgos falsos."
    )
)
P(
    c(
        "**Tableau Pulse** {pulse} detecta los hechos con modelos estadísticos deterministas y usa la IA sólo para redactarlos; su documentación indica que comprueba que ninguna cifra cambie {pulse2}. Trabaja sobre métricas que un analista ha definido antes."
    )
)
H("3.3 Control de los hallazgos falsos", 2)
P(
    c(
        "Cuantas más comparaciones se hacen, más patrones aparecen por azar. **Zgraggen et al.** {zgr} lo midieron con datos sintéticos: más del 60 % de los hallazgos de los usuarios eran falsos. **Zhao et al.** {cude} proponen controlar ese error durante la exploración interactiva."
    )
)
P(
    c(
        "El problema se repite con la IA. **Eldridge et al.** {mult} dieron a agentes de cuatro modelos comerciales almacenes de datos sin ningún efecto real, y en 18 de 28 sesiones comunicaron un hallazgo inexistente; con otras semillas, en 21 de 28. Un procedimiento con la corrección de Benjamini-Hochberg {bh}, la misma que usa DataFlow AI, lo redujo a 6 de 28."
    )
)
H("3.4 Modelos de lenguaje como analistas", 2)
P(
    c(
        "Varios bancos de pruebas miden cuánto aciertan los modelos al trabajar con datos. En **BIRD** {bird}, GPT-4 acierta el 54,89 % de las consultas SQL, frente al 92,96 % de las personas. En **InfiAgent-DABench** {dab}, GPT-4 alcanza el 78,99 % en preguntas sobre archivos CSV. En **DABstep** {step}, el mejor agente resuelve el 14,55 % de las tareas difíciles."
    )
)
P(
    c(
        "**RADAR** {radar} añade dos matices. Con tablas limpias y ejecución de código, un modelo llega al 100 %, pero cae un 59 % cuando los datos tienen errores. Y si responde leyendo la tabla, sin código, la exactitud es casi nula a partir de 16 000 tokens."
    )
)
P(
    c(
        "**InsightBench** {ib} evalúa análisis completos, de la pregunta al resumen, y su agente obtiene 0,60 sobre 1. **InsightEval** {ie}, de 2026, corrige defectos de ese banco: el mejor agente queda en un F1 de 0,587."
    )
)
H("3.5 Reconocimiento de columnas", 2)
P(
    c(
        "**Sherlock** {sher} clasifica columnas en 78 tipos semánticos con una red neuronal (F1 ponderado de 0,89). **Sato** {sato} añade el contexto de la tabla (0,925) y **Doduo** {dodo} usa un modelo de lenguaje preentrenado (F1 micro de 0,943 en el mismo corpus, VizNet)."
    )
)
H("3.6 Informes y verificación de cifras", 2)
P(
    c(
        "**Calliope** {call} genera historias visuales a partir de una hoja de cálculo y ofrece un editor para revisarlas. **DataNarrative** {narr} reparte el trabajo entre un agente que redacta y otro que verifica. **AggChecker** {agg} recorre el camino inverso: toma un texto ya escrito y contrasta sus cifras con los datos."
    )
)

H("4. Qué hace DataFlow AI")
P(
    "DataFlow AI recibe archivos CSV, Excel o PDF, o una base de datos, y entrega un dashboard y un informe sin formularios ni aprobaciones. Estas son las decisiones que se comparan en la sección siguiente:"
)
V(
    "**Relaciones:** une dos tablas sólo si el nombre de la columna lo sugiere y todos sus valores existen en la clave de la otra. Si la base declara sus claves foráneas, las usa.",
    "**Hallazgos:** prueba cada factor con chi-cuadrado o Kruskal-Wallis, corrige por comparaciones múltiples con Benjamini-Hochberg y exige una diferencia de tamaño mínimo.",
    "**Cifras:** las calcula el motor sobre todas las filas. La IA propone qué investigar y redacta; sólo puede citar una cifra mediante su identificador de evidencia.",
    "**Trazabilidad:** el archivo original no se modifica y cada cifra guarda de dónde sale.",
)

H("5. Comparación")
H("5.1 Por funciones", 2)
SI, PA, NO = "Sí", "Parcial", "No consta"
T(
    "Funciones de DataFlow AI y de los sistemas más cercanos.",
    [
        "Función",
        "Auto-BI",
        "Meta-Insight",
        "Insight-Pilot",
        "Tableau Pulse",
        "Data-Narrative",
        "DataFlow AI",
    ],
    [
        [
            "Trabaja sin que el usuario pregunte ni configure",
            SI,
            SI,
            "No: parte de una pregunta",
            "No: requiere métricas definidas",
            PA,
            SI,
        ],
        ["Relaciona varias tablas solo", SI, NO, NO, NO, NO, SI],
        ["Descubre hallazgos", NO, SI, SI, SI, PA, SI],
        [
            "Las cifras las calcula un motor, no la IA",
            "No usa IA generativa",
            "No usa IA generativa",
            SI,
            SI,
            "Parcial: un agente verifica",
            SI,
        ],
        ["Corrige por comparaciones múltiples", NO, NO, NO, NO, NO, SI],
        ["Redacta un informe", NO, NO, PA, "Parcial: resúmenes", SI, SI],
    ],
    [4.0, 1.9, 1.9, 2.2, 2.4, 2.2, 1.9],
    c(
        "«No consta»: la fuente consultada no lo menciona, lo que no prueba que falte. «Parcial»: lo cubre en parte. Fuentes: {autobi}, {meta}, {pilot}, {pulse}, {pulse2}, {narr}. La columna de DataFlow AI describe funciones implementadas."
    ),
)
P(
    "Cada función existe por separado en algún antecedente. Entre los sistemas comparados, sólo DataFlow AI las reúne todas. Ese es su aporte: la integración, no un algoritmo nuevo."
)

H("5.2 Relaciones entre tablas, con los mismos datos", 2)
P(
    c(
        "Se aplicó la regla del sistema, sin modificarla, a tres bases que también midió Auto-BI {autobi}. Las bases se eligieron antes de ver los resultados. Se midió de dos formas: **sin claves declaradas**, como cuando se suben archivos, y **con claves declaradas**, como cuando se conecta una base de datos."
    )
)


def fila(nombre: str, *v: tuple[float, float, float]) -> list[str]:
    return [nombre, *(es(x) for t in v for x in t)]


def propia(metodo: str) -> list[tuple[float, float, float]]:
    return [
        (m[b][metodo]["precision"], m[b][metodo]["recall"], m[b][metodo]["f1"])
        for b in ("tpch", "tpcds", "northwind")
    ]


T(
    "Detección de relaciones: precisión (P), recall (R) y F1.",
    [
        "Método",
        "TPC-H: P",
        "R",
        "F1",
        "TPC-DS: P",
        "R",
        "F1",
        "North-wind: P",
        "R",
        "F1",
    ],
    [
        fila("DataFlow AI, sin claves declaradas", *propia("sistema")),
        fila("DataFlow AI, con claves declaradas", *propia("declaradas")),
        fila("Auto-BI", (1, 1, 1), (0.96, 0.91, 0.93), (1, 1, 1)),
        fila("HoPF", (0.86, 0.75, 0.80), (0.87, 0.51, 0.65), (0.80, 0.80, 0.80)),
        fila("MC-FK", (1, 1, 1), (0.73, 0.65, 0.68), (0.43, 0.80, 0.56)),
        fila("Fast-FK", (0.71, 0.88, 0.79), (0.62, 0.35, 0.44), (0.55, 0.60, 0.57)),
        fila("GPT-3.5", (0.75, 0.75, 0.75), (0, 0, 0), (1, 1, 1)),
        fila("Producto comercial («System-X»)", (0, 0, 0), (0, 0, 0), (0.90, 1, 0.95)),
    ],
    [4.0, 1.35, 1.2, 1.2, 1.4, 1.2, 1.2, 1.75, 1.2, 1.2],
    c(
        f"Las cifras ajenas son las publicadas en {{autobi}}, tablas 5 y 6 (Northwind normalizada). «—»: no propuso ninguna relación, así que la precisión no se puede calcular. Relaciones verdaderas en nuestra medición: {REL['tpch']['relaciones_verdaderas']}, {REL['tpcds']['relaciones_verdaderas']} y {REL['northwind']['relaciones_verdaderas']}. Con claves declaradas no hay detección: se mide cuántas acepta el sistema tras comprobar los valores."
    ),
    (0, 1),
)
fig, ax = plt.subplots(figsize=(6.6, 2.9), dpi=200)
grupos = ["TPC-H", "TPC-DS", "Northwind"]
series = [
    ("DataFlow AI", [x[2] for x in propia("sistema")], "#1F3A5F"),
    ("Auto-BI", [1, 0.93, 1], "#7FA6CC"),
    ("HoPF", [0.80, 0.65, 0.80], "#B9C4CF"),
    ("Producto comercial", [0, 0, 0.95], "#D98C4A"),
]
for i, (nom, v, col) in enumerate(series):
    xs = [g + (i - 1.5) * 0.2 for g in range(3)]
    ax.bar(xs, v, 0.18, color=col, label=nom)
    for x, y in zip(xs, v, strict=True):
        ax.text(x, y + 0.02, es(y), ha="center", fontsize=7.5)
ax.set_xticks(range(3), grupos, fontsize=9)
ax.set_ylim(0, 1.15)
ax.set_yticks([0, 0.5, 1], ["0", "0,5", "1"], fontsize=8)
ax.set_ylabel("F1", fontsize=9)
ax.spines[["top", "right"]].set_visible(False)
ax.margins(x=0.02)
ax.legend(
    fontsize=8, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1)
)
fig.tight_layout()
png = Path(tempfile.mkdtemp()) / "f1.png"
fig.savefig(png)
p = doc.add_paragraph()
p.alignment, p.paragraph_format.keep_with_next = WD_ALIGN_PARAGRAPH.CENTER, True
p.add_run().add_picture(str(png), width=Cm(15))
leyenda("Figura", "F1 al detectar relaciones sin claves declaradas.", False)
doc.paragraphs[-1].paragraph_format.space_after = Pt(10)
P(
    "**Por qué falla en TPC.** Esas bases ponen a cada columna el prefijo de su tabla: `l_orderkey` apunta a `o_orderkey`. La regla compara los nombres completos y no los reconoce. El producto comercial tampoco encuentra ninguna.".replace(
        "`", ""
    )
)
P(
    f"**Tiene arreglo.** Como prueba exploratoria, se quitó ese prefijo antes de aplicar la misma regla. El F1 sube de 0 a {es(m['tpch']['sin_prefijo']['f1'])} en TPC-H y a {es(m['tpcds']['sin_prefijo']['f1'])} en TPC-DS, con {m['tpcds']['sin_prefijo']['fp']} relación falsa. Este cambio no forma parte del sistema actual."
)
P(
    f"**Dónde es fuerte.** En Northwind y en Chinook, otra base pública, todas las relaciones que propuso eran correctas ({m['northwind']['sistema']['vp']} y {m['chinook']['sistema']['vp']} de 11). Comparar sólo los nombres habría añadido {m['northwind']['solo_nombre']['fp']} y {m['chinook']['solo_nombre']['fp']} relaciones falsas; comparar sólo los valores, {m['northwind']['solo_valores']['fp']} y {m['chinook']['solo_valores']['fp']}."
)

H("5.3 Hallazgos falsos", 2)
P(
    "Se analizaron 80 archivos sintéticos de 2 000 filas: 20 sin ningún efecto y 60 con un efecto conocido en una de cuatro variables. Se contó cuántos hallazgos estadísticamente significativos eran falsos."
)
T(
    "Hallazgos falsos en DataFlow AI y en los antecedentes.",
    [
        "Quién busca los hallazgos",
        "Hallazgos falsos",
        "Casos sin efecto con algún hallazgo falso",
        "Fuente",
    ],
    [
        [
            "DataFlow AI",
            f"{es(100 * len(FALSOS) / len(SIG), 1)} % ({len(FALSOS)} de {len(SIG)})",
            f"{NULAS_MAL} de {len(NULAS)}",
            "Este trabajo",
        ],
        ["Personas con una herramienta visual", "Más del 60 %", "—", N["zgr"]],
        ["Agentes de IA sin asistencia", "39,9 %", "21 de 28", N["mult"]],
        ["Agentes de IA con Benjamini-Hochberg", "10,7 %", "6 de 28", N["mult"]],
        [
            "Agentes de IA con registro de hipótesis (SignalGuard)",
            "7,1 %",
            "4 de 28",
            N["mult"],
        ],
    ],
    [5.6, 3.6, 4.6, 2.4],
    c(
        f"Intervalo de confianza del 95 % para DataFlow AI: {es(100 * IC[0], 1)} % a {es(100 * IC[1], 1)} %. Las filas de {{mult}} son de su segundo estudio. Los datos, el número de hipótesis y la forma de buscar cambian de un estudio a otro: la tabla sitúa el orden de magnitud, no establece un ganador."
    ),
    (0,),
)
P(
    f"**El precio de la prudencia.** El sistema detectó {len(VERD)} de los 60 efectos reales, pero después descartó {SIN_CORR} por ser diferencias pequeñas, incluidos los 17 de menor tamaño. Conservó los 20 efectos grandes y 11 de los 20 medianos, y ninguno de los {len(FALSOS)} falsos. Quien lea el informe no verá, por tanto, todos los efectos que existen."
)

H("5.4 Reconocimiento de columnas", 2)
g, e = C1["global"], C1["por_estilo"]
T(
    "Clasificación de columnas.",
    ["Sistema", "Clases", "Resultado", "Necesita entrenamiento", "Fuente"],
    [
        [
            "DataFlow AI",
            "5 papeles",
            f"Exactitud {es(100 * g['exactitud'], 1)} %; F1 macro {es(g['macro_f1'], 3)}",
            "No",
            "Este trabajo",
        ],
        ["Sherlock", "78 tipos", "F1 ponderado 0,89", "Sí", N["sher"]],
        ["Sato", "78 tipos", "F1 ponderado 0,925; F1 macro 0,735", "Sí", N["sato"]],
        ["Doduo", "78 tipos", "F1 micro 0,943; F1 macro 0,846", "Sí", N["dodo"]],
    ],
    [2.9, 2.2, 5.6, 3.0, 2.5],
    "La tarea de DataFlow AI es más sencilla: distingue identificador, fecha, categoría, medida y texto, en 141 columnas sintéticas. Las cifras no permiten decir que clasifique mejor.",
    (0,),
)
P(
    f"Con nombres en español o inglés, la exactitud es del {es(100 * e['español']['exactitud'], 1)} %. Con nombres sin significado (c1, c2…) baja al {es(100 * e['genérico']['exactitud'], 1)} %. Sherlock y Sato no dependen del nombre: aprenden de los valores."
)

H("5.5 Exactitud de las cifras", 2)
P(
    "Se hicieron doce preguntas de cálculo (sumas, promedios, medianas, conteos y un cociente) sobre muestras de 50, 200 y 1 000 filas de un archivo de ventas. La respuesta correcta la calculó un programa independiente, con fracciones exactas. Una cifra cuenta como correcta si se aparta como mucho 0,01."
)


T(
    "Respuestas correctas del motor de DataFlow AI.",
    ["50 filas", "200 filas", "1 000 filas"],
    [[CAL["resumen"][str(n)].replace("/", " de ") for n in (50, 200, 1000)]],
    [4.0, 4.0, 4.0],
    "Basta una ejecución por tamaño: el motor es determinista. No se midió a un modelo de IA con estas mismas preguntas.",
    (0,),
)
P(
    c(
        "Como contexto, los antecedentes miden una tarea más difícil, que incluye entender la pregunta: 54,89 % en BIRD {bird}, 78,99 % en DABench {dab} y 14,55 % en las tareas difíciles de DABstep {step}. DataFlow AI no responde preguntas libres, así que esas cifras no se pueden comparar con las suyas."
    )
)

H("5.6 Repetición de los resultados", 2)
P(
    f"Se repitieron {len(DET['analisis'])} análisis completos, desde la carga del archivo hasta el informe, en dos computadoras y con dos pasadas en cada una. Todas las cifras, textos y clasificaciones coincidieron. Los antecedentes que usan modelos de lenguaje informan de variación entre ejecuciones: InsightBench {N['ib']}, por ejemplo, publica la media de cinco semillas con su desviación. Nuestra prueba se hizo sin IA o con una IA simulada; los textos de la IA real sí pueden cambiar, pero las cifras no, porque las calcula el motor."
)

H("6. Discusión")
T(
    "Balance frente a los antecedentes.",
    ["Aspecto", "Balance", "Motivo"],
    [
        [
            "Integración de todo el recorrido",
            "Mejor",
            "Ningún sistema comparado reúne las seis funciones de la tabla 1.",
        ],
        [
            "Repetición exacta",
            "Mejor que los agentes de IA",
            "Mismo resultado en dos equipos; los agentes varían entre ejecuciones.",
        ],
        [
            "Control de hallazgos falsos",
            "Favorable, con cautela",
            "Tasa menor que la publicada para personas y agentes sin asistencia, en condiciones distintas.",
        ],
        [
            "Cálculo separado de la redacción",
            "Similar",
            "InsightPilot y Tableau Pulse aplican la misma idea.",
        ],
        [
            "Relaciones con nombres descriptivos",
            "Similar",
            "F1 de 0,90, entre HoPF (0,80) y el producto comercial (0,95).",
        ],
        [
            "Relaciones con nombres con prefijo",
            "Peor",
            "No detecta ninguna en TPC; Auto-BI llega a 1,00 y 0,93.",
        ],
        ["Tipos de columnas", "Menos detalle", "5 papeles frente a 78 tipos."],
        [
            "Preguntas libres del usuario",
            "No lo ofrece",
            "Los agentes de IA sí responden preguntas.",
        ],
    ],
    [5.0, 3.8, 7.4],
)
H("7. Límites de la comparación")
V(
    c(
        "**Sólo la comparación de relaciones usa las mismas bases.** Las cifras de los otros métodos se copiaron de {autobi}; no se volvieron a ejecutar. El artículo no indica a qué escala generó TPC-H y TPC-DS; nosotros usamos una escala pequeña y una muestra de las tablas más grandes."
    ),
    "**La cuenta de relaciones puede variar algo.** Las claves compuestas se separaron en columnas y las tablas que se refieren a sí mismas se contaron como relaciones que el sistema no encuentra.",
    "**Los experimentos de hallazgos y columnas usan datos sintéticos propios.** Con datos reales los resultados pueden ser peores.",
    "**Dos fuentes son preprints.** Sus cifras no han pasado una revisión por pares.",
    "**La tabla de funciones se basa en lo publicado.** No se instalaron ni probaron los otros sistemas.",
)
H("8. Conclusión")
P(
    "DataFlow AI no supera a los antecedentes en cada tarea por separado: Auto-BI relaciona tablas mejor, y Sato y Doduo reconocen muchos más tipos de columna. Su aporte es llevar un archivo sin preparar hasta un informe, sin intervención, con cifras que se repiten exactamente y con pocos hallazgos falsos. La mejora más clara que deja esta comparación es reconocer los prefijos en los nombres de las columnas, que resolvería por completo el caso de TPC-H."
)

H("Referencias")
assert set(N) == set(REF), set(REF) - set(N)
for k, r in ((k, REF[k]) for k in N):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = (
        Cm(0.9),
        Cm(-0.9),
    )
    p.paragraph_format.space_after = Pt(3)
    trozos(p, f"{N[k]} {r}", 9)

H("Anexo. Cómo repetir las mediciones")
P(
    "Los programas y sus resultados están en la carpeta test/antecedentes del repositorio; los experimentos de hallazgos y columnas, en test/evaluacion (experimentos D y C1), y la prueba de repetición, en test/determinismo."
)
V(
    "**Relaciones:** relaciones_publicas.py. TPC-H se genera a escala 0,01 y TPC-DS a escala 1 con DuckDB; de TPC-DS se leen 20 000 filas de cada tabla de hechos. Northwind es el guion oficial de Microsoft y Chinook, la base publicada por su autor.",
    "**Cálculo:** calculo_motor.py, con semilla fija.",
    "**Este documento:** generar_documento.py, que lee las cifras propias de los archivos de resultados.",
)

pie = s.footer.paragraphs[0]
pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = pie.add_run()
for tipo, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    el = OxmlElement("w:fldChar" if tipo else "w:instrText")
    if tipo:
        el.set(qn("w:fldCharType"), tipo)
    else:
        el.text = txt
    r._r.append(el)
r.font.size = Pt(9)
doc.core_properties.title = (
    "Antecedentes y comparación con el estado del arte - DataFlow AI"
)
doc.core_properties.author = "Alexander Sarmiento Montoya; Jose Donayre Alvarez"
doc.save(DESTINO)
print(
    DESTINO.name,
    "| significativos",
    len(SIG),
    "falsos",
    len(FALSOS),
    "verdaderos",
    len(VERD),
    "descartados",
    SIN_CORR,
    "mostrados",
    len(MOSTRADOS),
    "IC",
    IC,
)
