# CB-10 — Migraciones de base de datos y registros inmutables

| Campo              | Valor                                                                                 |
| ------------------ | ------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (estructura interna del esquema)                                          |
| Técnica            | Pruebas de migración (ida y vuelta) y verificación independiente del esquema          |
| Objeto de prueba   | `apps/api/migrations/versions` (0001–0032) y los triggers `dataflow_immutable_record` |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                            |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                             |
| Resultado          | **PASA**                                                                              |

## Objetivo

Comprobar que las 32 migraciones construyen el esquema completo desde cero, que el esquema resultante
coincide exactamente con los modelos del código, que los registros declarados inmutables no se pueden
modificar ni borrar, y que la cadena se puede deshacer hasta el principio.

## Diseño

1. **Pruebas del proyecto** (`apps/api/tests/test_migration_*.py`, 24 archivos): ida y vuelta de cada
   migración, `compare_metadata`, inmutabilidad y bloqueo del downgrade cuando hay datos nuevos.
2. **Verificación independiente**, sobre una base vacía creada sólo para esta ejecución
   (`dataflow_migraciones_<fecha>`, que se elimina al final):
   - `alembic upgrade head` desde cero;
   - `alembic check`: Alembic compara los modelos con la base y debe no encontrar diferencias;
   - recuento de tablas y de tablas con el trigger de inmutabilidad;
   - prueba directa del trigger: un `UPDATE` y un `DELETE` sobre una fila protegida deben fallar con
     `IMMUTABLE_RECORD` y la fila debe seguir igual;
   - `alembic downgrade base`: la cadena se deshace entera.

## Criterios de aceptación

1. Todas las pruebas de migración pasan.
2. `upgrade head` y `downgrade base` terminan sin error; `alembic check` no detecta diferencias.
3. El trigger rechaza `UPDATE` y `DELETE`.

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-10-migraciones-de-base-de-datos\ejecutar.ps1
```

Requiere el contenedor `dataflow-postgres-1` en marcha. El script crea y elimina su propia base vacía;
no toca ninguna otra.

## Resultados

| Verificación                        | Resultado                                                         | Criterio |
| ----------------------------------- | ----------------------------------------------------------------- | -------- |
| Pruebas de migración del proyecto   | 25 casos en 24 archivos, 0 fallos                                 | Cumple   |
| `alembic upgrade head` (base vacía) | 32 migraciones aplicadas en 3,08 s; revisión `0032 (head)`        | Cumple   |
| `alembic check`                     | «No new upgrade operations detected»: modelos y esquema idénticos | Cumple   |
| Tablas creadas                      | 60                                                                | —        |
| Tablas con trigger de inmutabilidad | 35 (`BEFORE UPDATE OR DELETE`)                                    | —        |
| `UPDATE` sobre fila protegida       | `ERROR: IMMUTABLE_RECORD`; la fila no cambia                      | Cumple   |
| `DELETE` sobre fila protegida       | `ERROR: IMMUTABLE_RECORD`; la fila sigue                          | Cumple   |
| `alembic downgrade base`            | Sin error en 3,01 s; sólo queda `alembic_version`                 | Cumple   |

La prueba del trigger usa una tabla auxiliar con el mismo trigger y la misma función que las 35 tablas
reales (que exigen filas relacionadas para poder insertar); que esas 35 tablas tengan el trigger se
comprueba en `evidencias/triggers-inmutables.txt`.

## Conclusión

El esquema se construye y se deshace completo con las migraciones, coincide exactamente con el modelo
del código y los registros inmutables (originales, versiones, planes, artefactos, auditoría…) no se
pueden alterar desde la base de datos.

## Evidencias

| Archivo                                                                        | Contenido                         |
| ------------------------------------------------------------------------------ | --------------------------------- |
| `evidencias/entorno.json`                                                      | Commit, versiones, equipo y fecha |
| `evidencias/pytest-migraciones.txt`, `junit-migraciones.xml`                   | Pruebas de migración del proyecto |
| `evidencias/alembic-upgrade.txt`, `alembic-current.txt`, `alembic-history.txt` | Ida a head y cadena de revisiones |
| `evidencias/alembic-check.txt`                                                 | Comparación modelo ↔ esquema      |
| `evidencias/tablas.txt`, `triggers-inmutables.txt`                             | Tablas y tablas protegidas        |
| `evidencias/inmutabilidad.txt`                                                 | UPDATE y DELETE rechazados        |
| `evidencias/alembic-downgrade.txt`, `tablas-tras-downgrade.txt`                | Vuelta a base                     |
| `evidencias/base-creada.txt`, `base-eliminada.txt`                             | Base vacía de la ejecución        |
| `metricas.json`                                                                | Resumen y veredicto               |
