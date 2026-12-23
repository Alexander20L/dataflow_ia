"""Detección de relaciones en cuatro bases públicas, las mismas de los antecedentes.

Auto-BI (Lin, He y Chaudhuri, PVLDB 16(10), 2023) publica precisión, recall y F1 por arista sobre
TPC-H, TPC-DS y Northwind. Aquí se mide la regla real del sistema (`relations-v1`) en esas bases y en
Chinook. Las bases y la verdad se fijaron antes de ver ningún resultado.

Métodos:
  sistema        relations-v1 sin claves declaradas (como al subir archivos CSV);
  declaradas     relations-v1 con las claves foráneas de la base (como al conectar una base de datos);
  solo_nombre    la misma afinidad de nombres, sin comprobar valores;
  solo_valores   dependencias de inclusión (columna contenida en una clave de otra tabla);
  sin_prefijo    EXPLORATORIO, no es el sistema: relations-v1 tras quitar el prefijo que comparten
                 todas las columnas de una tabla (l_orderkey -> orderkey).

Unidad: (tabla, columna) -> tabla referida. Una clave compuesta se descompone en sus columnas. Las
autorreferencias cuentan como verdaderas aunque la regla no las busca.

    python relaciones_publicas.py tpch|tpcds|northwind|chinook  <carpeta con chinook.sqlite e instnwnd.sql>

TPC-H y TPC-DS los genera DuckDB, que se instala en un entorno aparte del de la aplicación.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "apps" / "api" / "src"))

from dataflow.modules.ingestion.relations import (
    Declared,
    Table,
    affinity,
    candidates,
    keys,
)

Verdad = dict[tuple[str, str], set[str]]  # (tabla, columna) -> tablas correctas
# TPC-DS se genera a escala 1 porque a escalas menores hay tablas de una sola fila (una tienda, un
# almacén) que ninguna regla puede reconocer como clave. De cada tabla de hechos se leen 20 000 filas;
# las tablas referidas van completas, así que la integridad se conserva.
SF = {"tpch": 0.01, "tpcds": 1}
HECHOS_DS = {
    "store_sales",
    "catalog_sales",
    "web_sales",
    "store_returns",
    "catalog_returns",
    "web_returns",
    "inventory",
}


def celda(v: object) -> str | None:
    return None if v is None or v == "" else str(v)


def de_duckdb(nombre: str) -> tuple[list[Table], Verdad]:
    import duckdb

    con = duckdb.connect()
    con.execute(f"INSTALL {nombre}; LOAD {nombre};")
    con.execute(f"CALL {'dbgen' if nombre == 'tpch' else 'dsdgen'}(sf={SF[nombre]})")
    tablas = []
    for (t,) in con.execute("SHOW TABLES").fetchall():
        donde = ""
        if t == "customer_demographics":
            # 1,9 M filas a cualquier escala: se conservan las 20 000 primeras y todas las referidas.
            usadas = " UNION ".join(
                f"SELECT {c} FROM {x}"
                for x, c in con.execute(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE column_name LIKE '%cdemo_sk'"
                ).fetchall()
            )
            donde = f" WHERE cd_demo_sk <= 20000 OR cd_demo_sk IN ({usadas})"
        if t in HECHOS_DS:
            donde = " USING SAMPLE reservoir(20000 ROWS) REPEATABLE (2026)"
        cur = con.execute(f'SELECT * FROM "{t}"{donde}')
        cab = [d[0] for d in cur.description]
        filas = [[celda(v) for v in f] for f in cur.fetchall()]
        if filas:
            tablas.append(Table(f"{t}.csv", cab, filas))
    return tablas, (verdad_tpch() if nombre == "tpch" else verdad_tpcds(tablas))


def verdad_tpch() -> Verdad:
    """Claves foráneas de la especificación TPC-H (§1.4.2). La compuesta de lineitem a partsupp se
    descompone; part y supplier son equivalentes porque partsupp las hereda de ellas."""
    v = {
        ("nation", "n_regionkey"): {"region"},
        ("supplier", "s_nationkey"): {"nation"},
        ("customer", "c_nationkey"): {"nation"},
        ("partsupp", "ps_partkey"): {"part"},
        ("partsupp", "ps_suppkey"): {"supplier"},
        ("orders", "o_custkey"): {"customer"},
        ("lineitem", "l_orderkey"): {"orders"},
        ("lineitem", "l_partkey"): {"partsupp", "part"},
        ("lineitem", "l_suppkey"): {"partsupp", "supplier"},
    }
    return {(f"{t}.csv", c): {f"{r}.csv" for r in rs} for (t, c), rs in v.items()}


SUFIJOS = {
    "date_sk": "date_dim",
    "time_sk": "time_dim",
    "item_sk": "item",
    "customer_sk": "customer",
    "cdemo_sk": "customer_demographics",
    "hdemo_sk": "household_demographics",
    "addr_sk": "customer_address",
    "store_sk": "store",
    "promo_sk": "promotion",
    "call_center_sk": "call_center",
    "catalog_page_sk": "catalog_page",
    "ship_mode_sk": "ship_mode",
    "warehouse_sk": "warehouse",
    "web_site_sk": "web_site",
    "web_page_sk": "web_page",
    "reason_sk": "reason",
    "income_band_sk": "income_band",
}
CLAVES_DS = {
    "date_dim": "d_date_sk", "time_dim": "t_time_sk", "item": "i_item_sk",
    "customer": "c_customer_sk", "customer_demographics": "cd_demo_sk",
    "household_demographics": "hd_demo_sk", "customer_address": "ca_address_sk",
    "store": "s_store_sk", "promotion": "p_promo_sk", "call_center": "cc_call_center_sk",
    "catalog_page": "cp_catalog_page_sk", "ship_mode": "sm_ship_mode_sk",
    "warehouse": "w_warehouse_sk", "web_site": "web_site_sk", "web_page": "wp_web_page_sk",
    "reason": "r_reason_sk", "income_band": "ib_income_band_sk",
}  # fmt: skip


def verdad_tpcds(tablas: list[Table]) -> Verdad:
    """La especificación nombra cada clave foránea con el sufijo de la tabla a la que apunta."""
    v: Verdad = {}
    for t in tablas:
        nombre = t.label[:-4]
        for c in t.headers:
            if c == CLAVES_DS.get(nombre) or not c.endswith("_sk"):
                continue
            destino = [r for s, r in SUFIJOS.items() if c.endswith("_" + s) or c == s]
            assert destino, (nombre, c)
            v[(t.label, c)] = {f"{destino[0]}.csv"}
    for t, c, r in (
        ("store_returns", "sr_ticket_number", "store_sales"),
        ("catalog_returns", "cr_order_number", "catalog_sales"),
        ("web_returns", "wr_order_number", "web_sales"),
    ):
        v[(f"{t}.csv", c)] = {f"{r}.csv"}
    return v


def de_chinook(carpeta: Path) -> tuple[list[Table], Verdad]:
    con = sqlite3.connect(carpeta / "chinook.sqlite")
    tablas, v = [], {}
    for (t,) in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite%'"
    ):
        cur = con.execute(f'SELECT * FROM "{t}"')
        tablas.append(
            Table(
                f"{t}.csv",
                [d[0] for d in cur.description],
                [[celda(x) for x in f] for f in cur],
            )
        )
        for fk in con.execute(f'PRAGMA foreign_key_list("{t}")'):
            v[(f"{t}.csv", fk[3])] = {f"{fk[2]}.csv"}
    return tablas, v


def de_northwind(carpeta: Path) -> tuple[list[Table], Verdad]:
    """Del guion oficial de Microsoft: CREATE TABLE, INSERT y FOREIGN KEY."""
    crudo = (carpeta / "instnwnd.sql").read_bytes()
    sql = crudo.decode(
        "utf-16" if crudo[:2] in (b"\xff\xfe", b"\xfe\xff") else "latin-1"
    )
    columnas: dict[str, list[str]] = {}
    identidad: dict[str, str] = {}
    v: Verdad = {}
    fk = re.compile(
        r'FOREIGN KEY\s*\(\s*["\[]?(\w+)["\]]?\s*\)\s*REFERENCES\s+(?:"?dbo"?\.|\[dbo\]\.)?["\[]([\w ]+)["\]]',
        re.IGNORECASE,
    )
    for m in re.finditer(
        r'CREATE TABLE\s+(?:\[dbo\]\.|"?dbo"?\.)?["\[]([\w ]+)["\]]\s*\((.*?)\n\)?\s*GO\b',
        sql,
        re.DOTALL | re.IGNORECASE,
    ):
        cols = []
        for linea in m[2].splitlines():
            c = re.match(r'\s*["\[](\w+)["\]]\s+["\[]?(\w+)', linea)
            if c and c[2].upper() not in {"PRIMARY", "FOREIGN", "CHECK", "DEFAULT"}:
                cols.append(c[1])
                if "IDENTITY" in linea.upper():
                    identidad[m[1]] = c[1]
        columnas[m[1]] = cols
        for f in fk.finditer(m[2]):
            v[(f"{m[1]}.csv", f[1])] = {f"{f[2]}.csv"}
    for m in re.finditer(
        r'ALTER TABLE\s+["\[]?(\w+)["\]]?\s+ADD\s+CONSTRAINT(.*?)\bGO\b',
        sql,
        re.DOTALL | re.IGNORECASE,
    ):
        for f in fk.finditer(m[2]):
            v[(f"{m[1]}.csv", f[1])] = {f"{f[2]}.csv"}
    filas: dict[str, list[list[str | None]]] = {t: [] for t in columnas}
    inserta = re.compile(
        r'^\s*INSERT\s+(?:INTO\s+)?["\[]?([\w ]+?)["\]]?\s*(\([^)]*\))?\s*VALUES\s*\(',
        re.IGNORECASE | re.MULTILINE,
    )
    for m in inserta.finditer(sql):
        t = next((x for x in columnas if x.lower() == m[1].strip().lower()), None)
        if t is None:
            continue
        valores = leer_valores(sql, m.end())
        cols = re.findall(r"\w+", m[2]) if m[2] else [c for c in columnas[t]]
        if len(valores) == len(cols) - 1 and t in identidad:
            cols = [c for c in cols if c != identidad[t]]
        fila = dict(zip(cols, valores, strict=True))
        if t in identidad and identidad[t] not in fila:
            fila[identidad[t]] = str(len(filas[t]) + 1)
        filas[t].append([celda(fila.get(c)) for c in columnas[t]])
    return [Table(f"{t}.csv", columnas[t], f) for t, f in filas.items() if f], v


def leer_valores(sql: str, i: int) -> list[str | None]:
    valores: list[str | None] = []
    actual, comillas, hondo = "", False, 0
    texto = False
    while True:
        ch = sql[i]
        if comillas:
            if ch == "'" and sql[i + 1] == "'":
                actual += "'"
                i += 1
            elif ch == "'":
                comillas = False
            else:
                actual += ch
        elif ch == "'":
            comillas, texto = True, True
            actual = "" if actual.strip() in ("", "N") else actual
        elif ch == "(":
            hondo += 1
            actual += ch
        elif ch in ",)" and hondo == 0:
            valor = actual if texto else actual.strip()
            valores.append(None if not texto and valor.upper() == "NULL" else valor)
            actual, texto = "", False
            if ch == ")":
                return valores
        else:
            hondo -= ch == ")"
            actual += ch
        i += 1


def solo_nombre(tablas: list[Table]) -> set[tuple[str, str, str]]:
    return {
        (h.label, c, p.label)
        for p in tablas for k in keys(p) for h in tablas if h is not p
        for c in h.headers if affinity(c, p, p.headers[k])
    }  # fmt: skip


def solo_valores(tablas: list[Table]) -> set[tuple[str, str, str]]:
    conj = {
        t.label: [
            {f[i] for f in t.rows if f[i] is not None} for i in range(len(t.headers))
        ]
        for t in tablas
    }
    clave = {t.label: keys(t) for t in tablas}
    return {
        (h.label, c, p.label)
        for p in tablas for k in clave[p.label] for h in tablas if h is not p
        for i, c in enumerate(h.headers)
        if len(conj[h.label][i]) >= 2 and conj[h.label][i] <= conj[p.label][k]
    }  # fmt: skip


def sin_prefijo(t: Table) -> list[str]:
    pre = {c.split("_", 1)[0] for c in t.headers}
    if len(t.headers) > 1 and len(pre) == 1 and all("_" in c for c in t.headers):
        return [c.split("_", 1)[1] for c in t.headers]
    return list(t.headers)


def regla(
    tablas: list[Table], declaradas: list[Declared]
) -> tuple[set[tuple[str, str, str]], list[str]]:
    rel = candidates(tablas, declaradas)
    return (
        {(r.table, r.column, r.references_table) for r in rel if r.valid},
        [
            f"{r.table}.{r.column} -> {r.references_table}: {r.reason}"
            for r in rel
            if not r.valid
        ],
    )


def medir(hallado: set[tuple[str, str, str]], v: Verdad) -> dict[str, object]:
    buenas = {(t, c) for t, c, r in hallado if r in v.get((t, c), set())}
    malas = sorted(x for x in hallado if x[2] not in v.get((x[0], x[1]), set()))
    vp, fp, fn = len(buenas), len(malas), len(v) - len(buenas)
    p = vp / (vp + fp) if vp + fp else None
    r = vp / len(v)
    return {
        "vp": vp, "fp": fp, "fn": fn, "precision": p, "recall": r,
        "f1": 2 * vp / (2 * vp + fp + fn),
        "falsas": [" -> ".join((f"{a}.{b}", c)) for a, b, c in malas][:25],
        "faltan": [f"{a}.{b}" for a, b in sorted(set(v) - buenas)][:120],
    }  # fmt: skip


def main() -> None:
    base, carpeta = sys.argv[1], Path(sys.argv[2])
    tablas, v = (
        de_duckdb(base)
        if base in SF
        else de_northwind(carpeta)
        if base == "northwind"
        else de_chinook(carpeta)
    )
    por = {t.label: t for t in tablas}
    v = {k: r for k, r in v.items() if k[0] in por}
    declaradas = []
    for (t, c), destinos in v.items():
        destino = por.get(min(destinos, key=lambda d: (d == "partsupp.csv", d)))
        if destino is None:
            continue
        ks = keys(destino)
        if ks:
            declaradas.append(Declared(t, c, destino.label, destino.headers[ks[0]]))
    inicio = time.perf_counter()
    sistema, descartadas = regla(tablas, [])
    segundos = time.perf_counter() - inicio
    pelado, _ = regla([Table(t.label, sin_prefijo(t), t.rows) for t in tablas], [])
    original = {
        (t.label, n): c
        for t in tablas
        for n, c in zip(sin_prefijo(t), t.headers, strict=True)
    }
    res = {
        "base": base, "escala": SF.get(base), "tablas": len(tablas),
        "columnas": sum(len(t.headers) for t in tablas), "filas": sum(len(t.rows) for t in tablas),
        "relaciones_verdaderas": len(v), "segundos_regla": round(segundos, 3),
        "metodos": {
            "sistema": medir(sistema, v) | {"descartadas": descartadas[:30]},
            "declaradas": medir(regla(tablas, declaradas)[0], v),
            "solo_nombre": medir(solo_nombre(tablas), v),
            "solo_valores": medir(solo_valores(tablas), v),
            "sin_prefijo": medir({(a, original[a, b], c) for a, b, c in pelado}, v),
        },
    }  # fmt: skip
    (AQUI / "resultados" / f"relaciones_{base}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        base,
        {
            k: res[k]
            for k in (
                "tablas",
                "columnas",
                "filas",
                "relaciones_verdaderas",
                "segundos_regla",
            )
        },
    )
    for m, d in res["metodos"].items():
        print(
            f"  {m:13} VP {d['vp']:3} FP {d['fp']:4} FN {d['fn']:3}  P {d['precision']}  R {d['recall']:.3f}  F1 {d['f1']:.3f}"
        )


if __name__ == "__main__":
    main()
