"""Experimento C1: papel de cada columna (inspección `dataset-inspection-v3`) frente a una
verdad conocida, en 6 dominios × 3 estilos de nombres (español, inglés y genéricos).

Clases: identificador, tiempo, medida, categórica (dimension o category) y texto.
"""

import random
from collections import Counter, defaultdict
from datetime import date, timedelta

from comun import Cuenta, guardar

FILAS = 2000
rng = random.Random(35)
INICIO = date(2022, 1, 1)
PALABRAS = ("cliente satisfecho entrega tarde producto dañado buena atención volverá a comprar "
            "reclamo pendiente pago confirmado revisar stock llamada sin respuesta pedido urgente "
            "factura corregida descuento aplicado").split()


def ident(i: int) -> str:
    return str(i)


def codigo(pref: str):
    return lambda i: f"{pref}{i:06d}"


def ref(n: int):
    return lambda i: str(rng.randint(1, n))


def fecha(i: int) -> str:
    return (INICIO + timedelta(days=rng.randint(0, 1200))).isoformat()


def fecha_dmy(i: int) -> str:
    d = INICIO + timedelta(days=rng.randint(0, 1200))
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def num(a: float, b: float, dec: int = 2):
    return lambda i: f"{rng.uniform(a, b):.{dec}f}" if dec else str(rng.randint(int(a), int(b)))


def cat(*valores: str):
    return lambda i: rng.choice(valores)


def texto(i: int) -> str:
    return " ".join(rng.choice(PALABRAS) for _ in range(rng.randint(4, 12)))


def persona(i: int) -> str:
    return f"{rng.choice(['Ana', 'Luis', 'María', 'José', 'Rosa', 'Jorge'])} {rng.choice(['Pérez', 'Quispe', 'Torres', 'Rojas', 'Flores'])}"


# (nombre español, nombre inglés, generador, clase verdadera)
DOMINIOS = {
    "ventas": [
        ("id_venta", "sale_id", ident, "identificador"),
        ("fecha", "sale_date", fecha, "tiempo"),
        ("id_cliente", "customer_id", ref(400), "identificador"),
        ("region", "region", cat("Norte", "Sur", "Este", "Oeste", "Centro"), "categórica"),
        ("canal", "channel", cat("Tienda", "Web", "App"), "categórica"),
        ("cantidad", "quantity", num(1, 12, 0), "medida"),
        ("precio_unitario", "unit_price", num(5, 900), "medida"),
        ("total", "total_amount", num(5, 9000), "medida"),
        ("comentario", "comment", texto, "texto"),
    ],
    "educacion": [
        ("codigo_estudiante", "student_code", codigo("E"), "identificador"),
        ("carrera", "major", cat("Sistemas", "Civil", "Industrial", "Medicina", "Derecho"), "categórica"),
        ("turno", "shift", cat("Mañana", "Tarde", "Noche"), "categórica"),
        ("fecha_matricula", "enrollment_date", fecha_dmy, "tiempo"),
        ("nota_final", "final_grade", num(0, 20, 1), "medida"),
        ("asistencia_pct", "attendance_pct", num(40, 100, 1), "medida"),
        ("creditos", "credits", num(12, 24, 0), "medida"),
        ("estado", "status", cat("Aprobado", "Desaprobado", "Retirado"), "categórica"),
    ],
    "salud": [
        ("id_atencion", "visit_id", ident, "identificador"),
        ("fecha_atencion", "visit_date", fecha, "tiempo"),
        ("sexo", "sex", cat("F", "M"), "categórica"),
        ("servicio", "department", cat("Emergencia", "Pediatría", "Cardiología", "Traumatología"), "categórica"),
        ("edad", "age", num(0, 95, 0), "medida"),
        ("dias_hospitalizacion", "length_of_stay_days", num(0, 30, 0), "medida"),
        ("costo", "cost", num(30, 12000), "medida"),
        ("observacion", "notes", texto, "texto"),
    ],
    "rrhh": [
        ("id_empleado", "employee_id", ident, "identificador"),
        ("nombre", "full_name", persona, "texto"),
        ("area", "department_name", cat("Finanzas", "Ventas", "TI", "Logística", "Marketing"), "categórica"),
        ("cargo", "position", cat("Analista", "Asistente", "Jefe", "Gerente"), "categórica"),
        ("fecha_ingreso", "hire_date", fecha, "tiempo"),
        ("salario", "salary", num(1100, 15000), "medida"),
        ("horas_extra", "overtime_hours", num(0, 40, 0), "medida"),
    ],
    "inventario": [
        ("sku", "sku", codigo("SKU-"), "identificador"),
        ("almacen", "warehouse", cat("Lima", "Arequipa", "Trujillo"), "categórica"),
        ("categoria", "category", cat("Bebidas", "Limpieza", "Abarrotes", "Lácteos"), "categórica"),
        ("stock", "stock_units", num(0, 900, 0), "medida"),
        ("costo_unitario", "unit_cost", num(0.5, 80), "medida"),
        ("fecha_corte", "snapshot_date", fecha, "tiempo"),
        ("proveedor", "supplier", cat("Alfa", "Beta", "Gamma", "Delta", "Omega", "Sigma"), "categórica"),
    ],
    "logistica": [
        ("id_envio", "shipment_id", ident, "identificador"),
        ("fecha_envio", "ship_date", fecha, "tiempo"),
        ("origen", "origin", cat("Lima", "Callao", "Arequipa"), "categórica"),
        ("destino", "destination", cat("Cusco", "Piura", "Iquitos", "Tacna", "Puno"), "categórica"),
        ("peso_kg", "weight_kg", num(0.2, 80, 1), "medida"),
        ("distancia_km", "distance_km", num(10, 1800, 0), "medida"),
        ("tiempo_entrega_h", "delivery_hours", num(4, 120, 1), "medida"),
        ("transportista", "carrier", cat("Rápido SAC", "Andes Cargo", "Costa Express"), "categórica"),
    ],
}
MAPA = {"identifier": "identificador", "time": "tiempo", "measure": "medida",
        "dimension": "categórica", "category": "categórica", "text": "texto", "unknown": "desconocido"}
CLASES = ["identificador", "tiempo", "medida", "categórica", "texto"]

cuenta = Cuenta("Comprension")
pares: list[tuple[str, str, str, str, str]] = []  # dominio, estilo, columna, verdad, predicho
for dominio, columnas in DOMINIOS.items():
    for estilo in ("español", "inglés", "genérico"):
        nombres = [c[0] if estilo == "español" else c[1] if estilo == "inglés" else f"c{k + 1}"
                   for k, c in enumerate(columnas)]
        lineas = [",".join(nombres)]
        for i in range(1, FILAS + 1):
            lineas.append(",".join(f'"{c[2](i)}"' if c[3] == "texto" else c[2](i) for c in columnas))
        pid = cuenta.proyecto(f"C1 {dominio} {estilo}")
        vid = cuenta.subir(pid, f"{dominio}_{estilo}.csv", ("\n".join(lineas) + "\n").encode())
        cuenta.esperar(vid)
        ins = cuenta.get(f"/versions/{vid}/inspection")["inspection"]
        roles = {c["name"]: c["role"] for c in ins["columns"]}
        for nombre, columna in zip(nombres, columnas, strict=True):
            pred = MAPA.get(roles.get(nombre, "unknown"), "desconocido")
            pares.append((dominio, estilo, nombre, columna[3], pred))
        aciertos = sum(1 for p in pares if p[0] == dominio and p[1] == estilo and p[3] == p[4])
        print(f"{dominio:<11} {estilo:<9} {aciertos}/{len(columnas)}", flush=True)

# Métricas por clase y por estilo
def metricas(sub: list[tuple]) -> dict:
    res = {}
    for clase in CLASES:
        vp = sum(1 for p in sub if p[3] == clase and p[4] == clase)
        fp = sum(1 for p in sub if p[3] != clase and p[4] == clase)
        fn = sum(1 for p in sub if p[3] == clase and p[4] != clase)
        prec = vp / (vp + fp) if vp + fp else 0.0
        rec = vp / (vp + fn) if vp + fn else 0.0
        res[clase] = {"vp": vp, "fp": fp, "fn": fn, "precision": prec, "recall": rec,
                      "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0, "soporte": vp + fn}
    exactitud = sum(1 for p in sub if p[3] == p[4]) / len(sub)
    macro = sum(r["f1"] for r in res.values()) / len(CLASES)
    return {"por_clase": res, "exactitud": exactitud, "macro_f1": macro, "n": len(sub),
            "aciertos": sum(1 for p in sub if p[3] == p[4])}

global_ = metricas(pares)
por_estilo = {e: metricas([p for p in pares if p[1] == e]) for e in ("español", "inglés", "genérico")}
confusion = defaultdict(Counter)
for p in pares:
    confusion[p[3]][p[4]] += 1
errores = [p for p in pares if p[3] != p[4]]
print("GLOBAL exactitud", round(global_["exactitud"], 3), "macro-F1", round(global_["macro_f1"], 3))
for e, m in por_estilo.items():
    print(e, "exactitud", round(m["exactitud"], 3), "macro-F1", round(m["macro_f1"], 3))
for clase, r in global_["por_clase"].items():
    print(f"  {clase:<13} P {r['precision']:.3f} R {r['recall']:.3f} F1 {r['f1']:.3f} (n={r['soporte']})")
for p in errores:
    print("  error:", p)
guardar("expC1_roles.json", {"global": global_, "por_estilo": por_estilo,
                              "confusion": {k: dict(v) for k, v in confusion.items()},
                              "pares": pares})
