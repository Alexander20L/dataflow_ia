# CN-14 — Relaciones entre tablas en bases públicas

| Campo              | Valor                                                     |
| ------------------ | --------------------------------------------------------- |
| Tipo               | Caja negra                                                |
| Técnica            | Oráculo externo (claves foráneas publicadas de cada base) |
| Objeto de prueba   | Regla `relations-v1`                                      |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)                |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`                 |
| Resultado          | **OBSERVADO** (10/12)                                     |

## Objetivo

Medir la detección de relaciones con bases que no creó el equipo y cuyas claves reales se conocen.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-14-relaciones-en-bases-publicas\ejecutar.ps1 -Datos <carpeta>
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

`<carpeta>` contiene `chinook.sqlite` (publicado como `Chinook_Sqlite.sqlite` en <https://github.com/lerocha/chinook-database>) e `instnwnd.sql`
(<https://github.com/microsoft/sql-server-samples>). TPC-H y TPC-DS los genera DuckDB.

## Casos y resultados

| Caso | Qué se comprueba                                       | Esperado                 | Obtenido          | Resultado |
| ---- | ------------------------------------------------------ | ------------------------ | ----------------- | --------- |
| R1a  | northwind: relaciones inventadas                       | 0                        | 0                 | PASA      |
| R1b  | northwind: relaciones detectadas sin claves declaradas | recall ≥ 0,80            | 9/11 (F1 0.900)   | PASA      |
| R1c  | northwind: relaciones aceptadas con claves declaradas  | recall ≥ 0,80 y 0 falsas | 10/11, 0 falsas   | PASA      |
| R2a  | chinook: relaciones inventadas                         | 0                        | 0                 | PASA      |
| R2b  | chinook: relaciones detectadas sin claves declaradas   | recall ≥ 0,80            | 9/11 (F1 0.900)   | PASA      |
| R2c  | chinook: relaciones aceptadas con claves declaradas    | recall ≥ 0,80 y 0 falsas | 10/11, 0 falsas   | PASA      |
| R3a  | tpch: relaciones inventadas                            | 0                        | 0                 | PASA      |
| R3b  | tpch: relaciones detectadas sin claves declaradas      | recall ≥ 0,80            | 0/9 (F1 0.000)    | OBSERVADO |
| R3c  | tpch: relaciones aceptadas con claves declaradas       | recall ≥ 0,80 y 0 falsas | 9/9, 0 falsas     | PASA      |
| R4a  | tpcds: relaciones inventadas                           | 0                        | 0                 | PASA      |
| R4b  | tpcds: relaciones detectadas sin claves declaradas     | recall ≥ 0,80            | 0/107 (F1 0.000)  | OBSERVADO |
| R4c  | tpcds: relaciones aceptadas con claves declaradas      | recall ≥ 0,80 y 0 falsas | 103/107, 0 falsas | PASA      |

## Hallazgos

- **TPC-H y TPC-DS: 0 relaciones detectadas sin claves declaradas.** Sus columnas llevan el prefijo de la tabla (`l_orderkey`, `o_orderkey`) y la regla compara los nombres completos.
- Al conectar una base de datos no ocurre, porque se usan las claves declaradas.
- Mejora propuesta: ignorar el prefijo común de las columnas de una tabla. En una prueba aparte, TPC-H pasa de 0 a 9 de 9.

## Conclusión

Nunca inventa relaciones, pero no reconoce los nombres con prefijo. La prueba queda como **OBSERVADO**.
