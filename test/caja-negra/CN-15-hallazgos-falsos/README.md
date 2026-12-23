# CN-15 — Hallazgos falsos y efectos reales

| Campo              | Valor                                                          |
| ------------------ | -------------------------------------------------------------- |
| Tipo               | Caja negra                                                     |
| Técnica            | Datos sintéticos con respuesta conocida e intervalos de Wilson |
| Objeto de prueba   | Pestaña Investigación (`GET /versions/{id}/exploration`)       |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)                     |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`                      |
| Resultado          | **OBSERVADO** (5/6)                                            |

## Objetivo

Comprobar que el sistema no anuncia diferencias que no existen y que encuentra las que sí existen.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-15-hallazgos-falsos\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso | Qué se comprueba                                            | Esperado                        | Obtenido                | Resultado |
| ---- | ----------------------------------------------------------- | ------------------------------- | ----------------------- | --------- |
| H01  | Archivos sin efecto en los que se anuncia alguna diferencia | como mucho 1 de 20 (5 %)        | 0/20                    | PASA      |
| H02  | Proporción de hallazgos significativos que son falsos       | compatible con el 5 % (IC 95 %) | 4/61 (IC 0.026 a 0.157) | PASA      |
| H03  | Hallazgos falsos que llegan a mostrarse a la persona        | 0                               | 0                       | PASA      |
| H04  | Efectos grandes (0,8 desviaciones) detectados y mostrados   | 20/20                           | 20/20                   | PASA      |
| H05  | Efectos medianos (0,5) detectados                           | ≥ 16/20                         | 20/20                   | PASA      |
| H06  | Efectos medianos que además se muestran                     | ≥ 16/20                         | 11/20                   | OBSERVADO |

## Hallazgos

- **Nueve de los 20 efectos medianos se detectan pero se descartan** por poco importantes, y la persona no los ve. Conviene revisar el umbral de relevancia.
- Los 20 efectos pequeños: 17 detectados y ninguno mostrado. Es la conducta prevista, sin criterio de aceptación.
- Las cifras coinciden con las del experimento D de `test/evaluacion`, hecho en otro equipo.

## Conclusión

Los hallazgos falsos están controlados; el precio es ocultar parte de los efectos medianos. La prueba queda como **OBSERVADO**.
