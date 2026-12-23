# CN-17 — Copia de seguridad y restauración

| Campo              | Valor                                                            |
| ------------------ | ---------------------------------------------------------------- |
| Tipo               | Caja negra                                                       |
| Técnica            | Ida y vuelta completa en un servidor desechable                  |
| Objeto de prueba   | `backup.sh` y la restauración de `docs/operations/deployment.md` |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)                       |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`                        |
| Resultado          | **PASA** (7/7)                                                   |

## Objetivo

Demostrar que la copia de seguridad sirve: que con ella se recupera todo el sistema.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-17-copia-y-restauracion\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso | Qué se comprueba                                                       | Esperado                                | Obtenido                                                                                                        | Resultado |
| ---- | ---------------------------------------------------------------------- | --------------------------------------- | --------------------------------------------------------------------------------------------------------------- | --------- |
| B01  | Todas las tablas vuelven con las mismas filas                          | 0 tablas distintas                      | 60 tablas, 260 filas, 0 distintas                                                                               | PASA      |
| B02  | La cuenta entra con su contraseña de siempre                           | 200                                     | 200                                                                                                             | PASA      |
| B03  | ventas_tiendas_2025.csv: análisis, original, CSV e informe idénticos   | 4/4                                     | 4/4 ['publicado', 'original', 'export.csv', 'report.pdf']                                                       | PASA      |
| B04  | personal_rotacion.xlsx: análisis, original, CSV e informe idénticos    | 4/4                                     | 4/4 ['publicado', 'original', 'export.csv', 'report.pdf']                                                       | PASA      |
| B05  | inventario_almacenes.pdf: análisis, original, CSV e informe idénticos  | 4/4                                     | 4/4 ['publicado', 'original', 'export.csv', 'report.pdf']                                                       | PASA      |
| B06  | El sistema restaurado analiza un archivo nuevo                         | todas las etapas terminadas             | 5/5 {'analysis': 'done', 'comprehension': 'done', 'exploration': 'done', 'dashboard': 'done', 'report': 'done'} | PASA      |
| B07  | Restaurar encima de una base con cambios vuelve al momento de la copia | 0 tablas distintas; 404 en lo posterior | 0 distintas; 404                                                                                                | PASA      |

## Hallazgos

- Ninguno.
- Se probaron los mismos comandos (`pg_dump`, `pg_restore --clean --if-exists` y `tar`) en un PostgreSQL desechable. No se probaron el temporizador ni la subida a otro servidor de producción.

## Conclusión

La copia restaura cuentas, datos, análisis y descargas sin pérdidas. La prueba queda como **PASA**.
