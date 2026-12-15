"""Experimento C2: detección de relaciones entre archivos (relations-v1) frente a una verdad
conocida. Incluye casos trampa (mismo nombre sin relación) y casos difíciles (nombre distinto,
integridad incompleta) para medir precisión y recall con honestidad."""

import base64
import random

from comun import Cuenta, guardar

rng = random.Random(36)


def tabla(cab: list[str], filas: list[list[object]]) -> str:
    return "\n".join([",".join(cab)] + [",".join(str(v) for v in f) for f in filas]) + "\n"


ESQUEMAS: list[dict] = []

# S1 escuela (FK por prefijo id_)
car = [[i, c] for i, c in enumerate(["Sistemas", "Civil", "Industrial", "Medicina"], 1)]
est = [[i, f"Estudiante {i}", rng.randint(1, 4)] for i in range(1, 301)]
notas = [[rng.randint(1, 300), rng.choice(["Mate", "Fisica", "Quimica"]), rng.randint(0, 20)] for _ in range(900)]
asis = [[i, rng.randint(1, 300), f"2026-03-{rng.randint(1, 28):02d}", rng.choice(["si", "no"])] for i in range(1, 1201)]
ESQUEMAS.append({"nombre": "S1 escuela", "archivos": {
    "carreras.csv": tabla(["id", "carrera"], car),
    "estudiantes.csv": tabla(["id", "nombre", "id_carrera"], est),
    "notas.csv": tabla(["id_estudiante", "curso", "nota"], notas),
    "asistencia.csv": tabla(["id", "id_estudiante", "fecha", "asistio"], asis)},
    "verdad": {("estudiantes.csv", "id_carrera", "carreras.csv", "id"),
               ("notas.csv", "id_estudiante", "estudiantes.csv", "id"),
               ("asistencia.csv", "id_estudiante", "estudiantes.csv", "id")}})

# S2 tienda (mismo nombre de clave en ambas tablas)
cli = [[i, f"Cliente {i}", rng.choice(["Lima", "Cusco", "Piura"])] for i in range(1, 201)]
pro = [[i, f"Producto {i}", rng.choice(["A", "B", "C"])] for i in range(1, 61)]
ven = [[i, rng.randint(1, 200), rng.randint(1, 60), f"2025-{rng.randint(1, 12):02d}-10", rng.randint(1, 5)] for i in range(1, 2001)]
ESQUEMAS.append({"nombre": "S2 tienda", "archivos": {
    "clientes.csv": tabla(["id_cliente", "nombre", "ciudad"], cli),
    "productos.csv": tabla(["id_producto", "nombre", "categoria"], pro),
    "ventas.csv": tabla(["id_venta", "id_cliente", "id_producto", "fecha", "cantidad"], ven)},
    "verdad": {("ventas.csv", "id_cliente", "clientes.csv", "id_cliente"),
               ("ventas.csv", "id_producto", "productos.csv", "id_producto")}})

# S3 hospital (sufijo _id)
pac = [[i, f"Paciente {i}", rng.randint(1, 90)] for i in range(1, 401)]
med = [[i, f"Medico {i}", rng.choice(["Cardiologia", "Pediatria", "Traumatologia"])] for i in range(1, 31)]
cit = [[i, rng.randint(1, 400), rng.randint(1, 30), f"2025-{rng.randint(1, 12):02d}-05", round(rng.uniform(50, 400), 2)] for i in range(1, 1501)]
ESQUEMAS.append({"nombre": "S3 hospital", "archivos": {
    "pacientes.csv": tabla(["id", "nombre", "edad"], pac),
    "medicos.csv": tabla(["id", "nombre", "especialidad"], med),
    "citas.csv": tabla(["id", "paciente_id", "medico_id", "fecha", "costo"], cit)},
    "verdad": {("citas.csv", "paciente_id", "pacientes.csv", "id"),
               ("citas.csv", "medico_id", "medicos.csv", "id")}})

# S4 RR. HH. (clave de texto)
dep = [[c, n] for c, n in [("FIN", "Finanzas"), ("TIC", "Tecnologia"), ("VEN", "Ventas"), ("LOG", "Logistica")]]
emp = [[i, f"Empleado {i}", rng.choice(["FIN", "TIC", "VEN", "LOG"]), round(rng.uniform(1500, 9000), 2)] for i in range(1, 251)]
pla = [[i, rng.randint(1, 250), f"2025-{rng.randint(1, 12):02d}", round(rng.uniform(1500, 9000), 2)] for i in range(1, 1001)]
ESQUEMAS.append({"nombre": "S4 RR. HH.", "archivos": {
    "departamentos.csv": tabla(["codigo", "nombre"], dep),
    "empleados.csv": tabla(["id_empleado", "nombre", "codigo_departamento", "salario"], emp),
    "planillas.csv": tabla(["id", "id_empleado", "mes", "monto"], pla)},
    "verdad": {("empleados.csv", "codigo_departamento", "departamentos.csv", "codigo"),
               ("planillas.csv", "id_empleado", "empleados.csv", "id_empleado")}})

# S5 inglés
cus = [[i, f"Customer {i}", rng.choice(["NY", "LA"])] for i in range(1, 151)]
prd = [[i, f"Item {i}", round(rng.uniform(1, 90), 2)] for i in range(1, 41)]
ords = [[i, rng.randint(1, 150), f"2025-0{rng.randint(1, 9)}-01"] for i in range(1, 601)]
items = [[rng.randint(1, 600), rng.randint(1, 40), rng.randint(1, 4)] for _ in range(1500)]
ESQUEMAS.append({"nombre": "S5 ingles", "archivos": {
    "customers.csv": tabla(["customer_id", "name", "city"], cus),
    "products.csv": tabla(["product_id", "name", "price"], prd),
    "orders.csv": tabla(["order_id", "customer_id", "order_date"], ords),
    "order_items.csv": tabla(["order_id", "product_id", "qty"], items)},
    "verdad": {("orders.csv", "customer_id", "customers.csv", "customer_id"),
               ("order_items.csv", "order_id", "orders.csv", "order_id"),
               ("order_items.csv", "product_id", "products.csv", "product_id")}})

# S6 trampa: dos tablas con «id» 1..N y nada en común
ESQUEMAS.append({"nombre": "S6 trampa (mismo id)", "archivos": {
    "productos.csv": tabla(["id", "nombre"], [[i, f"Producto {i}"] for i in range(1, 101)]),
    "empleados.csv": tabla(["id", "nombre"], [[i, f"Empleado {i}"] for i in range(1, 101)])},
    "verdad": set()})

# S7 difícil: la clave foránea no se parece al nombre de la tabla
ESQUEMAS.append({"nombre": "S7 dificil (nombre distinto)", "archivos": {
    "clientes.csv": tabla(["id", "nombre"], [[i, f"Cliente {i}"] for i in range(1, 101)]),
    "pedidos.csv": tabla(["id", "comprador", "fecha", "total"],
                         [[i, rng.randint(1, 100), "2025-05-01", round(rng.uniform(5, 99), 2)] for i in range(1, 501)])},
    "verdad": {("pedidos.csv", "comprador", "clientes.csv", "id")}})

# S8 difícil: integridad incompleta (5 % de claves huérfanas)
ven8 = [[i, rng.randint(1, 100) if rng.random() > 0.05 else rng.randint(101, 120), rng.randint(1, 5)] for i in range(1, 801)]
ESQUEMAS.append({"nombre": "S8 dificil (claves huerfanas)", "archivos": {
    "clientes.csv": tabla(["id_cliente", "nombre"], [[i, f"Cliente {i}"] for i in range(1, 101)]),
    "ventas.csv": tabla(["id_venta", "id_cliente", "cantidad"], ven8)},
    "verdad": {("ventas.csv", "id_cliente", "clientes.csv", "id_cliente")}})

# S9 trampa: columnas con el mismo nombre que son atributos, no claves
ESQUEMAS.append({"nombre": "S9 trampa (atributos homonimos)", "archivos": {
    "sedes.csv": tabla(["id_sede", "ciudad", "anio"], [[i, rng.choice(["Lima", "Cusco"]), rng.randint(2015, 2025)] for i in range(1, 21)]),
    "eventos.csv": tabla(["id_evento", "id_sede", "ciudad", "anio", "asistentes"],
                         [[i, rng.randint(1, 20), rng.choice(["Lima", "Cusco"]), rng.randint(2015, 2025), rng.randint(10, 500)] for i in range(1, 301)])},
    "verdad": {("eventos.csv", "id_sede", "sedes.csv", "id_sede")}})

# S10 logística con tres niveles
alm = [[i, rng.choice(["Lima", "Arequipa", "Trujillo"])] for i in range(1, 11)]
rut = [[i, rng.randint(1, 10), rng.choice(["Norte", "Sur"])] for i in range(1, 41)]
env = [[i, rng.randint(1, 40), round(rng.uniform(1, 50), 1)] for i in range(1, 1201)]
ESQUEMAS.append({"nombre": "S10 logistica", "archivos": {
    "almacenes.csv": tabla(["id_almacen", "ciudad"], alm),
    "rutas.csv": tabla(["id_ruta", "id_almacen", "zona"], rut),
    "envios.csv": tabla(["id_envio", "id_ruta", "peso_kg"], env)},
    "verdad": {("rutas.csv", "id_almacen", "almacenes.csv", "id_almacen"),
               ("envios.csv", "id_ruta", "rutas.csv", "id_ruta")}})

cuenta = Cuenta("Relaciones")
vp = fp = fn = 0
detalle = []
for esquema in ESQUEMAS:
    files = [{"name": n, "content_base64": base64.b64encode(c.encode()).decode()} for n, c in esquema["archivos"].items()]
    r = cuenta.c.post("/imports/related/inspect", json={"files": files}, headers=cuenta.h)
    r.raise_for_status()
    rel = r.json()["relations"]
    # Sólo cuentan las relaciones que el sistema acepta y usa; las descartadas (con su motivo)
    # se informan aparte como candidatos rechazados.
    hallado = {(x["table"], x["column"], x["references_table"], x["references_column"]) for x in rel if x["status"] == "joined"}
    rechazados = [(x["table"], x["column"], x["references_table"], x["references_column"], x["reason"]) for x in rel if x["status"] != "joined"]
    verdad = esquema["verdad"]
    a, b, c = len(hallado & verdad), len(hallado - verdad), len(verdad - hallado)
    vp, fp, fn = vp + a, fp + b, fn + c
    detalle.append({"esquema": esquema["nombre"], "verdad": sorted(map(list, verdad)), "hallado": sorted(map(list, hallado)),
                    "vp": a, "fp": b, "fn": c, "rechazados": rechazados})
    print(f"{esquema['nombre']:<34} VP {a}  FP {b}  FN {c}   extra={sorted(hallado - verdad)} faltan={sorted(verdad - hallado)} rechazados={len(rechazados)}")
prec = vp / (vp + fp) if vp + fp else 1.0
rec = vp / (vp + fn)
f1 = 2 * prec * rec / (prec + rec)
print(f"VP {vp} FP {fp} FN {fn} | precision {prec:.3f} recall {rec:.3f} F1 {f1:.3f}")
guardar("expC2_relaciones.json", {"esquemas": detalle, "vp": vp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1})
