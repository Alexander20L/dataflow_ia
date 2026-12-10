# CN-02 — Registro, verificación del correo, inicio de sesión y recuperación de contraseña

| Campo              | Valor                                                                                                           |
| ------------------ | --------------------------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                                      |
| Técnica            | Valores límite (registro), transición de estados (verificación y recuperación) y particiones (inicio de sesión) |
| Objeto de prueba   | `POST /auth/register`, `/auth/email-verification(/resend)`, `/auth/login`, `/auth/password-reset(/confirm)`     |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                                      |
| Versión probada    | commit `d903270`                                                                                                |
| Resultado          | **PASA** (32/32)                                                                                                |

## Objetivo

Comprobar las reglas de acceso a una cuenta desde fuera: qué datos acepta el registro, cuándo se
puede usar la cuenta, cómo se bloquean los intentos repetidos y que la recuperación de contraseña no
revela qué correos existen.

## Especificación de partida (Fases 35 y 36)

- Registro: nombre de 2 a 80 caracteres (sin sólo espacios), contraseña de 12 a 128, correo válido de
  hasta 254 caracteres; un correo ya registrado no crea otra cuenta.
- Verificación: código de 6 dígitos por correo, 5 intentos, caduca a los 15 min, reenvío tras 60 s; sin
  verificar no se pueden crear proyectos.
- Inicio de sesión: el mismo mensaje para «correo inexistente» y «contraseña incorrecta»; como mucho 15
  intentos por correo (y 100 por IP) cada 15 min.
- Recuperación: siempre 202 (no revela si el correo existe), código de un solo uso, contraseña nueva
  con la misma política.

## Casos y resultados

| Grupo        | Casos   | Qué se prueba                                                                                                                                                                   | Resultado |
| ------------ | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| Registro     | R01–R14 | válido; nombre 1/2/80/81 y sólo espacios; contraseña 11/12/128/129; correo sin @, 254 y 255; repetido                                                                           | 14/14     |
| Verificación | V01–V07 | sin verificar → 403 `EMAIL_NOT_VERIFIED`; código de 5 dígitos → 422; reenvío < 60 s → 429; 5 fallos y después el correcto → bloqueado; correcto → 200; ya puede crear proyectos | 7/7       |
| Sesión       | L01–L04 | correcta → 200; contraseña mala → 401; correo inexistente → mismo 401 y mensaje; 16 intentos → 15×401 y el 16.º 429                                                             | 4/4       |
| Recuperación | P01–P07 | 202 con correo existente e inexistente; contraseña de 11 → 422; confirmar → 200; la anterior deja de servir; la nueva sirve; reusar el código → 422                             | 7/7       |

El detalle (esperado, obtenido y código de error de cada caso) está en `resultados.csv` y la salida
completa en `evidencias/ejecucion.txt`. Los códigos de verificación se leen del buzón en disco
(`DATAFLOW_EMAIL_PROVIDER=outbox`), como hace la interfaz con un correo real.

Algunos códigos observados: `ACCOUNT_UNAVAILABLE` (409, correo repetido), `EMAIL_RESEND_TOO_SOON`,
`EMAIL_CODE_INVALID`, `EMAIL_CODE_EXPIRED` (tras agotar los intentos), `INVALID_CREDENTIALS`,
`RESET_CODE_INVALID`.

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-02-acceso-y-cuentas\ejecutar.ps1
```

Antes de empezar, el script espera a que queden al menos 60 intentos de acceso libres en la ventana de
15 minutos (`Esperar-Intentos`, ver Hallazgos).

## Hallazgos

- Con 5 códigos fallidos, el correcto se rechaza como `EMAIL_CODE_EXPIRED`: el código queda anulado y
  hay que pedir otro. Es seguro; el mensaje podría decir «demasiados intentos» para ser más claro.
- El límite cuenta **todos** los intentos de un correo (también los correctos) y los registros cuentan
  para el límite por IP. En la primera versión de la prueba, L04 reutilizaba un correo con intentos
  previos y P01–P07 agotaron el límite de 100 por IP, porque todas las pruebas salen de 127.0.0.1. La
  prueba usa ahora un correo sin intentos y los scripts esperan a tener margen. La API no confía en
  `X-Forwarded-For` (`proxy_headers=False`), así que ese límite no se puede saltar falseando la IP.

## Conclusión

Todas las reglas de acceso se cumplen en sus límites y en sus transiciones de estado, sin revelar qué
correos existen. La prueba **pasa**.
