# CN-05 — Conformidad con el contrato OpenAPI

| Campo              | Valor                                                                                       |
| ------------------ | ------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                  |
| Técnica            | Pruebas de contrato: cada respuesta real se valida contra `contracts/openapi/dataflow.json` |
| Objeto de prueba   | Las 74 operaciones de la API HTTP (OpenAPI 3.1, API 0.47.0)                                 |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                  |
| Versión probada    | commit `d903270`                                                                            |
| Resultado          | **OBSERVADO** (79/80 respuestas conformes; 74/74 operaciones ejercitadas)                   |

## Objetivo

El contrato OpenAPI es la fuente de la que se genera el cliente de la web. Esta prueba comprueba que
lo que la API responde de verdad coincide con lo documentado: código HTTP, tipo de contenido y forma
del cuerpo (propiedades obligatorias, tipos, enumerados, formatos y propiedades no documentadas).

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-05-contrato-openapi\ejecutar.ps1
```

1. **Autoprueba del validador.** `validador.py` es un validador mínimo de JSON Schema 2020-12 escrito
   para esta prueba (sólo biblioteca estándar; no añade dependencias). Antes de usarlo se comprueba
   que acepta un cuerpo válido y rechaza cinco violaciones conocidas de `AnnotationRequest`.
2. **Fase 1.** Con una cuenta nueva sube un CSV de 300 filas, espera todas sus etapas y llama a cada
   operación de lectura con recursos reales.
3. **Fase 2.** Ejercita el resto: registro, verificación, sesión y recuperación; Excel, PDF y archivos
   relacionados; anotaciones, significados, objetivo, valoraciones, filtros, personalización del
   dashboard, control de la investigación, versiones del informe, evidencias, copias de bases y la
   inspección de PostgreSQL y SQL Server contra `127.0.0.1` (que debe rechazarse).
4. Provoca los errores documentados (401, 403, 404, 409, 415, 422, 429, 503) para validar que todos
   devuelven `ErrorResponse`.

Cada respuesta (operación, código, tipo, errores del validador) queda en `resultados.csv`; los
cuerpos, en `evidencias/respuestas.json`.

## Resultados

| Métrica                  | Valor                                                      |
| ------------------------ | ---------------------------------------------------------- |
| Autoprueba del validador | 7/7                                                        |
| Operaciones ejercitadas  | 74/74 (100 %)                                              |
| Respuestas validadas     | 80                                                         |
| Respuestas conformes     | 79 (98,8 %)                                                |
| Códigos HTTP observados  | 200, 201, 202, 204, 401, 403, 404, 409, 415, 422, 429, 503 |

| Operación               | Obtenido                                | Documentado                | Resultado |
| ----------------------- | --------------------------------------- | -------------------------- | --------- |
| las demás 79 respuestas | código, tipo y cuerpo según el contrato | —                          | PASA      |
| `requestPasswordReset`  | 202 sin cuerpo y sin `Content-Type`     | 202 con `application/json` | FALLA     |

## Hallazgos

- **Contrato de `POST /auth/password-reset` (severidad 4 - Baja).** La implementación
  (`apps/api/src/dataflow/modules/identity/presentation.py:122`) devuelve `Response(status_code=202)`
  vacío, pero el contrato generado declara un cuerpo `application/json` (con esquema vacío) porque la
  ruta no indica `response_class`. La web funciona porque no lee ese cuerpo, pero un cliente que siga
  el contrato intentaría leer JSON de una respuesta vacía. Corrección propuesta: declarar
  `response_class=Response` (o un 202 sin contenido) en la ruta y regenerar el contrato.
- Todas las respuestas de error cumplen `ErrorResponse` (`code`, `message`, `correlation_id`).
- La primera ejecución sólo llegó a 43 de 74 operaciones; añadí la fase 2 para cubrirlas todas.

## Conclusión

La API respeta su contrato en 79 de 80 respuestas, cubriendo las 74 operaciones. La única diferencia
es de documentación (una respuesta vacía declarada como JSON), por lo que el resultado es
**OBSERVADO**.
