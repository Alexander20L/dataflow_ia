# CN-09 — Selección automática de hoja, tabla y cabecera en Excel

| Campo              | Valor                                                                                  |
| ------------------ | -------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                             |
| Técnica            | Partición de equivalencia y tabla de decisión sobre la estructura del libro            |
| Objeto de prueba   | Reglas `xlsx-selection-v1/v2`: `POST /projects/{id}/imports/xlsx/inspect` y carga real |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                             |
| Versión probada    | commit `d903270`                                                                       |
| Resultado          | **PASA** (10/10)                                                                       |

## Objetivo

Comprobar que, sin preguntar nada a la persona, el sistema elige la hoja o tabla correcta de un libro
y su fila de cabecera, rechaza lo que no es un `.xlsx` y analiza aparte las demás tablas con datos.

## Especificación de partida (ADR-027 y `docs/architecture/phase-18.md`)

1. Sólo hojas visibles (todas, si todas están ocultas).
2. Si hay tablas con nombre, la de mayor área (registros × columnas); si no, la hoja con más celdas con
   valor. Empates: orden del libro.
3. Cabecera = primera fila con el máximo de celdas con valor entre las primeras 50 (salta títulos).
4. Un archivo que no es `.xlsx` se rechaza al subirlo (422 con código).
5. v2: hasta cuatro tablas más con ≥ 2 columnas y ≥ 2 registros se analizan como versiones propias;
   las notas de una columna quedan omitidas.

## Casos

| Caso | Regla | Libro (generado con openpyxl)                                | Esperado                         |
| ---- | ----- | ------------------------------------------------------------ | -------------------------------- |
| X01  | 2     | una hoja                                                     | esa hoja, cabecera 1             |
| X02  | 2     | «Pequeña» (5×3) y «Grande» (40×4)                            | Grande                           |
| X03  | 1     | «Visible» pequeña y «Oculta» (100×6)                         | Visible                          |
| X04  | 1     | dos hojas, ambas ocultas                                     | B (la de más celdas)             |
| X05  | 3     | dos filas de título y la cabecera en la fila 4               | cabecera 4                       |
| X06  | 2     | hoja mayor sin tabla y tabla con nombre «Ventas» más pequeña | tabla Ventas                     |
| X07  | 2     | dos tablas con nombre en la misma hoja                       | tabla Mayor                      |
| X08  | 2     | dos hojas iguales                                            | Primera (orden)                  |
| X09  | 4     | un CSV con extensión `.xlsx`                                 | 422 con código                   |
| X10  | 5     | «Ventas» (30×4), «Clientes» (8×3) y «Notas» (1 columna)      | Ventas + Clientes; Notas omitida |

openpyxl no guarda un libro sin hojas visibles; X04 se prepara ocultándolas después en
`xl/workbook.xml` (función `ocultar_todas`). Los libros quedan en `evidencias/libros/`.

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-09-excel-seleccion-de-hoja\ejecutar.ps1
```

## Resultados

| Caso | Obtenido                                                                | Resultado |
| ---- | ----------------------------------------------------------------------- | --------- |
| X01  | hoja Única, cabecera 1                                                  | PASA      |
| X02  | hoja Grande                                                             | PASA      |
| X03  | hoja Visible                                                            | PASA      |
| X04  | hoja B                                                                  | PASA      |
| X05  | hoja Informe, cabecera 4                                                | PASA      |
| X06  | hoja ConTabla, tabla Ventas                                             | PASA      |
| X07  | tabla Mayor, cabecera 8                                                 | PASA      |
| X08  | hoja Primera                                                            | PASA      |
| X09  | 422 `UNSUPPORTED_FORMAT`                                                | PASA      |
| X10  | principal Ventas; analizada aparte Clientes; omitida Notas; 2 versiones | PASA      |

Métricas: 10 casos, 10 pasan (100 %); las cinco reglas de la especificación quedan cubiertas.

## Conclusión

La elección automática de hoja, tabla y cabecera sigue la regla documentada en todos los casos,
incluidos los de borde (todas ocultas, empates, títulos), y el libro con varias tablas se analiza como
varias versiones. La prueba **pasa**.
