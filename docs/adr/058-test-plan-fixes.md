# ADR-058 — Correcciones del plan de pruebas de la web

Estado: aceptado e implementado en la Fase 39 (API 0.48.0, sin migración). Documentación:
[Fase 39](../architecture/phase-39.md).

## Contexto

El 10/12/2026 se ejecutó el plan de pruebas de la web: 30 casos en 5 áreas sobre la aplicación
local (0.47.0) con la IA real. El resultado fue de 19 PASE, 11 OBSERVADO y ninguno bloqueante.
Al revisar el código, uno de los observados (2.4, CSV vacío) resultó no ser un defecto: el
formulario sí avisa «El archivo está vacío.» al elegirlo, y «Continuar» sin archivo crea un
proyecto vacío, opción que la pantalla ofrece a propósito.

## Decisión

1. **Origen de una cifra filtrada.**
   - Ruta nueva `POST /versions/{id}/dashboard/records`. Recibe los filtros del dashboard (los
     mismos de `/dashboard/filter`) más `limit` y `offset`, y devuelve un `RecordsPage` con los
     registros que los cumplen.
   - Con filtros, «Ver los registros» abre un diálogo con esos registros. Antes llevaba a la
     tabla entera.
2. **Lista de proyectos.**
   - `ProjectResponse` añade `latest_version`: archivo, estado, filas, columnas y número de
     versiones de la última versión.
   - Lo calcula `bootstrap/project_data.py`, así que `projects` sigue sin importar `datasets`
     ni `executions`.
   - La lista muestra «archivo · N versiones» y los registros. Antes mostraba el nombre dado al
     crear el proyecto («Sin dataset» si se subió después) y nunca los registros.
3. **Textos de la investigación** (son textos; las reglas no cambian):
   - cifras con coma decimal (`es()` en `exploration/plan.py`);
   - cuando una comprobación o la corrección por comparaciones múltiples cambian la clase, la
     decisión se reescribe con la etiqueta nueva (`relabel`);
   - la pregunta «¿Qué X explica el cambio reciente de la suma/el promedio de Y?» nombra la
     agregación, para que dos preguntas distintas no se lean iguales;
   - si el motivo de la IA trae cifras propias, se omite en lugar de mostrar
     «Motivo retirado…»;
   - en la web, «de el %» pasa a «del %».
4. **`automatic-report-v3`:**
   - **Estacionalidad:** un hallazgo de estacionalidad sólo es relevante con al menos 36 meses
     (tres ciclos). Con 24 a 35 se presenta como descriptivo. Con dos años, un índice por mes
     no separa la estacionalidad de una tendencia o de un salto de nivel. En la prueba, un salto
     del último trimestre salía como «Estacionalidad de importe — Hallazgo relevante».
   - **Etiquetas en español:** escalas (identificador, intervalo, razón…) y dimensiones de
     calidad (Validez, Completitud…).
5. **Web:**
   - diálogos centrados: el reinicio de márgenes anulaba el `margin: auto` nativo de `<dialog>`;
   - singular y plural en «1 registro contiene» y «1 llamada a la IA»;
   - nombres accesibles en las casillas de los filtros y en «Aprobar» y «Rechazar»;
   - al cerrar sesión, la dirección pasa a `/login`;
   - un indicador sin valor explica que no se puede calcular (con o sin filtros);
   - mientras se repite una investigación, un botón lleva a las anteriores.

## Decisiones tomadas sin consulta

- **Sin versión nueva de la investigación.** Los cambios de la investigación son de redacción;
  sus reglas de cálculo y de clase no cambian. Las investigaciones ya publicadas conservan sus
  textos.
- **La estacionalidad se decide en el informe, no en `analytics.automatic@1`.** Cambiar el
  análisis automático obligaba a un catálogo nuevo. El informe ya decide qué hallazgos son
  principales. Los meses se leen de `coverage` («N meses seguidos»), que escribe la misma regla.
- **La última versión es la de número más alto.** En archivos relacionados puede ser una tabla y
  no la vista unida; por eso la lista indica cuántas versiones hay.
- **`pruebas-de-calidad/**/evidencias/` (hoy `test/**/evidencias/`) en `.prettierignore`.** Son salidas generadas que se
  conservan byte a byte. Los README y `metricas.json` de esa carpeta (PR 58) se formatearon con
  Prettier para que `format:check` pase.

## Límites

- Los 178 valores atípicos de una serie con un salto de nivel se mantienen: la regla de Tukey
  los marca correctamente, porque tras el salto esos valores sí se salen del rango.
- El diálogo de registros filtrados no ordena ni busca: muestra los registros en su orden.
