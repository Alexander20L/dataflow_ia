"""Buzón en disco para pruebas y desarrollo: cada mensaje es un JSON en un directorio.

Lo usan pytest y los E2E para leer el código enviado; nunca sale nada a la red.
"""

import json
import time
from pathlib import Path
from uuid import uuid4

from dataflow.integrations.email.port import EmailMessage, MailerError


class OutboxMailer:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def send(self, message: EmailMessage) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            name = f"{time.time_ns():020d}-{uuid4().hex}.json"
            temporary = self.directory / f".{name}.tmp"
            temporary.write_text(
                json.dumps(
                    {"to": message.to, "subject": message.subject, "text": message.text},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            temporary.replace(self.directory / name)
        except OSError as exc:
            raise MailerError("No se pudo escribir el correo en el buzón.") from exc


def latest_for(directory: Path, address: str) -> EmailMessage | None:
    """El último mensaje del buzón para una dirección (pruebas)."""
    found: EmailMessage | None = None
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if str(data["to"]).lower() == address.lower():
            found = EmailMessage(data["to"], data["subject"], data["text"])
    return found
