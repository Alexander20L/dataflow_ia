# CN-06 — Rendimiento: latencia, concurrencia y escalabilidad

| Campo              | Valor                                                                      |
| ------------------ | -------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                 |
| Técnica            | Pruebas de carga (latencia p50/p95 con 1 y 10 clientes) y de escalabilidad |
| Objeto de prueba   | API HTTP de lectura, carga de archivos y recorrido automático completo     |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                 |
| Versión probada    | commit `d903270`                                                           |
| Resultado          | **PASA** (5/5 requisitos)                                                  |

## Objetivo

Medir si la aplicación responde con holgura en uso normal y con varias personas a la vez, si acepta
archivos grandes sin hacer esperar, y si el tiempo de lectura crece de forma lineal con el número de
filas hasta el máximo documentado (1 000 000).

## Criterios de aceptación

El proyecto no documenta requisitos de rendimiento, así que fijé umbrales razonables para una
aplicación web interactiva y los justifico:

| Req. | Criterio                                                                        | Justificación                                                 |
| ---- | ------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| R1   | lecturas con 1 cliente: peor p95 ≤ 1 000 ms                                     | límite habitual de respuesta «inmediata» para una persona     |
| R2   | lecturas con 10 clientes simultáneos: peor p95 ≤ 2 000 ms, 0 errores            | el doble de margen bajo concurrencia, sin fallos              |
| R3   | aceptar (202) un CSV grande en ≤ 10 s                                           | la carga se procesa en segundo plano; aceptar debe ser rápido |
| R4   | leer 1 000 000 de filas dentro de `DATAFLOW_PROCESSING_TIMEOUT_SECONDS` (300 s) | el máximo documentado debe caber en el plazo                  |
| R5   | el tiempo por fila de 100 000 a 1 000 000 filas crece ≤ ×2                      | escalabilidad aproximadamente lineal                          |

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-06-rendimiento\ejecutar.ps1
```

1. Sube un CSV de ventas de 10 000 filas y espera el recorrido completo (lectura, análisis,
   comprensión, exploración, dashboard e informe), anotando el tiempo de cada etapa.
2. Hace 40 lecturas de cada una de 9 rutas (`/auth/me`, `/projects`, `/versions/{id}`, `/progress`,
   `/preview`, `/inspection`, `/comprehension`, `/dashboard`, `/report`) con 1 cliente y luego con
   10 hilos a la vez.
3. Sube un CSV grande y mide cuánto tarda en aceptarse; luego cancela su procesamiento.
4. Sube CSV de 1 000, 10 000, 100 000 y 1 000 000 filas y mide el tiempo de lectura de cada uno.

Los datos se generan con semilla fija dentro de la prueba; el servidor corre en el mismo equipo
(Windows 10, ver `entorno.json`), con IA determinista.

## Resultados

| Req. | Obtenido                                                      | Resultado |
| ---- | ------------------------------------------------------------- | --------- |
| R1   | peor p95 93,2 ms (`/comprehension`)                           | PASA      |
| R2   | peor p95 333,1 ms (`/dashboard`), 0 errores en 360 peticiones | PASA      |
| R3   | 202 en 1,24 s (CSV de 44,3 MiB)                               | PASA      |
| R4   | 1 000 000 de filas (34,2 MiB) leídas en 106,4 s               | PASA      |
| R5   | ×0,78 (136,5 → 106,4 µs por fila)                             | PASA      |

Lectura por tamaño:

| Filas     | MiB   | Segundos | µs por fila |
| --------- | ----- | -------- | ----------- |
| 1 000     | 0,03  | 4,27     | 4 267       |
| 10 000    | 0,32  | 5,29     | 529         |
| 100 000   | 3,32  | 13,65    | 137         |
| 1 000 000 | 34,17 | 106,38   | 106         |

Recorrido completo de 10 000 filas: 10,3 s (análisis 5,55 s; comprensión 1,25 s; exploración 0,59 s;
dashboard 0,51 s; informe 0,27 s). Detalle de cada ruta en `evidencias/lecturas.csv` y de cada etapa
en `evidencias/etapas-10k.csv`.

## Hallazgos

- Hay un coste fijo de unos 4 s por carga (cola, subproceso aislado de ingesta y arranque de Python);
  por eso el tiempo por fila baja al crecer el archivo. Con archivos grandes domina el coste lineal.
- Con 10 clientes la latencia sube ×3,6 (93 → 333 ms) sin ningún error: la API atiende las lecturas
  en paralelo sin bloquearse.
- El archivo «grande» de R3 quedó en 44,3 MiB (480 000 filas recortadas a 50 MiB no alcanzan el
  tope). La aceptación de exactamente 50 MiB ya está comprobada en CN-01; aquí se mide el tiempo.
- Las cifras dependen del equipo; sirven como línea base para comparar versiones futuras en el mismo
  entorno, no como garantía en producción.

## Conclusión

Todas las respuestas quedan muy por debajo de los umbrales, la concurrencia no produce errores y la
lectura escala de forma lineal hasta el máximo documentado. La prueba **pasa**.
