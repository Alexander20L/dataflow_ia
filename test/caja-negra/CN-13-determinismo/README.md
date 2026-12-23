# CN-13 — Determinismo: mismo archivo, mismo resultado

| Campo              | Valor                                                  |
| ------------------ | ------------------------------------------------------ |
| Tipo               | Caja negra                                             |
| Técnica            | Repetición desde cero y comparación con una referencia |
| Objeto de prueba   | API y proceso completo                                 |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)             |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`              |
| Resultado          | **PASA** (4/4)                                         |

## Objetivo

Comprobar que el mismo archivo da siempre el mismo resultado: cifras, textos, clasificación y orden.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-13-determinismo\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso | Qué se comprueba                                                  | Esperado      | Obtenido                   | Resultado |
| ---- | ----------------------------------------------------------------- | ------------- | -------------------------- | --------- |
| D01  | Análisis completos idénticos en las dos pasadas y a la referencia | 0 diferencias | 17 análisis, 0 diferencias | PASA      |
| D02  | Efectos sembrados que se encuentran                               | todos         | 21/21                      | PASA      |
| D03  | Condiciones de caja negra por la API                              | todos         | 54/54                      | PASA      |
| D04  | Caminos de caja blanca                                            | todos         | 59/59                      | PASA      |

## Hallazgos

- Ninguno. La IA es simulada o está desactivada: los textos de la IA real pueden cambiar; las cifras, no, porque las calcula el motor.
- La prueba completa, con pytest y navegador, está en `test/determinismo` (`--todo`, una hora).

## Conclusión

Con los mismos datos, el sistema da el mismo resultado. La prueba queda como **PASA**.
