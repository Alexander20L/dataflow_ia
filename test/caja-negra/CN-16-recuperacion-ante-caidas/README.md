# CN-16 — Recuperación ante caídas a mitad de un análisis

| Campo              | Valor                                          |
| ------------------ | ---------------------------------------------- |
| Tipo               | Caja negra                                     |
| Técnica            | Inyección de fallos (corte brusco de procesos) |
| Objeto de prueba   | Worker, API y cola de trabajos                 |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)     |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`      |
| Resultado          | **OBSERVADO** (11/14)                          |

## Objetivo

Comprobar que un corte brusco no pierde, duplica ni altera un análisis.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-16-recuperacion-ante-caidas\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso  | Qué se comprueba                                                      | Esperado                                    | Obtenido                                                                                  | Resultado |
| ----- | --------------------------------------------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------- | --------- |
| F01   | El corte deja a medias un trabajo de cada tipo                        | carga, comprensión, investigación e informe | ['csv_import', 'comprehension', 'exploration', 'automatic_report']                        | PASA      |
| F02   | Justo tras el corte, la web responde y no da por fallido el análisis  | ninguno fallido                             | ninguno                                                                                   | PASA      |
| F03   | Un archivo subido sin worker se acepta y espera en la cola            | 202                                         | 202, en cola                                                                              | PASA      |
| F04   | Tras cortar y arrancar la API, la sesión sigue abierta                | 200                                         | 200                                                                                       | PASA      |
| F05.1 | csv_import-0: termina solo y da lo mismo que sin interrupciones       | 0 diferencias                               | 0 diferencias, a los 82 s                                                                 | PASA      |
| F05.2 | comprehension-0: el análisis cortado termina solo                     | 0 etapas fallidas                           | queda incompleto: ['comprehension']; aviso en pantalla y análisis básico disponible: True | OBSERVADO |
| F05.3 | exploration-0: el análisis cortado termina solo                       | 0 etapas fallidas                           | queda incompleto: ['exploration']; aviso en pantalla y análisis básico disponible: True   | OBSERVADO |
| F05.4 | automatic_report-0: termina solo y da lo mismo que sin interrupciones | 0 diferencias                               | 0 diferencias, a los 85 s                                                                 | PASA      |
| F05.5 | automatic_report-1: el análisis cortado termina solo                  | 0 etapas fallidas                           | queda incompleto: ['report']; aviso en pantalla y análisis básico disponible: True        | OBSERVADO |
| F05.6 | sin worker: termina solo y da lo mismo que sin interrupciones         | 0 diferencias                               | 0 diferencias, a los 120 s                                                                | PASA      |
| F05r  | Volver a subir el archivo recupera el análisis completo               | 0 diferencias                               | 0 diferencias                                                                             | PASA      |
| F06   | Cada trabajo cortado queda registrado como intento caducado           | ≥ 4                                         | [('expired', 5), ('succeeded', 40)]                                                       | PASA      |
| F07   | Ningún trabajo se publica dos veces                                   | 0                                           | 0                                                                                         | PASA      |
| F08   | No queda ningún trabajo colgado                                       | 0                                           | 0                                                                                         | PASA      |

## Hallazgos

- **Si el worker cae durante la comprensión, la investigación o el informe, el análisis queda incompleto.** Esas etapas tienen un solo intento para no pagar dos veces la misma llamada a la IA (ADR-029 y ADR-033). El dashboard tiene la misma configuración.
- La pantalla avisa y el análisis básico sigue disponible. Volver a subir el archivo lo completa.
- Mejora propuesta: reintentar cuando el trabajo cortado no llegó a llamar a la IA.
- El plazo de proceso se fijó en 60 s: un trabajo cortado se retoma a los 120 s. Con el valor por defecto (300 s) tarda más.

## Conclusión

La lectura del archivo y la cola se recuperan solas; las etapas con IA, no. La prueba queda como **OBSERVADO**.
