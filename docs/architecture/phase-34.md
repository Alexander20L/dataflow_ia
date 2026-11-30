# Fase 34 — Archivos de hasta 50 MB y 1 000 000 de filas

Estado: **implementada** (API 0.43.0, sin migración). Decisión:
[ADR-053](../adr/053-large-files.md).

## Objetivo

Que DataFlow analice archivos diez veces mayores que antes, con el mismo recorrido automático,
los mismos resultados exactos sobre todas las filas y la IA completa. Lo pidió el asesor del
proyecto.

## Decisiones del usuario

1. **50 MB y 1 000 000 de filas** por archivo (antes 5 MB y 100 000).
2. **La IA se queda con Anthropic**: el respaldo con OpenRouter se dejó para más adelante.

## Qué se cambió

| Freno                             | Antes                    | Fase 34                                     |
| --------------------------------- | ------------------------ | ------------------------------------------- |
| Tamaño de un archivo              | 5 MB                     | 50 MB (`DATAFLOW_MAX_UPLOAD_BYTES`)         |
| Filas de una tabla                | 100 000                  | 1 000 000 (`DATAFLOW_MAX_CSV_ROWS`)         |
| Archivos relacionados             | 5 MB cada uno, 10 MB     | 50 MB cada uno, 100 MB en total             |
| Plazo de leer y calcular          | 45 s (tope 60)           | 300 s (tope 600)                            |
| Lease de un trabajo               | 120 s fijos              | plazo + 20 s, nunca menos de 120            |
| Tiempo de la investigación        | 95 s                     | 295 s (lo que deja el plazo del trabajo)    |
| Memoria del worker                | 512 MB (1 GB producción) | 3 GB                                        |
| Memoria de la API (Compose local) | 768 MB                   | 1,5 GB                                      |
| Proxy de Next                     | 5 MB (15 s)              | 50 MB, relacionados 150 MB en base64 (60 s) |
| Caddy (producción)                | 20 MB                    | 160 MB                                      |

No cambian: 128 columnas, 10 000 caracteres por campo, la cuota de originales de la cuenta
(1 GB) y el tope de una copia de base de datos (200 MB). Los planes guardados conservan sus
límites y su lease (el hash de configuración de un plan con los valores de antes es el mismo).

## Medición

Un CSV sintético de ventas de 690 000 filas × 11 columnas (49,8 MB). Se mide el recorrido
completo dentro de Docker, a través del proxy web y con la IA real (Claude), en el portátil de
desarrollo (worker con 2 CPU):

| Etapa                               | Tiempo      |
| ----------------------------------- | ----------- |
| Subida (respuesta 202)              | 2–5 s       |
| Lectura, perfil, calidad, hallazgos | 121–146 s   |
| Inspección                          | 6–8 s       |
| Comprensión (IA)                    | 20–24 s     |
| Investigación (IA)                  | 100–111 s   |
| Dashboard                           | 28–31 s     |
| Informe                             | 14–20 s     |
| **Total**                           | **≈ 5 min** |

Pico de memoria del worker: **1,34 GB** (el límite anterior, 512 MB, lo habría matado).

### Optimizaciones (resultados idénticos)

El paso más lento era la lectura de la carga (`ingestion.read_csv` → `understanding.profile@4`
→ `quality.evaluate@3` → `analytics.automatic@1`), que recorre las filas en Python. Con un
perfilado se aplicaron dos cambios que no alteran ningún resultado:

- **Motor de consultas** (`analytics/engine.py`, `accumulate`): la clave JSON canónica de cada
  grupo se calcula una vez por combinación de valores (`memo_part`), no por fila; una métrica
  sin filtros no los evalúa fila por fila.
- **Dependencias entre columnas** (`understanding/analysis.py`, `dependencies`): los pares se
  cuentan de una vez con `Counter`, y un determinante sin valores repetidos se descarta antes
  de recorrer sus pares (no puede tener dependencias).

| Paso                      | Antes | Después |
| ------------------------- | ----- | ------- |
| `understanding.profile@4` | 44 s  | 36 s    |
| `quality.evaluate@3`      | 54 s  | 38 s    |
| `analytics.automatic@1`   | 105 s | 51 s    |

Los artefactos `profile.json`, `quality.json` y `automatic.json` del archivo de medición son
idénticos byte a byte antes y después, y las pruebas de referencia (`test_text_golden.py`,
`test_analytics_query_v1_golden.py`) pasan sin regenerar nada.

### Problema encontrado al medir

Con el archivo grande, la investigación terminaba sus 20 nodos, pero la IA no llegaba a
juzgarlos (`AI_TIMEOUT`): los cálculos consumían casi todo su límite de 95 s. Con 295 s, la
propuesta y los dos juicios de relevancia terminan dentro del plazo.

## Interfaz

- Límites en un solo archivo (`apps/web/src/lib/limits.ts`), usados por las pantallas de carga
  y por el proxy.
- Las pantallas dicen «hasta 50 MB» y, para los archivos relacionados, «50 MB cada uno y
  100 MB en total»; un archivo o un conjunto que lo supera se rechaza antes de enviarlo.
- Corrección de paso: el proxy no reconocía la ruta de «Ver esquema» sin proyecto
  (`imports/related/inspect`, defecto D-02) y la limitaba a 64 KB.

## Límites conocidos

- Un archivo de 50 MB tarda unos 5 minutos en completar el recorrido; la pantalla muestra el
  progreso por etapas.
- Las respuestas inmediatas («Ver esquema» de un Excel grande o de archivos relacionados)
  deben caber en los 100 s de un túnel de Cloudflare.
- Para pasar de 1 M filas habría que reescribir el perfil y el análisis automático en Polars
  (hoy recorren filas en Python): queda fuera de esta fase.

## Pruebas

- `tests/test_phase34_large_files.py`: topes por defecto, lease calculada, planes guardados y
  plazo de los trabajos con IA.
- `tests/test_csv_ingestion.py`: 413 por encima de 50 MB con el límite en el mensaje.
- `tests/test_phase29_1_ai_limits.py`: la investigación dispone del plazo del trabajo.
- E2E `limits.spec.ts`: la interfaz anuncia y aplica los límites y un CSV de 150 000 filas se
  carga entero.
