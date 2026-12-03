# Fase 35 — Verificación del correo

Estado: **implementada** (API 0.44.0, migración 0031). Decisión:
[ADR-054](../adr/054-email-verification.md).

## Objetivo

Que solo use DataFlow quien controla el correo con el que se registró. Lo pidió el asesor del
proyecto tras registrarse con una dirección inventada.

## Decisiones del usuario

1. **Código de 6 dígitos**, no un enlace.
2. **SMTP genérico** (por ejemplo, Gmail con una contraseña de aplicación).
3. **Sin verificar no se puede usar nada**; las cuentas que ya existen quedan verificadas.

## Recorrido

1. La persona se registra. La API crea la cuenta y la sesión, marca el correo como pendiente y
   envía el código (`{código} es tu código de DataFlow AI`).
2. La web ve `email_verified: false` y muestra **Verifica tu correo**: el campo del código,
   «Enviar otro código» y «Usar otra cuenta».
3. `POST /auth/email-verification` con el código. Si es correcto, la cuenta queda verificada en
   todas sus sesiones y la web abre el inicio.
4. Mientras tanto, cualquier otra ruta responde 403 `EMAIL_NOT_VERIFIED`.

| Regla                | Valor                                 | Variable                        |
| -------------------- | ------------------------------------- | ------------------------------- |
| Caducidad del código | 15 min                                | `DATAFLOW_EMAIL_CODE_MINUTES`   |
| Intentos por código  | 5 (después hay que pedir otro)        | `DATAFLOW_EMAIL_CODE_ATTEMPTS`  |
| Espera entre envíos  | 60 s                                  | `DATAFLOW_EMAIL_RESEND_SECONDS` |
| Lo que se guarda     | la huella del código, nunca el código | —                               |

Errores estables:

- `EMAIL_NOT_VERIFIED` (403): la cuenta aún no verificó su correo.
- `EMAIL_CODE_INVALID` (422): el código no es correcto; el mensaje dice cuántos intentos quedan.
- `EMAIL_CODE_EXPIRED` (422): el código caducó o se agotaron sus intentos.
- `EMAIL_RESEND_TOO_SOON` (429): todavía no se puede pedir otro código.
- `EMAIL_ALREADY_VERIFIED` (409): el correo ya estaba verificado.
- `EMAIL_UNAVAILABLE` (503): el correo no salió o el envío no está configurado.

## Configuración

`DATAFLOW_EMAIL_VERIFICATION`:

- `auto` (por defecto): obligatoria si hay `DATAFLOW_SMTP_HOST`.
- `required`: no arranca sin correo.
- `off`: desactivada.

Con Gmail:

1. Activar la verificación en dos pasos de la cuenta de Google y crear una **contraseña de
   aplicación** (Cuenta de Google → Seguridad → Contraseñas de aplicaciones).
2. Guardarla en `infrastructure/compose/secrets/smtp_password.txt` (git lo ignora) y añadir a
   `infrastructure/compose/.env`:

   ```
   DATAFLOW_SMTP_HOST=smtp.gmail.com
   DATAFLOW_SMTP_USERNAME=tu.cuenta@gmail.com
   DATAFLOW_SMTP_PASSWORD_SECRET_FILE=./secrets/smtp_password.txt
   ```

3. Reiniciar la API (`docker compose … up -d api`).

La contraseña llega a la API como secreto de Docker (`/run/secrets/smtp_password`) y nunca se
registra. En producción, `provision.sh` crea el archivo vacío `/opt/dataflow/secrets/smtp_password`.

## Implementación

- `integrations/email`: puerto `Mailer`; `SmtpMailer` (`smtplib`, STARTTLS o TLS, valida el
  certificado y no repite en el error la respuesta del servidor); `OutboxMailer` (un JSON por
  mensaje, para pruebas).
- `identity`:
  - `VerificationPolicy` y `send_code`/`verify_email` en `application.py`;
  - `EmailVerificationRecord` en `infrastructure.py`, con bloqueo de fila al verificar y al
    reenviar;
  - `SessionIdentity.email_verified`.
- `bootstrap/email.py`: elige el `Mailer` y redacta el mensaje.
- `bootstrap/dependencies.py`: `SessionOnly` (cualquier sesión) y `CurrentIdentity`
  (verificada).
- Web: `features/identity/verify-email.tsx`; `AuthGate` la muestra si `email_verified` es
  `false`.

## Pruebas

- `tests/test_phase35_email_verification.py`: bloqueo, código incorrecto, CSRF, caducidad,
  intentos, reenvío, cuentas anteriores, fallo del correo, configuración y SMTP simulado.
- `tests/test_migration_0031.py`: ida y vuelta, modelo igual a la migración y bajada bloqueada
  con cuentas pendientes.
- E2E: los servidores de prueba exigen la verificación con el buzón en disco. Todas las pruebas
  verifican la cuenta que crean, y `access.spec.ts` recorre la pantalla: código incorrecto,
  reenvío y entrada.
