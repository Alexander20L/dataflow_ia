"""Experimento D: validez de los hallazgos de la investigación con efectos plantados.

Cada dataset tiene cuatro dimensiones y dos medidas. En las condiciones con efecto, la medida
«ventas» depende de UNA dimensión elegida al azar: el primer grupo se desplaza d desviaciones
estándar (d de Cohen 0,2 / 0,5 / 0,8). En la condición nula ninguna dimensión influye.

- Sensibilidad: proporción de datasets con efecto en los que la investigación marca como
  «relevante» un resultado que cruza «ventas» con la dimensión del efecto.
- Falsos positivos: resultados «relevantes» que cruzan una medida con una dimensión sin
  efecto (o cualquier dimensión en la condición nula), sobre las hipótesis evaluadas.
"""

import random

from comun import Cuenta, guardar

N = 2000
POR_CONDICION = 20
DESDE = 0  # medición completa en la 0.48.2
CONDICIONES = [("nula", 0.0), ("pequeño", 0.2), ("mediano", 0.5), ("grande", 0.8)]
DIMENSIONES = {
    "region": ["Norte", "Sur", "Este", "Oeste"],
    "canal": ["Tienda", "Web", "App"],
    "segmento": ["Hogar", "Empresa", "Gobierno", "Educación", "Salud"],
    "turno": ["Mañana", "Tarde", "Noche", "Madrugada"],
}


def dataset(d: float, semilla: int) -> tuple[bytes, str | None]:
    rng = random.Random(semilla)
    efecto = rng.choice(list(DIMENSIONES)) if d > 0 else None
    lineas = ["id_operacion,fecha," + ",".join(DIMENSIONES) + ",ventas,unidades"]
    for i in range(1, N + 1):
        valores = {k: rng.choice(v) for k, v in DIMENSIONES.items()}
        ventas = rng.gauss(500, 100)
        if efecto and valores[efecto] == DIMENSIONES[efecto][0]:
            ventas += d * 100
        unidades = max(1, round(rng.gauss(20, 5)))
        lineas.append(
            f"{i},2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d},"
            + ",".join(valores.values())
            + f",{ventas:.2f},{unidades}"
        )
    return ("\n".join(lineas) + "\n").encode(), efecto


import json
from comun import OUT
cuenta = Cuenta("Hallazgos 2")
corridas = []
for nombre, d in CONDICIONES:
    for k in range(DESDE, POR_CONDICION):
        data, efecto = dataset(d, 7000 + 100 * k + int(d * 10))
        pid = cuenta.proyecto(f"D {nombre} {k + 1}")
        vid = cuenta.subir(pid, f"operaciones_{nombre}_{k + 1}.csv", data)
        cuenta.esperar(vid)
        exp = cuenta.get(f"/versions/{vid}/exploration")["exploration"]
        hipotesis = []
        for nodo in exp["nodes"]:
            if nodo.get("status") != "computed":
                continue
            q = nodo.get("query") or {}
            dims = [x for x in (q.get("dimensions") or []) if x in DIMENSIONES]
            if not dims:
                continue
            hipotesis.append({
                "medida": q.get("measure"), "dimensiones": dims, "tipo": q.get("kind"),
                "clase": nodo.get("classification"),
                "plantado": bool(efecto) and efecto in dims and q.get("measure") == "ventas",
            })
        detectado = any(h["plantado"] and h["clase"] == "relevant" for h in hipotesis)
        falsos = [h for h in hipotesis if not h["plantado"] and h["clase"] == "relevant"]
        sin_efecto = [h for h in hipotesis if not h["plantado"]]
        corridas.append({"condicion": nombre, "d": d, "rep": k + 1, "efecto_en": efecto,
                         "detectado": detectado, "hipotesis": hipotesis,
                         "falsos_positivos": len(falsos), "hipotesis_sin_efecto": len(sin_efecto),
                         "evaluo_plantado": any(h["plantado"] for h in hipotesis)})
        print(f"{nombre:<8} {k + 1}: efecto={efecto} detectado={detectado} "
              f"evaluó={any(h['plantado'] for h in hipotesis)} FP={len(falsos)}/{len(sin_efecto)} "
              f"hipótesis={len(hipotesis)}", flush=True)
        guardar("expD_hallazgos.json", corridas)
