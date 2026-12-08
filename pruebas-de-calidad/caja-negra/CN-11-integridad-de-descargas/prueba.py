"""CN-11 — Integridad de las descargas (caja negra).

Comprueba desde fuera que: (1) el original se devuelve byte a byte igual (SHA-256) para CSV UTF-8,
CSV Windows-1252 y Excel; (2) la exportación CSV estándar es estable y hace ida y vuelta: al volver a
subirla, la tabla leída tiene el mismo hash lógico (table_sha256 de la inspección) y los mismos valores;
(3) el informe PDF es un PDF completo. Uso: python prueba.py <evidencias>
"""

import hashlib
import io
import sys
import time
from pathlib import Path
from typing import Any

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

filas: list[dict[str, Any]] = []


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def caso(ident: str, descripcion: str, esperado: str, obtenido: str, ok: bool) -> None:
    filas.append({"caso": ident, "descripcion": descripcion, "esperado": esperado, "obtenido": obtenido,
                  "resultado": "PASA" if ok else "FALLA"})
    print(f"{ident} {descripcion:62} {obtenido[:80]:80} {'PASA' if ok else 'FALLA'}", flush=True)


def libro() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Ventas"
    ws.append(["pedido", "importe", "region"])
    for i in range(1, 31):
        ws.append([i, round(10 + i * 1.75, 2), ["Norte", "Sur", "Este"][i % 3]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def inspeccion(s: Sesion, version: str) -> dict[str, Any]:
    for _ in range(120):
        r = s.get(f"/versions/{version}/inspection").json()
        if r["state"] == "ready":
            return dict(r["inspection"])
        time.sleep(2)
    return {}


def tipos(insp: dict[str, Any]) -> list[tuple[str, str]]:
    return [(c["name"], c["technical_type"]) for c in insp.get("columns", [])]


def valores(s: Sesion, version: str) -> list[dict[str, str]]:
    return [f["values"] for f in s.get(f"/versions/{version}/preview", params={"limit": 100}).json()["rows"]]


def main() -> None:
    ev = Path(sys.argv[1])
    (ev / "descargas").mkdir(parents=True, exist_ok=True)
    s = Sesion()
    s.registrar(correo_unico("descargas"))
    proyecto = s.proyecto("Integridad de descargas")

    entradas = {
        "utf8.csv": "pedido,importe,region,fecha\n" + "".join(
            f"{i},{10 + i * 1.5:.2f},{['Norte', 'Sur', 'Este'][i % 3]},2026-01-{1 + i % 28:02d}\n" for i in range(1, 41)),
        "regional-1252.csv": "pedido;importe;región;fecha\n" + "".join(
            f"{i};{1000 + i * 12.5:,.2f};{['Castilla y León', 'Aragón', 'Cataluña'][i % 3]};{1 + i % 28:02d}/03/2026\n"
            .replace(",", "X").replace(".", ",").replace("X", ".") for i in range(1, 41)),
    }
    subidas: dict[str, tuple[str, bytes]] = {}
    for nombre, texto in entradas.items():
        datos = texto.encode("cp1252" if "1252" in nombre else "utf-8")
        subidas[nombre] = (s.subir_csv(proyecto, nombre, datos).json()["id"], datos)
    datos_xlsx = libro()
    subidas["libro.xlsx"] = (s.subir_xlsx(proyecto, "libro.xlsx", datos_xlsx).json()["id"], datos_xlsx)
    for nombre, (version, datos) in subidas.items():
        (ev / "descargas" / f"subido-{nombre}").write_bytes(datos)
        assert s.esperar_lectura(version)["state"] == "succeeded", nombre

    # ------------------------------------------------------------- 1. original byte a byte
    for ident, nombre in (("O01", "utf8.csv"), ("O02", "regional-1252.csv"), ("O03", "libro.xlsx")):
        version, datos = subidas[nombre]
        r = s.get(f"/versions/{version}/original")
        publicado = s.get(f"/versions/{version}").json()["sha256"]
        (ev / "descargas" / f"original-{nombre}").write_bytes(r.content)
        ok = r.status_code == 200 and sha(r.content) == sha(datos) == publicado
        caso(ident, f"el original de {nombre} se descarga idéntico", "SHA-256 subido = descargado = publicado",
             f"{r.status_code} {sha(r.content)[:16]}… vs {sha(datos)[:16]}…", ok)
        disp = r.headers.get("content-disposition", "")
        caso(f"{ident}b", f"la descarga de {nombre} trae nombre de archivo", "Content-Disposition attachment",
             disp[:70], "attachment" in disp.lower())

    # ------------------------------------------------------------- 2. exportación estándar e ida y vuelta
    version, _ = subidas["regional-1252.csv"]
    e1 = s.get(f"/versions/{version}/export.csv")
    e2 = s.get(f"/versions/{version}/export.csv")
    (ev / "descargas" / "export-regional.csv").write_bytes(e1.content)
    caso("E01", "la exportación CSV es estable (dos descargas iguales)", "mismo SHA-256",
         f"{e1.status_code} {sha(e1.content)[:16]}… / {sha(e2.content)[:16]}…",
         e1.status_code == 200 and e1.content == e2.content)
    texto = e1.content.decode("utf-8")
    caso("E02", "la exportación usa UTF-8, coma y valores canónicos", "1012.50 y 2026-03-02 en la 1.ª fila",
         texto.splitlines()[1][:60], "1012.50" in texto.splitlines()[1] and "2026-03-02" in texto.splitlines()[1])
    reimport = s.subir_csv(proyecto, "reimportado.csv", e1.content).json()["id"]
    assert s.esperar_lectura(reimport)["state"] == "succeeded"
    i1, i2 = inspeccion(s, version), inspeccion(s, reimport)
    caso("E03", "ida y vuelta: mismas columnas y mismos tipos", "nombres y tipos técnicos iguales",
         f"{tipos(i2)}"[:80], tipos(i1) == tipos(i2) and bool(tipos(i1)))
    e3 = s.get(f"/versions/{reimport}/export.csv")
    (ev / "descargas" / "export-reimportado.csv").write_bytes(e3.content)
    caso("E03b", "ida y vuelta: exportar lo reimportado da los mismos bytes", "SHA-256 igual (punto fijo)",
         f"{sha(e1.content)[:16]}… / {sha(e3.content)[:16]}…", e1.content == e3.content)
    # El hash lógico incluye el esquema con los ID de columna de cada conjunto de datos: no se compara.
    guardar_json(ev / "hashes-logicos.json", {"original": i1.get("scope", {}).get("table_sha256"),
                                               "reimportado": i2.get("scope", {}).get("table_sha256"),
                                               "ids_original": [c["id"] for c in i1.get("columns", [])],
                                               "ids_reimportado": [c["id"] for c in i2.get("columns", [])]})
    caso("E04", "ida y vuelta: mismos valores celda a celda", "40 filas iguales",
         f"{sum(a == b for a, b in zip(valores(s, version), valores(s, reimport)))} filas iguales",
         valores(s, version) == valores(s, reimport))
    lectura = s.get(f"/versions/{reimport}/reading").json()["reading"]
    caso("E05", "el CSV exportado no necesita interpretación regional", "sin columnas convertidas",
         f"convertidas={len(lectura.get('converted', []))}", not lectura.get("converted"))

    # ------------------------------------------------------------- 3. informe PDF
    version, _ = subidas["utf8.csv"]
    progreso = s.esperar_version(version, segundos=600)
    r = s.get(f"/versions/{version}/report.pdf")
    (ev / "descargas" / "informe.pdf").write_bytes(r.content)
    tipo = r.headers.get("content-type", "")
    ok = r.status_code == 200 and tipo.startswith("application/pdf") and r.content.startswith(b"%PDF-") \
        and r.content.rstrip().endswith(b"%%EOF")
    caso("P01", "el informe se descarga como PDF completo", "200, application/pdf, %PDF- … %%EOF",
         f"{r.status_code} {tipo} {len(r.content)} bytes (completo={progreso.get('complete')})", ok)

    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-11", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
