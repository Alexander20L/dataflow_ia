# CB-06 — Reglas de arquitectura entre módulos

| Campo              | Valor                                                                                     |
| ------------------ | ----------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (estructura interna del código)                                               |
| Técnica            | Pruebas sobre el árbol sintáctico (AST) y oráculo independiente del grafo de dependencias |
| Objeto de prueba   | `apps/api/src/dataflow/modules` (20 módulos, 145 archivos)                                |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                 |
| Resultado          | **PASA**                                                                                  |

## Objetivo

Verificar que el código respeta la arquitectura de monolito modular declarada (CLAUDE.md y ADR): capas
domain → application → infrastructure → presentation, importaciones entre módulos sólo por `public` o
`contracts`, dependencias acíclicas y aislamiento del cálculo, la IA y los lectores de fuentes.

## Diseño

1. **Reglas del proyecto** (`apps/api/tests/test_architecture.py`): 17 pruebas que recorren el AST de
   cada archivo y fallan si encuentran un import prohibido.
2. **Oráculo independiente** (`grafo_dependencias.py`, escrito para esta prueba sin reutilizar el
   código anterior): reconstruye el grafo módulo → módulo con `ast`, busca ciclos con una búsqueda en
   profundidad (DFS) y lista todo import entre módulos que no pase por `public` o `contracts`. Si ambos
   métodos coinciden, el resultado no depende de un único algoritmo.

## Criterios de aceptación

1. Las 17 reglas AST pasan.
2. El oráculo no encuentra ciclos ni imports entre módulos fuera de `public`/`contracts`.

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-06-reglas-de-arquitectura\ejecutar.ps1
```

## Resultados

| #   | Regla (prueba AST)                                               | Resultado |
| --- | ---------------------------------------------------------------- | --------- |
| 1   | domain y application no importan infrastructure                  | PASA      |
| 2   | entre módulos sólo se importa `public` o `contracts`             | PASA      |
| 3   | las dependencias entre módulos de negocio son acíclicas          | PASA      |
| 4   | executions sólo depende de puertos, no de módulos de operaciones | PASA      |
| 5   | planning no importa implementaciones de operaciones              | PASA      |
| 6   | el cómputo de cleaning no accede a la base de datos              | PASA      |
| 7   | el cómputo de analytics no accede a la base de datos             | PASA      |
| 8   | dashboards sólo depende de sus puertos                           | PASA      |
| 9   | el pipeline de políticas retirado no vuelve                      | PASA      |
| 10  | la detección de contextos es pura                                | PASA      |
| 11  | copilot sólo depende de sus puertos y del puerto de IA           | PASA      |
| 12  | el SDK del proveedor de IA sólo vive en su adaptador             | PASA      |
| 13  | dashboards y reports sólo conservan sus tablas                   | PASA      |
| 14  | los lectores de fuentes sólo corren en el subproceso de ingesta  | PASA      |
| 15  | la regla de destinos de bases sólo usa la biblioteca estándar    | PASA      |
| 16  | delivery sólo reordena resultados publicados                     | PASA      |
| 17  | la inspección diagnostica sin IA ni base de datos en su motor    | PASA      |

**Oráculo independiente**

| Métrica                                 | Valor                                                                            |
| --------------------------------------- | -------------------------------------------------------------------------------- |
| Archivos analizados / módulos           | 145 / 20                                                                         |
| Dependencias distintas entre módulos    | 39 (96 sentencias import)                                                        |
| Ciclos encontrados                      | 0                                                                                |
| Imports fuera de `public` o `contracts` | 0                                                                                |
| Módulos que no dependen de otros        | audit, comprehension, copilot, curation, dashboards, datasets, identity, reports |

El grafo completo está en `evidencias/grafo.mmd` (Mermaid) y `evidencias/dependencias.csv`.

## Conclusión

La arquitectura declarada se cumple: ninguna regla falla y un segundo método, independiente, confirma
que el grafo de módulos es acíclico y que sólo se comunican por sus contratos públicos.

## Evidencias

| Archivo                                  | Contenido                                     |
| ---------------------------------------- | --------------------------------------------- |
| `evidencias/entorno.json`                | Commit, versiones, equipo y fecha             |
| `evidencias/pytest-arquitectura.txt`     | Salida completa de pytest (-v)                |
| `evidencias/junit-arquitectura.xml`      | Resultado por regla en formato JUnit          |
| `evidencias/oraculo.txt`, `oraculo.json` | Salida del oráculo                            |
| `evidencias/dependencias.csv`            | Aristas módulo → módulo con número de imports |
| `evidencias/violaciones.csv`             | Imports fuera de `public`/`contracts` (vacío) |
| `evidencias/grafo.mmd`                   | Grafo de dependencias en Mermaid              |
| `resultados.csv`                         | Resultado y tiempo de cada regla              |
| `metricas.json`                          | Resumen y veredicto                           |
