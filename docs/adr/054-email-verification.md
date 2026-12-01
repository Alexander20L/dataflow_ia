# ADR-054 — Verificación del correo con un código de 6 dígitos

Estado: aceptado e implementado en la Fase 35 (API 0.44.0, migración 0031). Documentación:
[Fase 35](../architecture/phase-35.md).

## Contexto

`POST /auth/register` creaba la cuenta y abría la sesión al momento, sin comprobar el correo. En
la revisión del proyecto, el asesor se registró con una dirección inventada y entró sin problema.
DataFlow no enviaba correos: no había adaptador ni configuración SMTP.

## Decisión

1. **Código de 6 dígitos** enviado al correo. La persona lo escribe en la pantalla «Verifica tu
   correo». Se eligió un código y no un enlace porque funciona aunque cambie la dirección
   pública, como pasa con el túnel de Cloudflare.
2. **Sin verificar, la cuenta no puede usar nada**. La dependencia `CurrentIdentity` responde
   403 `EMAIL_NOT_VERIFIED`, y solo `SessionOnly` (las rutas de `identity`) permite consultar la
   sesión, verificar, pedir otro código y salir. `SessionResponse` lleva `email_verified`.
3. **Reglas del código**:
   - caduca a los 15 minutos;
   - admite 5 intentos;
   - el reenvío exige 60 s de espera y deja sin valor el código anterior;
   - solo se guarda su huella (`sha256` con el id de la cuenta), nunca el código.
4. **SMTP genérico con la biblioteca estándar** (`integrations/email`, puerto `Mailer`), sin
   dependencias nuevas. Con Gmail se usa `smtp.gmail.com:587`, STARTTLS y una contraseña de
   aplicación guardada como secreto de Docker (`smtp_password`), igual que la clave de la IA.
5. **`DATAFLOW_EMAIL_VERIFICATION=auto`** (por defecto): la verificación es obligatoria si hay
   un servidor SMTP configurado. Con `required` y sin correo, la API no arranca; `off` la
   desactiva.
6. **Migración 0031 aditiva y sin datos**: la tabla `identity_email_verifications`. Una cuenta
   sin fila, como todas las anteriores, cuenta como verificada.

## Decisiones tomadas sin consulta

- **El registro no falla si el correo no sale**: la cuenta queda pendiente y la persona pide
  otro código, y el fallo se informa (503 `EMAIL_UNAVAILABLE`). Así un corte del SMTP no deja
  cuentas a medio crear.
- **La sesión se crea al registrarse**, pero sin acceso: la pantalla del código la usa para
  verificar y reenviar sin pedir otra vez la contraseña.
- **Asunto con el código** («123456 es tu código de DataFlow AI»), para que se lea en la
  notificación del móvil.
- **Bajar de 0031 se bloquea** si hay cuentas sin verificar, porque al no tener fila quedarían
  verificadas.
- **Pruebas sin correo real**: pytest desactiva la verificación salvo en sus pruebas propias. Los
  E2E la activan con un buzón en disco (`DATAFLOW_EMAIL_PROVIDER=outbox`) del que leen el
  código.

## Alternativas descartadas

- **Enlace de confirmación**: depende de una dirección pública fija.
- **Servicio de envío (Resend, Brevo…)**: obliga a crear una cuenta y a verificar un dominio
  propio para enviar a cualquier destinatario.
- **Entrar con un aviso y limitar solo las cargas**: deja usar la cuenta con un correo falso,
  que es justo lo que se quiere evitar.

## Consecuencias

- Para activarla en un despliegue hay que configurar `DATAFLOW_SMTP_HOST`,
  `DATAFLOW_SMTP_USERNAME` y el secreto con la contraseña. Mientras no se configure, todo
  funciona como antes (`auto`).
- Gmail limita el envío a unos 500 correos al día por cuenta.
- Límite conocido: alguien puede registrar una dirección ajena y dejarla sin verificar. La
  dueña no puede registrarse con ella hasta que esa cuenta se borre a mano. Liberar cuentas
  pendientes antiguas queda para más adelante.
