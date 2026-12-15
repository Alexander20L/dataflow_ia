"""CN-09 — Selección automática de hoja, tabla y cabecera en Excel (caja negra).

Especificación: ADR-027 (regla xlsx-selection-v1) y Fase 18 (xlsx-selection-v2): sólo hojas visibles
(todas si todas están ocultas); si hay tablas con nombre, la de mayor área; si no, la hoja con más
celdas con valor; cabecera = primera fila con el máximo de celdas con valor entre las primeras 50;
empates por orden del libro; un archivo que no es .xlsx se rechaza al subirlo (422). En v2, hasta
cuatro tablas más con ≥ 2 columnas y ≥ 2 registros se analizan como versiones propias; las notas de
una columna quedan omitidas. Los libros se generan con openpyxl. Uso: python prueba.py <evidencias>
"""

import io
import re
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, Callable

from openpyxl import Workbook
from openpyxl.worksheet.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402


def datos(ws: Any, filas: int, columnas: int, desde: int = 1, prefijo: str = "c") -> None:
    for c in range(columnas):
        ws.cell(row=desde, column=c + 1, value=f"{prefijo}{c + 1}")
    for f in range(filas):
        for c in range(columnas):
            ws.cell(row=desde + 1 + f, column=c + 1, value=(f + 1) * (c + 1))


def libro(construir: Callable[[Workbook], None]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    construir(wb)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def x01(wb: Workbook) -> None:
    datos(wb.create_sheet("Única"), 10, 3)


def x02(wb: Workbook) -> None:
    datos(wb.create_sheet("Pequeña"), 5, 3)
    datos(wb.create_sheet("Grande"), 40, 4)


def x03(wb: Workbook) -> None:
    datos(wb.create_sheet("Visible"), 5, 3)
    oculta = wb.create_sheet("Oculta")
    datos(oculta, 100, 6)
    oculta.sheet_state = "hidden"


def x04(wb: Workbook) -> None:
    # openpyxl no guarda un libro sin hojas visibles: se ocultan después, en el XML (ocultar_todas).
    datos(wb.create_sheet("A"), 5, 3)
    datos(wb.create_sheet("B"), 20, 3)


def ocultar_todas(contenido: bytes) -> bytes:
    """Marca todas las hojas como ocultas en xl/workbook.xml (Excel lo permite al abrir con VBA/otros)."""
    entrada, salida = zipfile.ZipFile(io.BytesIO(contenido)), io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for item in entrada.infolist():
            datos_item = entrada.read(item.filename)
            if item.filename == "xl/workbook.xml":
                texto = datos_item.decode("utf-8")
                texto = re.sub(r"<sheet (?![^>]*state=)", '<sheet state="hidden" ', texto)
                datos_item = texto.encode("utf-8")
            z.writestr(item, datos_item)
    return salida.getvalue()


def x05(wb: Workbook) -> None:
    ws = wb.create_sheet("Informe")
    ws["A1"] = "Informe de ventas 2026"
    ws["A2"] = "Generado automáticamente"
    datos(ws, 12, 4, desde=4)


def x06(wb: Workbook) -> None:
    plana = wb.create_sheet("Plana")
    datos(plana, 60, 5)  # más celdas, pero sin tabla con nombre
    con_tabla = wb.create_sheet("ConTabla")
    datos(con_tabla, 8, 3)
    con_tabla.add_table(Table(displayName="Ventas", ref="A1:C9"))


def x07(wb: Workbook) -> None:
    ws = wb.create_sheet("Tablas")
    datos(ws, 4, 2)
    ws.add_table(Table(displayName="Chica", ref="A1:B5"))
    datos(ws, 10, 3, desde=8, prefijo="t")
    ws.add_table(Table(displayName="Mayor", ref="A8:C18"))


def x08(wb: Workbook) -> None:
    datos(wb.create_sheet("Primera"), 10, 3)
    datos(wb.create_sheet("Segunda"), 10, 3)


def x10(wb: Workbook) -> None:
    datos(wb.create_sheet("Ventas"), 30, 4)
    datos(wb.create_sheet("Clientes"), 8, 3, prefijo="k")
    notas = wb.create_sheet("Notas")
    for i in range(1, 6):
        notas.cell(row=i, column=1, value=f"Nota {i}")


CASOS: list[tuple[str, str, Callable[[Workbook], None] | None, dict[str, Any], str]] = [
    ("X01", "una sola hoja", x01, {"sheet": "Única", "header_row": 1}, "hoja Única, cabecera 1"),
    ("X02", "dos hojas: gana la de más celdas", x02, {"sheet": "Grande"}, "hoja Grande"),
    ("X03", "la hoja oculta mayor no se elige", x03, {"sheet": "Visible"}, "hoja Visible"),
    ("X04", "todas ocultas: se elige entre todas", x04, {"sheet": "B"}, "hoja B (más celdas)"),
    ("X05", "títulos sobre la cabecera se saltan", x05, {"sheet": "Informe", "header_row": 4}, "cabecera en la fila 4"),
    ("X06", "una tabla con nombre gana a una hoja mayor sin tabla", x06, {"sheet": "ConTabla", "table": "Ventas"},
     "tabla Ventas"),
    ("X07", "entre dos tablas gana la de mayor área", x07, {"table": "Mayor"}, "tabla Mayor"),
    ("X08", "empate: orden del libro", x08, {"sheet": "Primera"}, "hoja Primera"),
]


def main() -> None:
    ev = Path(sys.argv[1])
    (ev / "libros").mkdir(parents=True, exist_ok=True)
    s = Sesion()
    s.registrar(correo_unico("excel"))
    proyecto = s.proyecto("Selección de hoja en Excel")
    tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    filas: list[dict[str, Any]] = []
    respuestas: dict[str, Any] = {}

    def anotar(ident: str, descripcion: str, esperado: str, obtenido: str, ok: bool) -> None:
        filas.append({"caso": ident, "descripcion": descripcion, "esperado": esperado, "obtenido": obtenido,
                      "resultado": "PASA" if ok else "FALLA"})
        print(f"{ident} {descripcion:55} esperado={esperado:28} obtenido={obtenido[:70]:70} {'PASA' if ok else 'FALLA'}",
              flush=True)

    for ident, descripcion, construir, esperado, texto in CASOS:
        contenido = libro(construir)  # type: ignore[arg-type]
        if ident == "X04":
            contenido = ocultar_todas(contenido)
        (ev / "libros" / f"{ident}.xlsx").write_bytes(contenido)
        r = s.post(f"/projects/{proyecto}/imports/xlsx/inspect", params={"file_name": f"{ident}.xlsx"},
                   content=contenido, headers={"Content-Type": tipo})
        if r.status_code != 200:
            anotar(ident, descripcion, texto, f"http {r.status_code} {r.text[:60]}", False)
            continue
        j = r.json()
        respuestas[ident] = {k: j[k] for k in ("sheet", "table", "header_row", "columns", "row_count", "selection",
                                               "sheets", "problem")}
        obtenido = {"sheet": j["sheet"], "table": j["table"], "header_row": j["header_row"]}
        ok = all(obtenido[k] == v for k, v in esperado.items())
        anotar(ident, descripcion, texto, f"hoja={j['sheet']} tabla={j['table']} cabecera={j['header_row']}", ok)

    # X09: un CSV con extensión .xlsx se rechaza al subir
    r = s.subir_xlsx(proyecto, "falso.xlsx", b"a,b\n1,2\n")
    cuerpo = r.json() if "json" in r.headers.get("content-type", "") else {}
    anotar("X09", "un CSV renombrado a .xlsx se rechaza al subir", "422 con código",
           f"{r.status_code} {cuerpo.get('code', '')}", r.status_code == 422 and bool(cuerpo.get("code")))

    # X10: v2 — la hoja principal y otra tabla válida se analizan; la hoja de notas se omite
    contenido = libro(x10)
    (ev / "libros" / "X10.xlsx").write_bytes(contenido)
    principal = s.subir_xlsx(proyecto, "X10.xlsx", contenido).json()
    s.esperar_lectura(principal["id"])
    time.sleep(3)
    versiones = s.get(f"/projects/{proyecto}/versions").json()
    lista = versiones.get("items", versiones) if isinstance(versiones, dict) else versiones
    del_libro = [v for v in lista if v.get("file_name") == "X10.xlsx" or v.get("sha256") == principal["sha256"]]
    seleccion = s.get(f"/versions/{principal['id']}").json().get("source_selection") or {}
    respuestas["X10"] = {"source_selection": seleccion, "versiones": [
        {k: v.get(k) for k in ("id", "file_name", "row_count", "column_count", "source_selection")} for v in del_libro]}
    juntas = [c.get("sheet") for c in seleccion.get("analyzed_together", [])]
    omitidas = [c.get("sheet") for c in seleccion.get("omitted", [])]
    ok = seleccion.get("sheet") == "Ventas" and "Clientes" in juntas and "Notas" in omitidas and len(del_libro) >= 2
    anotar("X10", "v2: otra tabla válida se analiza aparte; las notas se omiten",
           "Ventas + Clientes; Notas omitida", f"principal={seleccion.get('sheet')} juntas={juntas} omitidas={omitidas} "
           f"versiones={len(del_libro)}", ok)

    guardar_json(ev / "respuestas.json", respuestas)
    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-09", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
