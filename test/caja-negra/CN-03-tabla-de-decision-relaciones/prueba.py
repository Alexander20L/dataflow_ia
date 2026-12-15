"""CN-03 — Tabla de decisión de la regla relations-v1 (caja negra).

Especificación: docs/architecture/phase-31.md, «Modelo de datos (relations-v1)». Una relación se une
sólo si (C1) la columna se llama como la clave de la otra tabla o `id_<tabla>`, (C2) todos sus valores
existen en la otra tabla y (C3) la columna apuntada es clave (sin vacíos ni repetidos). Además se
prueban los papeles (hechos, entidad, separada), la vista general con dos tablas de hechos, la vista de
hechos a dos pasos y que la vista conserve los registros. Se usa POST /projects/{id}/imports/related/inspect
(«Ver esquema»), que no guarda nada. Uso: python prueba.py <evidencias>
"""

import base64
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

CLIENTES = "cliente_id,nombre,segmento\n" + "".join(
    f"{i},Cliente {i},{['Pyme', 'Grande', 'Particular'][i % 3]}\n" for i in range(1, 11))
CLIENTES_REPETIDOS = CLIENTES + "3,Cliente 3 bis,Pyme\n"
CLIENTES_CON_ID = "id,nombre\n" + "".join(f"{i},Cliente {i}\n" for i in range(1, 11))


def pedidos(columna: str = "cliente_id", maximo: int = 10, filas: int = 30) -> str:
    return f"pedido,{columna},importe\n" + "".join(
        f"{p},{1 + (p * 7) % maximo},{10 + p * 2.5:.2f}\n" for p in range(1, filas + 1))


DEVOLUCIONES = "devolucion,cliente_id,motivo\n" + "".join(
    f"{d},{1 + (d * 3) % 10},{['Roto', 'Tarde', 'Otro'][d % 3]}\n" for d in range(1, 13))
PRODUCTOS = "producto_id,nombre_producto,categoria_id\n" + "".join(
    f"{p},Producto {p},{1 + p % 3}\n" for p in range(1, 7))
CATEGORIAS = "categoria_id,categoria\n1,Hogar\n2,Oficina\n3,Jardín\n"
LINEAS = "linea,producto_id,cantidad\n" + "".join(f"{x},{1 + x % 6},{1 + x % 4}\n" for x in range(1, 41))

# id, regla de la tabla, C1 nombre, C2 valores existen, C3 clave, archivos, comprobación
Comprobar = Any
CASOS: list[tuple[str, str, str, str, str, dict[str, str], str]] = [
    ("R1", "C1 sí · C2 sí · C3 sí", "sí", "sí", "sí",
     {"pedidos.csv": pedidos(), "clientes.csv": CLIENTES}, "une"),
    ("R2", "C1 sí · C2 no · C3 sí", "sí", "no", "sí",
     {"pedidos.csv": pedidos(maximo=12), "clientes.csv": CLIENTES}, "no_une"),
    ("R3", "C1 sí · C2 sí · C3 no (clave con repetidos)", "sí", "sí", "no",
     {"pedidos.csv": pedidos(), "clientes.csv": CLIENTES_REPETIDOS}, "no_une"),
    ("R4", "C1 no (otro nombre) · C2 sí · C3 sí", "no", "sí", "sí",
     {"pedidos.csv": pedidos("comprador"), "clientes.csv": CLIENTES}, "no_une"),
    ("R5", "C1 sí por id_<tabla> · C2 sí · C3 sí", "sí (id_clientes → id)", "sí", "sí",
     {"pedidos.csv": pedidos("id_clientes"), "clientes.csv": CLIENTES_CON_ID}, "une"),
]


def relacion(modelo: dict[str, Any], tabla: str, referida: str) -> dict[str, Any] | None:
    return next((r for r in modelo["relations"] if r["table"] == tabla and r["references_table"] == referida), None)


def papeles(modelo: dict[str, Any]) -> dict[str, str]:
    return {t["label"]: t["role"] for t in modelo["tables"]}


def main() -> None:
    ev = Path(sys.argv[1])
    s = Sesion()
    s.registrar(correo_unico("relaciones"))
    proyecto = s.proyecto("Tabla de decisión de relaciones")
    filas: list[dict[str, Any]] = []
    modelos: dict[str, Any] = {}

    def inspeccionar(archivos: dict[str, str]) -> dict[str, Any]:
        cuerpo = {"files": [{"name": n, "content_base64": base64.b64encode(t.encode()).decode()}
                            for n, t in archivos.items()]}
        r = s.post(f"/projects/{proyecto}/imports/related/inspect", json=cuerpo)
        assert r.status_code == 200, r.text
        return dict(r.json())

    def anotar(ident: str, regla: str, c1: str, c2: str, c3: str, esperado: str, obtenido: str, ok: bool) -> None:
        filas.append({"caso": ident, "regla": regla, "C1_nombre": c1, "C2_valores_existen": c2, "C3_clave": c3,
                      "esperado": esperado, "obtenido": obtenido, "resultado": "PASA" if ok else "FALLA"})
        print(f"{ident} {regla:48} esperado={esperado:42} obtenido={obtenido[:70]:70} {'PASA' if ok else 'FALLA'}",
              flush=True)

    for ident, regla, c1, c2, c3, archivos, accion in CASOS:
        modelo = inspeccionar(archivos)
        modelos[ident] = modelo
        rel = relacion(modelo, "pedidos.csv", "clientes.csv")
        unida = rel is not None and rel["status"] == "joined"
        rol = papeles(modelo)
        if accion == "une":
            ok = unida and rol.get("pedidos.csv") == "fact" and rol.get("clientes.csv") in ("entity", "dimension")
            esperado = "unida N:1; pedidos=hechos"
        else:
            ok = not unida and rol.get("pedidos.csv") != "fact"
            esperado = "sin unir; tablas separadas"
        obtenido = (f"{rel['status']} ({rel['reason'][:30]})" if rel else "sin relación") + f"; papeles={rol}"
        anotar(ident, regla, c1, c2, c3, esperado, obtenido, ok)

    # Papeles, vistas y apertura
    modelo = inspeccionar({"pedidos.csv": pedidos(), "devoluciones.csv": DEVOLUCIONES, "clientes.csv": CLIENTES})
    modelos["R6"] = modelo
    rol = papeles(modelo)
    general = [v for v in modelo["views"] if v["kind"] == "entity"]
    ok = rol.get("pedidos.csv") == "fact" and rol.get("devoluciones.csv") == "fact" and rol.get("clientes.csv") == "entity" \
        and len(general) == 1 and general[0]["rows"] == 10 and modelo["main"] == general[0]["name"]
    anotar("R6", "dos tablas de hechos → vista general por entidad", "sí", "sí", "sí",
           "clientes=entidad; se abre la vista general (10 reg.)",
           f"papeles={rol}; main={modelo['main']}; general={[(v['name'], v['rows']) for v in general]}", ok)

    modelo = inspeccionar({"lineas.csv": LINEAS, "productos.csv": PRODUCTOS, "categorias.csv": CATEGORIAS})
    modelos["R7"] = modelo
    hechos = [v for v in modelo["views"] if v["kind"] == "fact" and v["base"] == "lineas.csv"]
    cabeceras = hechos[0]["headers"] if hechos else []
    ok = bool(hechos) and "categoria" in cabeceras and "nombre_producto" in cabeceras
    anotar("R7", "vista de hechos a dos pasos (líneas → productos → categorías)", "sí", "sí", "sí",
           "la vista incluye nombre_producto y categoria", f"columnas={cabeceras}", ok)
    ok = bool(hechos) and hechos[0]["rows"] == 40
    anotar("R8", "la vista de hechos conserva los registros (N:1)", "sí", "sí", "sí", "40 registros (= líneas)",
           f"{hechos[0]['rows'] if hechos else '-'} registros", ok)

    # R9: sin relaciones no hay vistas; al cargar de verdad se abre la tabla mayor (pedidos, 30 reg.)
    archivos = {"pedidos.csv": pedidos(maximo=12), "clientes.csv": CLIENTES}
    modelo = inspeccionar(archivos)
    cuerpo = {"files": [{"name": n, "content_base64": base64.b64encode(t.encode()).decode()} for n, t in archivos.items()]}
    r = s.post(f"/projects/{proyecto}/imports/related", json=cuerpo, headers={"Idempotency-Key": str(uuid.uuid4())})
    abierta = r.json() if r.status_code == 202 else {}
    anotar("R9", "sin relaciones se abre la tabla mayor", "-", "-", "-", "sin vistas; se abre pedidos.csv (30 reg.)",
           f"vistas={len(modelo['views'])}; abierta={abierta.get('file_name')} ({abierta.get('row_count')} reg.) "
           f"http={r.status_code}", not modelo["views"] and "pedidos" in str(abierta.get("file_name")))

    guardar_json(ev / "modelos.json", modelos)
    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-03", "reglas_de_la_tabla": 5, "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
