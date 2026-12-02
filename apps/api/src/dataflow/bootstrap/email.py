"""Composición del correo (Fase 35, ADR-054): el `Mailer` según la configuración y el emisor del
código de verificación que usa `identity`.

`DATAFLOW_EMAIL_PROVIDER`: `auto` (SMTP si hay `DATAFLOW_SMTP_HOST`; si no, sin correo),
`disabled`, `smtp` u `outbox` (pruebas: un JSON por mensaje en `DATAFLOW_EMAIL_OUTBOX_PATH`).
"""

from collections.abc import Callable

from dataflow.integrations.email import EmailMessage, Mailer, MailerError
from dataflow.integrations.email.outbox import OutboxMailer
from dataflow.integrations.email.smtp import SmtpMailer
from dataflow.modules.identity.application import (
    CodeSender,
    DeliveryFailed,
    ResetSender,
    VerificationPolicy,
)
from dataflow.modules.identity.contracts import User
from dataflow.platform.config import Settings, get_settings


def mailer(settings: Settings | None = None) -> Mailer | None:
    settings = settings or get_settings()
    provider = settings.effective_email_provider()
    if provider == "outbox":
        return OutboxMailer(settings.email_outbox_path)
    if provider == "smtp" and settings.smtp_host:
        sender = settings.email_from or settings.smtp_username or ""
        return SmtpMailer(
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_security,
            settings.smtp_username,
            settings.smtp_secret(),
            sender,
        )
    return None


def verification_message(user: User, code: str, minutes: int) -> EmailMessage:
    return EmailMessage(
        to=user.email,
        subject=f"{code} es tu código de DataFlow AI",
        text=(
            f"Hola, {user.name}:\n\n"
            "Tu código para verificar tu correo en DataFlow AI es:\n\n"
            f"    {code}\n\n"
            f"Caduca en {minutes} minutos. Si no creaste una cuenta en DataFlow AI, ignora este "
            "mensaje: sin el código nadie puede usarla.\n"
        ),
    )


def reset_message(user: User, code: str, minutes: int) -> EmailMessage:
    return EmailMessage(
        to=user.email,
        subject=f"{code} es tu código para cambiar la contraseña de DataFlow AI",
        text=(
            f"Hola, {user.name}:\n\n"
            "Pediste cambiar la contraseña de tu cuenta de DataFlow AI. Tu código es:\n\n"
            f"    {code}\n\n"
            f"Caduca en {minutes} minutos. Si no lo pediste tú, ignora este mensaje: tu "
            "contraseña no cambia sin el código.\n"
        ),
    )


def sender_for(
    compose: Callable[[User, str, int], EmailMessage], settings: Settings | None = None
) -> CodeSender | None:
    chosen = mailer(settings)
    if chosen is None:
        return None
    outgoing: Mailer = chosen

    def send(user: User, code: str, minutes: int) -> None:
        try:
            outgoing.send(compose(user, code, minutes))
        except MailerError as exc:
            raise DeliveryFailed(str(exc)) from exc

    return send


def code_sender(settings: Settings | None = None) -> CodeSender | None:
    return sender_for(verification_message, settings)


def reset_sender(settings: Settings | None = None) -> ResetSender | None:
    """Fase 36: el código para cambiar la contraseña."""
    return sender_for(reset_message, settings)


def verification_policy(settings: Settings | None = None) -> VerificationPolicy:
    settings = settings or get_settings()
    return VerificationPolicy(
        required=settings.email_verification_required(),
        minutes=settings.email_code_minutes,
        attempts=settings.email_code_attempts,
        resend_seconds=settings.email_resend_seconds,
    )
