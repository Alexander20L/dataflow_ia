# Fase 38 — Banco de aciertos del analista

Estado: **implementada** (API 0.47.0, sin migración). Decisión:
[ADR-057](../adr/057-analyst-accuracy-benchmark.md).

## Objetivo

Medir, de punta a punta, si el analista automático encuentra lo que hay en un archivo y si se calla
cuando no hay nada, con archivos cuyos efectos se conocen de antemano. Así cualquier cambio futuro
del análisis se compara con lo mismo, y la evaluación tiene cifras: efectos encontrados y falsas
alarmas.

## Casos

| Caso                       | Lo sembrado                                         | Qué se comprueba                                                    |
| -------------------------- | --------------------------------------------------- | ------------------------------------------------------------------- |
| Factor categórico fuerte   | Área «Ventas»: 40 % de renuncias frente a 10 %      | Objetivo «renuncio»; área relevante; sede y turno no                |
| Escala de 1 a 5            | Satisfacción 1–2: 45 % frente a 6 %                 | Satisfacción relevante; área y cuartiles de salario no              |
| Factor numérico continuo   | La renuncia baja con el salario (45 % → 5 %)        | Cuartiles de salario relevantes; cuartiles de edad no               |
| Ningún efecto              | Todo independiente del abandono                     | Se prueban los factores y ninguno queda relevante                   |
| Grupos pequeños            | 80 oficinas de 6 ventas, sin efecto                 | Ningún promedio por oficina ni la región quedan relevantes          |
| Confusión                  | Sólo el producto influye; el Norte vende zapatillas | Producto relevante; la región se explica por el producto            |
| Serie con un cambio brusco | +50 % en el último trimestre de 24 meses            | Periodo de 24 meses; la comparación de periodos es relevante        |
| Atípicos sembrados         | 5 importes de 5000 entre valores de 100 a 200       | Aviso con esas 5 filas exactas y ninguno en otras columnas          |
| Dos fechas                 | Pedido en 2025, alta del cliente en 2020–2024       | Periodo del pedido; ninguna evolución con la fecha de alta          |
| Clave y referencia         | Clave con 3 repetidos; dos referencias              | Aviso en la clave, no en las referencias                            |
| Columna calculada          | total = cantidad × precio                           | «total» como fórmula; su asociación con sus fuentes no se investiga |
| Datos personales           | Nombre completo, correo y teléfono; 10 % «sin dato» | Las tres columnas personales y fuera de la IA; «sin dato» faltante  |

Cada caso tiene entre 300 y 1 462 filas y se genera con una semilla fija.

## Cómo se ejecuta

- **Sin IA, en cada batería:** `tests/test_analyst_benchmark.py` carga cada caso con el recorrido
  completo (unos 5 s por caso) y falla si una comprobación no se cumple.
- **Con la IA real, a mano:** con la API y el worker en marcha y una cuenta verificada:

  ```powershell
  $env:DATAFLOW_BENCH_EMAIL = "<correo>"
  $env:DATAFLOW_BENCH_PASSWORD = "<contraseña>"
  apps/api/.venv/Scripts/python.exe apps/api/scripts/analyst_benchmark.py --out benchmark
  ```

  El script escribe `banco.md` y `banco.json` tras cada caso, con el marcador, el tiempo, el coste
  de IA y, si una carga no termina, la etapa en la que se quedó. Cada caso gasta como mucho el
  presupuesto de una carga (0,20 USD). Los doce casos consumen buena parte del límite diario de
  tokens de una cuenta (1 000 000 por defecto).

## Resultados

| Pasada                    | Efectos encontrados | Falsas alarmas |
| ------------------------- | ------------------- | -------------- |
| Sin IA, antes de corregir | 14 de 21 (\*)       | 0 de 14        |
| Sin IA, después           | 21 de 21            | 0 de 14        |

(\*) 4 fallos del sistema (3 en el caso de confusión y 1 en el del cambio brusco) y 3 del propio
banco (ver el ADR).

Con la IA real, la primera pasada (7 casos, hasta agotar el presupuesto diario de la cuenta) dio
20 de 22 comprobaciones. Las dos que fallaron eran del caso de confusión y revelaron el tercer
fallo del sistema que se corrige aquí.

## Correcciones

| Regla                            | Antes                                                                            | Ahora                                                                           |
| -------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `investigation-v6` (`explore@6`) | La comparación de periodos se rebajaba si había más de 6 meses fuera de ventanas | Se juzga sobre sus dos ventanas, sin la limitación falsa de registros excluidos |
|                                  | Una propuesta rechazada antes de calcular contaba como explorada                 | Sólo cuentan las preguntas calculadas o pendientes                              |
| `business-comprehension-v8`      | Objetivo por reglas sin devoluciones                                             | «devuelto», «devolución», «reembolso» y sus formas también son un resultado     |

## Implementación

- **Banco:** `apps/api/tests/analyst_benchmark.py` (casos, comprobaciones y marcador),
  `tests/test_analyst_benchmark.py` y `apps/api/scripts/analyst_benchmark.py`.
- **Investigación:**
  - `exploration/plan.py`: `evaluate(..., windows)`;
  - `exploration/investigator.py`: `Investigator(..., version)`, que activa las dos correcciones
    desde la 6;
  - `exploration/contracts.py`, `bootstrap/exploration_job.py` (`VERSION = 6`) y
    `bootstrap/services.py` (`exploration.explore@6`).
- **Comprensión:** `comprehension/domain.py` (`OUTCOME_WORDS_V8`, `analysis_target(...,
vocabulary)`) y `bootstrap/comprehension_job.py` (`RULES = v8`, `LEVELED`).

## Pruebas

- `tests/test_analyst_benchmark.py`: los doce casos, que los generadores son deterministas y el
  marcador.
- `tests/test_phase38_benchmark_fixes.py`:
  - la comparación de periodos por sus ventanas (y las demás consultas como antes);
  - las devoluciones como objetivo sólo desde la v8;
  - una propuesta rechazada antes de calcular no bloquea la misma pregunta desde la v6 (y sí la
    bloqueaba en la v5).

Las pruebas de fases anteriores sólo cambian la versión vigente que comprueban.

## Límites

- Un cambio de nivel a mitad de la serie se ve como una evolución de principio a fin, no como un
  salto en un mes concreto.
- Datos sintéticos y limpios, con un solo tamaño por caso.
