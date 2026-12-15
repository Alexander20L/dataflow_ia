"""CN-01 — Particiones de equivalencia y valores límite de la carga de archivos (caja negra).

Los casos salen de la especificación (Fase 34 y Anexo B del TDDR), no del código: 50 MiB por
archivo, 1 000 000 de filas, 128 columnas, 10 000 caracteres por campo, sólo CSV UTF-8/Windows-1252
bien formado. Cada caso se envía por la interfaz pública (web → API) y se compara lo observado con lo
esperado. Uso: python prueba.py <evidencias>
"""

import io
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

MIB = 1024 * 1024
LIMITE_BYTES = 50 * MIB
LIMITE_FILAS = 1_000_000
LIMITE_COLUMNAS = 128
LIMITE_CAMPO = 10_000


def csv_filas(n: int) -> bytes:
    buf = io.StringIO()
    buf.write("id\n")
    buf.writelines(f"{i}\n" for i in range(1, n + 1))
    return buf.getvalue().encode()


def csv_de_tamano(exacto: int) -> bytes:
    """CSV válido de exactamente `exacto` bytes (filas de ventas; la última rellena el resto)."""
    cab = b"id,fecha,region,producto,importe,unidades,nota\n"
    partes = [cab]
    total = len(cab)
    i = 0
    # Filas de ~110 bytes: 50 MiB son ~480 000 filas, lejos del límite de 1 000 000 (sólo se prueba el tamaño).
    plantilla = "{i},2026-{m:02d}-{d:02d},{r},P{p:03d},{imp}.{c:02d},{u}," + "x" * 64 + "\n"
    regiones = ["Norte", "Sur", "Este", "Oeste"]
    while True:
        i += 1
        fila = plantilla.format(i=i, m=1 + i % 12, d=1 + i % 28, r=regiones[i % 4], p=i % 50,
                                imp=5 + i % 495, c=i % 100, u=1 + i % 9).encode()
        if total + len(fila) + 60 > exacto:
            break
        partes.append(fila)
        total += len(fila)
    i += 1
    base = f"{i},2026-01-01,Norte,P001,1.00,1,".encode()
    relleno = exacto - total - len(base) - 1
    partes.append(base + b"x" * relleno + b"\n")
    datos = b"".join(partes)
    assert len(datos) == exacto, len(datos)
    return datos


def columnas(n: int) -> bytes:
    cab = ",".join(f"c{i}" for i in range(1, n + 1))
    fila = ",".join(str(i) for i in range(1, n + 1))
    return f"{cab}\n{fila}\n{fila}\n".encode()


def campo(largo: int) -> bytes:
    return f"id,texto\n1,{'a' * largo}\n2,b\n".encode()


# (id, clase, descripción, generador, esperado). Esperado: "aceptado" (la carga se procesa entera),
# "rechazo:<http>" (rechazo inmediato) o "falla" (se acepta y la lectura termina en error).
CASOS = [
    ("T1", "inválida", "archivo vacío (0 bytes)", lambda: b"", "rechazo:4xx"),
    ("T2", "válida", "CSV mínimo (2 filas)", lambda: b"id,v\n1,a\n2,b\n", "aceptado"),
    ("T3", "límite válido", "exactamente 50 MiB (52 428 800 bytes)", lambda: csv_de_tamano(LIMITE_BYTES), "aceptado"),
    ("T4", "límite inválido", "50 MiB + 1 byte", lambda: csv_de_tamano(LIMITE_BYTES + 1), "rechazo:413"),
    ("F1", "inválida", "sólo la cabecera (0 filas)", lambda: b"id,v\n", "falla"),
    ("F2", "límite válido", "1 000 000 de filas", lambda: csv_filas(LIMITE_FILAS), "aceptado"),
    ("F3", "límite inválido", "1 000 001 filas", lambda: csv_filas(LIMITE_FILAS + 1), "falla"),
    ("C1", "límite válido", "128 columnas", lambda: columnas(LIMITE_COLUMNAS), "aceptado"),
    ("C2", "límite inválido", "129 columnas", lambda: columnas(LIMITE_COLUMNAS + 1), "falla"),
    ("L1", "límite válido", "campo de 10 000 caracteres", lambda: campo(LIMITE_CAMPO), "aceptado"),
    ("L2", "límite inválido", "campo de 10 001 caracteres", lambda: campo(LIMITE_CAMPO + 1), "falla"),
    ("X1", "inválida", "encabezados duplicados", lambda: b"id,id\n1,2\n3,4\n", "falla"),
    ("X2", "inválida", "comillas sin cerrar", lambda: b'id,v\n1,"abierta\n2,b\n', "falla"),
    ("X3", "inválida", "filas con distinto número de campos", lambda: b"id,v\n1\n2,b\n", "falla"),
    ("X4", "inválida", "codificación UTF-16 (sólo se admiten UTF-8 y Windows-1252)",
     lambda: "id,v\n1,año\n2,b\n".encode("utf-16"), "falla"),
]


def ejecutar(sesion: Sesion, proyecto: str, caso: tuple) -> dict:  # type: ignore[type-arg]
    ident, clase, descripcion, generar, esperado = caso
    contenido = generar()
    inicio = time.perf_counter()
    r = sesion.subir_csv(proyecto, f"{ident.lower()}.csv", contenido)
    fila = {"caso": ident, "clase": clase, "descripcion": descripcion, "bytes": len(contenido),
            "esperado": esperado, "http": r.status_code, "estado_final": "", "codigo": "",
            "segundos": 0.0}
    if r.status_code != 202:
        cuerpo = r.json() if "json" in r.headers.get("content-type", "") else {}
        fila.update(estado_final="rechazada", codigo=cuerpo.get("code", ""))
    else:
        version = r.json()
        ejecucion = version["execution_id"]
        limite = time.time() + 900
        detalle: dict = {}  # type: ignore[type-arg]
        while time.time() < limite:
            detalle = sesion.get(f"/executions/{ejecucion}").json()
            if detalle["state"] in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(2)
        fila.update(estado_final=detalle.get("state", ""), codigo=detalle.get("error_code") or "",
                    filas_leidas=detalle.get("row_count"), columnas_leidas=detalle.get("column_count"))
    fila["segundos"] = round(time.perf_counter() - inicio, 2)
    if esperado == "aceptado":
        ok = fila["http"] == 202 and fila["estado_final"] == "succeeded"
    elif esperado == "falla":
        ok = (fila["http"] == 202 and fila["estado_final"] == "failed") or (400 <= fila["http"] < 500)
    elif esperado == "rechazo:4xx":
        ok = 400 <= fila["http"] < 500
    else:
        ok = str(fila["http"]) == esperado.split(":")[1]
    fila["resultado"] = "PASA" if ok else "FALLA"
    print(f"{ident:3} {descripcion:55} http={fila['http']} {fila['estado_final']:10} "
          f"{fila['codigo']:24} {fila['resultado']}", flush=True)
    return fila


def main() -> None:
    ev = Path(sys.argv[1])
    sesion = Sesion()
    sesion.registrar(correo_unico("cn01"))
    proyecto = sesion.proyecto("CN-01 límites de carga")
    filas = [ejecutar(sesion, proyecto, c) for c in CASOS]
    columnas_csv = ["caso", "clase", "descripcion", "bytes", "esperado", "http", "estado_final",
                    "codigo", "filas_leidas", "columnas_leidas", "segundos", "resultado"]
    guardar_csv(ev.parent / "resultados.csv", [{k: f.get(k, "") for k in columnas_csv} for f in filas])
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-01", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "clases_validas": sum("válida" in f["clase"] and "inválida" not in f["clase"] for f in filas),
        "clases_invalidas": sum("inválida" in f["clase"] for f in filas),
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
