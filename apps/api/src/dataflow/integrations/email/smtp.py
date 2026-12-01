"""Envío por SMTP con `smtplib` (STARTTLS en el 587 o TLS directo en el 465).

Sirve para Gmail con una «contraseña de aplicación» y para cualquier servidor SMTP. Se valida el
certificado del servidor; la conexión se abre por mensaje (los correos son pocos).
"""

import smtplib
import ssl
from email.message import EmailMessage as MimeMessage
from email.utils import formataddr, make_msgid
from typing import Literal

from dataflow.integrations.email.port import EmailMessage, MailerError

Security = Literal["starttls", "ssl"]


class SmtpMailer:
    def __init__(
        self,
        host: str,
        port: int,
        security: Security,
        username: str | None,
        password: str | None,
        sender: str,
        sender_name: str = "DataFlow AI",
        timeout: float = 20.0,
    ) -> None:
        self.host, self.port, self.security = host, port, security
        self.username, self.password = username, password
        self.sender, self.sender_name, self.timeout = sender, sender_name, timeout

    def send(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = formataddr((self.sender_name, self.sender))
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime["Message-ID"] = make_msgid(domain=self.sender.rpartition("@")[2] or None)
        mime.set_content(message.text)
        context = ssl.create_default_context()
        try:
            if self.security == "ssl":
                with smtplib.SMTP_SSL(
                    self.host, self.port, timeout=self.timeout, context=context
                ) as server:
                    self.deliver(server, mime)
            else:
                with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as server:
                    server.starttls(context=context)
                    self.deliver(server, mime)
        except (smtplib.SMTPException, OSError) as exc:
            # Sin el detalle del servidor: podría repetir el usuario o la dirección.
            raise MailerError(f"No se pudo enviar el correo ({type(exc).__name__}).") from exc

    def deliver(self, server: smtplib.SMTP, mime: MimeMessage) -> None:
        if self.username and self.password:
            server.login(self.username, self.password)
        server.send_message(mime)
