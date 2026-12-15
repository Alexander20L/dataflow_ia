"""Resume CB-10: pruebas de migración del proyecto y verificación independiente."""

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ev = Path(sys.argv[1])
carpeta = ev.parent


def leer(nombre: str) -> str:
    return (ev / nombre).read_text(encoding="utf-8", errors="replace") if (ev / nombre).exists() else ""


def salida(texto: str) -> int | None:
    m = re.search(r"exit=(-?\d+)", texto)
    return int(m.group(1)) if m else None


def duracion(texto: str) -> float | None:
    m = re.search(r"duracion_s=([\d.,]+)", texto)
    return float(m.group(1).replace(",", ".")) if m else None


raiz = ET.parse(ev / "junit-migraciones.xml").getroot()
suite = raiz if raiz.tag == "testsuite" else raiz.find("testsuite")
upgrade, downgrade, check = leer("alembic-upgrade.txt"), leer("alembic-downgrade.txt"), leer("alembic-check.txt")
inmutable = leer("inmutabilidad.txt")
triggers = [l for l in leer("triggers-inmutables.txt").splitlines() if l.strip()]
metricas = {
    "prueba": "CB-10",
    "pruebas_de_migracion": {
        "casos": int(suite.get("tests", 0)), "fallidos": int(suite.get("failures", 0)),
        "errores": int(suite.get("errors", 0)), "archivos": len({c.get("classname") for c in raiz.iter("testcase")}),
    },
    "upgrade_head": {"exit": salida(upgrade), "duracion_s": duracion(upgrade),
                     "revision": leer("alembic-current.txt").strip().splitlines()[-1] if leer("alembic-current.txt").strip() else None},
    "migraciones": len(re.findall(r"->", leer("alembic-history.txt"))),
    "alembic_check": {"exit": salida(check), "sin_diferencias": "No new upgrade operations detected" in check},
    "tablas_tras_upgrade": int(leer("tablas.txt").strip() or 0),
    "tablas_con_trigger_inmutable": len(triggers),
    "inmutabilidad": {
        "update_rechazado": inmutable.count("IMMUTABLE_RECORD") >= 1 and "UPDATE 1" not in inmutable,
        "delete_rechazado": inmutable.count("IMMUTABLE_RECORD") >= 2 and "DELETE 1" not in inmutable,
    },
    "downgrade_base": {"exit": salida(downgrade), "duracion_s": duracion(downgrade),
                       "tablas_restantes": int(leer("tablas-tras-downgrade.txt").strip() or -1)},
}
m = metricas
ok = (
    m["pruebas_de_migracion"]["fallidos"] == 0 and m["pruebas_de_migracion"]["errores"] == 0
    and m["upgrade_head"]["exit"] == 0 and m["alembic_check"]["sin_diferencias"]
    and m["inmutabilidad"]["update_rechazado"] and m["inmutabilidad"]["delete_rechazado"]
    and m["downgrade_base"]["exit"] == 0
)
m["veredicto"] = "PASA" if ok else "OBSERVADO"
(carpeta / "metricas.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(m, ensure_ascii=False, indent=2))
