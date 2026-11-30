# ADR-053 — Archivos de hasta 50 MB y 1 000 000 de filas

Estado: aceptado e implementado en la Fase 34 (API 0.43.0, sin migración). Documentación:
[Fase 34](../architecture/phase-34.md).

## Contexto

El asesor del proyecto pidió que DataFlow acepte archivos más grandes. Desde la Fase 1 el
límite era de 5 MB y 100 000 filas por archivo, y estaba repetido en varios sitios:

- la configuración, con un tope fijo;
- el contrato interno de los planes (`ProcessingConfig.max_rows ≤ 100000`) y el del conector;
- las rutas de carga y sus mensajes;
- el proxy de Next;
- las pantallas de carga;
- Caddy, en producción.

Además, cada trabajo tenía 60 s como mucho para leer y calcular y una lease fija de 120 s. El
worker tenía 512 MB (1 GB en producción), y el perfil y el análisis automático recorren las
filas en Python.

## Decisión

1. **50 MB y 1 000 000 de filas por archivo** (`DATAFLOW_MAX_UPLOAD_BYTES`,
   `DATAFLOW_MAX_CSV_ROWS`), con esos valores como tope. Los archivos relacionados aceptan hasta
   50 MB cada uno y 100 MB en total. Los límites de 128 columnas y de la cuota de la cuenta no
   cambian.
2. **Plazo configurable**: `DATAFLOW_PROCESSING_TIMEOUT_SECONDS` pasa a 300 s por defecto y
   admite hasta 600 s. La lease de cada trabajo ya no es fija: se calcula como plazo + 20 s, y
   nunca baja de 120 s (`ProcessingConfig.with_timeout`, `lease_for`). Los planes guardados
   conservan su lease de 120 s.
3. **La investigación usa el plazo del trabajo**: `ExplorationLimits.max_seconds` pasa de 95 a
   295 s. Con un archivo grande, los cálculos consumían los 95 s y la IA no llegaba a juzgar
   (`AI_TIMEOUT`).
4. **Memoria**: el worker pasa a 3 GB en Compose y en producción, y la API a 1,5 GB en local.
5. **Optimizaciones sin cambiar resultados**:
   - En `analytics.engine.accumulate`, la clave JSON de cada grupo se calcula una vez por
     combinación de valores, no una vez por fila.
   - Una métrica sin filtros no los evalúa fila por fila.
   - En `understanding.analysis.dependencies`, los pares se cuentan de una vez y se descartan
     los determinantes sin valores repetidos.

   Los artefactos `profile.json`, `quality.json` y `automatic.json` del archivo de medición son
   idénticos byte a byte antes y después.

## Decisiones tomadas sin consulta

- **Un solo límite para los CSV, los Excel y las tablas de una base**: cada tabla es un
  original y usa los mismos topes. El tope total de una copia de base (200 MB) no cambia.
- **Lease calculada y no un campo nuevo de la configuración**: un plan que no la trae la
  calcula, y uno guardado conserva la suya. El hash de configuración de un plan con los valores
  de antes no cambia.
- **El plazo de los trabajos con IA nunca es menor que el de procesamiento**: ya era así
  (`ai_job_config`); con 300 s también cubre la investigación de un archivo grande.
- **Se corrige de paso el proxy de «Ver esquema» sin proyecto**: la ruta
  `imports/related/inspect` (D-02) caía en el límite general de 64 KB del proxy.

## Alternativas descartadas

- **Reescribir el perfil y el análisis automático en Polars**: es el camino para pasar de
  1 M filas, pero cambia código protegido por pruebas de referencia y no hace falta para
  50 MB.
- **Muestrear filas en los archivos grandes**: contradice el principio de conteos exactos
  sobre todo el dataset (ADR-026).
- **Mantener la lease fija y trocear los trabajos**: el recorrido por etapas ya lo trocea; lo
  que tardaba era un único paso.

## Consecuencias

- Analizar un archivo de 50 MB tarda unos minutos y el worker necesita unos 1,4 GB de memoria
  en el pico; el servidor recomendado en `docs/operations/deployment.md` (8 GB) basta.
- Un worker caído tarda hasta plazo + 20 s en devolver su trabajo a la cola (antes, 120 s).
- Las peticiones que se responden al momento (subir el archivo, «Ver esquema» de un Excel o de
  archivos relacionados) deben caber en los 100 s de un túnel de Cloudflare. Las cargas se
  aceptan en segundos, porque el análisis va por la cola.
