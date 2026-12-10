# CB-07 — Pruebas de mutación

| Campo              | Valor                                                                                                    |
| ------------------ | -------------------------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (dinámica)                                                                                   |
| Técnica            | Pruebas de mutación: se introducen errores pequeños en el código y se mide si las pruebas los detectan   |
| Herramienta        | `mutar.py`, escrita para esta prueba (mutmut no funciona en Windows; no añade dependencias)              |
| Objeto de prueba   | 8 funciones de `platform/destinations.py`, `platform/canonical.py` y `modules/exploration/statistics.py` |
| Pruebas evaluadas  | las de CB-02 (`canonical`), CB-03 (destinos) y CB-04 (estadística)                                       |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                               |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                                |
| Resultado          | **PASA** — 142 mutantes; 133 detectados; los 9 restantes son equivalentes (puntuación efectiva 100 %)    |

## Objetivo

La cobertura dice qué líneas se ejecutan, no si las pruebas comprobarían un error en ellas. La
mutación mide la **capacidad de detección** de las pruebas: si al cambiar `<` por `<=` ninguna prueba
falla, ese cambio (un error plausible) pasaría inadvertido.

## Cómo funciona `mutar.py`

1. Analiza el AST de cada módulo y, dentro de las funciones objetivo, enumera cada punto de mutación:
   operador relacional (`<` ↔ `<=`, `==` ↔ `!=`, `in` ↔ `not in`…), lógico (`and` ↔ `or`),
   aritmético (`+` ↔ `-`, `*` ↔ `/`…), constante numérica (c → c + 1), constante booleana y
   eliminación de `not`.
2. Para cada mutante (un solo cambio) genera el código y lo inyecta en `sys.modules` mediante un plugin
   de pytest (`inyectar_mutante.py`), sin tocar los archivos del repositorio.
3. Ejecuta las pruebas: si alguna falla, el mutante está **muerto** (detectado); si todas pasan,
   **sobrevive**. Antes comprueba que las pruebas pasan con el código original.
4. Cada sobreviviente se analiza a mano: o es **equivalente** (no puede cambiar ningún resultado) o
   revela un **hueco** en las pruebas.

Puntuación de mutación = muertos / (mutantes − equivalentes).

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-07-pruebas-de-mutacion\ejecutar.ps1
```

Duración en el equipo de prueba: 371 s (142 ejecuciones de pytest).

## Resultados

| Módulo                              | Mutantes | Muertos | Sobrevivientes | Equivalentes | Puntuación efectiva |
| ----------------------------------- | -------- | ------- | -------------- | ------------ | ------------------- |
| `platform/canonical.py`             | 18       | 18      | 0              | 0            | 100 %               |
| `platform/destinations.py`          | 28       | 25      | 3              | 3            | 100 %               |
| `modules/exploration/statistics.py` | 96       | 90      | 6              | 6            | 100 %               |
| **Total**                           | **142**  | **133** | **9**          | **9**        | **100 %**           |

### Primera ejecución: dos huecos reales

La primera ejecución dejó **11** sobrevivientes. Dos no eran equivalentes y revelaron casos que faltaban
en las pruebas de CB-03 y CB-04:

| Mutante            | Cambio                                                  | Qué habría pasado inadvertido                                                                              | Caso añadido                                                   |
| ------------------ | ------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `destinations-017` | `is_denied`: `c.version == n.version and c in n` → `or` | Con cualquier red denegada configurada, **toda** dirección pública de la misma versión se habría rechazado | CB-03 E8: `8.8.8.8` con `10.9.0.0/16` denegada debe permitirse |
| `statistics-015`   | `chi_square`: `a + b > 0` → `a + b > 1`                 | Las filas con un único registro se habrían descartado del χ²                                               | CB-04: `[(1,0),(0,1)]` → χ² = 2                                |

Con esos dos casos, la segunda ejecución (la registrada en `evidencias/`) los detecta.

### Los 9 sobrevivientes equivalentes

Detalle y justificación en `sobrevivientes-analizados.csv`. En resumen: inicializaciones que siempre se
sobrescriben (`[0.0] * n`), `split("%", 1)` frente a `split("%", 2)` cuando sólo se usa el primer
trozo, `zip(strict=…)` con listas de igual longitud, cotas que el valor nunca alcanza en
`benjamini_hochberg` y una rama de 6to4 cuyo resultado `is_public` ya rechaza.

## Conclusión

Las pruebas de caja blanca detectan el 100 % de los mutantes no equivalentes. La técnica, además,
encontró dos casos que faltaban (uno de ellos de seguridad: la lista de redes denegadas), que se
añadieron.

## Evidencias

| Archivo                            | Contenido                                              |
| ---------------------------------- | ------------------------------------------------------ |
| `mutar.py`, `inyectar_mutante.py`  | Herramienta de mutación y plugin de inyección          |
| `evidencias/entorno.json`          | Commit, versiones, equipo y fecha                      |
| `evidencias/mutacion.txt`          | Salida de la ejecución, mutante por mutante            |
| `evidencias/mutantes.csv`          | Los 142 mutantes con línea, cambio, resultado y tiempo |
| `evidencias/resumen-mutacion.json` | Puntuación por módulo                                  |
| `sobrevivientes-analizados.csv`    | Clasificación y justificación de cada sobreviviente    |
| `metricas.json`                    | Resumen y veredicto                                    |
