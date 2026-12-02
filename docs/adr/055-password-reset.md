# ADR-055 — Ver la contraseña y recuperarla con un código por correo

Estado: aceptado e implementado en la Fase 36 (API 0.45.0, migración 0032). Documentación:
[Fase 36](../architecture/phase-36.md).

## Contexto

La pantalla de acceso no dejaba ver la contraseña mientras se escribía, y quien la olvidaba no
tenía forma de recuperar su cuenta. La Fase 35 (ADR-054) ya envía correos con un código de 6
dígitos.

## Decisión

1. **Botón para mostrar u ocultar la contraseña** (`PasswordField`) en «Iniciar sesión», «Crear
   cuenta» y «Contraseña nueva».
2. **Recuperación con un código de 6 dígitos**, el mismo mecanismo que la verificación:
   - `POST /auth/password-reset` con el correo responde siempre 202;
   - `POST /auth/password-reset/confirm` con el correo, el código y la contraseña nueva abre una
     sesión.
3. **No se revela si un correo existe**: la petición responde igual con una cuenta o sin ella,
   aunque haya que esperar para reenviar o el correo no salga. El error de confirmación es el
   mismo (`RESET_CODE_INVALID`) para un código incorrecto, caducado o de un correo sin cuenta.
4. **Mismas reglas que la verificación**:
   - caduca en 15 min y admite 5 intentos;
   - el reenvío exige 60 s de espera;
   - solo se guarda la huella del código;
   - cuenta dentro del límite de intentos por correo e IP.
5. **Al cambiarla se cierran todas las sesiones** de la cuenta y se borra la petición, en una
   sola transacción. Se abre una sesión nueva.
6. **El correo queda verificado**, porque recibir el código demuestra que es de esa persona.
7. **Migración 0032 aditiva**: la tabla `identity_password_resets`, con una petición por
   cuenta.

## Decisiones tomadas sin consulta

- **Sin correo configurado, la recuperación responde 503** `EMAIL_UNAVAILABLE`, sea cual sea el
  correo, así que tampoco revela nada.
- **La bajada de 0032 no se bloquea**: las peticiones caducan en minutos y perderlas solo obliga
  a pedir otro código.
- **El asunto lleva el código** («123456 es tu código para cambiar la contraseña de DataFlow
  AI»), como en la verificación.

## Alternativas descartadas

- **Enlace de recuperación**: depende de una dirección pública fija, como en ADR-054.
- **Mantener las demás sesiones abiertas**: si la contraseña se cambia porque alguien la
  conocía, esa persona seguiría dentro.

## Consecuencias

- Necesita el SMTP de la Fase 35. Sin él, la pantalla muestra que el envío no está
  configurado.
- Las pruebas E2E recorren el ojo y la recuperación completa con el buzón en disco.
