"""CN-08 — CSV regionales y codificaciones (caja negra).

Particiones de la lectura de un CSV según la especificación de la Fase 18 (docs/architecture/phase-18.md,
regla regional-values-v1): codificación (UTF-8 con y sin BOM, Windows-1252, otra), separador (coma,
punto y coma, tabulador), convención numérica (coma o punto decimal), fechas día/mes/año y valores
ambiguos. Se comprueba lo que devuelve la API (GET /versions/{id}/reading y /preview), no el código.
Uso: python prueba.py <evidencias>
"""

import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

Lectura = dict[str, Any]
Filas = list[dict[str, str]]


def convertida(lectura: Lectura, columna: str) -> dict[str, Any] | None:
    return next((c for c in lectura.get("converted", []) if c["column"] == columna), None)


def como_texto(lectura: Lectura, columna: str) -> dict[str, Any] | None:
    return next((c for c in lectura.get("kept_as_text", []) if c["column"] == columna), None)


# (id, partición, descripción, contenido, esperado (texto), comprobación(lectura, filas, columnas) -> (ok, obtenido))
Comprobacion = Callable[[Lectura, Filas, list[str]], tuple[bool, str]]


def c01(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = lec["encoding"].startswith("utf-8") and lec["separator"] == "," and filas[0]["precio"] == "10.5"
    return ok, f"{lec['encoding']} sep={lec['separator']!r} precio={filas[0]['precio']}"


def c02(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    return cols[0] == "id" and lec["encoding"] == "utf-8-sig", f"{lec['encoding']} primera columna={cols[0]!r}"


def c03(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = "1252" in lec["encoding"] and cols == ["Año", "Región"] and filas[0]["Región"] == "Castilla y León"
    return ok, f"{lec['encoding']} columnas={cols} valor={filas[0]['Región']!r}"


def c04(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    c = convertida(lec, "importe")
    ok = lec["separator"] == ";" and c is not None and c["format"] == "decimal_comma" \
        and [f["importe"] for f in filas] == ["1234.56", "99.90", "0.50"]
    return ok, f"sep={lec['separator']!r} formato={c and c['format']} valores={[f['importe'] for f in filas]}"


def c05(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    c = convertida(lec, "importe")
    ok = c is not None and [f["importe"] for f in filas] == ["1234.56", "2500000.00", "7.25"]
    return ok, f"formato={c and c['format']} valores={[f['importe'] for f in filas]}"


def c06(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = lec["separator"] in ("\t", "tab") and cols == ["id", "nombre", "valor"] and filas[1]["nombre"] == "Beta"
    return ok, f"sep={lec['separator']!r} columnas={cols}"


def c07(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    c = convertida(lec, "fecha")
    ok = c is not None and c["kind"] == "date" and [f["fecha"] for f in filas] == ["2024-12-31", "2025-01-15", "2025-02-03"]
    return ok, f"tipo={c and c['kind']} valores={[f['fecha'] for f in filas]}"


def c08(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    t = como_texto(lec, "fecha")
    ok = convertida(lec, "fecha") is None and t is not None and bool(t.get("explanation") or t.get("reason")) \
        and [f["fecha"] for f in filas] == ["01/02/2024", "03/04/2024", "05/06/2024"]
    return ok, f"texto={'sí' if t else 'no'} motivo={(t or {}).get('explanation', (t or {}).get('reason', ''))[:50]!r}"


def c09(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = [f["miles"] for f in filas] == ["1234", "5678", "9012"] and lec.get("convention") == "decimal_comma"
    return ok, f"convención={lec.get('convention')} valores={[f['miles'] for f in filas]}"


def c10(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = convertida(lec, "valor") is None and [f["valor"] for f in filas] == ["1.234", "5.678", "9.012"]
    return ok, f"convertida={'sí' if convertida(lec, 'valor') else 'no'} valores={[f['valor'] for f in filas]}"


def c11(lec: Lectura, filas: Filas, cols: list[str]) -> tuple[bool, str]:
    ok = len(filas) == 2 and all(not v.endswith("\r") for f in filas for v in f.values())
    return ok, f"filas={len(filas)} sin \\r={ok}"


CASOS: list[tuple[str, str, str, bytes, str, Comprobacion | None]] = [
    ("E01", "UTF-8, coma, punto decimal", "CSV canónico sin BOM", b"id,precio\n1,10.5\n2,3.25\n",
     "utf-8, separador «,», 10.5 sin cambios", c01),
    ("E02", "UTF-8 con BOM", "el BOM no forma parte del nombre de la primera columna",
     "﻿id,nombre\n1,Ana\n2,Luis\n".encode("utf-8"), "utf-8-sig, columna «id»", c02),
    ("E03", "Windows-1252", "acentos y eñes en cabecera y valores",
     "Año;Región\n2026;Castilla y León\n2025;Aragón\n".encode("cp1252"), "windows-1252, «Año», «León»", c03),
    ("E04", "coma decimal y punto de miles", "1.234,56 · 99,90 · 0,50 con separador «;»",
     b"id;importe\n1;1.234,56\n2;99,90\n3;0,50\n", "1234.56, 99.90, 0.50", c04),
    ("E05", "punto decimal y coma de miles", "1,234.56 · 2,500,000.00 · 7.25 entre comillas",
     b'id,importe\n1,"1,234.56"\n2,"2,500,000.00"\n3,7.25\n', "1234.56, 2500000.00, 7.25", c05),
    ("E06", "separador tabulador", "tres columnas separadas por tabulador",
     b"id\tnombre\tvalor\n1\tAlfa\t3\n2\tBeta\t4\n", "separador tabulador, 3 columnas", c06),
    ("E07", "fecha día/mes/año no ambigua", "31/12/2024 · 15/01/2025 · 03/02/2025 (un día > 12)",
     b"id,fecha\n1,31/12/2024\n2,15/01/2025\n3,03/02/2025\n", "fecha ISO 2024-12-31…", c07),
    ("E08", "fecha ambigua", "todas las fechas admiten día/mes y mes/día",
     b"id,fecha\n1,01/02/2024\n2,03/04/2024\n3,05/06/2024\n", "texto con motivo, sin cambios", c08),
    ("E09", "ambigua con convención del archivo", "«1.234» con otra columna que prueba la coma decimal",
     b"id;miles;precio\n1;1.234;5,50\n2;5.678;6,25\n3;9.012;7,75\n", "convención coma: 1234, 5678, 9012", c09),
    ("E10", "ambigua sin convención", "«1.234» sin otra columna que decida",
     b"id,valor\n1,1.234\n2,5.678\n3,9.012\n", "sin cambio: 1.234, 5.678, 9.012", c10),
    ("E11", "fin de línea CRLF", "saltos de línea de Windows", b"id,nombre\r\n1,Ana\r\n2,Luis\r\n",
     "2 filas sin «\\r»", c11),
    ("E12", "codificación no admitida", "byte 0x81 (no válido en UTF-8 ni en Windows-1252)",
     b"id,nombre\n1,Caf\x81\n2,Otro\n", "falla CSV_ENCODING", None),
]


def main() -> None:
    ev = Path(sys.argv[1])
    s = Sesion()
    s.registrar(correo_unico("regional"))
    proyecto = s.proyecto("CSV regionales")
    filas: list[dict[str, Any]] = []
    detalle: dict[str, Any] = {}
    for ident, particion, descripcion, contenido, esperado, comprobar in CASOS:
        (ev / "entradas").mkdir(parents=True, exist_ok=True)
        (ev / "entradas" / f"{ident}.csv").write_bytes(contenido)
        r = s.subir_csv(proyecto, f"{ident}.csv", contenido)
        if r.status_code != 202:
            ok, obtenido = False, f"http {r.status_code} {r.text[:80]}"
        else:
            version = s.esperar_lectura(r.json()["id"])
            if comprobar is None:
                ok = version["state"] == "failed" and version.get("error_code") == "CSV_ENCODING"
                obtenido = f"{version['state']} {version.get('error_code') or ''}".strip()
            elif version["state"] != "succeeded":
                ok, obtenido = False, f"{version['state']} {version.get('error_code')}"
            else:
                lectura = s.get(f"/versions/{version['id']}/reading").json()["reading"]
                vista = s.get(f"/versions/{version['id']}/preview", params={"limit": 50}).json()
                datos = [f["values"] for f in vista["rows"]]
                ok, obtenido = comprobar(lectura, datos, vista["columns"])
                detalle[ident] = {"reading": lectura, "columns": vista["columns"], "rows": datos}
        filas.append({"caso": ident, "particion": particion, "descripcion": descripcion,
                      "bytes": len(contenido), "esperado": esperado, "obtenido": obtenido,
                      "resultado": "PASA" if ok else "FALLA"})
        print(f"{ident} {descripcion:60} {obtenido[:90]:90} {'PASA' if ok else 'FALLA'}", flush=True)

    guardar_json(ev / "lecturas.json", detalle)
    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-08", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
