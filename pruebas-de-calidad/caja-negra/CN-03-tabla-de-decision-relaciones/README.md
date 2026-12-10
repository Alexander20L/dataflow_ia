# CN-03 — Tabla de decisión de la regla de relaciones entre archivos

| Campo              | Valor                                                                                         |
| ------------------ | --------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                    |
| Técnica            | Tabla de decisión (condiciones → acciones) más casos de papeles y vistas                      |
| Objeto de prueba   | Regla `relations-v1` vista desde «Ver esquema»: `POST /projects/{id}/imports/related/inspect` |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                    |
| Versión probada    | commit `d903270`                                                                              |
| Resultado          | **PASA** (9/9)                                                                                |

## Objetivo

Comprobar que, al subir varios archivos relacionados, el sistema une dos tablas exactamente cuando lo
dice la especificación, y que asigna bien los papeles (hechos, entidad) y las vistas.

## Especificación de partida (`docs/architecture/phase-31.md`, «Modelo de datos»)

- **Relación**: clave foránea declarada o mismo nombre / `id_<tabla>`; todos los valores existen.
- **Clave**: sin vacíos ni repetidos.
- **Tabla de hechos**: apunta a otras y nadie apunta a ella. **Entidad**: a la que apuntan más tablas de
  hechos. **Vista de hechos**: hechos + lo que apuntan (N:1, dos pasos), registros intactos.
- **Se abre**: la vista general con 2+ tablas de hechos; si no, la de hechos; si no, la mayor.

## Tabla de decisión (pedidos → clientes)

| Regla | C1: el nombre coincide    | C2: todos los valores existen | C3: la columna apuntada es clave | Acción esperada            |
| ----- | ------------------------- | ----------------------------- | -------------------------------- | -------------------------- |
| R1    | sí (`cliente_id`)         | sí                            | sí                               | unir N:1; pedidos = hechos |
| R2    | sí                        | **no** (2 clientes faltan)    | sí                               | no unir                    |
| R3    | sí                        | sí                            | **no** (clave repetida)          | no unir                    |
| R4    | **no** (`comprador`)      | sí                            | sí                               | no unir                    |
| R5    | sí (`id_clientes` → `id`) | sí                            | sí                               | unir N:1                   |

Las tres condiciones son necesarias: basta con que una sea «no» para no unir (R2–R4), y con las tres
«sí» se une, también por la variante `id_<tabla>` (R5). Casos complementarios:

| Caso | Situación                                        | Esperado                                                            |
| ---- | ------------------------------------------------ | ------------------------------------------------------------------- |
| R6   | pedidos y devoluciones apuntan a clientes        | clientes = entidad; se abre la vista general (10 registros)         |
| R7   | líneas → productos → categorías                  | la vista de líneas trae `nombre_producto` y `categoria` (dos pasos) |
| R8   | la misma vista                                   | conserva los 40 registros de líneas                                 |
| R9   | sin relaciones (carga real con `POST …/related`) | no hay vistas y se abre la tabla mayor (pedidos)                    |

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-03-tabla-de-decision-relaciones\ejecutar.ps1
```

Los CSV se generan en `prueba.py`. «Ver esquema» no guarda nada; sólo R9 hace una carga real. Los
modelos devueltos quedan en `evidencias/modelos.json`.

## Resultados

| Caso | Obtenido                                                                      | Resultado |
| ---- | ----------------------------------------------------------------------------- | --------- |
| R1   | relación `joined`, N:1; pedidos = hechos, clientes = entidad                  | PASA      |
| R2   | relación `not_joined` con motivo («2 valor(es) de cliente_id no…»); separadas | PASA      |
| R3   | sin relación; tablas separadas                                                | PASA      |
| R4   | sin relación; tablas separadas                                                | PASA      |
| R5   | relación `joined` (`id_clientes` → `id`)                                      | PASA      |
| R6   | dos tablas de hechos, clientes = entidad, se abre «clientes (vista general)»  | PASA      |
| R7   | la vista de líneas incluye `nombre_producto`, `categoria_id` y `categoria`    | PASA      |
| R8   | 40 registros                                                                  | PASA      |
| R9   | 0 vistas; se abre `pedidos.csv`                                               | PASA      |

Métricas: 5 reglas de la tabla y 4 casos complementarios; 9 de 9 pasan (100 %).

## Hallazgos

- Cuando el nombre coincide pero faltan valores (R2), la relación no se une y se explica el motivo
  (`not_joined` con el número de valores sin pareja), en vez de desaparecer sin rastro: es el
  comportamiento más útil para la persona.
- Con una clave repetida (R3) no se propone ninguna relación; la especificación no exige explicarlo.

## Conclusión

La regla `relations-v1` une las tablas sólo cuando se cumplen las tres condiciones y asigna papeles,
vistas y tabla de apertura como dice la especificación. La prueba **pasa**.
