# CN-01 — Particiones de equivalencia y valores límite de la carga de archivos

| Campo              | Valor                                                                        |
| ------------------ | ---------------------------------------------------------------------------- |
| Tipo               | Caja negra (se usa la interfaz pública web → API, sin mirar el código)       |
| Técnica            | Partición de equivalencia y análisis de valores límite                       |
| Objeto de prueba   | Carga de un CSV: `POST /api/v1/projects/{id}/imports` y su lectura posterior |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                   |
| Versión probada    | commit `d903270` (rama `develop`, igual en contenido a `main`)               |
| Resultado          | **PASA** (15/15)                                                             |

## Objetivo

Comprobar que la carga acepta todo lo que la especificación admite y rechaza, con un código de error
estable, todo lo que queda fuera, justo en los bordes de cada límite.

## Especificación de partida (Fase 34, ADR-053, `.env.example`)

| Límite                 | Valor                                                         |
| ---------------------- | ------------------------------------------------------------- |
| Tamaño de un archivo   | 50 MiB (52 428 800 bytes)                                     |
| Filas                  | 1 000 000                                                     |
| Columnas               | 128                                                           |
| Caracteres de un campo | 10 000                                                        |
| Formato                | CSV UTF-8 o Windows-1252, bien formado, con al menos una fila |

## Diseño de casos

Clases de equivalencia: una válida (CSV bien formado dentro de los límites) y seis inválidas (vacío,
demasiado grande, sin filas, demasiadas filas/columnas/caracteres, mal formado o en otra codificación).
Para cada límite se prueban los dos valores frontera: el máximo admitido y el máximo + 1.

| Caso  | Clase / frontera | Entrada                                                            | Esperado         |
| ----- | ---------------- | ------------------------------------------------------------------ | ---------------- |
| T1    | inválida         | archivo vacío (0 bytes)                                            | rechazo 4xx      |
| T2    | válida           | CSV mínimo (2 filas)                                               | aceptado y leído |
| T3    | límite válido    | exactamente 52 428 800 bytes                                       | aceptado y leído |
| T4    | límite inválido  | 52 428 801 bytes                                                   | rechazo 413      |
| F1    | inválida         | sólo la cabecera                                                   | lectura falla    |
| F2    | límite válido    | 1 000 000 de filas                                                 | aceptado y leído |
| F3    | límite inválido  | 1 000 001 filas                                                    | lectura falla    |
| C1    | límite válido    | 128 columnas                                                       | aceptado y leído |
| C2    | límite inválido  | 129 columnas                                                       | lectura falla    |
| L1    | límite válido    | un campo de 10 000 caracteres                                      | aceptado y leído |
| L2    | límite inválido  | un campo de 10 001 caracteres                                      | lectura falla    |
| X1–X4 | inválida         | cabeceras repetidas, comillas sin cerrar, filas desiguales, UTF-16 | lectura falla    |

Los archivos se generan en `prueba.py` de forma determinista (el de 50 MiB, con filas de ~110 bytes
para quedar lejos del límite de filas y probar sólo el tamaño).

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-01-limites-de-carga\ejecutar.ps1
```

Para los casos que se aceptan, la prueba consulta `GET /executions/{id}` hasta que la lectura termina y
anota el estado, el código de error y las filas y columnas leídas.

## Resultados

| Caso | HTTP | Estado final | Código                  | Filas × columnas | s     | Resultado |
| ---- | ---- | ------------ | ----------------------- | ---------------- | ----- | --------- |
| T1   | 422  | rechazada    | `EMPTY_FILE`            | —                | 0,03  | PASA      |
| T2   | 202  | succeeded    | —                       | 2 × 2            | 6,26  | PASA      |
| T3   | 202  | succeeded    | —                       | 514 855 × 7      | 70,49 | PASA      |
| T4   | 413  | rechazada    | `BODY_TOO_LARGE`        | —                | 0,17  | PASA      |
| F1   | 202  | failed       | `CSV_NO_ROWS`           | —                | 10,26 | PASA      |
| F2   | 202  | succeeded    | —                       | 1 000 000 × 1    | 33,34 | PASA      |
| F3   | 202  | failed       | `CSV_ROW_LIMIT`         | —                | 4,82  | PASA      |
| C1   | 202  | succeeded    | —                       | 2 × 128          | 6,24  | PASA      |
| C2   | 202  | failed       | `CSV_HEADERS`           | —                | 2,14  | PASA      |
| L1   | 202  | succeeded    | —                       | 2 × 2            | 6,21  | PASA      |
| L2   | 202  | failed       | `CSV_MALFORMED`         | —                | 2,15  | PASA      |
| X1   | 202  | failed       | `CSV_DUPLICATE_HEADERS` | —                | 4,17  | PASA      |
| X2   | 202  | failed       | `CSV_MALFORMED`         | —                | 13,25 | PASA      |
| X3   | 202  | failed       | `CSV_SHAPE`             | —                | 4,35  | PASA      |
| X4   | 202  | failed       | `CSV_BINARY`            | —                | 10,36 | PASA      |

Métricas (`metricas.json`): 15 casos, 15 pasan (100 %); 1 clase válida y 6 inválidas cubiertas; 5
límites probados por sus dos fronteras.

## Hallazgos

- El límite de tamaño se aplica dos veces: el proxy de la web corta en 50 MiB + 1 (`BODY_TOO_LARGE`)
  y la API vuelve a comprobarlo (`FILE_TOO_LARGE`). Los demás límites se comprueban al leer, sin
  perder el original, y cada uno tiene su propio código.
- **Entorno**: el `apps/api/.env` local de desarrollo rebaja los límites (5 MiB, 100 000 filas, 45 s
  de proceso). En la primera ejecución T3 y F2 fallaron por eso. Los servidores de prueba fijan ahora
  los valores documentados por variables de entorno (`comun/entorno.ps1`), que tienen prioridad sobre
  el `.env`. Conviene que cualquier entorno compartido parta de `.env.example`.
- La especificación de la Fase 18 dice que otra codificación falla con `CSV_ENCODING`; un archivo
  UTF-16 (con bytes nulos) falla con `CSV_BINARY`, más específico. El rechazo es correcto; CN-08 prueba
  `CSV_ENCODING` con un byte inválido en ambas codificaciones.

## Conclusión

Todos los límites de la carga se comportan como dice la especificación en sus dos fronteras, y cada
rechazo llega con un código estable. La prueba **pasa**.
