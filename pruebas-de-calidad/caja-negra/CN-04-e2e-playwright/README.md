# CN-04 — Pruebas de extremo a extremo en el navegador

| Campo              | Valor                                                                          |
| ------------------ | ------------------------------------------------------------------------------ |
| Tipo               | Caja negra                                                                     |
| Técnica            | Pruebas de extremo a extremo (E2E) con Playwright sobre Chromium               |
| Objeto de prueba   | La aplicación completa: web Next.js + API + worker + PostgreSQL                |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                     |
| Versión probada    | commit `d903270`                                                               |
| Resultado          | **PASA** (23/23 casos en 16 archivos, 207 s)                                   |

## Objetivo

Comprobar, como lo haría una persona en el navegador, que los recorridos principales funcionan de
principio a fin: acceso, proyectos, carga de CSV, Excel, PDF, archivos relacionados, y las pestañas
Dataset, Comprensión, Investigación, Dashboard e Informe.

## Procedimiento (replicar)

```powershell
npm run build
.\pruebas-de-calidad\caja-negra\CN-04-e2e-playwright\ejecutar.ps1          # -Compilar repite el build
```

El script:

1. fija los límites documentados de `.env.example` (el `.env` local de desarrollo los rebaja);
2. crea la base `dataflow_e2e` si falta con `apps/api/scripts/prepare_e2e_db.py` (nunca la vacía);
3. ejecuta `npx playwright test` con la configuración del proyecto (`apps/web/playwright.config.ts`:
   API en 8001, web en 3100, IA falsa, buzón de correo en disco, en serie con 1 worker);
4. guarda el informe JUnit (`evidencias/junit-e2e.xml`) y la salida (`evidencias/playwright.txt`);
5. `resumir.py` produce `resultados.csv` (un caso por fila) y `metricas.json`.

Las pruebas E2E son las del propio proyecto (`apps/web/tests/e2e`); esta carpeta aporta la ejecución
reproducible, las evidencias y el resumen.

## Resultados

| Archivo                     | Casos | Qué recorre                                                         |
| --------------------------- | ----- | ------------------------------------------------------------------- |
| access.spec.ts              | 3/3   | registro, verificación del correo, inicio de sesión y recuperación  |
| projects.spec.ts            | 1/1   | persistencia, edición, archivo y aislamiento entre cuentas          |
| automatic-overview.spec.ts  | 1/1   | subir un CSV muestra el dashboard sin ningún paso manual            |
| csv.spec.ts                 | 2/2   | descarga íntegra, versiones independientes y error de un CSV inválido |
| limits.spec.ts              | 2/2   | rechazo antes de enviar > 50 MB; CSV de más de 100 000 filas        |
| regional.spec.ts            | 3/3   | CSV regional, PDF con tablas, SQL Server desactivado                |
| xlsx.spec.ts                | 1/1   | Excel: el sistema elige la hoja y lo explica                        |
| related.spec.ts             | 1/1   | archivos relacionados: esquema y vista general                      |
| dataset.spec.ts             | 2/2   | inspección, correcciones que cuentan, textos «sin dato»             |
| comprehension.spec.ts       | 1/1   | grano, fórmulas, relaciones y significados                          |
| analysis.spec.ts            | 1/1   | periodo mensual, medidas y clientes limitados                       |
| criteria.spec.ts            | 1/1   | fecha que describe al registro                                      |
| analyst.spec.ts             | 1/1   | objetivo, factores con significancia y cambio de objetivo           |
| investigation.spec.ts       | 1/1   | plan, árbol, evidencias e historial                                 |
| dashboard.spec.ts           | 1/1   | indicadores con origen, filtros y versión personalizada             |
| report.spec.ts              | 1/1   | vista previa, revisión, versión nueva e historial                   |

Tiempo de cada caso en `resultados.csv`; el más largo es `related.spec.ts` (28,8 s).

## Hallazgos

- Ninguno: los 23 casos pasan en la primera ejecución.
- El script fija los límites documentados antes de lanzar Playwright para que el resultado no
  dependa del `.env` local de desarrollo, que los rebaja.

## Conclusión

Todos los recorridos principales funcionan de extremo a extremo en un navegador real. La prueba
**pasa**.
