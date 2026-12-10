# CB-08 — Pruebas basadas en propiedades

| Campo              | Valor                                                                                          |
| ------------------ | ---------------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (dinámica)                                                                         |
| Técnica            | Pruebas basadas en propiedades (_property-based testing_) con generación de entradas           |
| Herramienta        | Hypothesis 6.140.2, perfil `calidad`: 300 ejemplos por propiedad, semilla fija (`derandomize`) |
| Objeto de prueba   | hash canónico, formato de números, estadística y detección de relaciones                       |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                     |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                      |
| Resultado          | **PASA** — 12/12 propiedades; 3 600 ejemplos generados, 0 contraejemplos                       |

## Objetivo

Los casos escritos a mano (CB-02 a CB-04) prueban entradas elegidas; aquí se enuncian **propiedades que
deben cumplirse para cualquier entrada válida** (invariantes, simetrías, ida y vuelta) y se deja que
Hypothesis genere cientos de entradas, incluidos extremos (vacíos, cero, valores límite, textos
Unicode). Si una propiedad falla, Hypothesis reduce la entrada al contraejemplo mínimo.

## Propiedades

| ID  | Función              | Propiedad                                                                              | Por qué importa                                          |
| --- | -------------------- | -------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| P01 | `canonical`          | El resultado es JSON válido y `json.loads(canonical(x)) == x`                          | La serialización no pierde ni cambia datos               |
| P02 | `canonical`          | El orden de las claves de un diccionario no cambia el resultado                        | El mismo efecto da siempre el mismo hash                 |
| P03 | `digest`             | Mismo hash ⇔ misma forma canónica; dominios distintos ⇒ hashes distintos               | Los hashes identifican y no se confunden entre contratos |
| P04 | `canonical_decimal`  | Conserva el valor redondeado a la escala, con esa cantidad de decimales y sin «-0»     | Las celdas decimales se hashean sin perder exactitud     |
| P05 | `format_number`      | Lo que se muestra («1.234,56») se puede leer de vuelta al mismo número                 | Las cifras visibles son exactas                          |
| P06 | `benjamini_hochberg` | q ≥ p, 0 ≤ q ≤ 1 y si pᵢ ≤ pⱼ entonces qᵢ ≤ qⱼ                                         | La corrección nunca vuelve más significativo un hallazgo |
| P07 | `benjamini_hochberg` | Permutar los p permuta los q de la misma forma                                         | El resultado no depende del orden de las investigaciones |
| P08 | `kruskal_wallis`     | El orden de los grupos no cambia H ni los grados de libertad                           | Simetría de la prueba                                    |
| P09 | `kruskal_wallis`     | x → 3x + 7 no cambia H; H ≥ 0 y 0 ≤ p ≤ 1                                              | Es una prueba de rangos: sólo importa el orden           |
| P10 | `chi_square`         | Intercambiar columnas o reordenar filas no cambia χ²; p y V en [0, 1]                  | Simetría de la tabla de contingencia                     |
| P11 | `relate`             | El orden en que se suben las tablas no cambia relaciones, vistas ni la vista principal | El modelo de datos es determinista                       |
| P12 | `relate`             | La vista de hechos tiene exactamente los registros de su tabla de hechos               | Unir tablas nunca duplica ni pierde registros            |

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-08-pruebas-basadas-en-propiedades\ejecutar.ps1
```

La semilla es fija: dos ejecuciones generan los mismos 3 600 ejemplos.

## Resultados

| Propiedad | Ejemplos válidos              | Contraejemplos | Resultado |
| --------- | ----------------------------- | -------------- | --------- |
| P01–P12   | 300 cada una (3 600 en total) | 0              | PASA      |

Los «ejemplos inválidos» que informa Hypothesis (`evidencias/pytest.txt`) son entradas descartadas por
la propia estrategia de generación (p. ej. diccionarios con claves repetidas); no son fallos.

## Conclusión

Las 12 propiedades se cumplen en todas las entradas generadas. En particular, el hash canónico es
estable e inyectivo en la práctica, la corrección de comparaciones múltiples es monótona y acotada, las
pruebas estadísticas son simétricas e invariantes como manda su definición, y la detección de relaciones
no depende del orden de los archivos ni altera el número de registros.

## Evidencias

| Archivo                   | Contenido                                               |
| ------------------------- | ------------------------------------------------------- |
| `test_propiedades.py`     | Las 12 propiedades y sus estrategias de generación      |
| `evidencias/entorno.json` | Commit, versiones, equipo y fecha                       |
| `evidencias/pytest.txt`   | Salida con las estadísticas de Hypothesis por propiedad |
| `evidencias/junit.xml`    | Resultado por propiedad                                 |
| `metricas.json`           | Resumen y veredicto                                     |
