# CN-18 — Peticiones simultáneas e idempotencia

| Campo              | Valor                                                                                  |
| ------------------ | -------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                             |
| Técnica            | Pruebas de condiciones de carrera                                                      |
| Objeto de prueba   | `POST /projects/{id}/imports`, `PATCH /projects/{id}`, `POST /auth/register` y la cola |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)                                             |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`                                              |
| Resultado          | **PASA** (9/9)                                                                         |

## Objetivo

Comprobar que las peticiones simultáneas no duplican ni pisan datos.

## Procedimiento (replicar)

```powershell
.\test\caja-negra\CN-18-concurrencia-e-idempotencia\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso | Qué se comprueba                                           | Esperado                          | Obtenido                                   | Resultado |
| ---- | ---------------------------------------------------------- | --------------------------------- | ------------------------------------------ | --------- |
| C01  | 20 envíos simultáneos del mismo archivo con la misma clave | una sola versión                  | {202: 20}, 1 versión                       | PASA      |
| C02  | Ninguno de esos envíos da error del servidor               | 0                                 | 0                                          | PASA      |
| C03  | La misma clave con otro contenido se rechaza               | 409                               | 409 IDEMPOTENCY_CONFLICT                   | PASA      |
| C04  | 5 rondas de 10 ediciones simultáneas: sólo una gana        | 5 guardadas y 45 rechazadas (409) | 5 guardadas, 45 con 409, 0 con otro código | PASA      |
| C04b | El nombre guardado es el de la única edición aceptada      | 5/5                               | 5/5                                        | PASA      |
| C05  | 8 registros simultáneos con el mismo correo                | 1 cuenta y 0 errores 5xx          | {201: 1, 409: 7}, 1 cuenta                 | PASA      |
| C06  | 10 archivos subidos a la vez se aceptan                    | 10                                | 10                                         | PASA      |
| C07  | Los diez terminan y sus resultados son idénticos entre sí  | 0 distintos                       | 0 etapas fallidas, 0 distintos             | PASA      |
| C08  | Con tres workers, ningún trabajo se toma dos veces         | 0                                 | 0                                          | PASA      |

## Hallazgos

- Ninguno.

## Conclusión

No hay duplicados ni cambios perdidos con peticiones simultáneas. La prueba queda como **PASA**.
