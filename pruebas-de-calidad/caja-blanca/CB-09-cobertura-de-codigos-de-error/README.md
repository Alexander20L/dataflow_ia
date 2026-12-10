# CB-09 — Cobertura de los códigos de error estables

| Campo              | Valor                                                                                  |
| ------------------ | -------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (inventario estático del código + cobertura dinámica de CB-01)             |
| Técnica            | Cobertura de condiciones de error (cada lugar del código que crea un error con código) |
| Objeto de prueba   | Todos los errores con código estable del backend (`ApplicationError` y sus fábricas)   |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                             |
| Versión probada    | commit `d903270`                                                                       |
| Resultado          | **OBSERVADO** (46,9 % verificados y 56,6 % ejercitados; umbral 80 %)                   |

## Objetivo

La API promete errores estables con `code` y `correlation_id` (CLAUDE.md, «Errores API estables»). Esta
prueba mide cuántos de esos códigos tienen una prueba que los compruebe y cuántos se llegan a provocar
al ejecutar la batería, para localizar los caminos de error que nadie ha probado.

## Método

`codigos.py` hace cuatro mediciones independientes:

1. **Inventario (estático)**: recorre el AST de `apps/api/src/dataflow` y anota cada llamada
   `ApplicationError("CODIGO", …)` o a sus fábricas (`fail`, `problem`, `failure`, `refusal`,
   `AIProviderError`) con un código en MAYÚSCULAS_CON_GUIONES.
2. **Verificado**: el código aparece literalmente en alguna prueba del proyecto (`apps/api/tests/**/*.py`
   o `apps/web/tests/**/*.ts`), es decir, alguna prueba espera ese error.
3. **Ejercitado**: alguna de las líneas que crean el error se ejecutó durante la batería, según el
   `coverage.json` de CB-01.
4. **Observado desde fuera**: el código aparece en los resultados o evidencias de las pruebas de caja
   negra de esta carpeta (`caja-negra/*/resultados.csv` y `evidencias/*.txt`).

Criterio: al menos el 80 % de los códigos verificados y el 80 % ejercitados; si no, OBSERVADO.

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-01-cobertura-backend\ejecutar.ps1   # si no se ha hecho
.\pruebas-de-calidad\caja-blanca\CB-09-cobertura-de-codigos-de-error\ejecutar.ps1
```

`codigos-de-error.csv` lista cada código con su módulo, los lugares donde se crea y las tres marcas;
`metricas.json` resume y enumera los que no tienen ninguna prueba.

## Resultados

| Métrica                                               | Valor                                                      |
| ----------------------------------------------------- | ---------------------------------------------------------- |
| Códigos distintos                                     | 228                                                        |
| Lugares del código que crean errores                  | 421                                                        |
| Verificados por una prueba                            | 107 (46,9 %)                                               |
| Ejercitados por la batería                            | 129 (56,6 %)                                               |
| Sin ninguna prueba (ni verificados ni ejercitados)    | 84                                                         |
| Observados en las pruebas de caja negra               | 20                                                         |
| Sin prueba del proyecto pero cubiertos por caja negra | 2 (`ACCOUNT_UNAVAILABLE` en CN-02, `CSV_HEADERS` en CN-01) |

Códigos con alguna prueba, por módulo (`con_alguna_prueba_por_modulo`):

| Módulo        | Con prueba | Módulo       | Con prueba |
| ------------- | ---------- | ------------ | ---------- |
| analytics     | 18/20      | identity     | 8/10       |
| understanding | 11/12      | executions   | 6/8        |
| cleaning      | 14/17      | projects     | 3/5        |
| bootstrap     | 27/54      | datasets     | 2/7        |
| ingestion     | 21/42      | integrations | 23/41      |

Los 84 códigos sin prueba se concentran en `bootstrap` (27: «aún no está listo» de cada pestaña,
artefactos heredados, base de datos o entorno no disponibles), `ingestion` (21: tipos de contenido,
PDF, copias de bases), `integrations` (18: errores del proveedor de IA y de los lectores de PDF,
PostgreSQL, SQL Server y Excel) y `datasets` (5).

## Hallazgos

- Menos de la mitad de los códigos de error tiene una prueba que lo espere. Las pruebas del proyecto se
  centran en los caminos felices y en los errores de validación; los errores de infraestructura
  (proveedor de IA caído, tiempo agotado, base no disponible) y los de los lectores (PDF cifrado,
  límites de Excel) quedan sin comprobar.
- Hay códigos del modelo antiguo (Fases 4–10: `LEGACY_*`, `PLAN_HASH_MISMATCH`, `SEMANTIC_*`) que ya no
  son alcanzables desde la API pública (ADR-026); conviene revisarlos para retirarlos o marcarlos.
- `ACCOUNT_UNAVAILABLE` (correo ya registrado) no lo prueba la batería del proyecto, pero sí CN-02; se
  recomienda añadir esa prueba al proyecto.
- Prioridad sugerida para nuevas pruebas: errores del proveedor de IA (`AI_TIMEOUT`, `AI_RATE_LIMITED`,
  `AI_INVALID_OUTPUT`), PDF (`PDF_ENCRYPTED`, `PDF_PAGE_LIMIT`) y los «no listo» de cada pestaña, que la
  interfaz muestra a la persona.

## Conclusión

La medición encuentra un hueco real de pruebas en los caminos de error: 84 de 228 códigos no los
comprueba ni los provoca ninguna prueba. El resultado es **OBSERVADO** y la lista exacta para cerrarlo
está en `metricas.json` (`codigos_sin_ninguna_prueba`).
