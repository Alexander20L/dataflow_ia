"""Construye la «Sección 5 — Evaluación y validación» del TDDR a partir de los resultados
medidos (resultados/*.json): gráficas con matplotlib y documento Word con python-docx."""

import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

AQUI = Path(__file__).resolve().parent
R = AQUI / "resultados"
FIG = AQUI / "figuras"
FIG.mkdir(exist_ok=True)
DESTINO = Path(r"C:/Users/alex_/AppData/Local/Temp/claude/caa0b85935c26b7f/ffb0dc90-3064-488e-9f53-ec63baae343d/scratchpad/tddr/descargas/Seccion 5 - Evaluacion y validacion - DataFlow AI.docx")

A = json.loads((R / "expA_carga.json").read_text(encoding="utf-8"))
B = json.loads((R / "expB_escalabilidad.json").read_text(encoding="utf-8"))
C1 = json.loads((R / "expC1_roles.json").read_text(encoding="utf-8"))
C2 = json.loads((R / "expC2_relaciones.json").read_text(encoding="utf-8"))
D = json.loads((R / "expD_analisis.json").read_text(encoding="utf-8"))
E = json.loads((R / "expE_optimizacion.json").read_text(encoding="utf-8"))

AZUL, NARANJA, GRIS, VERDE, ROJO = "#2563eb", "#ea580c", "#6b7280", "#16a34a", "#dc2626"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False})


def es(x: float, dec: int = 1) -> str:
    """Número con coma decimal y punto de miles (formato del informe)."""
    texto = f"{x:,.{dec}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def mds(valores: list[float], dec: int = 1) -> str:
    if len(valores) < 2:
        return es(valores[0], dec)
    return f"{es(statistics.mean(valores), dec)} ± {es(statistics.stdev(valores), dec)}"


def wilson(k: int, n: int) -> tuple[float, float]:
    z = 1.96
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - m), min(1.0, c + m)


# ---------------------------------------------------------------- A: carga
niveles = sorted({c["usuarios"] for c in A["corridas"]})
por_nivel = {u: [c for c in A["corridas"] if c["usuarios"] == u] for u in niveles}
fig, ax = plt.subplots(figsize=(7, 3.8))
for clave, color, etiqueta in (("p50_ms", AZUL, "p50"), ("p90_ms", NARANJA, "p90"), ("p99_ms", ROJO, "p99")):
    medias = [statistics.mean(c[clave] for c in por_nivel[u]) for u in niveles]
    des = [statistics.stdev(c[clave] for c in por_nivel[u]) for u in niveles]
    ax.errorbar(niveles, medias, yerr=des, marker="o", color=color, label=f"Latencia {etiqueta}", capsize=3)
ax.set_xlabel("Usuarios concurrentes")
ax.set_ylabel("Tiempo de respuesta (ms)")
ax2 = ax.twinx()
ax2.plot(niveles, [statistics.mean(c["throughput_rps"] for c in por_nivel[u]) for u in niveles],
         marker="s", linestyle="--", color=GRIS, label="Throughput")
ax2.set_ylabel("Throughput (peticiones/s)")
ax2.spines["top"].set_visible(False)
l1, e1 = ax.get_legend_handles_labels()
l2, e2 = ax2.get_legend_handles_labels()
ax.legend(l1 + l2, e1 + e2, loc="upper left", frameon=False)
ax.set_title("Figura 5.1. Latencia y throughput de la API según la concurrencia")
fig.tight_layout()
fig.savefig(FIG / "f51_carga.png", dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- B: escalabilidad
ocho = [c for c in B if c.get("esquema", "8 columnas") == "8 columnas"]
tam_b = sorted({c["filas"] for c in ocho})
med_b = [statistics.mean(c["total_s"] for c in ocho if c["filas"] == n) for n in tam_b]
de_b = [statistics.stdev(c["total_s"] for c in ocho if c["filas"] == n) for n in tam_b]
xs = [c["filas"] for c in ocho]
ys = [c["total_s"] for c in ocho]
mx, my = statistics.mean(xs), statistics.mean(ys)
pend = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
inter = my - pend * mx
r2 = 1 - sum((y - (inter + pend * x)) ** 2 for x, y in zip(xs, ys)) / sum((y - my) ** 2 for y in ys)
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.errorbar(tam_b, med_b, yerr=de_b, marker="o", color=AZUL, capsize=3, label="Medido (media ± DE)")
ax.plot(tam_b, [inter + pend * n for n in tam_b], linestyle="--", color=GRIS,
        label=f"Ajuste lineal (R² = {es(r2, 3)})")
ax.set_xlabel("Filas del archivo")
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: es(v, 0)))
ax.set_ylabel("Tiempo del análisis completo (s)")
ax.legend(frameon=False)
ax.set_title("Figura 5.2. Tiempo del recorrido completo según el tamaño del archivo")
fig.tight_layout()
fig.savefig(FIG / "f52_escalabilidad.png", dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- C1: matriz de confusión
clases = ["identificador", "tiempo", "medida", "categórica", "texto"]
predichas = clases + (["desconocido"] if any("desconocido" in v for v in C1["confusion"].values()) else [])
mat = [[C1["confusion"].get(v, {}).get(p, 0) for p in predichas] for v in clases]
fig, ax = plt.subplots(figsize=(6.2, 4.2))
ax.imshow(mat, cmap="Blues")
ax.set_xticks(range(len(predichas)), predichas, rotation=30, ha="right")
ax.set_yticks(range(len(clases)), clases)
for i, fila in enumerate(mat):
    for j, v in enumerate(fila):
        ax.text(j, i, v, ha="center", va="center", color="white" if v > max(map(max, mat)) / 2 else "black")
ax.set_xlabel("Papel asignado por el sistema")
ax.set_ylabel("Papel verdadero")
ax.set_title("Figura 5.3. Matriz de confusión del papel de las columnas")
fig.tight_layout()
fig.savefig(FIG / "f53_confusion.png", dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- D: sensibilidad
conds = ["pequeño", "mediano", "grande"]
orden = ["nula"] + conds
etq = ["Sin efecto", "Pequeño\n(d = 0,2)", "Mediano\n(d = 0,5)", "Grande\n(d = 0,8)"]
fig, ax = plt.subplots(figsize=(7, 3.8))
x = list(range(len(orden)))
sens = [D["resumen"][c]["sensibilidad"] or 0 for c in orden]
ic_s = [D["resumen"][c]["sensibilidad_ic95"] or (0, 0) for c in orden]
fp = [D["resumen"][c]["tasa_fp"] for c in orden]
ic_f = [D["resumen"][c]["tasa_fp_ic95"] for c in orden]
ax.bar([i - 0.2 for i in x[1:]], sens[1:], width=0.4, color=AZUL, label="Sensibilidad",
       yerr=[[s_ - lo for s_, (lo, _) in zip(sens[1:], ic_s[1:])], [hi - s_ for s_, (_, hi) in zip(sens[1:], ic_s[1:])]], capsize=4)
ax.bar([i + 0.2 for i in x], fp, width=0.4, color=ROJO, label="Tasa de falsos positivos",
       yerr=[[f - lo for f, (lo, _) in zip(fp, ic_f)], [hi - f for f, (_, hi) in zip(fp, ic_f)]], capsize=4)
ax.set_xticks(x, etq)
ax.set_ylim(0, 1.25)
ax.set_ylabel("Proporción (IC 95 % de Wilson)")
ax.legend(frameon=False, loc="upper center", ncol=2)
ax.set_title("Figura 5.4. Detección de efectos plantados y falsos positivos")
fig.tight_layout()
fig.savefig(FIG / "f54_hallazgos.png", dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- E: optimización
pasos = [("profile", "Perfil (profile@4)"), ("quality", "Calidad (evaluate@3)"),
         ("automatic", "Hallazgos (automatic@1)"), ("total", "Total")]
fig, ax = plt.subplots(figsize=(7, 3.6))
x = range(len(pasos))
ant = [E["resumen"][k]["antes_media"] for k, _ in pasos]
des = [E["resumen"][k]["despues_media"] for k, _ in pasos]
ax.bar([i - 0.2 for i in x], ant, width=0.4, color=GRIS, label="Antes (Fase 33)",
       yerr=[E["resumen"][k]["antes_de"] for k, _ in pasos], capsize=3)
ax.bar([i + 0.2 for i in x], des, width=0.4, color=VERDE, label="Después (Fase 34)",
       yerr=[E["resumen"][k]["despues_de"] for k, _ in pasos], capsize=3)
ax.set_xticks(list(x), [p for _, p in pasos])
ax.set_ylabel("Segundos (100 000 filas × 11 columnas)")
ax.legend(frameon=False)
ax.set_title("Figura 5.5. Tiempo de cálculo antes y después de la optimización")
fig.tight_layout()
fig.savefig(FIG / "f55_optimizacion.png", dpi=200)
plt.close(fig)

# ================================================================ Documento
doc = Document()
estilo = doc.styles["Normal"]
estilo.font.name = "Calibri"
estilo.font.size = Pt(11)
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2.5)


def parrafo(texto: str, negrita_inicio: str | None = None) -> None:
    p = doc.add_paragraph()
    if negrita_inicio:
        p.add_run(negrita_inicio).bold = True
    p.add_run(texto)
    p.paragraph_format.space_after = Pt(6)


def vineta(texto: str, negrita: str | None = None) -> None:
    p = doc.add_paragraph(style="List Bullet")
    if negrita:
        p.add_run(negrita).bold = True
    p.add_run(texto)


def tabla(titulo: str, cabecera: list[str], filas: list[list[str]], anchos: list[float] | None = None) -> None:
    cap = doc.add_paragraph()
    run = cap.add_run(titulo)
    run.bold = True
    run.font.size = Pt(10)
    t = doc.add_table(rows=1, cols=len(cabecera))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, c in enumerate(cabecera):
        celda = t.rows[0].cells[i]
        celda.text = ""
        r = celda.paragraphs[0].add_run(c)
        r.bold = True
        r.font.size = Pt(9)
    for fila in filas:
        celdas = t.add_row().cells
        for i, v in enumerate(fila):
            celdas[i].text = ""
            r = celdas[i].paragraphs[0].add_run(v)
            r.font.size = Pt(9)
    if anchos:
        for fila in t.rows:
            for i, w in enumerate(anchos):
                fila.cells[i].width = Cm(w)
    doc.add_paragraph()


def figura(archivo: str, nota: str) -> None:
    doc.add_picture(str(FIG / archivo), width=Cm(15.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    r = p.add_run(nota)
    r.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


h = doc.add_heading("SECCIÓN 5 — EVALUACIÓN Y VALIDACIÓN", level=1)
parrafo("Todas las cifras de esta sección se midieron sobre el sistema real (rama develop) con los scripts de "
        "evaluación descritos en 5.3; ninguna es estimada. Los experimentos que miden reglas de análisis (C1, C2 y D) "
        "se repitieron con la versión final de la API (0.48.2, 11/12/2026), porque las Fases 37 y 38 cambiaron la "
        "comprensión y la investigación; los de rendimiento (A, B y E) se midieron con la API 0.45.0 (2/12/2026), "
        "ya que esas fases no tocaron la lectura, el perfil ni la cola. Las pruebas de calidad del software (5.4.7) y "
        "el coste de la IA real (5.4.8) corresponden a la 0.48.2. Al repetirse, C1, C2 y D dieron exactamente las mismas cifras que con la 0.45.0. Los resultados completos, incluidos los negativos, "
        "forman el Anexo F.")

# 5.1
doc.add_heading("5.1 Estrategia de evaluación", level=2)
parrafo("DataFlow AI es una aplicación web que analiza automáticamente archivos tabulares: lee, perfila, "
        "comprende, investiga y publica un dashboard y un informe sin intervención del usuario. Por eso se "
        "evalúan dos cosas: (1) que el servicio responda bien como aplicación web (rendimiento, escalabilidad, "
        "errores) y (2) que lo que el sistema afirma sobre los datos sea correcto (comprensión de las columnas, "
        "relaciones entre tablas y hallazgos estadísticos). La validación es técnica y experimental "
        "comparativa: se usan conjuntos de datos con estructura y efectos conocidos (verdad de referencia) "
        "para poder calcular precisión, recall, sensibilidad y especificidad, y se compara la versión "
        "optimizada contra la anterior con una prueba de significancia. La evaluación con usuarios (SUS) se "
        "planifica aparte (véase 5.7).")
tabla("Tabla 5.1. Experimentos y pregunta que responde cada uno",
      ["Exp.", "Pregunta", "Datos", "Repeticiones"],
      [["A", "¿Con qué rapidez y fiabilidad responde la API bajo carga concurrente?", "1 análisis de 5 000 filas; 9 rutas de lectura", "5 niveles × 3 × 600 peticiones"],
       ["B", "¿Cómo crece el tiempo del análisis completo con el tamaño del archivo?", "Ventas sintéticas de 1 000 a 1 000 000 filas", "3–5 por tamaño (34 corridas)"],
       ["C1", "¿Asigna bien el papel de cada columna (identificador, tiempo, medida, categórica, texto)?", "6 dominios × 3 estilos de nombres = 18 datasets, 141 columnas", "1 por dataset"],
       ["C2", "¿Detecta bien las relaciones entre archivos?", "10 esquemas (27 tablas), con casos trampa y difíciles", "1 por esquema"],
       ["D", "¿Encuentra efectos reales sin inventar hallazgos?", "80 datasets: 20 sin efecto y 20 por cada tamaño de efecto", "1 por dataset"],
       ["E", "¿La optimización de la Fase 34 reduce el tiempo sin cambiar resultados?", "100 000 filas × 11 columnas", "10 pares alternados"]],
      [1.2, 6.5, 5, 3.3])

# 5.2
doc.add_heading("5.2 Métricas de evaluación definidas", level=2)
tabla("Tabla 5.2. Métricas, fórmula y justificación",
      ["Métrica", "Fórmula / definición", "Justificación"],
      [["Tiempo de respuesta p50 / p90 / p99", "Percentil 50, 90 y 99 de la latencia por petición", "La media oculta las colas; p99 refleja la peor experiencia habitual."],
       ["Throughput", "Peticiones completadas / tiempo total (req/s)", "Capacidad sostenida de un proceso de la API."],
       ["Tasa de error", "Respuestas ≠ 200 / peticiones", "Fiabilidad bajo carga."],
       ["Tiempo del análisis completo", "Desde la carga hasta el informe publicado (s); media ± DE", "Es lo que espera el usuario; se ajusta su crecimiento con el tamaño (R²)."],
       ["Precisión (P)", "VP / (VP + FP)", "Cuánto de lo que el sistema afirma es correcto."],
       ["Recall (R) / sensibilidad", "VP / (VP + FN)", "Cuánto de lo verdadero encuentra."],
       ["F1 y macro-F1", "2·P·R / (P + R); media simple de F1 por clase", "Equilibrio P–R; macro-F1 no favorece a las clases mayoritarias."],
       ["Especificidad / tasa de falsos positivos", "VN / (VN + FP); FP / (FP + VN)", "Que no se inventen hallazgos sobre ruido."],
       ["Intervalo de confianza de Wilson 95 %", "(p̂ + z²/2n ± z·√(p̂(1−p̂)/n + z²/4n²)) / (1 + z²/n)", "Adecuado para proporciones con n pequeño o cerca de 0 y 1."],
       ["Prueba de Wilcoxon de rangos con signo", "W = min(W+, W−), p exacto bilateral", "Datos pareados sin suponer normalidad."],
       ["Tamaño del efecto r (biserial de rangos)", "r = 1 − 2W / (n(n+1)/2)", "Magnitud de la mejora, independiente de n."]],
      [4, 6, 6])

# 5.3
doc.add_heading("5.3 Diseño experimental", level=2)
parrafo("Ambiente de prueba. ", None)
tabla("Tabla 5.3. Ambiente de ejecución",
      ["Elemento", "Valor"],
      [["Procesador", "Intel Core i7-13650HX (14 núcleos, 20 hilos)"],
       ["Memoria", "15,6 GB"],
       ["Sistema operativo", "Windows 11 Home 10.0.26300"],
       ["Software", "Python 3.12.5, Polars 1.44.2, FastAPI 0.160.0, PostgreSQL 17 (Docker 28.5.1), Node.js 24.13"],
       ["Configuración", "Una API (un proceso Uvicorn) y un worker de cola, como en el despliegue; base de datos aislada para la evaluación"],
       ["Red", "Local (127.0.0.1): se mide el sistema, no la red"],
       ["Versión medida", "C1, C2 y D: API 0.48.2 (11/12/2026); A, B y E: API 0.45.0 (2/12/2026); pruebas de calidad: API 0.48.2"],
       ["IA", "Proveedor simulado determinista (sin red ni coste) para que las cifras sean reproducibles; la IA no calcula cifras (ADR-033), por lo que no interviene en los cálculos medidos"]],
      [4, 12])
parrafo("Datos. Todos los conjuntos son sintéticos y generados con semilla fija, porque solo así se conoce la "
        "verdad de referencia (el papel real de cada columna, las claves foráneas verdaderas y el tamaño del "
        "efecto plantado). Los generadores y los resultados en bruto acompañan el Anexo F.")
parrafo("Casos de prueba. ", None)
vineta(" carga concurrente con 1, 5, 10, 25 y 50 usuarios simulados que piden al azar 9 rutas de lectura del análisis (sesión, proyectos, versión, progreso, inspección, comprensión, investigación, dashboard y registros), 600 peticiones por corrida, tras una corrida de calentamiento.", "A —")
vineta(" análisis completo de archivos de ventas de 8 columnas con 1 000, 10 000, 100 000, 250 000, 500 000 y 900 000 filas (50 MB, el máximo admitido) y de 1 000 000 de filas con 5 columnas.", "B —")
vineta(" 6 dominios (ventas, educación, salud, RR. HH., inventario, logística) con nombres en español, en inglés y genéricos (c1, c2…), 2 000 filas cada uno.", "C1 —")
vineta(" 10 esquemas de 2 a 4 tablas: 6 normales, 2 trampas (columnas homónimas sin relación) y 2 difíciles (clave con nombre distinto; 5 % de claves huérfanas).", "C2 —")
vineta(" 2 000 filas con 4 dimensiones y 2 medidas. En 60 datasets una dimensión elegida al azar desplaza la media de «ventas» del primer grupo en d = 0,2, 0,5 u 0,8 desviaciones estándar; en 20 no hay ningún efecto.", "D —")
vineta(" perfil, calidad y hallazgos con el código de la Fase 33 (commit 923a94a) y de la Fase 34 sobre el mismo Parquet, en 10 pares con orden alternado (ABBA) para repartir el efecto de la temperatura del equipo.", "E —")
vineta(" siete baterías documentadas en anexos propios sobre la 0.48.2: unitarias (592), integración (250), caja negra (57 condiciones), caja blanca (65 casos), funcionales (40), humo (16 comprobaciones) y carga (9 escenarios con un generador propio de usuarios concurrentes contra el despliegue en Docker).", "Calidad del software —")
parrafo("Participantes. Esta sección no incluye evaluación con usuarios; la prueba SUS se describe como trabajo pendiente en 5.7.")

# 5.4
doc.add_heading("5.4 Resultados obtenidos", level=2)
doc.add_heading("5.4.1 Rendimiento de la API (experimento A)", level=3)
filas_a = []
for u in niveles:
    cs = por_nivel[u]
    filas_a.append([str(u), mds([c["p50_ms"] for c in cs]), mds([c["p90_ms"] for c in cs]),
                    mds([c["p99_ms"] for c in cs]), mds([c["throughput_rps"] for c in cs]),
                    f"{sum(c['errores'] for c in cs)} / {sum(c['peticiones'] for c in cs)}"])
tabla("Tabla 5.4. Latencia (ms) y throughput (req/s) por nivel de concurrencia; media ± DE de 3 corridas",
      ["Usuarios", "p50", "p90", "p99", "Throughput", "Errores"], filas_a, [2, 2.8, 2.8, 2.8, 2.8, 2.8])
figura("f51_carga.png", "La latencia crece de forma lineal con la concurrencia mientras el throughput se estabiliza: un único proceso de la API se satura alrededor de 70 req/s.")
total_peticiones = sum(c["peticiones"] for c in A["corridas"])
parrafo(f"En las {es(total_peticiones, 0)} peticiones medidas no hubo ningún error (tasa de error 0 %, IC 95 % de "
        f"Wilson [0 %; {es(100 * wilson(0, total_peticiones)[1], 2)} %]). Con un usuario la mediana es de "
        f"{es(statistics.mean(c['p50_ms'] for c in por_nivel[1]))} ms y el p99 de "
        f"{es(statistics.mean(c['p99_ms'] for c in por_nivel[1]))} ms. A partir de 5 usuarios el throughput deja de "
        "crecer (≈ 70 req/s): las peticiones adicionales esperan en cola y la latencia aumenta en proporción, "
        "sin errores.")

doc.add_heading("5.4.2 Escalabilidad del análisis completo (experimento B)", level=3)
filas_b = []
for n in sorted({c["filas"] for c in B}):
    for esquema in ("8 columnas", "5 columnas"):
        cs = [c for c in B if c["filas"] == n and c.get("esquema", "8 columnas") == esquema]
        if not cs:
            continue
        etapas = defaultdict(list)
        for c in cs:
            for k, v in c["etapas"].items():
                etapas[k].append(v)
        lectura = statistics.mean(etapas["csv_import"])
        filas_b.append([es(n, 0), esquema, es(cs[0]["bytes"] / 1e6, 1), str(len(cs)), mds([c["total_s"] for c in cs]),
                        es(lectura, 1), es(100 * lectura / statistics.mean(c["total_s"] for c in cs), 0) + " %"])
tabla("Tabla 5.5. Tiempo del recorrido completo (s): carga, inspección, comprensión, investigación, dashboard e informe",
      ["Filas", "Esquema", "MB", "n", "Total (media ± DE)", "Lectura y perfil", "% lectura"], filas_b,
      [2.2, 2.2, 1.4, 1, 3.4, 2.8, 2])
figura("f52_escalabilidad.png", f"El tiempo crece de forma lineal con el número de filas (pendiente {es(pend * 100_000, 1)} s por cada 100 000 filas, R² = {es(r2, 3)}).")
parrafo(f"El recorrido completo tarda unos {es(med_b[0], 1)} s con 1 000 filas y {es(med_b[-1], 0)} s con 900 000 "
        f"filas (50 MB). El ajuste lineal explica el {es(100 * r2, 1)} % de la variación (R² = {es(r2, 3)}): "
        "duplicar el archivo duplica aproximadamente el tiempo, sin saltos. La etapa dominante es la lectura con "
        "perfil, calidad y hallazgos automáticos, que recorre las filas en Python. La variación entre "
        "repeticiones es baja (DE < 5 % de la media en los tamaños grandes). Un archivo de 1 000 000 de filas "
        "con 8 columnas (≈ 55 MB) supera el límite de 50 MB y la API lo rechaza con el código 413, como está "
        "previsto.")

doc.add_heading("5.4.3 Comprensión del papel de las columnas (experimento C1)", level=3)
g = C1["global"]
filas_c1 = []
for clase in clases:
    m = g["por_clase"][clase]
    filas_c1.append([clase, str(m["soporte"]), es(m["precision"], 3), es(m["recall"], 3), es(m["f1"], 3)])
filas_c1.append(["Exactitud global", str(g["n"]), "", "", es(g["exactitud"], 3)])
filas_c1.append(["Macro-F1", "", "", "", es(g["macro_f1"], 3)])
tabla("Tabla 5.6. Precisión, recall y F1 por clase (141 columnas)", ["Clase", "n", "P", "R", "F1"], filas_c1,
      [4, 1.5, 2, 2, 2])
filas_estilo = []
for estilo, m in C1["por_estilo"].items():
    lo, hi = wilson(m["aciertos"], m["n"])
    filas_estilo.append([estilo, f"{m['aciertos']} / {m['n']}", es(m["exactitud"], 3), f"[{es(lo, 3)}; {es(hi, 3)}]", es(m["macro_f1"], 3)])
tabla("Tabla 5.7. Exactitud según el estilo de los nombres de columna", ["Nombres", "Aciertos", "Exactitud", "IC 95 % (Wilson)", "Macro-F1"], filas_estilo,
      [3, 2.5, 2.5, 4, 2.5])
figura("f53_confusion.png", "Los errores se concentran en dos celdas: identificadores numéricos sin nombre leídos como medidas y nombres de persona leídos como categorías.")
parrafo(f"El sistema acierta el papel del {es(100 * g['exactitud'], 1)} % de las columnas (macro-F1 {es(g['macro_f1'], 3)}). "
        "Con nombres reales, en español o en inglés, la exactitud es del 97,9 %; sin nombres útiles (c1, c2…) baja "
        "al 87,2 %. Las fechas (en formato ISO y dd/mm/aaaa) se reconocen siempre (F1 = 1,000). Los fallos son "
        "explicables: un identificador numérico correlativo sin el prefijo «id» es indistinguible de una "
        "cantidad por sus valores, y una columna de nombres de persona con pocos valores distintos se parece a "
        "una categoría.")

doc.add_heading("5.4.4 Relaciones entre archivos (experimento C2)", level=3)
filas_c2 = [[e["esquema"], str(len(e["verdad"])), str(e["vp"]), str(e["fp"]), str(e["fn"]), str(len(e.get("rechazados", [])))] for e in C2["esquemas"]]
filas_c2.append(["Total", str(C2["vp"] + C2["fn"]), str(C2["vp"]), str(C2["fp"]), str(C2["fn"]), str(sum(len(e.get("rechazados", [])) for e in C2["esquemas"]))])
tabla("Tabla 5.8. Relaciones verdaderas, aceptadas correctamente (VP), aceptadas por error (FP), omitidas (FN) y candidatos descartados con motivo",
      ["Esquema", "Verdaderas", "VP", "FP", "FN", "Descartados"], filas_c2, [6, 2, 1.5, 1.5, 1.5, 2.5])
parrafo(f"Sobre 17 relaciones verdaderas, el sistema acepta {C2['vp']} y ninguna falsa: precisión {es(C2['precision'], 3)}, "
        f"recall {es(C2['recall'], 3)} y F1 {es(C2['f1'], 3)}. Los dos casos trampa no producen ninguna relación "
        "aceptada: las columnas homónimas sin relación se proponen como candidatas y se descartan con su motivo "
        "(«100 valores no están en la otra tabla»). Las dos relaciones omitidas son los casos difíciles: una clave "
        "cuyo nombre no se parece al de la tabla («comprador» → clientes) y una con 5 % de claves huérfanas, que "
        "la regla relations-v1 detecta pero no une para no dejar registros sin pareja.")

doc.add_heading("5.4.5 Validez de los hallazgos (experimento D)", level=3)
filas_d = []
for c in ["nula"] + conds:
    s = D["resumen"][c]
    sens_txt = "—" if c == "nula" else f"{s['detectados']} / {s['datasets']} = {es(s['sensibilidad'], 2)} [{es(s['sensibilidad_ic95'][0], 2)}; {es(s['sensibilidad_ic95'][1], 2)}]"
    filas_d.append([{"nula": "Sin efecto", "pequeño": "Pequeño (d = 0,2)", "mediano": "Mediano (d = 0,5)", "grande": "Grande (d = 0,8)"}[c],
                    str(s["datasets"]), sens_txt,
                    f"{s['falsos_positivos']} / {s['pruebas_sin_efecto']} = {es(s['tasa_fp'], 3)} [{es(s['tasa_fp_ic95'][0], 3)}; {es(s['tasa_fp_ic95'][1], 3)}]",
                    "—" if s["tamano_efecto_medio"] is None else es(s["tamano_efecto_medio"], 3)])
tabla("Tabla 5.9. Sensibilidad y falsos positivos de la detección estadística (IC 95 % de Wilson)",
      ["Condición", "Datasets", "Sensibilidad", "Falsos positivos", "ε² medio"], filas_d, [3.2, 1.8, 4.6, 4.6, 1.8])
figura("f54_hallazgos.png", "La sensibilidad es completa para efectos medianos y grandes y alta para efectos pequeños; la tasa de falsos positivos se mantiene por debajo del 4 %.")
parrafo(f"La investigación evalúa siempre el cruce del efecto plantado. Con un efecto pequeño lo declara "
        f"significativo en el 85 % de los casos y con efectos mediano y grande en el 100 %. En los 20 datasets sin "
        f"efecto no declara ninguna diferencia significativa (0 de 80 pruebas). Sobre todas las pruebas sin efecto, "
        f"la especificidad es de {es(D['especificidad_global'], 3)} ({D['pruebas_sin_efecto_total'] - D['fp_total']} de "
        f"{D['pruebas_sin_efecto_total']}), coherente con la corrección de Benjamini-Hochberg al 5 % que aplica la "
        "regla relevance-v3. Se mide la detección estadística del motor (Kruskal-Wallis o χ² con corrección por "
        "comparaciones múltiples); la clasificación final «relevante» además depende del juicio de negocio de la "
        "IA, que solo puede rebajarla y que con el proveedor simulado no se evalúa.")

doc.add_heading("5.4.6 Optimización de la Fase 34 (experimento E)", level=3)
filas_e = []
for k, nombre in pasos:
    s = E["resumen"][k]
    filas_e.append([nombre, f"{es(s['antes_media'], 2)} ± {es(s['antes_de'], 2)}", f"{es(s['despues_media'], 2)} ± {es(s['despues_de'], 2)}",
                    es(s["reduccion_pct"], 1) + " %", f"[{es(s['ic95'][0], 2)}; {es(s['ic95'][1], 2)}]",
                    f"{es(s['wilcoxon_W'], 0)} / {es(s['p_valor'], 4)}", es(s["r_biserial"], 2)])
tabla("Tabla 5.10. Tiempo (s) antes y después, diferencia media con IC 95 % (t de Student) y prueba de Wilcoxon (n = 10 pares)",
      ["Paso", "Antes", "Después", "Reducción", "IC 95 % dif.", "W / p", "r"], filas_e, [3.6, 2.2, 2.2, 1.8, 2.6, 2, 1.2])
figura("f55_optimizacion.png", "Todas las diferencias son a favor de la versión optimizada; los artefactos producidos son idénticos byte a byte.")
s = E["resumen"]["total"]
parrafo(f"La optimización reduce el tiempo total de los tres pasos en un {es(s['reduccion_pct'], 1)} % "
        f"(de {es(s['antes_media'], 2)} s a {es(s['despues_media'], 2)} s). La prueba de Wilcoxon exacta da p = "
        f"{es(s['p_valor'], 4)} con un tamaño del efecto r = {es(s['r_biserial'], 2)}. "
        + ("Los archivos de perfil, calidad y hallazgos son idénticos en todos los pares, por lo que la mejora no cambia ningún resultado."
           if E["resultados_identicos"] else "ATENCIÓN: en algún par los artefactos no son idénticos."))

# 5.4.7 y 5.4.8
CM = json.loads((R / "carga_metricas.json").read_text(encoding="utf-8"))
HU = json.loads((R / "humo.json").read_text(encoding="utf-8"))
doc.add_heading("5.4.7 Pruebas de calidad del software (API 0.48.2)", level=3)
tabla("Tabla 5.12. Resultados de las pruebas de calidad (anexos de pruebas)",
      ["Tipo", "Alcance", "Resultado", "Negativos"],
      [["Unitarias (pytest, sin base de datos)", "592 pruebas", "592 pasan; 65,0 % de sentencias", "—"],
       ["Integración (API + PostgreSQL + cola + worker)", "250 pruebas", "250 pasan; 92,8 % de sentencias con las unitarias", "—"],
       ["Caja negra (particiones y valores límite)", "57 condiciones", "56 conformes", "1 defecto (verificación al iniciar sesión), corregido en la 0.48.2"],
       ["Caja blanca (caminos de 8 funciones)", "65 casos", "65 pasan; 100 % de cobertura", "—"],
       ["Funcionales (historias de usuario)", "40 casos", "40 pasan", "CP-29 falló la primera vez por el límite diario de IA; pasó al repetirse"],
       ["Humo (despliegue con IA real)", f"{len(HU)} comprobaciones", f"{sum(h['ok'] for h in HU)} pasan en {es(sum(h['ms'] for h in HU) / 1000, 1)} s", "2 ejecuciones previas fallaron por el guion"],
       ["Carga (usuarios concurrentes)", "9 escenarios", "7 pasan, 1 con observación", "Filtros del dashboard sobre 100 000 filas (no pasa)"]],
      [4.6, 2.6, 4.4, 4.4])
fil = []
for k, nom in [("PC-01", "1 usuario sin pausa"), ("PC-02", "10 usuarios"), ("PC-03", "30 usuarios"), ("PC-08", "15 usuarios, 10 min")]:
    t = CM[k]["total"]
    fil.append([nom, es(t["rps"], 1), es(t["p50"], 0), es(t["p95"], 0), es(t["p99"], 0), es(t["err_pct"], 2) + " %"])
for st in CM["PC-04"]["steps"]:
    fil.append([f"Estrés: {st['usuarios']} usuarios sin pausa", es(st["ok"] / 45, 1), es(st["p50"], 0), es(st["p95"], 0), es(st["p99"], 0),
                es(st["err_pct"], 2) + " % (503)"])
tabla("Tabla 5.13. Prueba de carga sobre el despliegue en Docker (ms; peticiones correctas por segundo)",
      ["Escenario", "Correctas/s", "p50", "p95", "p99", "No 200"], fil, [5.4, 2.2, 1.8, 1.8, 1.8, 3.0])
f5 = CM["PC-05"]["steps"]
parrafo("En el despliegue con Docker (un proceso Uvicorn limitado a 32 peticiones simultáneas) el sistema atendió a 10 y "
        f"30 usuarios sin ningún error (p95 de {es(CM['PC-02']['total']['p95'], 0)} y {es(CM['PC-03']['total']['p95'], 0)} ms) "
        "y mantuvo el tiempo estable durante 10 minutos. Por encima de 32 peticiones simultáneas rechaza el exceso con 503 en "
        "lugar de degradarse, y se recupera solo. El techo de unas 50 lecturas por segundo es coherente con la saturación de "
        "un proceso medida en el experimento A. El punto débil son los filtros del dashboard sobre 100 000 filas: se calculan "
        f"de uno en uno (unos {es(f5[0]['rps'], 1)} por segundo) y con 10 usuarios filtrando sin pausa el p95 sube a "
        f"{es(f5[1]['p95'] / 1000, 1)} s.")
doc.add_heading("5.4.8 Coste y tiempo de la IA real", level=3)
_t = [l.strip().split("|") for l in open(R / "ia_tareas.txt", encoding="utf-8") if "|" in l]
_tot = open(R / "ia_total.txt", encoding="utf-8").read().strip().split("|")
_p = sorted(float(l.split("|")[1] or 0) for l in open(R / "ia_proyectos.txt", encoding="utf-8") if "|" in l)
_n = {"business_comprehension": "Comprensión del negocio", "exploration_proposal": "Propuestas de investigación",
      "exploration_relevance": "Juicio de relevancia", "dashboard_design": "Diseño del dashboard", "report_narrative": "Narrativa del informe"}
_nc = int(next(r for r in _t if r[0] == "business_comprehension")[1])
tabla("Tabla 5.14. Llamadas aceptadas a Claude Opus 5.5 por tarea (registro copilot_ai_calls)",
      ["Tarea", "Llamadas", "Por análisis", "Coste medio (USD)", "Tokens entrada / salida", "Latencia media (s)"],
      [[_n.get(r[0], r[0]), r[1], es(int(r[1]) / _nc, 2), es(float(r[3]), 4), f"{es(float(r[4]), 0)} / {es(float(r[5]), 0)}", es(float(r[7]) / 1000, 1)]
       for r in sorted(_t, key=lambda r: -int(r[1]))], [4.4, 1.8, 2.0, 2.6, 3.2, 2.4])
_cadena = sum(int(r[1]) / _nc * float(r[3]) for r in _t)
parrafo(f"Del 15/11 al 11/12/2026 el sistema registró {_tot[0]} llamadas reales al modelo ({es(float(_tot[1]), 2)} USD; "
        f"{_tot[8]} fallaron en el proveedor y se reintentaron). Un análisis completo hace unas {es(sum(int(r[1]) for r in _t) / _nc, 1)} "
        f"llamadas y cuesta {es(_cadena, 3)} USD; por proyecto, la mediana es de {es(statistics.median(_p), 3)} USD y el máximo de "
        f"{es(max(_p), 3)} USD (proyectos con varias tablas o recálculos). Cada llamada tarda entre 9 y 14 s, por lo que la IA "
        "añade alrededor de un minuto al análisis: en la prueba de humo, un archivo de 276 filas tardó 76 s con la IA real "
        "y en la prueba de carga uno de ventas del mismo tamaño, 4 s con el proveedor simulado. Son datos de uso real durante el desarrollo, no un experimento controlado; "
        "el acierto del juicio de la IA no se mide aquí (véase 6.3).")

# 5.5
REL = {b: json.loads((Path(__file__).resolve().parents[1] / f"antecedentes/resultados/relaciones_{b}.json")
                     .read_text(encoding="utf-8"))["metodos"]["sistema"]["f1"] for b in ("northwind", "tpch", "tpcds")}
doc.add_heading("5.5 Comparación con línea base y estado del arte", level=2)
parrafo("Línea base interna. La versión anterior del propio sistema (Fase 33) sirve de línea base para el "
        "rendimiento del cálculo (experimento E). Línea base externa. La comparación con trabajos del estado "
        "del arte usa las cifras publicadas por sus autores. Los datos y las tareas no son los mismos, salvo en "
        "relaciones: sobre las bases públicas de Auto-BI, DataFlow AI obtiene un F1 de "
        f"{es(REL['northwind'], 2)} en Northwind, {es(REL['tpch'], 2)} en TPC-H y {es(REL['tpcds'], 2)} en TPC-DS sin claves "
        "declaradas. El detalle está en el documento de antecedentes (test/antecedentes).")
tabla("Tabla 5.11. Comparación con el estado del arte (cifras publicadas por cada autor)",
      ["Método", "Exactitud de tipos/papeles", "Detección de relaciones (F1)", "Hallazgos: sensibilidad / especificidad", "Fuente"],
      [["DataFlow AI (este trabajo)", f"{es(100 * g['exactitud'], 1)} %", es(C2["f1"], 3),
        f"{es(D['resumen']['mediano']['sensibilidad'], 2)} (d = 0,5) / {es(D['especificidad_global'], 3)}", "Este trabajo"],
       ["DataFlow AI — Fase 33 (línea base interna)", "—", "—", "—", f"Exp. E: −{es(s['reduccion_pct'], 1)} % de tiempo"],
       ["Auto-BI", "—", "Northwind 1,00; TPC-H 1,00; TPC-DS 0,93", "—", "Lin et al., PVLDB 16(10), 2023"],
       ["Producto comercial evaluado por Auto-BI", "—", "Northwind 0,95; TPC-H 0; TPC-DS 0", "—", "Lin et al., PVLDB 16(10), 2023"],
       ["Sato", "F1 ponderado 0,925 (78 tipos)", "—", "—", "Zhang et al., PVLDB 13(12), 2020"],
       ["Agentes de IA sin asistencia", "—", "—", "57,6 % de señales recuperadas; hallazgos falsos en 21 de 28 sesiones sin efecto",
        "Eldridge et al., arXiv:2612.15333, 2026 (preprint)"]],
      [4.2, 2.8, 2.8, 3.6, 2.6])

# 5.6
doc.add_heading("5.6 Análisis estadístico", level=2)
vineta(f" con n pequeño (8–20 por condición) las proporciones se informan con intervalos de Wilson al 95 %, que no salen de [0; 1] y son fiables cerca de 0 y 1. Por ejemplo, la sensibilidad con efecto pequeño es 0,85 con IC [{es(D['resumen']['pequeño']['sensibilidad_ic95'][0], 2)}; {es(D['resumen']['pequeño']['sensibilidad_ic95'][1], 2)}].", "Proporciones (C1, C2, D):")
vineta(f" prueba de Wilcoxon de rangos con signo (exacta, bilateral) sobre 10 pares, porque las diferencias no tienen por qué ser normales: W = {es(s['wilcoxon_W'], 0)}, p = {es(s['p_valor'], 4)}, tamaño del efecto r = {es(s['r_biserial'], 2)}; IC 95 % de la diferencia media [{es(s['ic95'][0], 2)}; {es(s['ic95'][1], 2)}] s.", "Antes y después (E):")
vineta(f" regresión lineal del tiempo sobre el número de filas: R² = {es(r2, 3)}, pendiente {es(pend * 100_000, 2)} s por 100 000 filas.", "Escalabilidad (B):")
vineta(" media ± desviación estándar de 3 repeticiones por nivel; la variación entre repeticiones es pequeña frente a la diferencia entre niveles.", "Carga (A):")
vineta(" el motor ya informa para cada hallazgo de factor su prueba (Kruskal-Wallis o χ²), el valor p, el tamaño del efecto (ε² o V de Cramér) y el valor q tras Benjamini-Hochberg; el experimento D comprueba que esa cadena controla los falsos positivos en la práctica.", "Hallazgos (D):")

# 5.7
doc.add_heading("5.7 Discusión de resultados", level=2)
parrafo("Rendimiento. ", None)
parrafo("La API responde en decenas de milisegundos con poca concurrencia y nunca devolvió errores, pero un solo "
        "proceso se satura en torno a 70 req/s. Para muchos usuarios simultáneos hay que ejecutar varios procesos "
        "de la API (la aplicación no guarda estado en memoria, salvo las copias de bases de datos en curso).")
parrafo("Escalabilidad. ", None)
parrafo("El crecimiento lineal confirma que no hay pasos cuadráticos en el recorrido. El coste está dominado por "
        "el perfil y los hallazgos que recorren filas en Python; el experimento E muestra que optimizarlos sin "
        "cambiar resultados es posible, y reescribirlos en Polars es el camino para pasar de 1 M filas.")
parrafo("Comprensión. ", None)
parrafo("El sistema se apoya a la vez en los valores y en los nombres de las columnas. Con nombres reales acierta "
        "casi siempre; cuando los nombres no informan (c1, c2…) pierde los identificadores numéricos. En ese caso "
        "la pestaña Dataset permite corregir el papel, y la corrección se respeta en todo el análisis (Fase 23).")
parrafo("Relaciones. ", None)
parrafo("La regla relations-v1 prioriza la precisión: no une tablas si alguna clave no tiene pareja ni si los "
        "nombres no sugieren la relación. Por eso no inventa relaciones (precisión 1,000) a cambio de perder las "
        "que tienen datos sucios o nombres poco claros, que el usuario puede declarar.")
parrafo("Hallazgos. ", None)
parrafo("La corrección por comparaciones múltiples cumple su función: sobre datos sin ningún efecto no apareció "
        "ninguna diferencia significativa. Los efectos pequeños (d = 0,2) se pierden a veces con 2 000 filas, lo "
        "que es esperable por potencia estadística. Los pocos falsos positivos aparecen en datasets que sí tienen "
        "un efecto real en otra dimensión.")
parrafo("Casos donde la solución falla o rinde menos. ", None)
vineta(" identificadores numéricos sin nombre informativo se clasifican como medidas.", "C1:")
vineta(" columnas de nombres de persona con pocos valores distintos se clasifican como categorías (los datos personales sí se detectan por otra regla).", "C1:")
vineta(" claves foráneas con nombres no relacionados o con claves huérfanas no se unen automáticamente.", "C2:")
vineta(" 15 % de efectos pequeños sin detectar con 2 000 filas.", "D:")
vineta(" saturación de un proceso de la API a partir de ~70 req/s.", "A:")
vineta(" filtros del dashboard sobre 100 000 filas calculados de uno en uno (p95 de 13 s con 10 usuarios filtrando sin pausa).", "Carga:")
parrafo("Pendiente para completar la sección. ", None)
vineta(" medir la usabilidad con el cuestionario SUS con usuarios reales (perfil, N y consentimiento informado en el Anexo G).", "Evaluación con usuarios:")
vineta(" repetir C1 y D sobre conjuntos de datos públicos reales, con su verdad de referencia anotada a mano, para la validez externa.", "Datos reales:")
vineta(" medir con el proveedor real el acierto del juicio de relevancia (el tiempo y el coste ya se miden en 5.4.8).", "IA real:")

doc.save(DESTINO)
print("Guardado:", DESTINO)
