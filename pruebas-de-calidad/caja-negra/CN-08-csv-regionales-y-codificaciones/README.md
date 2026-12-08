# CN-08 — CSV regionales y codificaciones

| Campo              | Valor                                                                                 |
| ------------------ | ------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                            |
| Técnica            | Partición de equivalencia sobre el formato de entrada (codificación, separador, convención numérica, fechas) |
| Objeto de prueba   | Lectura de un CSV y regla `regional-values-v1`: `GET /versions/{id}/reading` y `/preview` |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                            |
| Versión probada    | commit `d903270`                                                                      |
| Resultado          | **PASA** (12/12)                                                                      |

## Objetivo

Comprobar que un CSV hecho en cualquier configuración regional habitual se lee sin pasos manuales y con
el valor correcto, y que los valores que admiten más de una lectura no se cambian.

## Especificación de partida (`docs/architecture/phase-18.md`)

- Codificación: UTF-8 (con o sin BOM) y, si no, Windows-1252; otro contenido falla con `CSV_ENCODING`.
- `1.234,56` → `1234.56`; `1,234.56` → `1234.56`; `31/12/2024` → `2024-12-31`.
- `1.234` sola es ambigua: se lee con la convención del archivo (probada por otra columna) o no cambia.
- `01/02/2024` sola es ambigua: queda como texto, con motivo.
- Una columna se reescribe sólo si **todos** sus valores admiten una única lectura.

## Particiones y casos

| Caso | Partición                         | Entrada                                         | Esperado                            |
| ---- | --------------------------------- | ----------------------------------------------- | ----------------------------------- |
| E01  | UTF-8, coma, punto decimal        | `10.5`, `3.25`                                  | sin cambios                         |
| E02  | UTF-8 con BOM                     | BOM antes de `id`                               | la columna se llama `id`            |
| E03  | Windows-1252                      | `Año;Región`, `Castilla y León`                 | acentos y eñes correctos            |
| E04  | coma decimal y punto de miles     | `1.234,56` · `99,90` · `0,50` con `;`           | `1234.56`, `99.90`, `0.50`          |
| E05  | punto decimal y coma de miles     | `"1,234.56"` · `"2,500,000.00"` · `7.25`        | `1234.56`, `2500000.00`, `7.25`     |
| E06  | separador tabulador               | 3 columnas con `\t`                             | 3 columnas                          |
| E07  | fecha día/mes/año no ambigua      | `31/12/2024`, `15/01/2025`, `03/02/2025`        | `2024-12-31`, …                     |
| E08  | fecha ambigua                     | todas con día ≤ 12                              | texto con motivo, sin cambios       |
| E09  | número ambiguo con convención     | `1.234` + otra columna con `5,50`               | `1234` (convención coma)            |
| E10  | número ambiguo sin convención     | sólo `1.234`, `5.678`, `9.012`                  | sin cambios                         |
| E11  | fin de línea CRLF                 | `\r\n`                                          | 2 filas sin `\r`                    |
| E12  | codificación no admitida          | byte `0x81` (inválido en UTF-8 y en Windows-1252) | falla `CSV_ENCODING`              |

Los archivos enviados se guardan en `evidencias/entradas/` y la lectura devuelta por la API, en
`evidencias/lecturas.json`.

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-08-csv-regionales-y-codificaciones\ejecutar.ps1
```

## Resultados

| Caso | Obtenido                                                                     | Resultado |
| ---- | ---------------------------------------------------------------------------- | --------- |
| E01  | `utf-8-sig`, separador `,`, `10.5`                                           | PASA      |
| E02  | `utf-8-sig`, primera columna `id`                                            | PASA      |
| E03  | `cp1252`, columnas `Año`, `Región`, valor `Castilla y León`                  | PASA      |
| E04  | separador `;`, formato `decimal_comma`, `1234.56`, `99.90`, `0.50`           | PASA      |
| E05  | formato `decimal_point_grouped`, `1234.56`, `2500000.00`, `7.25`             | PASA      |
| E06  | separador `\t`, columnas `id`, `nombre`, `valor`                             | PASA      |
| E07  | tipo `date`, `2024-12-31`, `2025-01-15`, `2025-02-03`                        | PASA      |
| E08  | texto con motivo «Ningún valor tiene un día mayor que 12: puede ser…»        | PASA      |
| E09  | convención `decimal_comma`, `1234`, `5678`, `9012`                           | PASA      |
| E10  | sin convertir, `1.234`, `5.678`, `9.012`                                     | PASA      |
| E11  | 2 filas, ningún valor termina en `\r`                                        | PASA      |
| E12  | `failed` `CSV_ENCODING`                                                      | PASA      |

Métricas: 12 particiones, 12 pasan (100 %).

## Hallazgos

- La API informa `utf-8-sig` también para archivos UTF-8 sin BOM (E01). No cambia la lectura (el
  códec `utf-8-sig` acepta ambos), pero el nombre puede confundir a quien lea la sección «Lectura del
  archivo»; se sugiere informar `utf-8` cuando no hay BOM.
- Las decisiones ambiguas (E08, E10) se dejan sin cambiar y explicadas, como pide el principio «ante la
  duda, no se transforma».

## Conclusión

Las doce particiones se leen como dice la especificación de la Fase 18, incluidos los casos ambiguos y
el rechazo de una codificación no admitida. La prueba **pasa**.
