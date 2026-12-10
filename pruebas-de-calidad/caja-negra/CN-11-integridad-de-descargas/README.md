# CN-11 — Integridad de las descargas

| Campo              | Valor                                                                                |
| ------------------ | ------------------------------------------------------------------------------------ |
| Tipo               | Caja negra                                                                           |
| Técnica            | Verificación de integridad con huellas SHA-256 y prueba de ida y vuelta (round trip) |
| Objeto de prueba   | `GET /versions/{id}/original`, `/export.csv` y `/report.pdf`                         |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                           |
| Versión probada    | commit `d903270`                                                                     |
| Resultado          | **PASA** (13/13)                                                                     |

## Objetivo

Comprobar que lo que la persona descarga es fiel: el original, byte a byte igual a lo que subió (el
principio de original inmutable); la exportación CSV, estable y sin pérdida (al volver a subirla se
obtiene la misma tabla); y el informe, un PDF completo.

## Casos

| Caso      | Qué se comprueba                                                                                                                                                  |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| O01–O03   | el original de un CSV UTF-8, un CSV regional en Windows-1252 y un libro `.xlsx` se descarga con el mismo SHA-256 que se subió y que publica la versión (`sha256`) |
| O01b–O03b | cada descarga se ofrece como adjunto con su nombre de archivo                                                                                                     |
| E01       | dos exportaciones seguidas son idénticas (mismo SHA-256)                                                                                                          |
| E02       | la exportación usa UTF-8, coma y valores canónicos (`1.012,50` → `1012.50`, `02/03/2026` → `2026-03-02`)                                                          |
| E03       | al volver a subir la exportación, la tabla tiene las mismas columnas y los mismos tipos                                                                           |
| E03b      | exportar la versión reimportada da exactamente los mismos bytes (punto fijo)                                                                                      |
| E04       | los 40 registros coinciden celda a celda                                                                                                                          |
| E05       | el CSV exportado no necesita ninguna interpretación regional                                                                                                      |
| P01       | el informe se descarga como `application/pdf`, empieza por `%PDF-` y termina en `%%EOF`                                                                           |

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-11-integridad-de-descargas\ejecutar.ps1
```

Todo lo subido y lo descargado queda en `evidencias/descargas/` para poder recalcular las huellas.

## Resultados

| Caso | Obtenido                                                                     | Resultado |
| ---- | ---------------------------------------------------------------------------- | --------- |
| O01  | SHA-256 `1c39b68a…` subido = descargado = publicado                          | PASA      |
| O02  | SHA-256 `960626ab…` (Windows-1252, sin recodificar)                          | PASA      |
| O03  | SHA-256 `0f897b70…` (libro Excel)                                            | PASA      |
| O·b  | `attachment; filename*=UTF-8''…` en las tres descargas                       | PASA      |
| E01  | `269794616c40…` en las dos descargas                                         | PASA      |
| E02  | primera fila `1,1012.50,Aragón,2026-03-02`                                   | PASA      |
| E03  | `pedido` integer, `importe` decimal, `región` string, `fecha` date (iguales) | PASA      |
| E03b | `269794616c40…` = `269794616c40…`                                            | PASA      |
| E04  | 40 filas iguales                                                             | PASA      |
| E05  | 0 columnas convertidas                                                       | PASA      |
| P01  | 200, `application/pdf`, 15 398 bytes, completo                               | PASA      |

## Hallazgos

- Al diseñar la prueba se esperaba además el mismo hash lógico (`table_sha256`) entre la versión
  original y la reimportada, y no coincide. No es un defecto: según el contrato (§6) el hash `table`
  incluye el esquema de columnas, y cada carga recibe sus propios ID de columna (guardados en
  `evidencias/hashes-logicos.json`). Por eso el criterio de ida y vuelta es el punto fijo de la
  exportación (E03b), que sí es independiente de los ID.
- La exportación cumple la promesa del perfil CSV `standard`: lo exportado se vuelve a leer sin
  conversiones y vuelve a exportarse igual.

## Conclusión

El original se conserva intacto, la exportación es estable y sin pérdida, y el informe es un PDF
completo. La prueba **pasa**.
