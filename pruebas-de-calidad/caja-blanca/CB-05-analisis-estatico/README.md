# CB-05 — Análisis estático del código

| Campo                | Valor                                                                                        |
| -------------------- | -------------------------------------------------------------------------------------------- |
| Tipo                 | Caja blanca (estática: se examina el código sin ejecutarlo)                                  |
| Técnica              | Análisis estático con herramientas y medición de la complejidad ciclomática de McCabe        |
| Objeto de prueba     | Backend (`apps/api`: código, pruebas, migraciones, scripts) y frontend (`apps/web`)          |
| Fecha de ejecución   | 2026-12-07 (ver `evidencias/entorno.json`)                                                   |
| Versión probada      | commit `d903270` (rama `develop`, igual en contenido a `main`)                               |
| Resultado            | **PASA**                                                                                     |

## Objetivo

Comprobar que todo el código cumple las reglas de estilo, de tipos y de calidad del proyecto (sin
errores en ningún analizador) y medir la complejidad ciclomática de cada función del backend para
identificar las que tienen más caminos que probar.

## Herramientas

| Herramienta       | Versión | Qué revisa                                                         |
| ----------------- | ------- | ------------------------------------------------------------------ |
| ruff check        | 0.17.1  | Errores, malas prácticas, imports y reglas del proyecto (Python)   |
| ruff format       | 0.17.1  | Formato del código Python                                          |
| mypy (`strict`)   | 1.20.2  | Tipos estáticos del backend                                        |
| eslint            | 9.39.5  | Reglas del frontend (Next.js/React)                                |
| tsc (`--noEmit`)  | 5.9.3   | Tipos estáticos del frontend (TypeScript estricto)                 |
| ruff C901 (McCabe) | 0.17.1 | Complejidad ciclomática V(G) = decisiones + 1 de cada función      |

## Criterios de aceptación

1. ruff check, ruff format, mypy strict, eslint y tsc terminan con código de salida 0 (cero incidencias).
2. Se mide la complejidad de todas las funciones del backend y se clasifica por riesgo (SEI):
   1–10 bajo, 11–20 moderado, 21–50 alto, > 50 muy alto. Ninguna función debe ser de riesgo muy alto.

## Procedimiento (replicar)

Requisitos: entorno de calidad preparado (ver `../../README.md`), `npm install` hecho.

```powershell
.\pruebas-de-calidad\caja-blanca\CB-05-analisis-estatico\ejecutar.ps1
```

El script guarda la salida completa de cada herramienta en `evidencias/` (con su código de salida al
final), el listado de complejidad en `complejidad.csv` y el resumen en `metricas.json`.

## Resultados

| Verificación       | Resultado                                  | Criterio |
| ------------------ | ------------------------------------------ | -------- |
| ruff check         | 0 incidencias (exit 0)                     | Cumple   |
| ruff format        | 343 archivos ya formateados (exit 0)       | Cumple   |
| mypy strict        | 0 errores en 206 archivos (exit 0)         | Cumple   |
| eslint             | 0 incidencias (exit 0)                     | Cumple   |
| tsc                | 0 errores (exit 0)                         | Cumple   |

**Complejidad ciclomática** (854 funciones del backend con al menos una decisión; las de V(G) = 1 no se
listan):

| Métrica                         | Valor                                               |
| ------------------------------- | --------------------------------------------------- |
| Media / mediana                 | 4,59 / 3                                            |
| Máxima                          | 39 — `magnitude` (`modules/exploration/plan.py`)    |
| Riesgo bajo (1–10)              | 798 funciones (93,4 %)                              |
| Riesgo moderado (11–20)         | 43 funciones                                        |
| Riesgo alto (21–50)             | 13 funciones                                        |
| Riesgo muy alto (> 50)          | 0 funciones                                         |

Las 13 funciones de riesgo alto (detalle en `complejidad.csv`) incluyen `relate` y `candidates`
(`ingestion/relations.py`, 24 y 23), que se prueban por caminos básicos en CB-02.

## Hallazgos

- Ningún analizador reporta incidencias.
- 13 funciones superan V(G) = 20. No es un fallo (el proyecto no fija un máximo), pero son las de mayor
  riesgo de defectos y las que más casos de prueba necesitan: se recomienda dividir `magnitude`,
  `cutover` y `validate` (39, 32 y 32) en funciones más pequeñas.

## Conclusión

El código cumple todas las reglas estáticas del proyecto. La complejidad es baja en el 93,4 % de las
funciones y ninguna alcanza riesgo muy alto.

## Evidencias

| Archivo                          | Contenido                                       |
| -------------------------------- | ----------------------------------------------- |
| `evidencias/entorno.json`        | Commit, versiones, equipo y fecha               |
| `evidencias/ruff-check.txt`      | Salida completa de ruff check                   |
| `evidencias/ruff-format.txt`     | Salida completa de ruff format --check          |
| `evidencias/mypy.txt`            | Salida completa de mypy strict                  |
| `evidencias/eslint.txt`          | Salida completa de eslint                       |
| `evidencias/tsc.txt`             | Salida completa de tsc                          |
| `evidencias/complejidad-ruff.txt`| Salida cruda de ruff C901                       |
| `complejidad.csv`                | Complejidad de cada función con su riesgo       |
| `metricas.json`                  | Resumen de métricas y veredicto                 |
