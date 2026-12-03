# Fase 36 — Ver la contraseña y recuperarla

Estado: **implementada** (API 0.45.0, migración 0032). Decisión:
[ADR-055](../adr/055-password-reset.md).

## Objetivo

- Poder ver la contraseña mientras se escribe, al entrar y al crear la cuenta.
- Recuperar la cuenta cuando se olvida la contraseña, sin ayuda de nadie.

## Recorrido

1. En «Iniciar sesión», **«¿Olvidaste tu contraseña?»** abre **Recupera tu contraseña**.
2. La persona escribe su correo y pulsa **Enviar código**. La pantalla siempre dice «Si el correo
   tiene una cuenta, te enviamos un código».
3. Llega «123456 es tu código para cambiar la contraseña de DataFlow AI».
4. La persona escribe el código y la **contraseña nueva** (mínimo 12 caracteres, con el botón del
   ojo) y pulsa **Cambiar contraseña**. Entra directamente, y sus demás sesiones se cierran.

Errores:

- `RESET_CODE_INVALID` (422): el código no es correcto (el mensaje dice cuántos intentos quedan),
  caducó o se agotaron sus intentos.
- `RATE_LIMITED` (429): demasiados intentos con ese correo o desde esa IP.
- `EMAIL_UNAVAILABLE` (503): el envío de correos no está configurado.

## Implementación

- `identity/application.py`: `request_password_reset` y `reset_password`, con la misma
  `VerificationPolicy` que la Fase 35.
- `identity/infrastructure.py`: `PasswordResetRecord` (0032) y `replace_password`, que en una
  transacción cambia la contraseña, borra la petición y las sesiones, y verifica el correo.
- `bootstrap/email.py`: `reset_message` y `reset_sender`.
- Web:
  - `features/identity/password-field.tsx` (botón del ojo, con `aria-pressed`);
  - `features/identity/password-reset.tsx` (las dos pantallas);
  - `AuthScreen` alterna entre entrar, crear cuenta y recuperar.

## Pruebas

- `tests/test_phase36_password_reset.py`:
  - el cambio cierra las demás sesiones;
  - la contraseña anterior deja de servir;
  - el código no se puede reutilizar;
  - no revela si la cuenta existe;
  - caducidad, intentos y espera para reenviar;
  - verifica un correo pendiente;
  - el fallo del correo no se revela;
  - sin correo responde 503.
- `tests/test_migration_0032.py`: ida y vuelta y modelo igual a la migración.
- E2E `access.spec.ts`: mostrar y ocultar la contraseña, y la recuperación completa hasta entrar
  con la contraseña nueva.
