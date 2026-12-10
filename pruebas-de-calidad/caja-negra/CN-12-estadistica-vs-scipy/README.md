# CN-12 — Estadística de la investigación contra SciPy

| Campo              | Valor                                                                                                 |
| ------------------ | ----------------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                            |
| Técnica            | Prueba con oráculo de referencia (SciPy 1.16.2)                                                       |
| Objeto de prueba   | Factores de la pestaña Investigación: `GET /versions/{id}/exploration` (`explore-v4`, `relevance-v3`) |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                            |
| Versión probada    | commit `d903270`                                                                                      |
| Resultado          | **PASA** (133/133 cifras coinciden)                                                                   |

## Objetivo

Comprobar que las pruebas de significancia, los intervalos y la corrección por comparaciones múltiples
que el sistema publica como hallazgos son correctas, comparándolas con una biblioteca estadística de
referencia sobre los mismos datos. CB-04 prueba las funciones por dentro; aquí se prueba lo que ve la
persona.

## Datos

CSV generado con semilla fija (`7`): 800 clientes con `segmento` (A–D, con gasto medio distinto),
`canal` (Web, Tienda, Teléfono, con tasas de baja del 35 %, 15 % y 25 %), `antiguedad_meses`,
`gasto_mensual` y `baja` (Sí/No). Se guarda en `evidencias/entradas/clientes-semilla.csv`.

## Qué se compara

| #   | Cifra publicada                                                                                      | Referencia SciPy                                                |
| --- | ---------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| 1   | filas y casos «Sí» por grupo                                                                         | recuento propio sobre el CSV                                    |
| 2   | chi², gl, p y V de Cramér (objetivo `baja`)                                                          | `chi2_contingency(correction=False)`, `contingency.association` |
| 3   | intervalos de Wilson al 95 % de cada tasa                                                            | `binomtest(k, n).proportion_ci(method="wilson")`                |
| 4   | H, gl, p y ε² de Kruskal-Wallis (objetivo `gasto_mensual`, elegido con `POST /comprehension/target`) | `kruskal` (corrige empates); ε² = H / (n − 1)                   |
| 5   | promedio e intervalo t al 95 % de cada grupo                                                         | `t.interval(0.95, n−1, media, sem)`                             |
| 6   | valores q de Benjamini-Hochberg de cada familia                                                      | `false_discovery_control(method="bh")`                          |

Sólo entran en las pruebas los grupos con al menos 10 registros (lo declara el método publicado).
Tolerancia: media unidad del último decimal publicado.

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-12-estadistica-vs-scipy\ejecutar.ps1
```

Las dos investigaciones completas (objetivo `baja` y objetivo `gasto_mensual`) quedan en `evidencias/`.

## Resultados

| Bloque                                           | Pruebas                               | Cifras comparadas | Coinciden |
| ------------------------------------------------ | ------------------------------------- | ----------------- | --------- |
| Recuentos, chi² y Wilson (objetivo `baja`)       | 5                                     | 72                | 72        |
| Kruskal-Wallis, promedios y t (objetivo `gasto`) | 3 verificables (+2 no reconstruibles) | 51                | 51        |
| Benjamini-Hochberg (dos familias)                | 10 q                                  | 10                | 10        |
| **Total**                                        |                                       | **133**           | **133**   |

Ejemplos: canal × baja: χ² = 17,3896, gl = 2, p = 0,000167, q = 0,000835, V = 0,1474 (SciPy igual).
Segmento C: promedio 90,4967 con IC t [86,969086; 94,024314] (SciPy igual).

Dos pruebas de Kruskal-Wallis usan variables derivadas («cuartil de cliente», «cuartil de
antiguedad_meses»); sus grupos no se pueden reconstruir exactamente desde fuera y figuran como
informativas en `resultados.csv`.

## Hallazgos

- Todas las cifras estadísticas coinciden con SciPy, también la corrección por empates de
  Kruskal-Wallis y la corrección de Benjamini-Hochberg (calculada con los p sin redondear).
- **Criterio analítico (observado)**: la investigación crea la variable derivada «cuartil de
  cliente» a partir de `cliente`, que es un identificador correlativo (1 a 800), y la usa como factor
  de `baja` y de `gasto_mensual`. Partir un identificador en cuartiles no tiene significado de negocio;
  aquí el resultado no es significativo (q = 0,92), pero gasta parte del presupuesto de la
  investigación. Se recomienda excluir las columnas de identificador de las variables derivadas.

## Conclusión

La estadística que la investigación publica es exacta respecto de la referencia. La prueba **pasa**,
con una observación de criterio analítico sobre las variables derivadas de identificadores.
