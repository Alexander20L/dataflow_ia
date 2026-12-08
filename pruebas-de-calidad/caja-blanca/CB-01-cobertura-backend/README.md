# CB-01 — Cobertura de sentencias y de ramas del backend

| Campo              | Valor                                                                              |
| ------------------ | ---------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (dinámica: se mide qué partes del código ejecutan las pruebas)         |
| Técnica            | Cobertura de sentencias y de ramas (decisiones) con coverage.py                    |
| Objeto de prueba   | Paquete `dataflow` del backend (`apps/api/src/dataflow`, 201 archivos)             |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                         |
| Versión probada    | commit `d903270` (rama `develop`, igual en contenido a `main`)                     |
| Resultado          | **PASA**                                                                           |

## Objetivo

Medir qué proporción de las sentencias y de las ramas (cada salida verdadera/falsa de un `if`, `while`,
`for`, `match`…) del backend ejecuta la batería de pruebas automatizadas del proyecto, e identificar los
archivos y módulos menos probados.

## Herramientas

| Herramienta | Versión | Uso                                                               |
| ----------- | ------- | ----------------------------------------------------------------- |
| pytest      | 9.x     | Batería de pruebas del proyecto (`apps/api/tests`, 834 pruebas)   |
| coverage.py | 7.10.7  | Medición con `branch = True` (`.coveragerc` de esta carpeta)      |
| PostgreSQL  | 17      | Base real de las pruebas (esquema temporal por ejecución)         |

## Criterios de aceptación

1. La batería termina sin pruebas fallidas ni errores.
2. Cobertura de sentencias ≥ 80 % y cobertura de ramas ≥ 70 % (umbrales habituales para código de
   negocio; si no se alcanzan, el resultado es OBSERVADO).

## Procedimiento (replicar)

Requisitos: entorno de calidad (`../../README.md`) y PostgreSQL en marcha
(`docker compose -f infrastructure/compose/compose.yaml up -d postgres`). No deben estar definidas
`DATAFLOW_AI_PROVIDER` ni `DATAFLOW_EMAIL_PROVIDER` (el `conftest` del proyecto las fija; `entorno.ps1`
las retira de la sesión).

```powershell
.\pruebas-de-calidad\caja-blanca\CB-01-cobertura-backend\ejecutar.ps1
```

Dura unos 21 minutos. Deja en `evidencias/` la salida de pytest (`pytest.txt`, `junit-pytest.xml`) y de
coverage (`coverage-report.txt`, `coverage.json`, `coverage.xml`); `resumir.py` genera
`cobertura-por-archivo.csv`, `cobertura-por-modulo.csv` y `metricas.json`.

## Resultados

| Métrica                        | Valor                                | Criterio |
| ------------------------------ | ------------------------------------ | -------- |
| Pruebas ejecutadas             | 834 (833 pasan, 1 omitida, 0 fallan) | Cumple   |
| Sentencias cubiertas           | 19 236 de 20 743 → **92,73 %**       | ≥ 80 %   |
| Ramas cubiertas                | 4 545 de 5 604 → **81,10 %**         | ≥ 70 %   |
| Cobertura combinada            | 90,26 %                              | —        |
| Archivos con menos del 60 %    | 5 de 201                             | —        |

La prueba omitida es `tests/ai/test_ai_live.py`, que sólo corre con una clave real de IA
(`DATAFLOW_AI_LIVE_TESTS=1`).

**Por módulo** (extracto de `cobertura-por-modulo.csv`):

| Módulo        | Sentencias | Ramas   | Módulo        | Sentencias | Ramas   |
| ------------- | ---------- | ------- | ------------- | ---------- | ------- |
| quality       | 98,10 %    | 92,11 % | analytics     | 94,89 %    | 84,52 % |
| identity      | 97,69 %    | 87,88 % | exploration   | 93,16 %    | 82,02 % |
| inspection    | 97,03 %    | 87,50 % | copilot       | 91,32 %    | 63,04 % |
| delivery      | 96,68 %    | 86,05 % | ingestion     | 87,39 %    | 74,19 % |
| comprehension | 95,88 %    | 87,34 % | bootstrap     | 87,03 %    | 66,25 % |
| platform      | 96,57 %    | 94,74 % | integrations  | 83,41 %    | 73,80 % |

**Archivos menos cubiertos:**

| Archivo                                      | Cobertura | Motivo                                                       |
| -------------------------------------------- | --------- | ------------------------------------------------------------ |
| `modules/ingestion/processor.py`             | 34,35 %   | Corre en el subproceso aislado de ingesta (ver limitación)   |
| `bootstrap/investigation_job.py`             | 34,50 %   | Seguimiento de la Fase 16, retirado de las cargas nuevas     |
| `integrations/sources/postgresql_reader.py`  | 38,99 %   | Subproceso de ingesta y servidor PostgreSQL externo          |
| `modules/copilot/investigation.py`           | 53,52 %   | Misma razón que `investigation_job.py`                       |
| `integrations/ai/anthropic_provider.py`      | 55,22 %   | Sólo se ejercita con la clave real (prueba en vivo omitida)  |

## Hallazgos

- La batería completa pasa y los dos umbrales se superan con margen (+12,7 y +11,1 puntos).
- Las ramas de `bootstrap` (66,25 %) y `copilot` (63,04 %) quedan por debajo del 70 % por módulo: son
  los caminos de error de los trabajos de fondo (plazos, reintentos, IA no disponible) y las
  respuestas inválidas del modelo. Son los primeros candidatos para nuevas pruebas.
- **Limitación de la medición**: la lectura de archivos corre en un subproceso aislado
  (`run_isolated`, Fase 32A) que coverage.py no instrumenta, por lo que `processor.py` y los lectores
  de `integrations/sources` aparecen menos cubiertos de lo que realmente se ejecutan. Su comportamiento
  se comprueba desde fuera en CN-01, CN-08, CN-09 y CN-11.

## Conclusión

Las pruebas del proyecto ejecutan el 92,73 % de las sentencias y el 81,10 % de las ramas del backend,
por encima de los umbrales fijados. La prueba **pasa**; los huecos están localizados (trabajos de
fondo, copiloto y código retirado) y documentados en los CSV de esta carpeta.
