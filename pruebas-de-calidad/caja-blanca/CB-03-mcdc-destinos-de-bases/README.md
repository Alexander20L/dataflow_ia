# CB-03 — MC/DC de la regla de destinos de bases de datos

| Campo              | Valor                                                                                                                      |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (dinámica)                                                                                                     |
| Técnica            | Cobertura de condición/decisión modificada (MC/DC)                                                                         |
| Objeto de prueba   | `platform/destinations.py`: `decide`, `is_public`, `is_denied`, `embedded_ipv4` (regla `database-destination-v1`, ADR-050) |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                                                 |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                                                  |
| Resultado          | **PASA** — 28/28 casos; MC/DC completo; 100 % de sentencias y ramas en las 4 funciones                                     |

## Objetivo

La regla decide a qué servidor de base de datos puede conectarse DataFlow; un error abriría la puerta a
ataques SSRF (llegar a la red interna, a la propia base o a los metadatos de la nube). Por eso se exige
el criterio MC/DC, el de software crítico: cada condición de cada decisión debe cambiar el resultado por
sí sola, con las demás fijas.

## Decisiones y condiciones

| Decisión | Expresión                                                                | Condiciones                                        |
| -------- | ------------------------------------------------------------------------ | -------------------------------------------------- |
| A        | `policy.enabled` = `public OR any(lista no vacía)`                       | A1 `public`, A2 hay servidores en la lista         |
| B        | `policy.listed(server)` y, dentro, `addresses` no vacío                  | B1 servidor en la lista, B2 hay direcciones        |
| C        | `not policy.public`                                                      | C1 `public`                                        |
| D        | `not addresses`                                                          | D1 hay direcciones                                 |
| E        | por dirección: `not is_public(a) OR is_denied(a)`                        | E1 `is_public`, E2 `is_denied`                     |
| F        | `is_public` = `NOT(IPv4 interna no global) AND global AND NOT multicast` | F1 IPv4 interna no global, F2 global, F3 multicast |

## Matriz MC/DC (pares que demuestran la independencia de cada condición)

| Condición       | Caso base                                  | Caso con la condición cambiada            | Resultado base → cambiado                |
| --------------- | ------------------------------------------ | ----------------------------------------- | ---------------------------------------- |
| A1 `public`     | A1: sin lista, `public=F`                  | A2: sin lista, `public=V`                 | DISABLED → permitido                     |
| A2 lista        | A1: `public=F`, sin lista                  | A3: `public=F`, lista `("otro",)`         | DISABLED → HOST_NOT_ALLOWED (habilitada) |
| B1 en la lista  | C1: `db.ejemplo.com` fuera de la lista     | B1: `db.local` en la lista                | HOST_NOT_ALLOWED → permitido (allowlist) |
| B2 direcciones  | B1: `db.local`, `[10.0.0.5]`               | B3: `db.local`, `[]`                      | permitido → HOST_UNKNOWN                 |
| C1 `public`     | C1: fuera de la lista, `public=F`          | C2: fuera de la lista, `public=V`         | HOST_NOT_ALLOWED → permitido (public)    |
| D1 direcciones  | E1: `public=V`, `[8.8.8.8]`                | D1: `public=V`, `[]`                      | permitido → HOST_UNKNOWN                 |
| E1 `is_public`  | E1: `8.8.8.8`, sin denegadas               | E2: `10.0.0.1`, sin denegadas             | permitido → HOST_PRIVATE                 |
| E2 `is_denied`  | E1: `8.8.8.8`, sin denegadas               | E3: `8.8.8.8`, denegada `8.8.8.0/24`      | permitido → HOST_PRIVATE                 |
| F2 global       | F1: `8.8.8.8`                              | F2: `10.0.0.1`                            | pública → no pública                     |
| F3 multicast    | F1: `8.8.8.8`                              | F3: `224.0.1.1` (global y multicast)      | pública → no pública                     |
| F1 IPv4 interna | F5: `64:ff9b::808:808` (NAT64 con 8.8.8.8) | F4: `64:ff9b::a00:1` (NAT64 con 10.0.0.1) | pública → no pública                     |

El par F4/F5 es el más revelador: para Python `64:ff9b::a00:1` es una dirección **global**, y sólo la
condición que mira la IPv4 interna (10.0.0.1, privada) impide la conexión.

## Casos adicionales (valores límite y combinaciones)

| Caso  | Entrada                                                        | Esperado                                                                                                          | Obtenido |
| ----- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | -------- |
| A4    | lista con sólo espacios `("  ",)`                              | DISABLED (cuenta como vacía)                                                                                      | PASA     |
| B2    | `" DB.Local "` contra `db.local`                               | permitido (sin mayúsculas ni espacios)                                                                            | PASA     |
| E4    | `[8.8.8.8, 192.168.1.1]`                                       | HOST_PRIVATE: una privada rechaza el nombre entero                                                                | PASA     |
| E5    | `[169.254.169.254]` (metadatos de la nube)                     | HOST_PRIVATE                                                                                                      | PASA     |
| E6    | `::ffff:8.8.8.8` con `8.8.8.8/32` denegada                     | HOST_PRIVATE (se juzga la IPv4 mapeada)                                                                           | PASA     |
| E7    | `[1.1.1.1, 8.8.8.8]`                                           | permitido y fijado a la primera                                                                                   | PASA     |
| E8    | `[8.8.8.8]` con `10.9.0.0/16` denegada                         | permitido (la red denegada no lo contiene). Añadido tras CB-07: mata al mutante `destinations-017` (`and` → `or`) | PASA     |
| F6–F9 | `no-es-ip`, IPv6 global, `fe80::1%eth0`, 6to4 `2002:808:808::` | F, V, F, F                                                                                                        | PASA     |
| G1    | `is_denied("no-es-ip", [])`                                    | V (se deniega)                                                                                                    | PASA     |

## Hallazgo

La rama de `is_denied` que deniega una dirección ilegible **no es alcanzable desde `decide`**: la
expresión `not is_public(a) or is_denied(a, …)` corta en la primera condición, que ya es verdadera para
cualquier dirección ilegible. Es código defensivo correcto (si se usa `is_denied` por separado), así que
se cubre con una prueba directa (G1). No es un defecto.

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-03-mcdc-destinos-de-bases\ejecutar.ps1
```

## Resultados y métricas

| Función         | Sentencias    | Ramas         |
| --------------- | ------------- | ------------- |
| `decide`        | 12/12 (100 %) | 10/10 (100 %) |
| `is_public`     | 8/8 (100 %)   | 2/2 (100 %)   |
| `is_denied`     | 9/9 (100 %)   | 2/2 (100 %)   |
| `embedded_ipv4` | 9/9 (100 %)   | 8/8 (100 %)   |

28 casos ejecutados, 28 pasan; 11 condiciones con su par MC/DC demostrado.

## Conclusión

Cada condición de la regla de destinos influye por sí sola en la decisión, y todas las ramas de las
cuatro funciones se ejecutan. La regla rechaza las redes privadas, los metadatos de la nube, las IPv4
escondidas dentro de IPv6 y los nombres con alguna dirección privada.

## Evidencias

| Archivo                              | Contenido                                |
| ------------------------------------ | ---------------------------------------- |
| `test_mcdc.py`                       | Los 28 casos, nombrados según la matriz  |
| `evidencias/entorno.json`            | Commit, versiones, equipo y fecha        |
| `evidencias/pytest.txt`, `junit.xml` | Salida de la ejecución caso por caso     |
| `evidencias/coverage.json`           | Cobertura completa de la ejecución       |
| `evidencias/cobertura-funciones.txt` | Cobertura de las 4 funciones             |
| `cobertura-funciones.csv`            | Sentencias y ramas cubiertas por función |
| `metricas.json`                      | Resumen y veredicto                      |
