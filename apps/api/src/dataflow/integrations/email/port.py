"""Puerto `Mailer`: un mensaje de texto a un destinatario; un error estable si no sale."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str


class MailerError(Exception):
    """El correo no salió (servidor caído, credenciales rechazadas, destinatario inválido…)."""


class Mailer(Protocol):
    def send(self, message: EmailMessage) -> None: ...
