# CB-04 — Pruebas de bucles y de flujo de datos en la estadística

| Campo              | Valor                                                                                                      |
| ------------------ | ---------------------------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (dinámica)                                                                                     |
| Técnica            | Prueba de bucles (simples y anidados, Beizer) y de flujo de datos (pares definición-uso)                   |
| Objeto de prueba   | `modules/exploration/statistics.py`: `benjamini_hochberg`, `chi_square`, `kruskal_wallis`                  |
| Oráculo            | SciPy 1.16.2 (`stats.false_discovery_control`, `stats.chi2_contingency`, `stats.kruskal`) y cálculo a mano |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                                 |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                                  |
| Resultado          | **PASA** — 18/18 casos; 100 % de sentencias y ramas; coincidencia con SciPy a 10⁻⁹                         |

## Objetivo

Las tres funciones están escritas en Python puro (sin SciPy, ADR-047) y deciden qué hallazgos se
publican como significativos. Sus bucles acumulan valores entre iteraciones (rangos, empates, valores
q), justo donde suelen esconderse los errores de «uno de más» o de inicialización. Se prueba cada bucle
en sus casos límite y cada variable que cruza iteraciones desde su definición hasta su uso.

## Estructura de bucles

| Función              | Bucles                                                                                                        | Variables que cruzan iteraciones (DU)                                                                |
| -------------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `benjamini_hochberg` | 1 bucle simple descendente sobre los m valores ordenados                                                      | `previous`: def. inicial 1.0 → uso en la 1.ª vuelta; def. en la vuelta i → uso en la i+1 (monotonía) |
| `chi_square`         | filtrado de filas; bucle por fila con bucle interno de 2 vueltas                                              | `statistic`: acumulado → uso en p y en V de Cramér                                                   |
| `kruskal_wallis`     | `while` externo por bloques de valores; `while` interno que alarga un empate; `for` que asigna el rango medio | `ties`: acumulado → uso en `correction`; `correction` → uso en la guarda `<= 0` y en H               |

## Casos (bucles)

| Caso                | Bucle y vueltas                         | Entrada                          | Esperado (fuente)                                                                             | Obtenido |
| ------------------- | --------------------------------------- | -------------------------------- | --------------------------------------------------------------------------------------------- | -------- |
| BH_L0               | 0 vueltas                               | `[]`                             | `[]`                                                                                          | PASA     |
| BH_L1               | 1 vuelta                                | `[0.03]`                         | `[0.03]` (q = p con m = 1)                                                                    | PASA     |
| BH_L2               | 2 vueltas                               | `[0.04, 0.01]`                   | `[0.04, 0.02]` (a mano)                                                                       | PASA     |
| BH_Ln               | n = 10 vueltas                          | 10 valores p                     | igual a SciPy                                                                                 | PASA     |
| CHI_L0              | externo 0 vueltas / fila vacía filtrada | `[]`; `[(3,2),(0,0)]`            | `None`                                                                                        | PASA     |
| CHI_sin_variación   | sin casos o todos casos                 | `[(0,5),(0,7)]`; `[(5,0),(7,0)]` | `None`                                                                                        | PASA     |
| CHI_L2              | 2 filas                                 | `[(10,20),(30,40)]`              | χ², p y V de Cramér de SciPy                                                                  | PASA     |
| CHI_Ln              | 5 filas                                 | tabla 5 × 2                      | igual a SciPy (gl = 4)                                                                        | PASA     |
| CHI_una_observación | filas con un solo registro              | `[(1,0),(0,1)]`                  | χ² = 2 (a mano) = SciPy. Añadido tras CB-07: mata al mutante `statistics-015` (`> 0` → `> 1`) | PASA     |
| CHI_fila_vacía      | fila `(0,0)` en medio                   | con y sin la fila                | mismo resultado                                                                               | PASA     |
| KW_<2 grupos        | externo sin datos                       | `[]`, `[[1,2]]`, `[[],[1,2]]`    | `None`                                                                                        | PASA     |
| KW_interno_0        | interno 0 vueltas (sin empates)         | `[[1,2,3],[4,5,6]]`              | H = 27/7 (a mano) = SciPy                                                                     | PASA     |
| KW_interno_1        | interno 1 vuelta (empate doble)         | `[[1,2,2],[3,4,5]]`              | igual a SciPy                                                                                 | PASA     |
| KW_interno_n        | interno varias vueltas (empates de 3)   | 3 grupos de 4                    | igual a SciPy (gl = 2)                                                                        | PASA     |
| KW_Ln               | típico                                  | 3 grupos (18 valores)            | H, p y ε² de SciPy                                                                            | PASA     |

## Casos (flujo de datos)

| Caso               | Par DU recorrido                                 | Entrada                  | Esperado                  | Obtenido |
| ------------------ | ------------------------------------------------ | ------------------------ | ------------------------- | -------- |
| BH_DU_monotonía    | `previous` (def. en la vuelta i → uso en la i+1) | `[0.05, 0.049, 0.048]`   | todos 0.05 (= SciPy)      | PASA     |
| BH_DU_tope         | `value` → `min(1.0, value)`                      | `[0.9, 0.95]`; `[1,1,1]` | `[0.95, 0.95]`; `[1,1,1]` | PASA     |
| KW_DU_correction_0 | `ties` → `correction = 0` → guarda               | `[[5,5],[5,5,5]]`        | `None`                    | PASA     |

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-04-bucles-y-flujo-de-datos\ejecutar.ps1
```

## Resultados y métricas

| Función              | Sentencias    | Ramas         |
| -------------------- | ------------- | ------------- |
| `benjamini_hochberg` | 9/9 (100 %)   | 2/2 (100 %)   |
| `chi_square`         | 15/15 (100 %) | 8/8 (100 %)   |
| `kruskal_wallis`     | 28/28 (100 %) | 12/12 (100 %) |

18 casos, 18 pasan. Diferencia máxima con SciPy: tolerancia relativa 10⁻⁹ en el estadístico y 10⁻⁷ en
el valor p (el valor p se calcula con funciones gamma incompletas propias, no con SciPy).

## Conclusión

Los bucles se comportan correctamente con 0, 1, 2 y n iteraciones y con empates de cualquier longitud;
las variables acumuladas se inicializan y usan bien, y los resultados coinciden con una implementación
de referencia independiente.

## Evidencias

| Archivo                              | Contenido                                |
| ------------------------------------ | ---------------------------------------- |
| `test_bucles.py`                     | Los 18 casos                             |
| `evidencias/entorno.json`            | Commit, versiones, equipo y fecha        |
| `evidencias/pytest.txt`, `junit.xml` | Salida de la ejecución caso por caso     |
| `evidencias/coverage.json`           | Cobertura completa de la ejecución       |
| `evidencias/cobertura-funciones.txt` | Cobertura de las 3 funciones             |
| `cobertura-funciones.csv`            | Sentencias y ramas cubiertas por función |
| `metricas.json`                      | Resumen y veredicto                      |
